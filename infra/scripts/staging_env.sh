#!/usr/bin/env bash
# ==============================================================================
# LexVault Staging 全隔离预演环境管理脚本（供本地 QA 与 Jenkins CI 质量门禁使用）
#
# 强隔离边界（对主服务 18080/8000/5173、正式库 lexvault、Redis DB 0 零污染）：
#   - PostgreSQL : POSTGRES_DB=lexvault_staging（复用同 PG17 容器内的独立库）
#   - Redis      : REDIS_DB=1 + OUTBOX_STREAM_KEY=lexvault:staging:doc_events
#   - Storage    : LEXVAULT_STORAGE_DIR=/tmp/lexvault_staging_storage
#   - Ports      : Java 18081 (-Xmx512m) / Python 18001 / Vite 15173
#   - PID & Logs : /tmp/lexvault_staging_{java,ai,web}.{pid,log}
#
# 用法：
#   bash infra/scripts/staging_env.sh init-db     # 创建/重置 lexvault_staging + 清空 Redis DB 1
#   bash infra/scripts/staging_env.sh reset-data  # 200ms 幂等复位 S001 演示集 + 清空 Redis DB 1
#   bash infra/scripts/staging_env.sh up          # 启动 Staging 三服务并等待全部就绪
#   bash infra/scripts/staging_env.sh health      # 校验三服务健康且严格指向 lexvault_staging / DB 1
#   bash infra/scripts/staging_env.sh down        # 仅终止 Staging 进程，绝不触碰主栈服务
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"

export PATH="/home/tanc/.local/bin:/home/tanc/.local/node/bin:/home/tanc/.local/npm-global/bin:/usr/local/bin:/usr/bin:/bin:${PATH}"
export NO_PROXY="127.0.0.1,localhost,::1${NO_PROXY:+,${NO_PROXY}}"
export no_proxy="${NO_PROXY}"

STAGING_PG_HOST="${POSTGRES_HOST:-127.0.0.1}"
STAGING_PG_PORT="${POSTGRES_PORT:-5432}"
STAGING_PG_DB="${STAGING_POSTGRES_DB:-lexvault_staging}"
STAGING_REDIS_HOST="${REDIS_HOST:-127.0.0.1}"
STAGING_REDIS_PORT="${REDIS_PORT:-16379}"
STAGING_REDIS_DB="${STAGING_REDIS_DB:-1}"
STAGING_REDIS_PASSWORD="${REDIS_PASSWORD:-lexvault_redis_dev_pwd}"
STAGING_OUTBOX_STREAM="${STAGING_OUTBOX_STREAM:-lexvault:staging:doc_events}"
STAGING_STORAGE_DIR="${STAGING_STORAGE_DIR:-/tmp/lexvault_staging_storage}"
STAGING_JAVA_PORT="${STAGING_JAVA_PORT:-18081}"
STAGING_AI_PORT="${STAGING_AI_PORT:-18001}"
STAGING_WEB_PORT="${STAGING_WEB_PORT:-15173}"
STAGING_LLM_PROVIDER="${STAGING_LLM_PROVIDER:-mock}"
STAGING_EMBEDDING_PROVIDER="${STAGING_EMBEDDING_PROVIDER:-hash_semantic}"
PYTHON_VENV_DIR="${STAGING_PYTHON_VENV:-${PROJECT_DIR}/services/ai-python/.venv}"
PYTHON_BIN="${PYTHON_VENV_DIR}/bin/python"
UVICORN_BIN="${PYTHON_VENV_DIR}/bin/uvicorn"

flush_staging_redis() {
  "${PYTHON_BIN}" - <<PY
import redis
r = redis.Redis(
    host="${STAGING_REDIS_HOST}",
    port=int("${STAGING_REDIS_PORT}"),
    db=int("${STAGING_REDIS_DB}"),
    password="${STAGING_REDIS_PASSWORD}",
    decode_responses=True,
)
r.flushdb()
print(f"[Staging] Redis DB {int('${STAGING_REDIS_DB}')} flushed cleanly (DB 0 untouched).")
PY
}

