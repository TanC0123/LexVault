"""
Auto-export PostgreSQL 17 Data Dictionary (Markdown) directly from live pg_catalog /
information_schema so documentation never drifts from DDL migrations.

Usage:
  python3 database/scripts/export_data_dictionary.py --out docs/05_数据库数据字典_自动导出.md
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime

import psycopg

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "lexvault")
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")


def export_markdown(out_path: str) -> None:
    with psycopg.connect(
        host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=MIGRATOR_USER, password=MIGRATOR_PWD
    ) as conn, conn.cursor() as cur:
        # 1. Fetch all 22 parent tables (exclude child partitions)
        cur.execute(
            """
            SELECT
                c.relname AS table_name,
                c.relkind,
                c.relrowsecurity AS rls_enabled,
                COALESCE(obj_description(c.oid, 'pg_class'), '') AS table_comment
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relkind IN ('r', 'p')
              AND NOT c.relispartition
            ORDER BY c.relname
            """
        )
        tables = cur.fetchall()

        lines: list[str] = [
            "# LexVault 数据库数据字典（从 PostgreSQL 17 实时自动导出）",
            "",
            f"> 导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ",
            f"> 数据库：`{PG_DB}`（PostgreSQL 17 + `pgvector` 1024 维 `BAAI/bge-m3`）  ",
            f"> 核心逻辑表总数：**{len(tables)} 张**（另含 1 个无锁刷新物化视图 `mv_firm_kpi_summary` 及按月子分区）",
            "",
            "---",
            "",
            "## 一、表清单总览",
            "",
            "| 序号 | 表名 | 类型 | RLS 隔离 | 业务说明 |",
            "| :---: | :--- | :---: | :---: | :--- |",
        ]

        for idx, (tname, relkind, rls, tcomment) in enumerate(tables, 1):
            kind_label = "分区主表 (Range)" if relkind == "p" else "普通表"
            rls_label = "✅ FORCE RLS" if rls else "—"
            lines.append(f"| {idx} | `{tname}` | {kind_label} | {rls_label} | {tcomment} |")

        lines.extend(["", "---", "", "## 二、各表字段与约束明细", ""])

        for tname, relkind, rls, tcomment in tables:
            lines.append(f"### `{tname}`")
            if tcomment:
                lines.append(f"> {tcomment}")
            lines.append("")
            lines.append("| 字段名 | 数据类型 | 可空 | 默认值 | 键/说明 |")
            lines.append("| :--- | :--- | :---: | :--- | :--- |")

            cur.execute(
                """
                SELECT
                    a.attname AS col_name,
                    pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
                    NOT a.attnotnull AS is_nullable,
                    COALESCE(pg_get_expr(ad.adbin, ad.adrelid), '') AS col_default,
                    COALESCE(col_description(c.oid, a.attnum), '') AS col_comment
                FROM pg_attribute a
                JOIN pg_class c ON c.oid = a.attrelid
                JOIN pg_namespace n ON n.oid = c.relnamespace
                LEFT JOIN pg_attrdef ad ON ad.adrelid = a.attrelid AND ad.adnum = a.attnum
                WHERE n.nspname = 'public'
                  AND c.relname = %s
                  AND a.attnum > 0
                  AND NOT a.attisdropped
                ORDER BY a.attnum
                """,
                (tname,),
            )
            for col_name, dtype, is_null, col_def, col_comment in cur.fetchall():
                null_str = "YES" if is_null else "NO"
                def_str = f"`{col_def}`" if col_def else "—"
                lines.append(f"| `{col_name}` | `{dtype}` | {null_str} | {def_str} | {col_comment} |")
            lines.append("")

        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    print(f"Exported {len(tables)} tables to {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="docs/05_数据库数据字典_自动导出.md")
    args = parser.parse_args()
    export_markdown(args.out)
