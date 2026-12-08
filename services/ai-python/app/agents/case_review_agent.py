"""Case Review Agent with PostgreSQL Checkpoint persistence & strict HITL Proposal schemas.

Dual-service write boundary invariant:
- This agent writes ONLY to `ai_agent_checkpoints`, `ai_action_proposals` (status='PENDING'),
  and `audit_trace_logs` via `lexvault_app` + `SET LOCAL` RLS.
- It NEVER writes directly to `case_milestones`, `time_entries`, or `cases`.
- Every proposal's `structured_payload` is validated against the frozen Sprint 2 Pydantic
  schemas so Java `POST /api/v1/proposals/{id}/approve` commits them atomically with zero friction.
"""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from datetime import date, timedelta
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

from app.db import DatabaseManager, write_audit_log
from app.providers.llm import LLMClient
from app.schemas import (
    AddMilestonePayload,
    AgentReviewRequest,
    AgentReviewResponse,
    CheckpointView,
    CitationItem,
    ContractRiskFlagPayload,
    DraftTimeEntryPayload,
    GeneratedProposalDraft,
    ProposalSummaryView,
    RagSearchRequest,
)
from app.security import AuthenticatedLawyer
from app.services.rag_service import LegalRagService
from app.xray import record_trace

logger = logging.getLogger("lexvault.agent")

_DATE_RE = re.compile(r"(20\d{2})[-年/.](\d{1,2})[-月/.](\d{1,2})日?")
_PERCENT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")


class _LLMProposalBundle(BaseModel):
    summary: str = Field(..., min_length=1, max_length=1200)
    proposals: list[GeneratedProposalDraft] = Field(default_factory=list)


