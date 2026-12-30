#!/usr/bin/env bash
# ==============================================================================
# LexVault 本地 CI/CD 启动与幂等引导脚本（零 docker.sock · 100% 支持离线复用）
#
# 包含组件：
#   1. lexvault-gitea   (127.0.0.1:13000 HTTP, 127.0.0.1:12222 SSH, mem_limit 384m)
#   2. lexvault-jenkins (127.0.0.1:18090 HTTP/WebSocket, mem_limit 1024m / -Xmx512m, 无 50000 端口)
#   3. WSL2 Native Inbound Agent (WebSocket 自动重连, -Xmx256m, 1 串行执行器)
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
COMPOSE_FILE="${PROJECT_DIR}/infra/docker-compose.ci.yml"
CI_DATA_DIR="${HOME}/.local/share/lexvault-ci"
AGENT_JAR="${CI_DATA_DIR}/agent.jar"
AGENT_SECRET_FILE="${CI_DATA_DIR}/agent.secret"
AGENT_WORKDIR="${CI_DATA_DIR}/workspace"
AGENT_PIDFILE="/tmp/lexvault_jenkins_agent.pid"
AGENT_LOGFILE="/tmp/lexvault_jenkins_agent.log"

GITEA_URL="http://127.0.0.1:13000"
GITEA_USER="${GITEA_ADMIN_USER:-lexvault}"
GITEA_PASS="${GITEA_ADMIN_PASS:-LexVaultCI@2026}"
GITEA_EMAIL="${GITEA_ADMIN_EMAIL:-qa@lexvault.local}"
GITEA_REPO="lexvault"

JENKINS_URL="http://127.0.0.1:18090"
JENKINS_USER="${JENKINS_ADMIN_USER:-lexvault-admin}"
JENKINS_PASS="${JENKINS_ADMIN_PASS:-LexVaultCI@2026}"
WEBHOOK_TOKEN="${JENKINS_WEBHOOK_TOKEN:-lexvault-ci-hook}"

export PATH="${HOME}/.local/bin:${HOME}/.local/node/bin:${HOME}/.local/npm-global/bin:/usr/local/bin:/usr/bin:/bin:${PATH}"
export NO_PROXY="127.0.0.1,localhost,::1,gitea,jenkins"
export no_proxy="${NO_PROXY}"
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy || true

mkdir -p "${CI_DATA_DIR}" "${AGENT_WORKDIR}"

echo "=== [1/5] Starting Gitea (:13000/:12222) & Jenkins (:18090) containers ==="
if docker image inspect lexvault-jenkins:lts-jdk21 >/dev/null 2>&1; then
  echo "[CI] Pre-baked lexvault-jenkins:lts-jdk21 image found locally (offline-ready, skipping build)."
  docker compose -f "${COMPOSE_FILE}" up -d --no-build --wait
else
  echo "[CI] Building pre-baked lexvault-jenkins:lts-jdk21 image (one-time online plugin bake)..."
  docker compose -f "${COMPOSE_FILE}" up -d --build --wait
fi

wait_http() {
  local label="$1"
  local url="$2"
  local max_wait="${3:-120}"
  local elapsed=0
  while [ "${elapsed}" -lt "${max_wait}" ]; do
    if curl -fsS --noproxy '*' --max-time 3 "${url}" >/dev/null 2>&1; then
      echo "[CI] ${label} is UP (${url}) in ${elapsed}s"
      return 0
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done
  echo "[CI][ERROR] ${label} did not respond within ${max_wait}s: ${url}" >&2
  return 1
}

wait_http "Gitea" "${GITEA_URL}/api/healthz" 60
wait_http "Jenkins" "${JENKINS_URL}/login" 120

echo "=== [2/5] Bootstrapping Gitea admin, repo, SSH key & Jenkins Webhook (idempotent) ==="
if ! docker exec -u git lexvault-gitea gitea admin user list 2>/dev/null | grep -q "[[:space:]]${GITEA_USER}[[:space:]]"; then
  docker exec -u git lexvault-gitea gitea admin user create \
    --username "${GITEA_USER}" \
    --password "${GITEA_PASS}" \
    --email "${GITEA_EMAIL}" \
    --admin \
    --must-change-password=false
  echo "[CI] Created Gitea admin user '${GITEA_USER}'."
