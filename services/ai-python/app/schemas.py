"""与 Java `core-java` 服务及 Sprint 2 冻结契约严格对齐的 Pydantic API 与领域模型 Schema。"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Generic, Literal, Optional, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    code: str = "OK"
    message: str = "success"
    data: Optional[T] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def ok(cls, data: T, message: str = "success") -> "ApiResponse[T]":
        return cls(success=True, code="OK", message=message, data=data)

    @classmethod
    def fail(cls, code: str, message: str) -> "ApiResponse[None]":
        return cls(success=False, code=code, message=message, data=None)


# ---------------------------------------------------------------------------
# RAG 混合检索与问答 Schema
# ---------------------------------------------------------------------------
class RagSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    case_id: Optional[UUID] = None
    as_of_date: date = Field(default_factory=date.today)
    top_k: int = Field(default=6, ge=1, le=20)
    include_statutes: bool = True
    rerank: bool = True

    @field_validator("query")
    @classmethod
    def _validate_non_blank_query(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("query must not be blank")
        return cleaned


class CitationItem(BaseModel):
    source_type: Literal["CASE_DOC", "STATUTE"]
    source_id: UUID
    citation_label: str
    content: str
    rrf_score: float
    rerank_score: float
    fts_rank: Optional[int] = None
    vec_rank: Optional[int] = None
    doc_id: Optional[UUID] = None
    version_id: Optional[UUID] = None
    page_no: Optional[int] = None
    para_index: Optional[int] = None
    law_name: Optional[str] = None
    version_tag: Optional[str] = None
    article_no: Optional[str] = None


class RagSearchResponse(BaseModel):
    query: str
    segmented_query: str
    case_id: Optional[UUID]
    as_of_date: date
    embedding_provider: str
    hits: list[CitationItem]
    latency_ms: float


class RagChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    case_id: Optional[UUID] = None
    as_of_date: date = Field(default_factory=date.today)
    top_k: int = Field(default=6, ge=1, le=20)
    include_statutes: bool = True
    use_cache: bool = True
    session_id: Optional[UUID] = None

    @field_validator("query")
    @classmethod
    def _validate_non_blank_query(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("query must not be blank")
        return cleaned


class RagChatResponse(BaseModel):
    query: str
    case_id: Optional[UUID]
    as_of_date: date
    answer: str
    citations: list[CitationItem]
    verified_citation_labels: list[str]
    stripped_hallucinated_labels: list[str] = Field(default_factory=list)
    cache_hit: bool = False
    cache_mode: str = "MISS"
    llm_provider: str
    embedding_provider: str
    token_in: int = 0
    token_out: int = 0
    latency_ms: float
    rls_blocked_notice: Optional[str] = None


# ---------------------------------------------------------------------------
# HITL Agent 结构化提案载荷（Sprint 2 冻结契约，严禁破坏性变更！）
# ---------------------------------------------------------------------------
class AddMilestonePayload(BaseModel):
    stage_name: str = Field(..., min_length=1, max_length=80)
    title: str = Field(..., min_length=1, max_length=200)
    due_date: str = Field(..., description="ISO YYYY-MM-DD")
    priority: Literal["STATUTORY_REDLINE", "HIGH", "NORMAL"] = "HIGH"

    @field_validator("due_date")
    @classmethod
    def _validate_date(cls, v: str) -> str:
        date.fromisoformat(v.strip())
        return v.strip()


class DraftTimeEntryPayload(BaseModel):
    work_date: str = Field(..., description="ISO YYYY-MM-DD")
    billable_hours: float = Field(..., gt=0, le=24)
    description: str = Field(..., min_length=1, max_length=500)

    @field_validator("work_date")
    @classmethod
    def _validate_date(cls, v: str) -> str:
        date.fromisoformat(v.strip())
        return v.strip()


class ContractRiskFlagPayload(BaseModel):
    severity: Literal["HIGH", "MEDIUM"] = "HIGH"
    clause: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=600)
    due_date: Optional[str] = Field(default=None, description="Optional ISO YYYY-MM-DD")

    @field_validator("due_date")
    @classmethod
    def _validate_optional_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        date.fromisoformat(v.strip())
        return v.strip()


class GeneratedProposalDraft(BaseModel):
    proposal_type: Literal["ADD_MILESTONE", "DRAFT_TIME_ENTRY", "CONTRACT_RISK_FLAG"]
    title: str = Field(..., min_length=1, max_length=200)
    structured_payload: dict[str, Any]
    citation_labels: list[str] = Field(default_factory=list)


class AgentReviewRequest(BaseModel):
    case_id: UUID
    task_type: Literal[
        "FULL_REVIEW", "CONTRACT_RISK", "DEADLINE_EXTRACT", "TIME_ENTRY_DRAFT"
    ] = "FULL_REVIEW"
    as_of_date: date = Field(default_factory=date.today)
    instructions: str = Field(default="", max_length=1000)
    session_id: Optional[UUID] = None


class CheckpointView(BaseModel):
    checkpoint_id: UUID
    session_id: UUID
    case_id: UUID
    lawyer_id: UUID
    step_no: int
    node_name: str
    state_json: dict[str, Any]
    created_at: datetime


class ProposalSummaryView(BaseModel):
    proposal_id: UUID
    case_id: UUID
    session_id: UUID
    proposal_type: str
    title: str
    structured_payload: dict[str, Any]
    citations_json: list[dict[str, Any]]
    status: str
    created_at: datetime


class AgentReviewResponse(BaseModel):
    session_id: UUID
    case_id: UUID
    task_type: str
    as_of_date: date
    summary: str
    checkpoints: list[CheckpointView]
    proposals: list[ProposalSummaryView]
    llm_provider: str
    latency_ms: float


# ---------------------------------------------------------------------------
# 文档摄取 Worker 状态返回 Schema
# ---------------------------------------------------------------------------
class IngestPollResult(BaseModel):
    processed: int
    succeeded: int
    failed: int
    details: list[dict[str, Any]]
