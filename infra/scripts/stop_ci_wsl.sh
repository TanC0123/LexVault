#!/usr/bin/env bash
# ==============================================================================
# LexVault 本地 CI/CD 安全停止脚本（保留 Gitea/Jenkins 数据卷，不触碰主栈与 Staging）
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
COMPOSE_FILE="${PROJECT_DIR}/infra/docker-compose.ci.yml"
AGENT_PIDFILE="/tmp/lexvault_jenkins_agent.pid"

if [ -f "${AGENT_PIDFILE}" ]; then
  pid="$(cat "${AGENT_PIDFILE}" 2>/dev/null || true)"
  if [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null; then
    kill -- "-${pid}" 2>/dev/null || kill "${pid}" 2>/dev/null || true
  fi
  rm -f "${AGENT_PIDFILE}"
fi
pkill -f "agent.jar.*wsl2-qa-agent" 2>/dev/null || true

docker compose -f "${COMPOSE_FILE}" stop
echo "[CI] Stopped WSL2 Inbound Agent, lexvault-gitea, and lexvault-jenkins (volumes preserved; live stack untouched)."
