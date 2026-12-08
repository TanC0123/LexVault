"""Read-only endpoint serving persisted RAG evaluation & benchmark JSON reports for Sprint 4/5 UI."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import Settings, get_settings
from app.schemas import ApiResponse
from app.xray import record_trace

router = APIRouter(prefix="/api/v1/ai/benchmarks", tags=["Benchmarks & Evaluation"])


@router.get("/rag-report", response_model=ApiResponse[dict[str, Any]])
async def get_rag_eval_report(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    report_path = settings.benchmarks_dir / "results" / "rag_eval_report.json"
    if not report_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "BENCHMARK_REPORT_NOT_FOUND",
                "message": "Run `python benchmarks/eval_rag.py` to generate rag_eval_report.json",
            },
        )
    data = json.loads(report_path.read_text(encoding="utf-8"))
    record_trace(
        sql_or_proc="LOAD benchmarks/results/rag_eval_report.json",
        index_path="Offline L4 Evaluation Artifact",
        rows_returned=data.get("dataset_size", 0),
    )
    return ApiResponse.ok(data)
