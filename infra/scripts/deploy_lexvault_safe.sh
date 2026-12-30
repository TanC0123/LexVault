#!/usr/bin/env bash
# ==============================================================================
# LexVault 安全发布与自动回滚脚本（供 Jenkins 质量门禁通过后调用）
#
# 核心机制：
#   1. 版本快照隔离：每次发布在 ~/.local/share/lexvault-releases/releases/<id> 下保存
#      不可变产物（core-java.jar + services/ai-python + benchmarks/results + frontend-dist）
#   2. 双指针原子切换：保留 current 与 previous 两个软链接
#   3. 强健康与隔离探活：校验 Java (:18080/8080) + Python AI (:8000, postgres_db=lexvault, redis_db=0)
#      + Frontend (:5173 及 /api/v1/ai/benchmarks/qa-gate 反向代理)
#   4. 失败自动回滚：任意探活失败自动将 current 切回 previous 并重新拉起旧版服务
#
# 用法：
#   bash infra/scripts/deploy_lexvault_safe.sh seed-baseline [source_dir]
#   bash infra/scripts/deploy_lexvault_safe.sh deploy <source_dir> [--simulate-bad-release]
#   bash infra/scripts/deploy_lexvault_safe.sh rollback
#   bash infra/scripts/deploy_lexvault_safe.sh status
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_MAIN_REPO="/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计"
MAIN_REPO="${LEXVAULT_MAIN_REPO:-${DEFAULT_MAIN_REPO}}"
RELEASE_ROOT="${LEXVAULT_RELEASE_ROOT:-${HOME}/.local/share/lexvault-releases}"
RELEASES_DIR="${RELEASE_ROOT}/releases"
CURRENT_LINK="${RELEASE_ROOT}/current"
PREVIOUS_LINK="${RELEASE_ROOT}/previous"

export PATH="${HOME}/.local/bin:${HOME}/.local/node/bin:${HOME}/.local/npm-global/bin:/usr/local/bin:/usr/bin:/bin:${PATH}"
export NO_PROXY="127.0.0.1,localhost,::1"
export no_proxy="${NO_PROXY}"
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true

LIVE_AI_PORT="${LIVE_AI_PORT:-8000}"
LIVE_WEB_PORT="${LIVE_WEB_PORT:-5173}"
LIVE_PG_DB="${LIVE_PG_DB:-lexvault}"
LIVE_REDIS_DB="${LIVE_REDIS_DB:-0}"
PYTHON_VENV="${LEXVAULT_PYTHON_VENV:-${MAIN_REPO}/services/ai-python/.venv}"
PYTHON_BIN="${PYTHON_VENV}/bin/python"
UVICORN_BIN="${PYTHON_VENV}/bin/uvicorn"

detect_live_java_port() {
  if [ -n "${LIVE_JAVA_PORT:-}" ]; then
    echo "${LIVE_JAVA_PORT}"
    return
  fi
  if curl -fsS --noproxy '*' --max-time 2 "http://127.0.0.1:18080/actuator/health" >/dev/null 2>&1; then
    echo "18080"
    return
  fi
  if ss -tlnH "sport = :8080" 2>/dev/null | grep -q ":8080"; then
    if curl -fsS --noproxy '*' --max-time 2 "http://127.0.0.1:8080/api/v1/auth/demo-accounts" >/dev/null 2>&1; then
      echo "8080"
      return
    fi
    echo "18080"
    return
  fi
  echo "18080"
}

JAVA_PORT="$(detect_live_java_port)"

