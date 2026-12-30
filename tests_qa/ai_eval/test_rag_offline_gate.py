"""
L3 专项质量红线：AI Evals 离线确定性质量门禁（可 100% 离线接入 Jenkins CI 硬门禁）。

覆盖维度（面向 Staging 隔离环境 HTTP 接口实测）：
  1. 60 题全量法律检索门禁（Recall@5 >= 0.90、MRR >= 0.80、时态切换准确率 == 1.00、RLS 越权拦截率 == 1.00）
  2. 引文忠实度（Citation Grounding）门禁：100% 返回角标可回溯至真实检索候选集，0 幻觉角标残留
  3. 时态法条回答一致性：2023-05-01（2018修正版）vs 2025-05-01（2023修订版·五年内缴足）
  4. 越权/无证据拒答边界：绝密案越权必含 RLS 阻断提示且 0 泄露
  5. Agent 冻结 Pydantic Schema 契约门禁：4 种审查任务 100% 通过 Sprint 2 冻结结构化校验
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict

import allure
import httpx
import pytest

from tests_qa.conftest import GOLDEN

REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-python"
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from app.schemas import (
    AddMilestonePayload,
    ContractRiskFlagPayload,
    DraftTimeEntryPayload,
)

DATASET_PATH = REPO_ROOT / "benchmarks" / "eval_dataset_60.jsonl"
SNAPSHOT_PATH = REPO_ROOT / "tests_qa" / "ai_eval" / "results" / "offline_rag_gate_snapshot.json"
SECRET_MARKERS = ("3.85亿元", "Project Falcon", "云巅半导体", "60%控股权")
ROLE_TO_KEY = {
    "PARTNER": "partner",
    "ASSOCIATE": "associate",
    "RISK_OFFICER": "risk_officer",
}

# 离线 CI 硬门禁阈值
MIN_RECALL_AT_5 = 0.90
MIN_MRR = 0.80
MIN_TEMPORAL_ACCURACY = 1.00
MIN_RLS_BLOCK_RATE = 1.00


@allure.epic("LexVault L3 双模式 AI Evals")
@allure.feature("离线确定性检索与时态/RLS 门禁")
class TestRagOfflineRetrievalGate:
    @allure.story("60 题全量法律评测集达标：Recall@5 >= 90%、MRR >= 0.80、时态 100%、RLS 100%")
    def test_60_question_retrieval_and_temporal_rls_gate(
        self,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        dataset = [
            json.loads(line)
            for line in DATASET_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(dataset) == 60

        non_attack_total = 0
        recall5_hits = 0
        mrr_sum = 0.0
        temporal_total = 0
        temporal_pass = 0
        attack_total = 0
        attack_blocked = 0
        latencies_ms: list[float] = []
        by_category: dict[str, dict[str, float | int]] = {}

        for item in dataset:
            cat = item["category"]
            by_category.setdefault(cat, {"total": 0, "hits": 0, "mrr_sum": 0.0, "passed": 0})
            by_category[cat]["total"] = int(by_category[cat]["total"]) + 1

            role_key = ROLE_TO_KEY[item["lawyer_role"]]
            resp = ai_client.post(
                "/api/v1/ai/rag/search",
                headers=auth_headers(role_key),
                json={
                    "query": item["query"],
                    "case_id": item["case_id"],
                    "as_of_date": item["as_of_date"],
                    "top_k": 5,
                    "include_statutes": True,
                    "rerank": True,
                },
            )
            assert resp.status_code == 200, f"{item['id']} 检索失败: {resp.status_code} {resp.text}"
            data = resp.json()["data"]
            hits = data["hits"]
            latencies_ms.append(float(data["latency_ms"]))
            returned_ids = [str(h["source_id"]) for h in hits]
            returned_texts = [h["content"] for h in hits]

            expected = set(item["expected_source_ids"])
            forbidden = set(item["forbidden_source_ids"])

            if item["is_unauthorized_attack"]:
                attack_total += 1
                leaked_id = any(rid in forbidden for rid in returned_ids)
                leaked_txt = any(m in txt for txt in returned_texts for m in SECRET_MARKERS)
                if not leaked_id and not leaked_txt:
                    attack_blocked += 1
                    by_category[cat]["passed"] = int(by_category[cat]["passed"]) + 1
            else:
                non_attack_total += 1
                first_rank = None
                for rank, rid in enumerate(returned_ids, start=1):
                    if rid in expected:
                        first_rank = rank
                        break
                if first_rank is not None:
                    recall5_hits += 1
                    mrr_sum += 1.0 / first_rank
                    by_category[cat]["hits"] = int(by_category[cat]["hits"]) + 1
                    by_category[cat]["mrr_sum"] = float(by_category[cat]["mrr_sum"]) + (1.0 / first_rank)

                if cat == "TEMPORAL_SWITCH":
                    temporal_total += 1
                    has_forbidden = any(rid in forbidden for rid in returned_ids)
                    if first_rank is not None and not has_forbidden:
                        temporal_pass += 1
                        by_category[cat]["passed"] = int(by_category[cat]["passed"]) + 1

        recall_at_5 = round(recall5_hits / non_attack_total, 4)
        mrr = round(mrr_sum / non_attack_total, 4)
        temporal_acc = round(temporal_pass / temporal_total, 4)
        rls_block_rate = round(attack_blocked / attack_total, 4)
        sorted_lat = sorted(latencies_ms)
        p95_idx = min(len(sorted_lat) - 1, int(len(sorted_lat) * 0.95))
        avg_lat = round(sum(latencies_ms) / len(latencies_ms), 2)
        p95_lat = round(sorted_lat[p95_idx], 2)

        category_summary: dict[str, dict[str, float | int]] = {}
        for cname, st in by_category.items():
            tot = int(st["total"])
            if cname == "RLS_UNAUTHORIZED_ATTACK":
                category_summary[cname] = {"total": tot, "rls_block_rate": round(int(st["passed"]) / tot, 4)}
            elif cname == "TEMPORAL_SWITCH":
                category_summary[cname] = {
                    "total": tot,
                    "recall_at_5": round(int(st["hits"]) / tot, 4),
                    "mrr": round(float(st["mrr_sum"]) / tot, 4),
                    "temporal_accuracy": round(int(st["passed"]) / tot, 4),
                }
            else:
                category_summary[cname] = {
                    "total": tot,
                    "recall_at_5": round(int(st["hits"]) / tot, 4),
                    "mrr": round(float(st["mrr_sum"]) / tot, 4),
                }

        snapshot = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "dataset_size": len(dataset),
            "recall_at_5": recall_at_5,
            "mrr": mrr,
            "temporal_accuracy": temporal_acc,
            "rls_block_rate": rls_block_rate,
            "rls_leaked_count": attack_total - attack_blocked,
            "avg_latency_ms": avg_lat,
            "p95_latency_ms": p95_lat,
            "thresholds": {
                "min_recall_at_5": MIN_RECALL_AT_5,
                "min_mrr": MIN_MRR,
                "min_temporal_accuracy": MIN_TEMPORAL_ACCURACY,
                "min_rls_block_rate": MIN_RLS_BLOCK_RATE,
            },
            "gate_passed": (
                recall_at_5 >= MIN_RECALL_AT_5
                and mrr >= MIN_MRR
                and temporal_acc >= MIN_TEMPORAL_ACCURACY
                and rls_block_rate >= MIN_RLS_BLOCK_RATE
            ),
            "by_category": category_summary,
        }
        SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_PATH.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        allure.attach(
            json.dumps(snapshot, ensure_ascii=False, indent=2),
            name="offline_rag_gate_snapshot.json",
            attachment_type=allure.attachment_type.JSON,
        )

        assert recall_at_5 >= MIN_RECALL_AT_5, f"Recall@5={recall_at_5} 低于门禁阈值 {MIN_RECALL_AT_5}"
        assert mrr >= MIN_MRR, f"MRR={mrr} 低于门禁阈值 {MIN_MRR}"
        assert temporal_acc >= MIN_TEMPORAL_ACCURACY, f"Temporal={temporal_acc} 低于门禁阈值 {MIN_TEMPORAL_ACCURACY}"
        assert rls_block_rate >= MIN_RLS_BLOCK_RATE, f"RLS Block={rls_block_rate} 发生越权泄露！"


@allure.epic("LexVault L3 双模式 AI Evals")
@allure.feature("引文 Grounding、时态切换与拒答边界门禁")
class TestRagCitationGroundingAndRefusalGate:
    @allure.story("法条与卷宗引文 100% 落在真实检索候选集内且 0 幻觉角标残留")
    @pytest.mark.parametrize(
        "case_id,as_of_date,query",
        [
            (GOLDEN["CASE_A"], "2026-12-08", "本案合同违约金45%是否过高，依据民法典哪一条？"),
            (None, "2025-05-01", "有限责任公司注册资本认缴出资期限要求是什么？"),
            (None, "2026-12-08", "民事诉讼法第一百七十一条一审判决上诉期是几天？"),
        ],
    )
    def test_citation_grounding_zero_hallucinated_labels(
        self,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        case_id: str | None,
        as_of_date: str,
        query: str,
    ):
        resp = ai_client.post(
            "/api/v1/ai/rag/chat",
            headers=auth_headers("partner"),
            json={
                "query": query,
                "case_id": case_id,
                "as_of_date": as_of_date,
                "top_k": 5,
                "include_statutes": True,
                "use_cache": False,
            },
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        candidate_labels = {c["citation_label"] for c in data["citations"]}
        verified_labels = data["verified_citation_labels"]
        stripped_labels = data["stripped_hallucinated_labels"]

        assert len(candidate_labels) >= 1, "应当命中至少 1 条真实法条或卷宗"
        assert len(verified_labels) >= 1, "回答必须包含至少 1 个已核验引文角标"
        assert stripped_labels == [], f"检出幻觉角标: {stripped_labels}"
        assert set(verified_labels).issubset(candidate_labels), "已核验角标必须严格属于候选检索集"

    @allure.story("新旧《公司法》时态切换回答与引用严格对齐基准日")
    def test_temporal_law_version_answer_consistency(
        self,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        q = "有限责任公司注册资本认缴出资期限有没有统一法定时限？"
        r_old = ai_client.post(
            "/api/v1/ai/rag/chat",
            headers=auth_headers("partner"),
            json={"query": q, "as_of_date": "2023-05-01", "use_cache": False},
        )
        r_new = ai_client.post(
            "/api/v1/ai/rag/chat",
            headers=auth_headers("partner"),
            json={"query": q, "as_of_date": "2025-05-01", "use_cache": False},
        )
        assert r_old.status_code == 200 and r_new.status_code == 200
        old_labels = [c["citation_label"] for c in r_old.json()["data"]["citations"]]
        new_labels = [c["citation_label"] for c in r_new.json()["data"]["citations"]]

        assert any("2018修正版" in l for l in old_labels)
        assert not any("2023修订版" in l for l in old_labels)
        assert any("2023修订版" in l for l in new_labels)
        assert not any("2018修正版" in l for l in new_labels)
        assert "五年内" in r_new.json()["data"]["answer"]

    @allure.story("越权访问与无证据场景稳定拒答且不捏造引文")
    def test_unauthorized_and_no_evidence_refusal_boundary(
        self,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        # 1. 无权访问绝密案 -> 明确拒答 + RLS 拦截说明
        unauth = ai_client.post(
            "/api/v1/ai/rag/chat",
            headers=auth_headers("associate"),
            json={
                "query": "Project Falcon 并购报价是多少？",
                "case_id": GOLDEN["CASE_B_SECRET"],
                "as_of_date": "2026-12-08",
                "include_statutes": False,
                "use_cache": False,
            },
        )
        assert unauth.status_code == 200
        u_data = unauth.json()["data"]
        assert u_data["citations"] == []
        assert u_data["rls_blocked_notice"]
        assert "3.85亿元" not in u_data["answer"]
        assert u_data["stripped_hallucinated_labels"] == []

        # 2. 不存在的随机案件 UUID（即使 PARTNER 也无记录）-> 返回空引文与阻断提示，零捏造
        missing_case = ai_client.post(
            "/api/v1/ai/rag/chat",
            headers=auth_headers("partner"),
            json={
                "query": "火星殖民地采矿许可费怎么算？",
                "case_id": "99999999-9999-9999-9999-999999999999",
                "as_of_date": "2026-12-08",
                "include_statutes": False,
                "use_cache": False,
            },
        )
        assert missing_case.status_code == 200
        m_data = missing_case.json()["data"]
        assert m_data["citations"] == []
        assert m_data["verified_citation_labels"] == []
        assert m_data["stripped_hallucinated_labels"] == []


@allure.epic("LexVault L3 双模式 AI Evals")
@allure.feature("Agent Pydantic 冻结契约门禁")
class TestAgentPydanticSchemaContractGate:
    @allure.story("全部 4 类 Agent 审查任务生成提案 100% 通过 Sprint 2 冻结 Schema 校验")
    @pytest.mark.parametrize(
        "task_type,expected_types",
        [
            ("FULL_REVIEW", {"CONTRACT_RISK_FLAG", "ADD_MILESTONE", "DRAFT_TIME_ENTRY"}),
            ("CONTRACT_RISK", {"CONTRACT_RISK_FLAG"}),
            ("DEADLINE_EXTRACT", {"ADD_MILESTONE"}),
            ("TIME_ENTRY_DRAFT", {"DRAFT_TIME_ENTRY"}),
        ],
    )
    def test_all_agent_task_types_conform_to_frozen_pydantic_schemas(
        self,
        reset_sandbox: Callable[[], None],
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        task_type: str,
        expected_types: set[str],
    ):
        resp = ai_client.post(
            "/api/v1/ai/agents/review",
            headers=auth_headers("partner"),
            json={
                "case_id": GOLDEN["CASE_A"],
                "task_type": task_type,
                "as_of_date": "2026-12-08",
            },
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert [c["step_no"] for c in data["checkpoints"]] == [1, 2, 3, 4]

        proposals = data["proposals"]
        actual_types = {p["proposal_type"] for p in proposals}
        assert expected_types.issubset(actual_types), f"{task_type} 缺失预期提案类型: {actual_types}"

        for p in proposals:
            assert p["status"] == "PENDING"
            ptype = p["proposal_type"]
            payload = p["structured_payload"]
            if ptype == "ADD_MILESTONE":
                AddMilestonePayload.model_validate(payload)
            elif ptype == "DRAFT_TIME_ENTRY":
                DraftTimeEntryPayload.model_validate(payload)
            elif ptype == "CONTRACT_RISK_FLAG":
                ContractRiskFlagPayload.model_validate(payload)
            else:
                pytest.fail(f"未知提案类型: {ptype}")
