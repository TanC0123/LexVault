#!/usr/bin/env bash
# ==============================================================================
# LexVault L3 Grafana k6 连续 3 轮基线实测脚本（严格针对 Staging 隔离环境）
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
RESULTS_DIR="${SCRIPT_DIR}/results"

export PATH="/home/tanc/.local/bin:${PATH}"
export NO_PROXY="127.0.0.1,localhost,::1"
export no_proxy="${NO_PROXY}"

cd "${PROJECT_DIR}"
mkdir -p "${RESULTS_DIR}"
rm -f "${RESULTS_DIR}/k6_core_read_slo_round.json"

echo "[k6] Validating script syntax with k6 inspect..."
k6 inspect tests_qa/perf/k6_core_read_slo.js >/dev/null
k6 inspect tests_qa/perf/k6_finance_concurrency.js >/dev/null
echo "[k6] Syntax check PASS."

for r in 1 2 3; do
  echo ""
  echo "================ CORE READ SLO: ROUND ${r}/3 ================"
  K6_SUMMARY_OUT="tests_qa/perf/results/k6_core_read_slo_round${r}.json" \
    k6 run tests_qa/perf/k6_core_read_slo.js
done
cp "${RESULTS_DIR}/k6_core_read_slo_round3.json" "${RESULTS_DIR}/k6_core_read_slo_summary.json"

for r in 1 2 3; do
  echo ""
  echo "================ FINANCE CONCURRENCY: ROUND ${r}/3 ================"
  K6_SUMMARY_OUT="tests_qa/perf/results/k6_finance_concurrency_round${r}.json" \
    k6 run tests_qa/perf/k6_finance_concurrency.js
done
cp "${RESULTS_DIR}/k6_finance_concurrency_round3.json" "${RESULTS_DIR}/k6_finance_concurrency_summary.json"

echo ""
echo "[k6] All 3 consecutive rounds for both scripts completed and passed thresholds!"
