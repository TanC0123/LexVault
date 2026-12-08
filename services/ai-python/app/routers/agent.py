"""FastAPI routers for Case Review Agent (PG Checkpoints + HITL Proposals)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.agents.case_review_agent import CaseReviewAgent
from app.schemas import AgentReviewRequest, AgentReviewResponse, ApiResponse
from app.security import AuthenticatedLawyer, get_current_lawyer

router = APIRouter(prefix="/api/v1/ai/agents", tags=["Case Review HITL Agent"])


def _get_agent(request: Request) -> CaseReviewAgent:
    return request.app.state.case_review_agent


@router.post("/review", response_model=ApiResponse[AgentReviewResponse])
async def run_case_review(
    body: AgentReviewRequest,
    lawyer: AuthenticatedLawyer = Depends(get_current_lawyer),
    agent: CaseReviewAgent = Depends(_get_agent),
) -> ApiResponse[AgentReviewResponse]:
    result = await agent.run_review(lawyer, body)
    return ApiResponse.ok(result, message="Agent review finished; HITL proposals pending lawyer approval")


@router.get("/sessions/{session_id}", response_model=ApiResponse[dict[str, Any]])
async def get_agent_session(
    session_id: UUID,
    lawyer: AuthenticatedLawyer = Depends(get_current_lawyer),
    agent: CaseReviewAgent = Depends(_get_agent),
) -> ApiResponse[dict[str, Any]]:
    data = await agent.get_session(lawyer, session_id)
    return ApiResponse.ok(data)


@router.get("/cases/{case_id}/sessions", response_model=ApiResponse[list[dict[str, Any]]])
async def list_case_sessions(
    case_id: UUID,
    lawyer: AuthenticatedLawyer = Depends(get_current_lawyer),
    agent: CaseReviewAgent = Depends(_get_agent),
) -> ApiResponse[list[dict[str, Any]]]:
    data = await agent.list_case_sessions(lawyer, case_id)
    return ApiResponse.ok(data)
