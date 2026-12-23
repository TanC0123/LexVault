#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="/home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计"
JAVA_PORT="${1:-8080}"
export PATH="/home/tanc/.local/node/bin:/home/tanc/.local/npm-global/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
# Ensure loopback traffic never routes through WSL autoProxy (e.g. 127.0.0.1:7890)
export NO_PROXY="127.0.0.1,localhost,::1${NO_PROXY:+,${NO_PROXY}}"
export no_proxy="$NO_PROXY"

# Stop any previous LexVault service processes cleanly
bash "${PROJECT_DIR}/infra/scripts/stop_all_wsl.sh" >/dev/null 2>&1 || true
rm -f /tmp/lexvault_java.log /tmp/lexvault_ai.log /tmp/lexvault_web.log

launch_detached() {
  local name="$1"
  local workdir="$2"
  local cmd="$3"
  local pidfile="/tmp/lexvault_${name}.pid"
  local logfile="/tmp/lexvault_${name}.log"

  rm -f "$pidfile"
  : > "$logfile"
  setsid -f bash -c "cd $(printf '%q' "$workdir") && echo \$\$ > $(printf '%q' "$pidfile") && exec $cmd" \
    </dev/null >>"$logfile" 2>&1
}

echo "[WSL] Starting Java core-java on port ${JAVA_PORT}..."
launch_detached "java" "${PROJECT_DIR}/services/core-java" \
  "mvn spring-boot:run -Dspring-boot.run.arguments=\"--server.port=${JAVA_PORT}\""

echo "[WSL] Starting Python ai-python on port 8000..."
launch_detached "ai" "${PROJECT_DIR}/services/ai-python" \
  ".venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000"

echo "[WSL] Starting React frontend on port 5173 (Java target=http://127.0.0.1:${JAVA_PORT})..."
launch_detached "web" "${PROJECT_DIR}/frontend" \
  "env VITE_JAVA_API_TARGET=\"http://127.0.0.1:${JAVA_PORT}\" pnpm exec vite --host 0.0.0.0 --port 5173"

# Wait briefly so detached sessions finish writing PID files before wsl.exe exits
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if [ -s /tmp/lexvault_java.pid ] && [ -s /tmp/lexvault_ai.pid ] && [ -s /tmp/lexvault_web.pid ]; then
    break
  fi
  sleep 0.2
done

echo "[WSL] All 3 services launched in detached sessions:"
for name in java ai web; do
  pid=$(cat "/tmp/lexvault_${name}.pid" 2>/dev/null || echo "missing")
  if [ "$pid" != "missing" ] && kill -0 "$pid" 2>/dev/null; then
    echo "  - ${name}: PID ${pid} (running, log: /tmp/lexvault_${name}.log)"
  else
    echo "  - ${name}: PID ${pid} (exited early! check /tmp/lexvault_${name}.log)"
  fi
done
