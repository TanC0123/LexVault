#!/usr/bin/env bash
# ==============================================================================
# LexVault QA 工具链离线预热安装脚本（WSL2 Ubuntu 非特权用户安装至 ~/.local/bin）
# 安装与预热内容：
#   1. Python QA 依赖组（playwright / pytest-playwright / allure-pytest / schemathesis / jsonschema）
#   2. Playwright Chromium 浏览器内核离线缓存（~/.cache/ms-playwright）
#   3. 固定版本 Grafana k6（v0.56.0 -> ~/.local/bin/k6）
#   4. 固定版本 Allure CLI（2.32.2 -> ~/.local/bin/allure）
#   5. 修正脚本文本换行符与可执行权限
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LOCAL_BIN="${HOME}/.local/bin"
mkdir -p "${LOCAL_BIN}"

export PATH="${LOCAL_BIN}:${HOME}/.local/node/bin:${HOME}/.local/npm-global/bin:/usr/local/bin:/usr/bin:/bin:${PATH}"

K6_VERSION="0.56.0"
ALLURE_VERSION="2.32.2"

echo "=== [1/5] Checking base WSL2 toolchains ==="
for cmd in docker java mvn node pnpm uv python3 curl tar; do
  if command -v "${cmd}" >/dev/null 2>&1; then
    printf "  [OK] %-8s -> %s\n" "${cmd}" "$(command -v "${cmd}")"
  else
    printf "  [MISSING] %-8s\n" "${cmd}"
  fi
done

echo "=== [2/5] Installing Python QA extras into services/ai-python/.venv ==="
cd "${PROJECT_DIR}/services/ai-python"
uv pip install --python .venv/bin/python -e ".[dev,qa]"

echo "=== [3/5] Pre-warming Playwright Chromium browser binary ==="
.venv/bin/playwright install chromium

echo "=== [4/5] Installing pinned Grafana k6 v${K6_VERSION} (if absent) ==="
if ! command -v k6 >/dev/null 2>&1; then
  tmp_dir="$(mktemp -d)"
  k6_tar="k6-v${K6_VERSION}-linux-amd64.tar.gz"
  k6_url="https://github.com/grafana/k6/releases/download/v${K6_VERSION}/${k6_tar}"
  echo "  Downloading ${k6_url} ..."
  curl -fL --retry 3 --retry-delay 2 -o "${tmp_dir}/${k6_tar}" "${k6_url}"
  tar -xzf "${tmp_dir}/${k6_tar}" -C "${tmp_dir}"
  install -m 0755 "${tmp_dir}/k6-v${K6_VERSION}-linux-amd64/k6" "${LOCAL_BIN}/k6"
  rm -rf "${tmp_dir}"
else
  echo "  k6 already installed: $(k6 version)"
fi

echo "=== [5/5] Installing pinned Allure CLI v${ALLURE_VERSION} (if absent) ==="
if ! command -v allure >/dev/null 2>&1; then
  tmp_dir="$(mktemp -d)"
  allure_tgz="allure-${ALLURE_VERSION}.tgz"
  allure_url="https://github.com/allure-framework/allure2/releases/download/${ALLURE_VERSION}/${allure_tgz}"
  echo "  Downloading ${allure_url} ..."
  curl -fL --retry 3 --retry-delay 2 -o "${tmp_dir}/${allure_tgz}" "${allure_url}"
  rm -rf "${HOME}/.local/allure-${ALLURE_VERSION}"
  tar -xzf "${tmp_dir}/${allure_tgz}" -C "${HOME}/.local"
  ln -sf "${HOME}/.local/allure-${ALLURE_VERSION}/bin/allure" "${LOCAL_BIN}/allure"
  rm -rf "${tmp_dir}"
else
  echo "  allure already installed: $(allure --version)"
fi

# 确保 ~/.bashrc 与 ~/.profile 包含 ~/.local/bin（便于 Jenkins WSL2 Agent 与子 Shell 直接调用）
for rc in "${HOME}/.bashrc" "${HOME}/.profile"; do
  if [ -f "${rc}" ] && ! grep -q 'HOME/.local/bin' "${rc}"; then
    printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "${rc}"
  fi
done

# 规范化脚本换行符与权限
sed -i 's/\r$//' "${SCRIPT_DIR}/staging_env.sh" "${SCRIPT_DIR}/setup_qa_toolchain_wsl.sh"
chmod +x "${SCRIPT_DIR}/staging_env.sh" "${SCRIPT_DIR}/setup_qa_toolchain_wsl.sh"

echo "=== Toolchain Verification ==="
echo "  k6         : $(k6 version)"
echo "  allure     : $(allure --version)"
echo "  playwright : $("${PROJECT_DIR}/services/ai-python/.venv/bin/playwright" --version)"
echo "  pytest     : $("${PROJECT_DIR}/services/ai-python/.venv/bin/pytest" --version)"
echo "  schemathesis: $("${PROJECT_DIR}/services/ai-python/.venv/bin/schemathesis" --version)"