else
  echo "[CI] Gitea admin user '${GITEA_USER}' already exists."
fi

# Create repository lexvault/lexvault if absent
repo_status="$(curl -sS --noproxy '*' -o /dev/null -w '%{http_code}' -u "${GITEA_USER}:${GITEA_PASS}" "${GITEA_URL}/api/v1/repos/${GITEA_USER}/${GITEA_REPO}")"
if [ "${repo_status}" != "200" ]; then
  curl -fsS --noproxy '*' -u "${GITEA_USER}:${GITEA_PASS}" \
    -H "Content-Type: application/json" \
    -X POST "${GITEA_URL}/api/v1/user/repos" \
    -d "{\"name\":\"${GITEA_REPO}\",\"private\":false,\"auto_init\":false,\"default_branch\":\"main\",\"description\":\"LexVault Local Offline CI Mirror\"}" >/dev/null
  echo "[CI] Created Gitea repo '${GITEA_USER}/${GITEA_REPO}'."
else
  echo "[CI] Gitea repo '${GITEA_USER}/${GITEA_REPO}' already exists."
fi

# Register WSL2 SSH public key in Gitea for passwordless ssh://git@127.0.0.1:12222 push
if [ -f "${HOME}/.ssh/id_ed25519.pub" ]; then
  pub_key="$(cat "${HOME}/.ssh/id_ed25519.pub")"
  existing_keys="$(curl -fsS --noproxy '*' -u "${GITEA_USER}:${GITEA_PASS}" "${GITEA_URL}/api/v1/user/keys")"
  if ! echo "${existing_keys}" | grep -q "wsl2-lexvault-ci"; then
    python3 - "${pub_key}" <<'PY' | curl -fsS --noproxy '*' -u "${GITEA_USER}:${GITEA_PASS}" -H "Content-Type: application/json" -X POST "${GITEA_URL}/api/v1/user/keys" --data-binary @- >/dev/null || true
import json, sys
print(json.dumps({"title": "wsl2-lexvault-ci", "key": sys.argv[1]}))
PY
    echo "[CI] Registered WSL2 SSH key with Gitea."
  fi
  mkdir -p "${HOME}/.ssh"
  touch "${HOME}/.ssh/known_hosts"
  ssh-keygen -R "[127.0.0.1]:12222" >/dev/null 2>&1 || true
  ssh-keyscan -p 12222 127.0.0.1 2>/dev/null >> "${HOME}/.ssh/known_hosts" || true
fi

# Ensure git remote 'gitea' points to local Gitea SSH endpoint
if ! git -C "${PROJECT_DIR}" remote get-url gitea >/dev/null 2>&1; then
  git -C "${PROJECT_DIR}" remote add gitea "ssh://git@127.0.0.1:12222/${GITEA_USER}/${GITEA_REPO}.git"
  echo "[CI] Added git remote 'gitea' -> ssh://git@127.0.0.1:12222/${GITEA_USER}/${GITEA_REPO}.git"
fi

# Ensure Gitea -> Jenkins Generic Webhook exists
webhook_url="http://jenkins:8080/generic-webhook-trigger/invoke?token=${WEBHOOK_TOKEN}"
existing_hooks="$(curl -fsS --noproxy '*' -u "${GITEA_USER}:${GITEA_PASS}" "${GITEA_URL}/api/v1/repos/${GITEA_USER}/${GITEA_REPO}/hooks")"
if ! echo "${existing_hooks}" | grep -q "${WEBHOOK_TOKEN}"; then
  curl -fsS --noproxy '*' -u "${GITEA_USER}:${GITEA_PASS}" \
    -H "Content-Type: application/json" \
    -X POST "${GITEA_URL}/api/v1/repos/${GITEA_USER}/${GITEA_REPO}/hooks" \
    -d "{\"type\":\"gitea\",\"active\":true,\"events\":[\"push\"],\"branch_filter\":\"main\",\"config\":{\"url\":\"${webhook_url}\",\"content_type\":\"json\"}}" >/dev/null
  echo "[CI] Created Gitea push webhook -> ${webhook_url}"
