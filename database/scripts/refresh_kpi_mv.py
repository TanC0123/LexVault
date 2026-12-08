"""
LexVault Lock-Free Materialized View Refresher (Operational Script)
Refreshes `mv_firm_kpi_summary` using `REFRESH MATERIALIZED VIEW CONCURRENTLY`
under the `lexvault_migrator` maintenance account with `autocommit=True`,
preserving strict least-privilege isolation for `lexvault_app`.

Usage:
  python3 database/scripts/refresh_kpi_mv.py
"""

from __future__ import annotations

import os
import time

import psycopg

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "lexvault")
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")


def main() -> None:
    started = time.perf_counter()
    with psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=MIGRATOR_USER,
        password=MIGRATOR_PWD,
        autocommit=True,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary;")
            cur.execute("SELECT COUNT(*) FROM mv_firm_kpi_summary;")
            row_count = cur.fetchone()[0]
    elapsed_ms = (time.perf_counter() - started) * 1000
    print(f"[LexVault] mv_firm_kpi_summary refreshed CONCURRENTLY ({row_count} rows) in {elapsed_ms:.1f} ms")


if __name__ == "__main__":
    main()