stop_live_services() {
  echo "[Deploy] Stopping live services on ports Java:${JAVA_PORT} / AI:${LIVE_AI_PORT} / Web:${LIVE_WEB_PORT}..."
  for name in java ai web; do
    local pidfile="/tmp/lexvault_${name}.pid"
    if [ -f "${pidfile}" ]; then
      local pid
      pid="$(cat "${pidfile}" 2>/dev/null || true)"
      if [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null; then
        kill -- "-${pid}" 2>/dev/null || kill "${pid}" 2>/dev/null || true
      fi
      rm -f "${pidfile}"
    fi
  done
  if command -v fuser >/dev/null 2>&1; then
    fuser -k -TERM "${JAVA_PORT}/tcp" >/dev/null 2>&1 || true
    fuser -k -TERM "${LIVE_AI_PORT}/tcp" >/dev/null 2>&1 || true
    fuser -k -TERM "${LIVE_WEB_PORT}/tcp" >/dev/null 2>&1 || true
  fi
  sleep 2
}

launch_detached() {
  local name="$1"
  local workdir="$2"
  local cmd="$3"
  local pidfile="/tmp/lexvault_${name}.pid"
  local logfile="/tmp/lexvault_${name}.log"

  rm -f "${pidfile}"
  : > "${logfile}"
  # Strip Jenkins ProcessTreeKiller tracking env vars so deployed live daemons survive after CI build finishes
  setsid -f env \
    -u BUILD_ID -u BUILD_NUMBER -u BUILD_TAG -u BUILD_URL \
    -u JENKINS_NODE_COOKIE -u HUDSON_COOKIE -u JENKINS_COOKIE -u JENKINS_SERVER_COOKIE \
    -u JENKINS_URL -u JOB_NAME -u JOB_BASE_NAME -u EXECUTOR_NUMBER -u WORKSPACE \
    bash -c "cd $(printf '%q' "${workdir}") && echo \$\$ > $(printf '%q' "${pidfile}") && exec ${cmd}" \
    </dev/null >>"${logfile}" 2>&1
}

wait_http_ok() {
  local label="$1"
  local url="$2"
  local max_wait="${3:-45}"
  local elapsed=0
  while [ "${elapsed}" -lt "${max_wait}" ]; do
    if curl -fsS --noproxy '*' --max-time 3 "${url}" >/dev/null 2>&1; then
      echo "[Deploy] ${label} is UP (${url}) in ${elapsed}s"
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  echo "[Deploy][ERROR] ${label} failed health probe within ${max_wait}s: ${url}" >&2
  return 1
}

verify_live_health() {
  wait_http_ok "Live Java Actuator" "http://127.0.0.1:${JAVA_PORT}/actuator/health" 45 || return 1
  wait_http_ok "Live Java Auth API" "http://127.0.0.1:${JAVA_PORT}/api/v1/auth/demo-accounts" 15 || return 1
  wait_http_ok "Live Python AI" "http://127.0.0.1:${LIVE_AI_PORT}/api/v1/ai/health" 30 || return 1
  wait_http_ok "Live Frontend" "http://127.0.0.1:${LIVE_WEB_PORT}/" 30 || return 1
  wait_http_ok "Live Frontend->AI Proxy" "http://127.0.0.1:${LIVE_WEB_PORT}/api/v1/ai/benchmarks/qa-gate" 15 || return 1

  local ai_json
  ai_json="$(curl -fsS --noproxy '*' "http://127.0.0.1:${LIVE_AI_PORT}/api/v1/ai/health")"
  "${PYTHON_BIN}" - "${ai_json}" "${LIVE_PG_DB}" "${LIVE_REDIS_DB}" <<'PY'
import json, sys
payload = json.loads(sys.argv[1])
expected_db = sys.argv[2]
expected_redis = int(sys.argv[3])
data = payload.get("data", {})
assert payload.get("success") is True, f"AI health failed: {payload}"
assert data.get("status") == "UP", f"AI status not UP: {data}"
assert data.get("postgres_db") == expected_db, f"Live AI pointed to wrong DB: {data.get('postgres_db')}"
assert int(data.get("redis_db", -1)) == expected_redis, f"Live AI pointed to wrong Redis DB: {data.get('redis_db')}"
print(f"[Deploy][OK] Live health & DB binding verified: postgres_db={data['postgres_db']}, redis_db={data['redis_db']}")
PY
}

start_release() {
  local release_dir="$1"
  local simulate_bad="${2:-false}"

  if [ ! -f "${release_dir}/core-java.jar" ]; then
    echo "[Deploy][ERROR] Missing core-java.jar in ${release_dir}" >&2
    return 1
  fi
  if [ ! -d "${release_dir}/services/ai-python/app" ]; then
    echo "[Deploy][ERROR] Missing services/ai-python/app in ${release_dir}" >&2
    return 1
  fi
  if [ ! -d "${release_dir}/frontend-dist" ]; then
    echo "[Deploy][ERROR] Missing frontend-dist in ${release_dir}" >&2
    return 1
  fi

  stop_live_services

  if [ "${simulate_bad}" = "true" ]; then
    echo "[Deploy][SIMULATION] Simulating a broken release startup (missing Java service) to verify automatic rollback..."
    return 1
  fi

  echo "[Deploy] Starting release $(basename "${release_dir}") on Java:${JAVA_PORT} / AI:${LIVE_AI_PORT} / Web:${LIVE_WEB_PORT}..."

  launch_detached "java" "${release_dir}" \
    "env POSTGRES_DB=${LIVE_PG_DB} REDIS_DB=${LIVE_REDIS_DB} OUTBOX_STREAM_KEY=lexvault:doc_events LEXVAULT_STORAGE_DIR=${MAIN_REPO}/storage JAVA_CORE_PORT=${JAVA_PORT} java -Xms128m -Xmx512m -jar $(printf '%q' "${release_dir}/core-java.jar") --server.port=${JAVA_PORT}"

  launch_detached "ai" "${release_dir}/services/ai-python" \
    "env PYTHONPATH=${release_dir}/services/ai-python POSTGRES_DB=${LIVE_PG_DB} REDIS_DB=${LIVE_REDIS_DB} OUTBOX_STREAM_KEY=lexvault:doc_events LEXVAULT_STORAGE_DIR=${MAIN_REPO}/storage PYTHON_AI_PORT=${LIVE_AI_PORT} $(printf '%q' "${UVICORN_BIN}") app.main:app --host 0.0.0.0 --port ${LIVE_AI_PORT}"

  launch_detached "web" "${MAIN_REPO}/frontend" \
    "env FRONTEND_PORT=${LIVE_WEB_PORT} VITE_OUT_DIR=${release_dir}/frontend-dist VITE_JAVA_API_TARGET=http://127.0.0.1:${JAVA_PORT} VITE_AI_API_TARGET=http://127.0.0.1:${LIVE_AI_PORT} pnpm exec vite preview --host 0.0.0.0 --port ${LIVE_WEB_PORT} --strictPort"

  verify_live_health
}

package_release() {
  local source_dir="$1"
  local rel_id="$2"
  local dest_dir="${RELEASES_DIR}/${rel_id}"

  if [ ! -d "${source_dir}/services/core-java" ] || [ ! -d "${source_dir}/services/ai-python" ] || [ ! -d "${source_dir}/frontend" ]; then
    echo "[Deploy][ERROR] Invalid LexVault source_dir: ${source_dir}" >&2
    return 1
  fi

  mkdir -p "${dest_dir}/services/ai-python" "${dest_dir}/benchmarks"

  local jar_path="${source_dir}/services/core-java/target/core-java-0.2.0-SNAPSHOT.jar"
  if [ ! -f "${jar_path}" ]; then
    echo "[Deploy] Building Java fat JAR in ${source_dir}/services/core-java..." >&2
    (cd "${source_dir}/services/core-java" && (mvn -B -o package -DskipTests >&2 || mvn -B package -DskipTests >&2))
  fi
  cp "${jar_path}" "${dest_dir}/core-java.jar"

  cp -a "${source_dir}/services/ai-python/app" "${dest_dir}/services/ai-python/app"
  cp -a "${source_dir}/services/ai-python/pyproject.toml" "${dest_dir}/services/ai-python/pyproject.toml"

  if [ -d "${source_dir}/benchmarks/results" ]; then
    cp -a "${source_dir}/benchmarks/results" "${dest_dir}/benchmarks/results"
  fi
  if [ -f "${MAIN_REPO}/.env" ]; then
    ln -sfn "${MAIN_REPO}/.env" "${dest_dir}/.env"
  fi
  mkdir -p "${MAIN_REPO}/storage"
  ln -sfn "${MAIN_REPO}/storage" "${dest_dir}/storage"

  local dist_path="${source_dir}/frontend/dist"
  if [ ! -d "${dist_path}" ] || [ ! -f "${dist_path}/index.html" ]; then
    echo "[Deploy] Building frontend production bundle in ${source_dir}/frontend..." >&2
    if [ ! -d "${source_dir}/frontend/node_modules/.pnpm" ]; then
      (cd "${source_dir}/frontend" && pnpm install --offline --frozen-lockfile >&2)
    fi
    (cd "${source_dir}/frontend" && pnpm run build >&2)
  fi
  cp -a "${dist_path}" "${dest_dir}/frontend-dist"

  local git_sha git_branch
  git_sha="$(git -C "${source_dir}" rev-parse --short HEAD 2>/dev/null || echo "nogit")"
  git_branch="$(git -C "${source_dir}" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")"
  cat > "${dest_dir}/release_meta.json" <<JSON
{
  "release_id": "${rel_id}",
  "git_sha": "${git_sha}",
  "git_branch": "${git_branch}",
  "build_number": "${BUILD_NUMBER:-manual}",
  "deployed_at": "$(date -Iseconds)",
  "java_port": ${JAVA_PORT},
  "ai_port": ${LIVE_AI_PORT},
  "web_port": ${LIVE_WEB_PORT}
}
JSON
  echo "${dest_dir}"
}