else
  echo "[CI] Gitea push webhook already configured."
fi

echo "=== [3/5] Fetching Jenkins WebSocket Agent JAR & secret ==="
# Wait for init.groovy.d to export .wsl2_agent_secret
for _ in $(seq 1 30); do
  if docker exec lexvault-jenkins test -s /var/jenkins_home/.wsl2_agent_secret 2>/dev/null; then
    break
  fi
  sleep 2
done
docker exec lexvault-jenkins cat /var/jenkins_home/.wsl2_agent_secret > "${AGENT_SECRET_FILE}"
chmod 600 "${AGENT_SECRET_FILE}"
curl -fsS --noproxy '*' -u "${JENKINS_USER}:${JENKINS_PASS}" -o "${AGENT_JAR}" "${JENKINS_URL}/jnlpJars/agent.jar"
echo "[CI] Cached agent.jar ($(stat -c%s "${AGENT_JAR}") bytes) & agent.secret."

echo "=== [4/5] Launching WSL2 Native Inbound Agent (WebSocket, -Xmx256m, auto-reconnect) ==="
# Stop previous agent supervisor if running
if [ -f "${AGENT_PIDFILE}" ]; then
  old_pid="$(cat "${AGENT_PIDFILE}" 2>/dev/null || true)"
  if [ -n "${old_pid}" ] && kill -0 "${old_pid}" 2>/dev/null; then
    kill -- "-${old_pid}" 2>/dev/null || kill "${old_pid}" 2>/dev/null || true
  fi
  rm -f "${AGENT_PIDFILE}"
fi
pkill -f "agent.jar.*wsl2-qa-agent" 2>/dev/null || true
sleep 1

: > "${AGENT_LOGFILE}"
setsid -f bash -c "
  echo \$\$ > '${AGENT_PIDFILE}'
  unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy
  export NO_PROXY='127.0.0.1,localhost,::1,gitea,jenkins'
  export no_proxy='127.0.0.1,localhost,::1,gitea,jenkins'
  export PATH='${HOME}/.local/bin:${HOME}/.local/node/bin:${HOME}/.local/npm-global/bin:/usr/local/bin:/usr/bin:/bin'
  export GIT_CONFIG_COUNT=1
  export GIT_CONFIG_KEY_0='url.http://127.0.0.1:13000/.insteadOf'
  export GIT_CONFIG_VALUE_0='http://gitea:3000/'
  export LEXVAULT_MAIN_REPO='${PROJECT_DIR}'
  while true; do
    echo \"[\$(date -Iseconds)] Connecting wsl2-qa-agent via WebSocket to ${JENKINS_URL}...\"
    java -Xms64m -Xmx256m -jar '${AGENT_JAR}' \
      -url '${JENKINS_URL}' \
      -secret '@${AGENT_SECRET_FILE}' \
      -name 'wsl2-qa-agent' \
      -webSocket \
      -workDir '${AGENT_WORKDIR}' || true
    echo \"[\$(date -Iseconds)] Agent disconnected; retrying in 5s...\"
    sleep 5
  done
" </dev/null >>"${AGENT_LOGFILE}" 2>&1

echo "=== [5/5] Waiting for wsl2-qa-agent to report ONLINE in Jenkins ==="
for i in $(seq 1 30); do
  offline_state="$(curl -fsS --noproxy '*' -u "${JENKINS_USER}:${JENKINS_PASS}" "${JENKINS_URL}/computer/wsl2-qa-agent/api/json?tree=offline" 2>/dev/null || true)"
  if echo "${offline_state}" | grep -q '"offline":false'; then
    echo "[CI][OK] wsl2-qa-agent is ONLINE (WebSocket connected, 0 docker.sock, 1 serial executor)!"
    exit 0
  fi
  sleep 2
done

echo "[CI][ERROR] wsl2-qa-agent did not come online in time. Recent log:" >&2
tail -n 30 "${AGENT_LOGFILE}" >&2
exit 1
