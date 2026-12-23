#!/usr/bin/env python3
"""LexVault Defense Preflight Check & Redis Semantic Cache Warm-up Script.

Run 10 minutes before live defense to verify:
  1. Java core-java & Python ai-python health, non-superuser lexvault_app, Redis 7 connectivity
  2. All 4 Sprint 5 benchmark report endpoints
  3. Redis semantic cache warm-up for the 2 golden temporal Corporate Law queries (2023 vs 2025)
  4. Live RLS zero-leakage probe as unauthorized lawyer Li Min against Project Falcon
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any

# Always bypass system HTTP(S)_PROXY for local loopback preflight probes
# (Python urllib does not match wildcard no_proxy patterns like `127.*`).
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_json(method: str, url: str, payload: dict[str, Any] | None = None,
              token: str | None = None, timeout: float = 10.0) -> tuple[int, dict[str, Any], float]:
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with _NO_PROXY_OPENER.open(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            dt = (time.perf_counter() - t0) * 1000
            return resp.status, (json.loads(body) if body else {}), dt
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        dt = (time.perf_counter() - t0) * 1000
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"raw": body}
        return exc.code, parsed, dt


def unwrap(resp: dict[str, Any]) -> Any:
    return resp.get("data") if isinstance(resp, dict) and "data" in resp else resp


def run_preflight(java_url: str, ai_url: str, frontend_url: str) -> int:
    checks: list[tuple[str, bool, str]] = []

    # 1. Python AI Health (ApiResponse<dict>)
    try:
        code, raw, ms = http_json("GET", f"{ai_url}/api/v1/ai/health")
        data = unwrap(raw) or {}
        ok = (
            code == 200
            and data.get("status") == "UP"
            and data.get("postgres_user") == "lexvault_app"
            and data.get("redis_connected") is True
        )
        checks.append(("Python AI Health + lexvault_app + Redis", ok,
                       f"HTTP {code}, user={data.get('postgres_user')}, redis={data.get('redis_connected')}, {ms:.1f}ms"))
    except Exception as e:
        checks.append(("Python AI Health + lexvault_app + Redis", False, str(e)))

    # 2. Java Demo Accounts & Login (S001 seed emails: @starlaw.cn)
    zhang_token = None
    li_token = None
    try:
        code, raw, ms = http_json("GET", f"{java_url}/api/v1/auth/demo-accounts")
        accounts = unwrap(raw) or []
        checks.append(("Java Core Service Demo Accounts", code == 200 and isinstance(accounts, list) and len(accounts) >= 3,
                       f"HTTP {code}, accounts={len(accounts) if isinstance(accounts, list) else 0}, {ms:.1f}ms"))
        for role_key, email in [("zhang", "zhangwei@starlaw.cn"), ("li", "limin@starlaw.cn")]:
            c2, r2, _ = http_json("POST", f"{java_url}/api/v1/auth/demo-switch", {"email": email})
            d2 = unwrap(r2) or {}
            tok = d2.get("accessToken") or d2.get("token")
            if role_key == "zhang":
                zhang_token = tok
            else:
                li_token = tok
        checks.append(("JWT Demo Switch (Zhang Wei & Li Min)", bool(zhang_token and li_token),
                       "Both JWTs issued" if (zhang_token and li_token) else "Failed to issue JWT"))
    except Exception as e:
        checks.append(("Java Core Service Demo Accounts", False, str(e)))

    # 3. Benchmark Endpoints (Module 5)
    for ep in ["scale-summary", "scale-index-report", "rag-report", "concurrency-report", "rls-security-report"]:
        try:
            code, _, ms = http_json("GET", f"{ai_url}/api/v1/ai/benchmarks/{ep}")
            checks.append((f"Benchmark API /{ep}", code == 200, f"HTTP {code}, {ms:.1f}ms"))
        except Exception as e:
            checks.append((f"Benchmark API /{ep}", False, str(e)))

    # 4. Pre-warm Redis Semantic Cache for Temporal Corporate Law Demo
    if zhang_token:
        for as_of in ["2023-05-01", "2025-05-01"]:
            payload = {
                "case_id": None,
                "query": "股东认缴出资期限有没有五年实缴限制？",
                "as_of_date": as_of,
                "include_statutes": True,
                "use_cache": True,
                "top_k": 5,
            }
            try:
                c1, _, ms1 = http_json("POST", f"{ai_url}/api/v1/ai/rag/chat", payload, token=zhang_token, timeout=20)
                c2, r2, ms2 = http_json("POST", f"{ai_url}/api/v1/ai/rag/chat", payload, token=zhang_token, timeout=20)
                d2 = unwrap(r2) or {}
                hit = bool(d2.get("cache_hit"))
                checks.append((f"Redis Cache Warm-up ({as_of})", c1 == 200 and c2 == 200 and hit,
                               f"cold={ms1:.1f}ms -> warm={ms2:.1f}ms, cache_hit={hit}, mode={d2.get('cache_mode')}"))
            except Exception as e:
                checks.append((f"Redis Cache Warm-up ({as_of})", False, str(e)))

    # 5. Live RLS Zero-Leakage Probe (Li Min -> Project Falcon)
    if li_token:
        try:
            c, r, ms = http_json("POST", f"{java_url}/api/v1/security/rls-probe",
                                 {"mode": "DIRECT_CASE_ID_ATTACK", "targetCaseId": "44444444-4444-4444-4444-444444444402"},
                                 token=li_token)
            d = unwrap(r) or {}
            leaked = d.get("confidentialBaitLeaked", True)
            rows = d.get("rowsReturned", -1)
            checks.append(("Live RLS Probe (Li Min -> Project Falcon)", c == 200 and not leaked and rows == 0,
                           f"HTTP {c}, rows={rows}, leaked={leaked}, blocked={d.get('rlsBlockedTarget')}, {ms:.1f}ms"))
        except Exception as e:
            checks.append(("Live RLS Probe (Li Min -> Project Falcon)", False, str(e)))

    # 6. Frontend Reachability
    try:
        t0 = time.perf_counter()
        with _NO_PROXY_OPENER.open(frontend_url, timeout=5) as resp:
            ms = (time.perf_counter() - t0) * 1000
            checks.append(("Frontend Workbench Reachable", resp.status == 200, f"HTTP {resp.status}, {ms:.1f}ms"))
    except Exception as e:
        checks.append(("Frontend Workbench Reachable", False, str(e)))

    # Print Report
    print("\n" + "=" * 78)
    print("  LexVault Defense Preflight Verification Report")
    print("=" * 78)
    passed = 0
    for name, ok, detail in checks:
        tag = "[PASS]" if ok else "[FAIL]"
        if ok:
            passed += 1
        print(f"  {tag}  {name:<44} {detail}")
    print("-" * 78)
    print(f"  Summary: {passed}/{len(checks)} checks passed.")
    print("=" * 78 + "\n")
    return 0 if passed == len(checks) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="LexVault Pre-Defense Health Check & Redis Cache Warm-up")
    parser.add_argument("--java-url", default="http://127.0.0.1:8080", help="Java core-java base URL (or :18080)")
    parser.add_argument("--ai-url", default="http://127.0.0.1:8000", help="Python ai-python base URL")
    parser.add_argument("--frontend-url", default="http://127.0.0.1:5173", help="React frontend URL")
    args = parser.parse_args()
    return run_preflight(args.java_url.rstrip("/"), args.ai_url.rstrip("/"), args.frontend_url.rstrip("/"))


if __name__ == "__main__":
    sys.exit(main())
