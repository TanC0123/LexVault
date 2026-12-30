"""
LexVault 跨平台数据库迁移与种子数据执行脚本（支持 Windows / WSL / Linux）
通过 TCP 直连 PostgreSQL 17 顺序执行 V001..V010 与 S001 脚本，无需依赖
宿主机到容器的目录绑定挂载路径。

用法：
  python3 database/scripts/migrate.py --reset --seed
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import psycopg
from psycopg import sql as pg_sql

ROOT_DIR = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = ROOT_DIR / "migrations"
SEEDS_DIR = ROOT_DIR / "seeds"

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "lexvault")
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")


def run_sql_file(conn: psycopg.Connection, sql_path: Path) -> None:
    sql = sql_path.read_text(encoding="utf-8")
    print(f"[LexVault] Executing {sql_path.relative_to(ROOT_DIR)} ...")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def ensure_database_exists() -> None:
    with psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname="postgres",
        user=MIGRATOR_USER,
        password=MIGRATOR_PWD,
        autocommit=True,
    ) as admin_conn:
        with admin_conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (PG_DB,))
            if cur.fetchone() is None:
                print(f"[LexVault] Creating database '{PG_DB}' ...")
                cur.execute(
                    pg_sql.SQL("CREATE DATABASE {}").format(pg_sql.Identifier(PG_DB))
                )
            else:
                print(f"[LexVault] Database '{PG_DB}' already exists.")


def main() -> None:
    parser = argparse.ArgumentParser(description="LexVault DB Migration Runner")
    parser.add_argument(
        "--ensure-db",
        action="store_true",
        help="Create target POSTGRES_DB if it does not exist yet",
    )
    parser.add_argument("--reset", action="store_true", help="Drop & recreate public schema before migrating")
    parser.add_argument("--seed", action="store_true", help="Run golden seed scripts after migrations")
    args = parser.parse_args()

    if args.ensure_db:
        ensure_database_exists()

    with psycopg.connect(
        host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=MIGRATOR_USER, password=MIGRATOR_PWD
    ) as conn:
        if args.reset:
            print("[LexVault] Resetting public schema...")
            with conn.cursor() as cur:
                cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
            conn.commit()

        for sql_file in sorted(MIGRATIONS_DIR.glob("V*.sql")):
            run_sql_file(conn, sql_file)

        if args.seed:
            for seed_file in sorted(SEEDS_DIR.glob("S*.sql")):
                run_sql_file(conn, seed_file)

    print("[LexVault] Migration completed successfully!")


if __name__ == "__main__":
    main()
