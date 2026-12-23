#!/usr/bin/env bash
set -euo pipefail

for name in java ai web; do
  if [ -f "/tmp/lexvault_${name}.pid" ]; then
    pid=$(cat "/tmp/lexvault_${name}.pid" 2>/dev/null || true)
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      # Kill entire detached process group first (e.g. mvn + child java, pnpm + vite)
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