init_db() {
  echo "[Staging] Initializing isolated DB '${STAGING_PG_DB}' + Redis DB ${STAGING_REDIS_DB}..."
  mkdir -p "${STAGING_STORAGE_DIR}"
  rm -rf "${STAGING_STORAGE_DIR:?}"/*
  POSTGRES_HOST="${STAGING_PG_HOST}" \
  POSTGRES_PORT="${STAGING_PG_PORT}" \
  POSTGRES_DB="${STAGING_PG_DB}" \
    "${PYTHON_BIN}" "${PROJECT_DIR}/database/scripts/migrate.py" --ensure-db --reset --seed
  POSTGRES_HOST="${STAGING_PG_HOST}" \
  POSTGRES_PORT="${STAGING_PG_PORT}" \
  POSTGRES_DB="${STAGING_PG_DB}" \
  EMBEDDING_PROVIDER="${STAGING_EMBEDDING_PROVIDER}" \
    "${PYTHON_BIN}" "${PROJECT_DIR}/benchmarks/seed_statutes_l1.py"
  flush_staging_redis
  echo "[Staging] Isolated database & Redis DB ${STAGING_REDIS_DB} ready."
}

reset_data() {
  echo "[Staging] Resetting sandbox data in '${STAGING_PG_DB}' + flushing Redis DB ${STAGING_REDIS_DB}..."
  mkdir -p "${STAGING_STORAGE_DIR}"
  rm -rf "${STAGING_STORAGE_DIR:?}"/*
  "${PYTHON_BIN}" - <<PY
import os, psycopg
with psycopg.connect(
    host="${STAGING_PG_HOST}",
    port=int("${STAGING_PG_PORT}"),
    dbname="${STAGING_PG_DB}",
    user=os.getenv("POSTGRES_APP_USER", "lexvault_app"),
    password=os.getenv("POSTGRES_APP_PASSWORD", "lexvault_app_dev_pwd"),
) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT sp_reset_demo_sandbox()")
    conn.commit()
print("[Staging] sp_reset_demo_sandbox() executed cleanly on ${STAGING_PG_DB}.")
PY
  flush_staging_redis
}

stop_port_listener() {
  local port="$1"
  if command -v fuser >/dev/null 2>&1; then
    fuser -k -TERM "${port}/tcp" >/dev/null 2>&1 || true
  fi
}

stop_services() {
  for name in java ai web; do
    local pidfile="/tmp/lexvault_staging_${name}.pid"
    if [ -f "${pidfile}" ]; then
      local pid
      pid="$(cat "${pidfile}" 2>/dev/null || true)"
      if [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null; then
        kill -- "-${pid}" 2>/dev/null || kill "${pid}" 2>/dev/null || true
      fi
      rm -f "${pidfile}"
    fi
  done
  stop_port_listener "${STAGING_JAVA_PORT}"
  stop_port_listener "${STAGING_AI_PORT}"
  stop_port_listener "${STAGING_WEB_PORT}"
  sleep 1
  echo "[Staging] Staging services (${STAGING_JAVA_PORT}/${STAGING_AI_PORT}/${STAGING_WEB_PORT}) stopped. Live stack untouched."
}

launch_detached() {
  local name="$1"
  local workdir="$2"
  local cmd="$3"
  local pidfile="/tmp/lexvault_staging_${name}.pid"
  local logfile="/tmp/lexvault_staging_${name}.log"

  rm -f "${pidfile}"
  : > "${logfile}"
  setsid -f bash -c "cd $(printf '%q' "${workdir}") && echo \$\$ > $(printf '%q' "${pidfile}") && exec ${cmd}" \
    </dev/null >>"${logfile}" 2>&1
}

wait_http_ok() {
  local label="$1"
  local url="$2"
  local max_wait="${3:-60}"
  local elapsed=0
  while [ "${elapsed}" -lt "${max_wait}" ]; do
    if curl -fsS --noproxy '*' --max-time 3 "${url}" >/dev/null 2>&1; then
      echo "[Staging] ${label} is UP (${url}) in ${elapsed}s"
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  echo "[Staging][ERROR] ${label} did not become healthy within ${max_wait}s: ${url}" >&2
  return 1
}

ensure_db_seeded() {
  local exists
  exists="$("${PYTHON_BIN}" - <<PY
import os, psycopg
try:
    with psycopg.connect(
        host="${STAGING_PG_HOST}",
        port=int("${STAGING_PG_PORT}"),
        dbname="${STAGING_PG_DB}",
        user=os.getenv("POSTGRES_APP_USER", "lexvault_app"),
        password=os.getenv("POSTGRES_APP_PASSWORD", "lexvault_app_dev_pwd"),
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM firms")
            print(cur.fetchone()[0])
except Exception:
    print("0")
PY
)"
  if [ "${exists:-0}" -eq 0 ]; then
    init_db
  else
    mkdir -p "${STAGING_STORAGE_DIR}"
    flush_staging_redis
  fi
}

start_services() {
  stop_services
  ensure_db_seeded

  echo "[Staging] Starting Staging Java on :${STAGING_JAVA_PORT} (-Xmx512m, DB=${STAGING_PG_DB}, RedisDB=${STAGING_REDIS_DB})..."
  local java_jar="${PROJECT_DIR}/services/core-java/target/core-java-0.2.0-SNAPSHOT.jar"
  local java_env="POSTGRES_HOST=${STAGING_PG_HOST} POSTGRES_PORT=${STAGING_PG_PORT} POSTGRES_DB=${STAGING_PG_DB} REDIS_HOST=${STAGING_REDIS_HOST} REDIS_PORT=${STAGING_REDIS_PORT} REDIS_DB=${STAGING_REDIS_DB} REDIS_PASSWORD=${STAGING_REDIS_PASSWORD} OUTBOX_STREAM_KEY=${STAGING_OUTBOX_STREAM} LEXVAULT_STORAGE_DIR=${STAGING_STORAGE_DIR} JAVA_CORE_PORT=${STAGING_JAVA_PORT}"
  if [ -f "${java_jar}" ]; then
    launch_detached "java" "${PROJECT_DIR}/services/core-java" \
      "env ${java_env} java -Xms128m -Xmx512m -jar $(printf '%q' "${java_jar}") --server.port=${STAGING_JAVA_PORT}"
  else
    launch_detached "java" "${PROJECT_DIR}/services/core-java" \
      "env ${java_env} MAVEN_OPTS='-Xms128m -Xmx512m' mvn -q spring-boot:run -Dspring-boot.run.jvmArguments='-Xms128m -Xmx512m' -Dspring-boot.run.arguments='--server.port=${STAGING_JAVA_PORT}'"
  fi

  echo "[Staging] Starting Staging Python AI on :${STAGING_AI_PORT} (DB=${STAGING_PG_DB}, RedisDB=${STAGING_REDIS_DB}, LLM=${STAGING_LLM_PROVIDER})..."
  local ai_env="PYTHONPATH=${PROJECT_DIR}/services/ai-python POSTGRES_HOST=${STAGING_PG_HOST} POSTGRES_PORT=${STAGING_PG_PORT} POSTGRES_DB=${STAGING_PG_DB} REDIS_HOST=${STAGING_REDIS_HOST} REDIS_PORT=${STAGING_REDIS_PORT} REDIS_DB=${STAGING_REDIS_DB} REDIS_PASSWORD=${STAGING_REDIS_PASSWORD} OUTBOX_STREAM_KEY=${STAGING_OUTBOX_STREAM} OUTBOX_CONSUMER_GROUP=lexvault_staging_ingest_group OUTBOX_CONSUMER_NAME=ai-staging-worker-1 LEXVAULT_STORAGE_DIR=${STAGING_STORAGE_DIR} PYTHON_AI_PORT=${STAGING_AI_PORT} LLM_PROVIDER=${STAGING_LLM_PROVIDER} EMBEDDING_PROVIDER=${STAGING_EMBEDDING_PROVIDER}"
  launch_detached "ai" "${PROJECT_DIR}/services/ai-python" \
    "env ${ai_env} $(printf '%q' "${UVICORN_BIN}") app.main:app --host 127.0.0.1 --port ${STAGING_AI_PORT}"

  echo "[Staging] Starting Staging React Frontend on :${STAGING_WEB_PORT}..."
  launch_detached "web" "${PROJECT_DIR}/frontend" \
    "env FRONTEND_PORT=${STAGING_WEB_PORT} VITE_JAVA_API_TARGET='http://127.0.0.1:${STAGING_JAVA_PORT}' VITE_AI_API_TARGET='http://127.0.0.1:${STAGING_AI_PORT}' pnpm exec vite --host 127.0.0.1 --port ${STAGING_WEB_PORT}"

  wait_http_ok "Staging Java" "http://127.0.0.1:${STAGING_JAVA_PORT}/actuator/health" 90
  wait_http_ok "Staging Python AI" "http://127.0.0.1:${STAGING_AI_PORT}/api/v1/ai/health" 45
  wait_http_ok "Staging Frontend" "http://127.0.0.1:${STAGING_WEB_PORT}/" 45
  check_health
}

check_health() {
  echo "[Staging] Verifying Staging health & strict DB/Redis isolation..."
  curl -fsS --noproxy '*' "http://127.0.0.1:${STAGING_JAVA_PORT}/actuator/health" >/dev/null
  curl -fsS --noproxy '*' "http://127.0.0.1:${STAGING_WEB_PORT}/" >/dev/null
  local ai_json
  ai_json="$(curl -fsS --noproxy '*' "http://127.0.0.1:${STAGING_AI_PORT}/api/v1/ai/health")"
  "${PYTHON_BIN}" - "${ai_json}" "${STAGING_PG_DB}" "${STAGING_REDIS_DB}" <<'PY'
import json, sys
payload = json.loads(sys.argv[1])
expected_db = sys.argv[2]
expected_redis_db = int(sys.argv[3])
data = payload.get("data", {})
assert payload.get("success") is True, f"AI health not success: {payload}"
assert data.get("status") == "UP", f"AI status not UP: {data}"
assert data.get("postgres_db") == expected_db, f"Expected postgres_db={expected_db}, got {data.get('postgres_db')}"
assert int(data.get("redis_db", -1)) == expected_redis_db, f"Expected redis_db={expected_redis_db}, got {data.get('redis_db')}"
assert data.get("redis_connected") is True, f"Redis not connected: {data}"
print(f"[Staging][OK] Isolation verified: postgres_db={data['postgres_db']}, redis_db={data['redis_db']}, stream={data['outbox_stream']}")
PY
}

cmd="${1:-help}"
case "${cmd}" in
  init-db)    init_db ;;
  reset-data) reset_data ;;
  up)         start_services ;;
  health)     check_health ;;
  down)       stop_services ;;
  *)
    echo "Usage: $0 {init-db|reset-data|up|health|down}" >&2
    exit 1
    ;;
esac
