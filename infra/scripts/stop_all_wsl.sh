#!/usr/bin/env bash
set -euo pipefail

for name in java ai web; do
  if [ -f "/tmp/lexvault_${name}.pid" ]; then
    pid=$(cat "/tmp/lexvault_${name}.pid" 2>/dev/null || true)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      # 优先按进程组终止整个后台分离会话（例如连同 mvn 与其子 java 进程、pnpm 与其子 vite 进程一并清理）
      kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
    fi
    rm -f "/tmp/lexvault_${name}.pid"
  fi
done
pkill -f "com.lexvault.core.LexVaultCoreApplication" 2>/dev/null || true
pkill -f "spring-boot:run" 2>/dev/null || true
pkill -f "uvicorn app.main:app --host 0.0.0.0 --port 8000" 2>/dev/null || true
pkill -f "vite --host 0.0.0.0 --port 5173" 2>/dev/null || true
sleep 1
echo "[WSL] Java / Python / Frontend services stopped cleanly."