def _validate_frozen_payload(proposal_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Enforce Sprint 2 frozen JSON contract for Java ProposalApprovalService."""
    if proposal_type == "ADD_MILESTONE":
        return AddMilestonePayload.model_validate(payload).model_dump()
    if proposal_type == "DRAFT_TIME_ENTRY":
        return DraftTimeEntryPayload.model_validate(payload).model_dump()
    if proposal_type == "CONTRACT_RISK_FLAG":
        return ContractRiskFlagPayload.model_validate(payload).model_dump(exclude_none=True)
    raise ValueError(f"Unsupported proposal_type: {proposal_type}")


def _extract_first_iso_date(text: str) -> Optional[date]:
    m = _DATE_RE.search(text)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


class CaseReviewAgent:
    def __init__(
        self,
        *,
        db: DatabaseManager,
        rag_service: LegalRagService,
        llm: LLMClient,
    ) -> None:
        self._db = db
        self._rag = rag_service
        self._llm = llm

    async def run_review(
        self, lawyer: AuthenticatedLawyer, req: AgentReviewRequest
    ) -> AgentReviewResponse:
        t0 = time.perf_counter()
        session_id = req.session_id or uuid.uuid4()
        checkpoints: list[CheckpointView] = []

        # ------------------------------------------------------------------
        # Step 1: LOAD_CASE_CONTEXT (strictly bound by PostgreSQL FORCE RLS)
        # ------------------------------------------------------------------
        async with self._db.lawyer_transaction(lawyer) as conn:
            cur_case = await conn.execute(
                """
                SELECT case_id, case_no, title, case_type, status, is_confidential
                FROM cases
                WHERE case_id = %s
                """,
                (str(req.case_id),),
            )
            case_row = await cur_case.fetchone()
            if case_row is None:
                await write_audit_log(
                    conn,
                    firm_id=lawyer.firm_id,
                    lawyer_id=lawyer.lawyer_id,
                    event_category="SECURITY_RLS_BLOCK",
                    sql_or_action="AGENT_REVIEW_CASE_RLS_BLOCKED",
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    detail={"case_id": str(req.case_id), "task_type": req.task_type},
                )
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={
                        "code": "CASE_NOT_FOUND_OR_RLS_HIDDEN",
                        "message": "Case not found or blocked by PostgreSQL RLS Chinese Wall",
                    },
                )

            cur_chunks = await conn.execute(
                """
                SELECT chunk_id, doc_id, version_id, page_no, para_index, raw_content, metadata
                FROM document_chunks
                WHERE case_id = %s
                  AND is_latest_version = true
                ORDER BY page_no ASC, para_index ASC
                LIMIT 30
                """,
                (str(req.case_id),),
            )
            case_chunks = await cur_chunks.fetchall()

            cp1 = await self._save_checkpoint(
                conn,
                firm_id=lawyer.firm_id,
                session_id=session_id,
                case_id=req.case_id,
                lawyer_id=lawyer.lawyer_id,
                step_no=1,
                node_name="LOAD_CASE_CONTEXT",
                state={
                    "case_no": case_row["case_no"],
                    "case_title": case_row["title"],
                    "case_type": case_row["case_type"],
                    "task_type": req.task_type,
                    "as_of_date": req.as_of_date.isoformat(),
                    "chunk_count": len(case_chunks),
                },
            )
            checkpoints.append(cp1)

        # ------------------------------------------------------------------
        # Step 2: RETRIEVE_EVIDENCE_AND_STATUTES (Temporal Hybrid Search)
        # ------------------------------------------------------------------
        search_queries = self._task_queries(req.task_type, req.instructions)
        evidence_map: dict[str, CitationItem] = {}
        for q in search_queries:
            res, _ = await self._rag.search(
                lawyer,
                RagSearchRequest(
                    query=q,
                    case_id=req.case_id,
                    as_of_date=req.as_of_date,
                    top_k=5,
                    include_statutes=True,
                    rerank=True,
                ),
            )
            for hit in res.hits:
                evidence_map.setdefault(hit.citation_label, hit)

        # Also ensure all loaded case chunks are addressable as verified citations
        for ch in case_chunks:
            label = f"卷宗 P.{ch['page_no']} §{ch['para_index']}"
            if label not in evidence_map:
                evidence_map[label] = CitationItem(
                    source_type="CASE_DOC",
                    source_id=ch["chunk_id"],
                    citation_label=label,
                    content=ch["raw_content"],
                    rrf_score=0.0,
                    rerank_score=0.0,
                    doc_id=ch["doc_id"],
                    version_id=ch["version_id"],
                    page_no=ch["page_no"],
                    para_index=ch["para_index"],
                )

        evidence_list = list(evidence_map.values())
        async with self._db.lawyer_transaction(lawyer) as conn:
            cp2 = await self._save_checkpoint(
                conn,
                firm_id=lawyer.firm_id,
                session_id=session_id,
                case_id=req.case_id,
                lawyer_id=lawyer.lawyer_id,
                step_no=2,
                node_name="RETRIEVE_EVIDENCE_AND_STATUTES",
                state={
                    "queries": search_queries,
                    "evidence_count": len(evidence_list),
                    "citation_labels": [e.citation_label for e in evidence_list[:12]],
                },
            )
            checkpoints.append(cp2)

        # ------------------------------------------------------------------
        # Step 3: ANALYZE_RISKS_AND_DEADLINES (LLM Structured Output / Fallback)
        # ------------------------------------------------------------------
        summary_text, validated_drafts, used_provider, tok_in, tok_out = (
            await self._analyze_and_build_proposals(
                case_row=case_row,
                req=req,
                case_chunks=case_chunks,
                evidence_map=evidence_map,
            )
        )

        async with self._db.lawyer_transaction(lawyer) as conn:
            cp3 = await self._save_checkpoint(
                conn,
                firm_id=lawyer.firm_id,
                session_id=session_id,
                case_id=req.case_id,
                lawyer_id=lawyer.lawyer_id,
                step_no=3,
                node_name="ANALYZE_RISKS_AND_DEADLINES",
                state={
                    "llm_provider": used_provider,
                    "summary": summary_text,
                    "draft_proposal_count": len(validated_drafts),
                    "proposal_types": [d.proposal_type for d in validated_drafts],
                },
            )
            checkpoints.append(cp3)

        # ------------------------------------------------------------------
        # Step 4: PERSIST_HITL_PROPOSALS (`ai_action_proposals` status=PENDING)
        # ------------------------------------------------------------------
        persisted_proposals: list[ProposalSummaryView] = []
        async with self._db.lawyer_transaction(lawyer) as conn:
            for draft in validated_drafts:
                citations_payload = [
                    {
                        "source_type": evidence_map[lbl].source_type,
                        "source_id": str(evidence_map[lbl].source_id),
                        "citation_label": lbl,
                        "page_no": evidence_map[lbl].page_no,
                        "para_index": evidence_map[lbl].para_index,
                        "snippet": evidence_map[lbl].content[:160],
                    }
                    for lbl in draft.citation_labels
                    if lbl in evidence_map
                ]
                cur_prop = await conn.execute(
                    """
                    INSERT INTO ai_action_proposals (
                        firm_id, case_id, session_id, proposal_type, title,
                        structured_payload, citations_json, status
                    ) VALUES (
                        %s, %s, %s, %s, %s,
                        %s::jsonb, %s::jsonb, 'PENDING'
                    )
                    RETURNING proposal_id, case_id, session_id, proposal_type, title,
                              structured_payload, citations_json, status, created_at
                    """,
                    (
                        str(lawyer.firm_id),
                        str(req.case_id),
                        str(session_id),
                        draft.proposal_type,
                        draft.title[:200],
                        json.dumps(draft.structured_payload, ensure_ascii=False),
                        json.dumps(citations_payload, ensure_ascii=False),
                    ),
                )
                row = await cur_prop.fetchone()
                persisted_proposals.append(ProposalSummaryView.model_validate(row))

            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            cp4 = await self._save_checkpoint(
                conn,
                firm_id=lawyer.firm_id,
                session_id=session_id,
                case_id=req.case_id,
                lawyer_id=lawyer.lawyer_id,
                step_no=4,
                node_name="PERSIST_HITL_PROPOSALS",
                state={
                    "status": "AWAITING_LAWYER_HITL_APPROVAL",
                    "proposal_ids": [str(p.proposal_id) for p in persisted_proposals],
                    "latency_ms": latency_ms,
                },
            )
            checkpoints.append(cp4)

            await write_audit_log(
                conn,
                firm_id=lawyer.firm_id,
                lawyer_id=lawyer.lawyer_id,
                event_category="AI_RAG_TRACE",
                sql_or_action=f"CASE_REVIEW_AGENT:{req.task_type}",
                latency_ms=latency_ms,
                token_in=tok_in,
                token_out=tok_out,
                cache_hit=False,
                detail={
                    "session_id": str(session_id),
                    "case_id": str(req.case_id),
                    "checkpoints_saved": len(checkpoints),
                    "proposals_created": len(persisted_proposals),
                    "llm_provider": used_provider,
                },
            )

        record_trace(
            sql_or_proc="AGENT 4-Step Pipeline -> INSERT ai_agent_checkpoints + INSERT ai_action_proposals (PENDING)",
            index_path="FORCE RLS rls_ai_checkpoints_wall + rls_ai_proposals_wall + hybrid_legal_search",
            rows_returned=len(persisted_proposals),
            cache=f"Agent Session {str(session_id)[:8]} ({latency_ms}ms)",
            token_in=tok_in,
            token_out=tok_out,
        )

        return AgentReviewResponse(
            session_id=session_id,
            case_id=req.case_id,
            task_type=req.task_type,
            as_of_date=req.as_of_date,
            summary=summary_text,
            checkpoints=checkpoints,
            proposals=persisted_proposals,
            llm_provider=used_provider,
            latency_ms=latency_ms,
        )

    async def get_session(
        self, lawyer: AuthenticatedLawyer, session_id: UUID
    ) -> dict[str, Any]:
        """Restore Agent checkpoints and HITL proposals from PostgreSQL under `SET LOCAL` RLS."""
        async with self._db.lawyer_transaction(lawyer) as conn:
            cur_cp = await conn.execute(
                """
                SELECT checkpoint_id, session_id, case_id, lawyer_id, step_no,
                       node_name, state_json, created_at
                FROM ai_agent_checkpoints
                WHERE session_id = %s
                ORDER BY step_no ASC
                """,
                (str(session_id),),
            )
            cp_rows = await cur_cp.fetchall()
            if not cp_rows:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={
                        "code": "SESSION_NOT_FOUND_OR_RLS_HIDDEN",
                        "message": "Agent session not found or blocked by PostgreSQL RLS",
                    },
                )

            cur_prop = await conn.execute(
                """
                SELECT proposal_id, case_id, session_id, proposal_type, title,
                       structured_payload, citations_json, status, created_at
                FROM ai_action_proposals
                WHERE session_id = %s
                ORDER BY created_at ASC
                """,
                (str(session_id),),
            )
            prop_rows = await cur_prop.fetchall()

        record_trace(
            sql_or_proc="SELECT * FROM ai_agent_checkpoints + ai_action_proposals WHERE session_id = ?",
            index_path="idx_checkpoints_case_session + FORCE RLS",
            rows_returned=len(cp_rows) + len(prop_rows),
        )
        return {
            "session_id": str(session_id),
            "case_id": str(cp_rows[0]["case_id"]),
            "checkpoints": [CheckpointView.model_validate(r).model_dump(mode="json") for r in cp_rows],
            "proposals": [ProposalSummaryView.model_validate(r).model_dump(mode="json") for r in prop_rows],
        }

    async def list_case_sessions(
        self, lawyer: AuthenticatedLawyer, case_id: UUID
    ) -> list[dict[str, Any]]:
        async with self._db.lawyer_transaction(lawyer) as conn:
            cur = await conn.execute(
                """
                SELECT session_id,
                       MAX(step_no) AS latest_step,
                       MAX(created_at) AS updated_at,
                       COUNT(*) AS checkpoint_count
                FROM ai_agent_checkpoints
                WHERE case_id = %s
                GROUP BY session_id
                ORDER BY MAX(created_at) DESC
                LIMIT 20
                """,
                (str(case_id),),
            )
            rows = await cur.fetchall()
        record_trace(
            sql_or_proc="SELECT session_id FROM ai_agent_checkpoints WHERE case_id = ? GROUP BY session_id",
            index_path="idx_checkpoints_case_session + FORCE RLS",
            rows_returned=len(rows),
        )
        return [
            {
                "session_id": str(r["session_id"]),
                "latest_step": r["latest_step"],
                "checkpoint_count": r["checkpoint_count"],
                "updated_at": r["updated_at"].isoformat(),
            }
            for r in rows
        ]

    async def _save_checkpoint(
        self,
        conn,
        *,
        firm_id: UUID,
        session_id: UUID,
        case_id: UUID,
        lawyer_id: UUID,
        step_no: int,
        node_name: str,
        state: dict[str, Any],
    ) -> CheckpointView:
        cur = await conn.execute(
            """
            INSERT INTO ai_agent_checkpoints (
                firm_id, session_id, case_id, lawyer_id, step_no, node_name, state_json
            ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (session_id, step_no) DO UPDATE
                SET node_name = EXCLUDED.node_name,
                    state_json = EXCLUDED.state_json,
                    created_at = now()
            RETURNING checkpoint_id, session_id, case_id, lawyer_id,
                      step_no, node_name, state_json, created_at
            """,
            (
                str(firm_id),
                str(session_id),
                str(case_id),
                str(lawyer_id),
                step_no,
                node_name,
                json.dumps(state, ensure_ascii=False),
            ),
        )
        row = await cur.fetchone()
        return CheckpointView.model_validate(row)

    def _task_queries(self, task_type: str, instructions: str) -> list[str]:
        base: list[str] = []
        if task_type in {"FULL_REVIEW", "CONTRACT_RISK"}:
            base.append("违约金 过分高于 损失赔偿 合同风险 条款")
        if task_type in {"FULL_REVIEW", "DEADLINE_EXTRACT"}:
            base.append("一审判决 裁定 送达 十五日 上诉期 诉讼时效 逾期")
        if task_type == "TIME_ENTRY_DRAFT":
            base.append("合同 审查 起诉状 违约金 核心条款")
        if instructions.strip():
            base.append(instructions.strip()[:200])
        return base or ["合同 违约金 诉讼时效"]

    async def _analyze_and_build_proposals(
        self,
        *,
        case_row: dict[str, Any],
        req: AgentReviewRequest,
        case_chunks: list[dict[str, Any]],
        evidence_map: dict[str, CitationItem],
    ) -> tuple[str, list[GeneratedProposalDraft], str, int, int]:
        # 1. Try real LLM structured output if configured
        system_prompt = (
            "你是 LexVault 律所办案审查 Agent。请基于案件卷宗与基准日生效法条输出严格 JSON：\n"
            '{"summary": "...", "proposals": [{"proposal_type": "ADD_MILESTONE|CONTRACT_RISK_FLAG|DRAFT_TIME_ENTRY", '
            '"title": "...", "structured_payload": {...}, "citation_labels": ["..."]}]}\n'
            "字段要求：\n"
            "- ADD_MILESTONE: stage_name, title, due_date(YYYY-MM-DD), priority(STATUTORY_REDLINE|HIGH|NORMAL)\n"
            "- CONTRACT_RISK_FLAG: severity(HIGH|MEDIUM), clause, summary, due_date(可选YYYY-MM-DD)\n"
            "- DRAFT_TIME_ENTRY: work_date(YYYY-MM-DD), billable_hours(0<h<=24), description\n"
            "citation_labels 必须严格从提供的证据角标中选择，严禁捏造。"
        )
        ev_lines = [
            f"- [{lbl}] ({item.source_type}): {item.content}"
            for lbl, item in list(evidence_map.items())[:12]
        ]
        user_prompt = (
            f"案件：{case_row['case_no']} {case_row['title']} ({case_row['case_type']})\n"
            f"任务类型：{req.task_type} | 基准日：{req.as_of_date.isoformat()}\n"
            f"附加要求：{req.instructions or '无'}\n"
            "检索证据：\n" + "\n".join(ev_lines)
        )
        llm_res = await self._llm.generate_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=_LLMProposalBundle,
        )
        if llm_res is not None:
            bundle, provider_name, tok_in, tok_out = llm_res
            validated: list[GeneratedProposalDraft] = []
            for p in bundle.proposals:
                try:
                    clean_payload = _validate_frozen_payload(p.proposal_type, p.structured_payload)
                    valid_cites = [lbl for lbl in p.citation_labels if lbl in evidence_map]
                    validated.append(
                        GeneratedProposalDraft(
                            proposal_type=p.proposal_type,
                            title=p.title,
                            structured_payload=clean_payload,
                            citation_labels=valid_cites,
                        )
                    )
                except Exception as exc:
                    logger.warning("Skipping invalid LLM proposal draft: %s", exc)
            if validated:
                return bundle.summary, validated, provider_name, tok_in, tok_out

        # 2. Deterministic grounded legal analyzer fallback (100% schema-valid & citation-verified)
        drafts = self._rule_based_proposals(
            case_row=case_row,
            req=req,
            case_chunks=case_chunks,
            evidence_map=evidence_map,
        )
        summary = (
            f"已完成案件【{case_row['case_no']} {case_row['title']}】的 {req.task_type} 审查"
            f"（适用基准日 {req.as_of_date.isoformat()}），共扫描 {len(case_chunks)} 条最新卷宗切片与 "
            f"{sum(1 for e in evidence_map.values() if e.source_type == 'STATUTE')} 条生效法条，"
            f"生成 {len(drafts)} 项待人工审批（HITL）业务提案。"
        )
        return (
            summary,
            drafts,
            "grounded_fallback:lexvault-agent-v1",
            max(120, len(user_prompt) // 2),
            max(160, len(summary) + len(drafts) * 85),
        )

    def _rule_based_proposals(
        self,
        *,
        case_row: dict[str, Any],
        req: AgentReviewRequest,
        case_chunks: list[dict[str, Any]],
        evidence_map: dict[str, CitationItem],
    ) -> list[GeneratedProposalDraft]:
        drafts: list[GeneratedProposalDraft] = []
        statute_labels = [
            lbl for lbl, item in evidence_map.items() if item.source_type == "STATUTE"
        ]
        doc_items = [
            item for item in evidence_map.values() if item.source_type == "CASE_DOC"
        ]
        all_doc_text = "\n".join(c["raw_content"] for c in case_chunks)

        # 1. CONTRACT_RISK_FLAG
        if req.task_type in {"FULL_REVIEW", "CONTRACT_RISK"}:
            penalty_chunk = next(
                (c for c in case_chunks if "违约金" in c["raw_content"]), None
            )
            if penalty_chunk is not None:
                pct_match = _PERCENT_RE.search(penalty_chunk["raw_content"])
                pct_val = float(pct_match.group(1)) if pct_match else 0.0
                severity = "HIGH" if pct_val > 30.0 else "MEDIUM"
                clause_name = (
                    (penalty_chunk.get("metadata") or {}).get("clause")
                    or "违约金条款"
                )
                doc_lbl = f"卷宗 P.{penalty_chunk['page_no']} §{penalty_chunk['para_index']}"
                stat_585 = next((l for l in statute_labels if "五百八十五" in l), None)
                cites = [lbl for lbl in (doc_lbl, stat_585) if lbl and lbl in evidence_map]
                remediation_due = (req.as_of_date + timedelta(days=7)).isoformat()
                payload = _validate_frozen_payload(
                    "CONTRACT_RISK_FLAG",
                    {
                        "severity": severity,
                        "clause": str(clause_name),
                        "summary": (
                            f"合同约定违约金比例达 {pct_val:g}%，显著超过一般司法实践 30% 过分高于标准，"
                            "存在被对方请求法院/仲裁机构依法调减或需补充实际损失举证预案的风险。"
                            if pct_val > 30.0
                            else "合同违约金条款需结合实际损失与可得利益进行证据固定与风险复核。"
                        ),
                        "due_date": remediation_due,
                    },
                )
                drafts.append(
                    GeneratedProposalDraft(
                        proposal_type="CONTRACT_RISK_FLAG",
                        title=f"违约金条款风险预警（{clause_name}）",
                        structured_payload=payload,
                        citation_labels=cites,
                    )
                )
            elif doc_items:
                first_doc = doc_items[0]
                payload = _validate_frozen_payload(
                    "CONTRACT_RISK_FLAG",
                    {
                        "severity": "MEDIUM",
                        "clause": "核心履约与责任条款",
                        "summary": f"经 AI 初步审查案件卷宗（{first_doc.citation_label}），建议律师重点复核违约责任上限、付款条件与争议管辖条款。",
                        "due_date": (req.as_of_date + timedelta(days=7)).isoformat(),
                    },
                )
                drafts.append(
                    GeneratedProposalDraft(
                        proposal_type="CONTRACT_RISK_FLAG",
                        title=f"核心条款合规复核建议（{case_row['case_no']}）",
                        structured_payload=payload,
                        citation_labels=[first_doc.citation_label],
                    )
                )

        # 2. ADD_MILESTONE (statutory redlines & deadlines)
        if req.task_type in {"FULL_REVIEW", "DEADLINE_EXTRACT"}:
            appeal_chunk = next(
                (
                    c
                    for c in case_chunks
                    if any(k in c["raw_content"] for k in ("判决", "裁定", "签收", "送达", "上诉"))
                ),
                None,
            )
            stat_171 = next((l for l in statute_labels if "一百七十一" in l), None)
            if appeal_chunk is not None:
                base_date = _extract_first_iso_date(appeal_chunk["raw_content"]) or req.as_of_date
                is_ruling = "裁定" in appeal_chunk["raw_content"] and "判决" not in appeal_chunk["raw_content"]
                days = 10 if is_ruling else 15
                due = (base_date + timedelta(days=days)).isoformat()
                doc_lbl = f"卷宗 P.{appeal_chunk['page_no']} §{appeal_chunk['para_index']}"
                cites = [lbl for lbl in (doc_lbl, stat_171) if lbl and lbl in evidence_map]
                payload = _validate_frozen_payload(
                    "ADD_MILESTONE",
                    {
                        "stage_name": "二审上诉时效红线",
                        "title": f"法定{days}日上诉期届满截止日（自 {base_date.isoformat()} 送达/签收起算）",
                        "due_date": due,
                        "priority": "STATUTORY_REDLINE",
                    },
                )
                drafts.append(
                    GeneratedProposalDraft(
                        proposal_type="ADD_MILESTONE",
                        title=f"法定时效红线：{days}日上诉期届满",
                        structured_payload=payload,
                        citation_labels=cites,
                    )
                )
            else:
                due_date = (req.as_of_date + timedelta(days=15)).isoformat()
                ref_cites = [d.citation_label for d in doc_items[:1]] + ([stat_171] if stat_171 else statute_labels[:1])
                has_overdue = "30日" in all_doc_text or "逾期" in all_doc_text
                payload = _validate_frozen_payload(
                    "ADD_MILESTONE",
                    {
                        "stage_name": "诉讼举证与时效管理" if not has_overdue else "违约催告与举证红线",
                        "title": (
                            "发送逾期交货书面催告函并固定实际损失/可得利益证据清单"
                            if has_overdue
                            else f"完成案件 {case_row['case_no']} 首轮证据目录提交与法定时效核对"
                        ),
                        "due_date": due_date,
                        "priority": "STATUTORY_REDLINE" if has_overdue else "HIGH",
                    },
                )
                drafts.append(
                    GeneratedProposalDraft(
                        proposal_type="ADD_MILESTONE",
                        title=payload["title"][:180],
                        structured_payload=payload,
                        citation_labels=[c for c in ref_cites if c in evidence_map],
                    )
                )

        # 3. DRAFT_TIME_ENTRY
        if req.task_type in {"FULL_REVIEW", "TIME_ENTRY_DRAFT"}:
            hours = 2.0 if req.task_type == "FULL_REVIEW" else 1.5
            doc_ref = doc_items[0].citation_label if doc_items else "案件卷宗"
            payload = _validate_frozen_payload(
                "DRAFT_TIME_ENTRY",
                {
                    "work_date": req.as_of_date.isoformat(),
                    "billable_hours": hours,
                    "description": (
                        f"AI 辅助深度审查案件【{case_row['case_no']}】核心卷宗（{doc_ref}），"
                        "核验基准日生效法条并梳理违约风险与法定时效清单"
                    ),
                },
            )
            drafts.append(
                GeneratedProposalDraft(
                    proposal_type="DRAFT_TIME_ENTRY",
                    title=f"工时草稿建议：{hours}h 卷宗审查与法条核验",
                    structured_payload=payload,
                    citation_labels=[d.citation_label for d in doc_items[:1]],
                )
            )

        return drafts
