# LexVault AI Engine (`services/ai-python`)

FastAPI + `psycopg3` + `pgvector` + Redis AI service for LexVault:
- Transaction-bound `SET LOCAL` RLS enforcement via `lexvault_app` (zero connection-pool cross-leakage).
- Redis Stream (`lexvault:doc_events`) async document ingestion worker (`PyMuPDF` / `python-docx` / `jieba` / 1024-dim `BAAI/bge-m3` embeddings).
- Single-SQL Temporal Hybrid Legal RAG (`hybrid_legal_search` + Rerank + Citation Guardrail + Redis Semantic Cache + SSE).
- Case Review HITL Agent with PostgreSQL `ai_agent_checkpoints` persistence and strict Pydantic proposals (`ai_action_proposals`).

## Quick Start
```bash
uv venv --python 3.12
uv pip install -e ".[dev]"
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
