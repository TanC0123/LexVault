#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计"
JAVA_PORT="${1:-8080}"
export PATH="/home/tanc/.local/node/bin:/home/tanc/.local/npm-global/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

# Stop any previous LexVault service processes cleanly
for name in java ai web; do
  if [ -f "/tmp/lexvault_${name}.pid" ]; then
    old_pid=$(cat "/tmp/lexvault_${name}.pid" 2>/dev/null || true)
    if [ -n "$old_pid" ] && kill -0 "$old_pid" 2>/dev/null; then
      kill "$old_pid" 2>/dev/null || true
    fi
    rm -f "/tmp/lexvault_${name}.pid"
  fi
done
pkill -f "com.lexvault.core.LexVaultCoreApplication" 2>/dev/null || true
pkill -f "uvicorn app.main:app --host 0.0.0.0 --port 8000" 2>/dev/null || true
pkill -f "vite --host 0.0.0.0 --port 5173" 2>/dev/null || true
sleep 1

echo "[WSL] Starting Java core-java on port ${JAVA_PORT}..."
cd "${PROJECT_DIR}/services/core-java"
nohup mvn spring-boot:run -Dspring-boot.run.arguments="--server.port=${JAVA_PORT}" \
  > /tmp/lexvault_java.log 2>&1 < /dev/null &
echo $! > /tmp/lexvault_java.pid

echo "[WSL] Starting Python ai-python on port 8000..."
cd "${PROJECT_DIR}/services/ai-python"
nohup .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 \
  > /tmp/lexvault_ai.log 2>&1 < /dev/null &
echo $! > /tmp/lexvault_ai.pid

echo "[WSL] Starting React frontend on port 5173 (Java target=http://127.0.0.1:${JAVA_PORT})..."
cd "${PROJECT_DIR}/frontend"
nohup env VITE_JAVA_API_TARGET="http://127.0.0.1:${JAVA_PORT}" pnpm exec vite --host 0.0.0.0 --port 5173 \
  > /tmp/lexvault_web.log 2>&1 < /dev/null &
echo $! > /tmp/lexvault_web.pid

echo "[WSL] All 3 services launched in background. Logs: /tmp/lexvault_{java,ai,web}.log"
