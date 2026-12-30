"""用于读取 Sprint 3/5 已落盘 RAG 评测与大规模压测 JSON 报告的只读路由端点。"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import Settings, get_settings
from app.schemas import ApiResponse
from app.xray import record_trace

router = APIRouter(prefix="/api/v1/ai/benchmarks", tags=["Benchmarks & Evaluation"])


def _load_artifact(
    settings: Settings,
    filename: str,
    hint_cmd: str,
    index_path: str,
    rows_key: str | None = None,
) -> ApiResponse[dict[str, Any]]:
    report_path = settings.benchmarks_dir / "results" / filename
    if not report_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "BENCHMARK_REPORT_NOT_FOUND",
                "message": f"Run `{hint_cmd}` to generate {filename}",
            },
        )
    data = json.loads(report_path.read_text(encoding="utf-8"))
    rows_returned = int(data.get(rows_key, 1)) if rows_key and isinstance(data.get(rows_key), int) else 1
    record_trace(
        sql_or_proc=f"LOAD benchmarks/results/{filename}",
        index_path=index_path,
        rows_returned=rows_returned,
    )
    return ApiResponse.ok(data)


@router.get("/rag-report", response_model=ApiResponse[dict[str, Any]])
async def get_rag_eval_report(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    return _load_artifact(
        settings,
        "rag_eval_report.json",
        "python benchmarks/eval_rag.py",
        "Offline L4 Legal RAG Evaluation (Exp 2)",
        rows_key="dataset_size",
    )


@router.get("/scale-index-report", response_model=ApiResponse[dict[str, Any]])
async def get_scale_index_report(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    return _load_artifact(
        settings,
        "scale_index_report.json",
        "python benchmarks/exp1_scale_index_perf.py",
        "Offline L3 200k Vector & 500k Partition Benchmark (Exp 1)",
    )


@router.get("/concurrency-report", response_model=ApiResponse[dict[str, Any]])
async def get_concurrency_report(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    return _load_artifact(
        settings,
        "concurrency_report.json",
        "python benchmarks/exp3_concurrency_stress.py",
        "Offline L3 50/100 Concurrency Lock Stress Report (Exp 3)",
    )


@router.get("/rls-security-report", response_model=ApiResponse[dict[str, Any]])
async def get_rls_security_report(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    return _load_artifact(
        settings,
        "rls_security_report.json",
        "python benchmarks/exp4_rls_redblue_replay.py",
        "Offline L3/L4 200k-Scale RLS Red-Blue Audit Report (Exp 4)",
    )


@router.get("/scale-summary", response_model=ApiResponse[dict[str, Any]])
async def get_scale_summary(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    return _load_artifact(
        settings,
        "seed_scale_summary.json",
        "python benchmarks/seed_scale_data.py",
        "W5.1 Three-Tier Scale Dataset Summary",
    )


@router.get("/qa-gate", response_model=ApiResponse[dict[str, Any]])
async def get_qa_gate_summary(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    return _load_artifact(
        settings,
        "qa_gate_summary.json",
        "python tests_qa/scripts/export_qa_summary.py",
        "Full-Stack QA, Security, AI Evals & k6 Gate Summary (Exp 5)",
    )