prune_old_releases() {
  local cur_real prev_real
  cur_real="$(readlink -f "${CURRENT_LINK}" 2>/dev/null || true)"
  prev_real="$(readlink -f "${PREVIOUS_LINK}" 2>/dev/null || true)"
  local count=0
  for d in $(ls -1dt "${RELEASES_DIR}"/* 2>/dev/null || true); do
    count=$((count + 1))
    if [ "${count}" -le 5 ]; then
      continue
    fi
    local d_real
    d_real="$(readlink -f "${d}" 2>/dev/null || true)"
    if [ "${d_real}" != "${cur_real}" ] && [ "${d_real}" != "${prev_real}" ]; then
      rm -rf "${d}"
    fi
  done
}

cmd_seed_baseline() {
  local source_dir="${1:-${MAIN_REPO}}"
  mkdir -p "${RELEASES_DIR}"
  if [ -L "${CURRENT_LINK}" ] && [ -d "$(readlink -f "${CURRENT_LINK}")" ]; then
    echo "[Deploy] Baseline release already exists: $(readlink -f "${CURRENT_LINK}")"
    return 0
  fi
  local sha rel_id rel_di
  sha="$(git -C "${source_dir}" rev-parse --short HEAD 2>/dev/null || echo "baseline")"
  rel_id="$(date +%Y%m%d_%H%M%S)_${sha}_baseline"
  rel_dir="$(package_release "${source_dir}" "${rel_id}")"
  ln -sfn "${rel_dir}" "${CURRENT_LINK}"
  echo "[Deploy][OK] Seeded baseline release: ${rel_dir}"
}

cmd_deploy() {
  local source_dir="${1:?Usage: $0 deploy <source_dir> [--simulate-bad-release]}"
  local simulate_bad="false"
  if [ "${2:-}" = "--simulate-bad-release" ]; then
    simulate_bad="true"
  fi

  mkdir -p "${RELEASES_DIR}"
  local prev_target=""
  if [ -L "${CURRENT_LINK}" ] && [ -d "$(readlink -f "${CURRENT_LINK}")" ]; then
    prev_target="$(readlink -f "${CURRENT_LINK}")"
  fi

  local sha rel_id new_rel_di
  sha="$(git -C "${source_dir}" rev-parse --short HEAD 2>/dev/null || echo "local")"
  rel_id="$(date +%Y%m%d_%H%M%S)_${sha}_b${BUILD_NUMBER:-0}"
  if [ "${simulate_bad}" = "true" ]; then
    rel_id="${rel_id}_badsim"
  fi

  echo "[Deploy] Packaging immutable release ${rel_id} from ${source_dir}..."
  new_rel_dir="$(package_release "${source_dir}" "${rel_id}")"

  if [ -n "${prev_target}" ]; then
    ln -sfn "${prev_target}" "${PREVIOUS_LINK}"
  fi
  ln -sfn "${new_rel_dir}" "${CURRENT_LINK}"

  if start_release "${new_rel_dir}" "${simulate_bad}"; then
    prune_old_releases
    echo "[Deploy][SUCCESS] Release ${rel_id} is LIVE and healthy!"
    return 0
  fi

  echo "[Deploy][ROLLBACK] New release ${rel_id} failed post-deploy health gate!" >&2
  if [ -n "${prev_target}" ] && [ -d "${prev_target}" ]; then
    echo "[Deploy][ROLLBACK] Restoring previous known-good release: $(basename "${prev_target}")" >&2
    ln -sfn "${prev_target}" "${CURRENT_LINK}"
    if start_release "${prev_target}" "false"; then
      echo "[Deploy][ROLLBACK-OK] Live services restored to $(basename "${prev_target}") and verified healthy." >&2
    else
      echo "[Deploy][ROLLBACK-CRITICAL] Previous release also failed to start! Check /tmp/lexvault_*.log" >&2
    fi
  else
    echo "[Deploy][ROLLBACK-SKIP] No previous release recorded; manual intervention required." >&2
  fi
  return 1
}

cmd_rollback() {
  if [ ! -L "${PREVIOUS_LINK}" ] || [ ! -d "$(readlink -f "${PREVIOUS_LINK}")" ]; then
    echo "[Deploy][ERROR] No previous release available for rollback." >&2
    exit 1
  fi
  local prev_target cur_target
  prev_target="$(readlink -f "${PREVIOUS_LINK}")"
  cur_target="$(readlink -f "${CURRENT_LINK}" 2>/dev/null || true)"
  echo "[Deploy] Rolling back live stack to $(basename "${prev_target}")..."
  ln -sfn "${prev_target}" "${CURRENT_LINK}"
  if [ -n "${cur_target}" ] && [ "${cur_target}" != "${prev_target}" ]; then
    ln -sfn "${cur_target}" "${PREVIOUS_LINK}"
  fi
  start_release "${prev_target}" "false"
  echo "[Deploy][OK] Rollback to $(basename "${prev_target}") completed and verified healthy."
}

cmd_status() {
  echo "=== LexVault Release Status ==="
  echo "  Release Root : ${RELEASE_ROOT}"
  echo "  current      : $(readlink -f "${CURRENT_LINK}" 2>/dev/null || echo 'none')"
  echo "  previous     : $(readlink -f "${PREVIOUS_LINK}" 2>/dev/null || echo 'none')"
  if [ -f "${CURRENT_LINK}/release_meta.json" ]; then
    echo "  current meta : $(tr -d '\n' < "${CURRENT_LINK}/release_meta.json")"
  fi
  echo "=== Live Ports Health ==="
  verify_live_health
}

case "${1:-status}" in
  seed-baseline) shift; cmd_seed_baseline "$@" ;;
  deploy)        shift; cmd_deploy "$@" ;;
  rollback)      cmd_rollback ;;
  status)        cmd_status ;;
  *)
    echo "Usage: $0 {seed-baseline|deploy <dir> [--simulate-bad-release]|rollback|status}" >&2
    exit 1
    ;;
esac
