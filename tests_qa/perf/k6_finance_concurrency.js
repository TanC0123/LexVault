/**
 * LexVault L3 性能与并发一致性门禁脚本 2：财务高并发防重/防超核/防重复红冲（Grafana k6）
 *
 * 三大高并发财务竞态验证（严格隔离于 lexvault_staging，运行前后自动复位沙箱确保无限次可重复）：
 *   1. idempotent_receipt_storm：20 VU 同毫秒携带【相同幂等键】并发收款 ¥25,000
 *      -> 校验账单实收严格等于 ¥25,000，仅产生 1 笔有效 RECEIPT 流水，其余走幂等重放
 *   2. overpayment_race_storm  ：20 VU 同毫秒携带【不同幂等键】向 ¥100,000 账单各核销 ¥25,000（总企图 ¥500,000）
 *      -> 校验 FOR UPDATE 行锁精确放行 4 笔（¥100,000），其余 16 笔全部 409 拦截，0 超额、0 账实差额
 *   3. red_ink_reversal_storm  ：20 VU 同毫秒携带【不同幂等键】并发红冲同一笔已入账 ¥40,000 实收流水
 *      -> 校验严格仅 1 笔红冲成功（200），其余 19 笔全部 409 拦截，账单余额精确回退至 ¥0，0 重复冲账
 */

import http from 'k6/http';
import { check } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';

const JAVA_BASE = (__ENV.QA_JAVA_BASE_URL || 'http://127.0.0.1:18081').replace(/\/$/, '');
const AI_BASE = (__ENV.QA_AI_BASE_URL || 'http://127.0.0.1:18001').replace(/\/$/, '');
const DEMO_PASSWORD = __ENV.QA_DEMO_PASSWORD || 'LexVault@2026';
const CASE_A_ID = '44444444-4444-4444-4444-444444444401';
const SUMMARY_OUT = __ENV.K6_SUMMARY_OUT || 'tests_qa/perf/results/k6_finance_concurrency_summary.json';

const idempLatencyMs = new Trend('idemp_storm_ms', true);
const overpayLatencyMs = new Trend('overpay_storm_ms', true);
const reversalLatencyMs = new Trend('reversal_storm_ms', true);

const idempFreshWrites = new Counter('idemp_fresh_writes');
const idempReplays = new Counter('idemp_replays');
const overpaySucceeded = new Counter('overpay_succeeded');
const overpayBlocked409 = new Counter('overpay_blocked_409');
const reversalSucceeded = new Counter('reversal_succeeded');
const reversalBlocked409 = new Counter('reversal_blocked_409');

const server5xxRate = new Rate('server_5xx_rate');
const accountingConserved = new Rate('accounting_conserved_rate');

const expected200Or409 = http.expectedStatuses(200, 409);

export const options = {
  scenarios: {
    idempotent_receipt_storm: {
      executor: 'per-vu-iterations',
      vus: 20,
      iterations: 1,
      startTime: '0s',
      exec: 'runIdempotentStorm',
      tags: { scenario_group: 'idempotency' },
    },
    overpayment_race_storm: {
      executor: 'per-vu-iterations',
      vus: 20,
      iterations: 1,
      startTime: '2s',
      exec: 'runOverpaymentStorm',
      tags: { scenario_group: 'overpayment' },
    },
    red_ink_reversal_storm: {
      executor: 'per-vu-iterations',
      vus: 20,
      iterations: 1,
      startTime: '4s',
      exec: 'runReversalStorm',
      tags: { scenario_group: 'red_ink_reversal' },
    },
  },
  thresholds: {
    server_5xx_rate: ['rate==0'],
    accounting_conserved_rate: ['rate==1'],
    idemp_fresh_writes: ['count==1'],
    idemp_replays: ['count==19'],
    overpay_succeeded: ['count==4'],
    overpay_blocked_409: ['count==16'],
    reversal_succeeded: ['count==1'],
    reversal_blocked_409: ['count==19'],
    idemp_storm_ms: ['p(95)<500'],
    overpay_storm_ms: ['p(95)<500'],
    reversal_storm_ms: ['p(95)<500'],
  },
};

function createTestInvoice(headers, invoiceNo, totalAmount) {
  const res = http.post(
    `${JAVA_BASE}/api/v1/finance/invoices`,
    JSON.stringify({
      caseId: CASE_A_ID,
      invoiceNo,
      totalAmount,
      dueDate: '2026-12-31',
    }),
    { headers }
  );
  if (res.status !== 200) {
    throw new Error(`Create invoice ${invoiceNo} failed: HTTP ${res.status} ${res.body}`);
  }
  return res.json('data.invoiceId');
}

export function setup() {
  // 1. 强校验 Staging 环境隔离
  const healthRes = http.get(`${AI_BASE}/api/v1/ai/health`);
  if (healthRes.status !== 200) {
    throw new Error(`Staging AI health unreachable: HTTP ${healthRes.status}`);
  }
  const pgDb = healthRes.json('data.postgres_db');
  const redisDb = Number(healthRes.json('data.redis_db'));
  if (pgDb !== 'lexvault_staging' || redisDb !== 1) {
    throw new Error(
      `ISOLATION ABORT: Expected lexvault_staging / Redis DB 1, got postgres_db=${pgDb}, redis_db=${redisDb}`
    );
  }

  // 2. 复位 Staging 演示沙箱，保证连续 N 轮压测 100% 幂等无枯竭
  const resetRes = http.post(`${JAVA_BASE}/api/v1/auth/demo-reset`);
  if (resetRes.status !== 200) {
    throw new Error(`Staging demo-reset failed: HTTP ${resetRes.status}`);
  }

  // 3. 登录合伙人张伟（拥有 can_view_finance=true）
  const loginRes = http.post(
    `${JAVA_BASE}/api/v1/auth/login`,
    JSON.stringify({ email: 'zhangwei@starlaw.cn', password: DEMO_PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } }
  );
  if (loginRes.status !== 200) {
    throw new Error(`Partner login failed: HTTP ${loginRes.status}`);
  }
  const token = loginRes.json('data.accessToken');
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

  const runTag = `${Date.now()}`;
  const invIdempId = createTestInvoice(headers, `K6-IDEMP-${runTag}`, 100000);
  const invOverpayId = createTestInvoice(headers, `K6-OVER-${runTag}`, 100000);
  const invReversalId = createTestInvoice(headers, `K6-REV-${runTag}`, 100000);

  // 为场景 3 预置 1 笔 ¥40,000 正常实收流水作为并发红冲靶子
  const seedPay = http.post(
    `${JAVA_BASE}/api/v1/finance/payments/allocate`,
    JSON.stringify({
      invoiceId: invReversalId,
      amount: 40000,
      idempotencyKey: `K6-SEED-PAY-${runTag}`,
      remark: 'k6 并发红冲基准收款',
    }),
    { headers }
  );
  if (seedPay.status !== 200) {
    throw new Error(`Seed payment for reversal test failed: HTTP ${seedPay.status} ${seedPay.body}`);
  }
  const seedLedgerId = seedPay.json('data.ledgerId');

  return {
    token,
    runTag,
    invIdempId,
    invOverpayId,
    invReversalId,
    seedLedgerId,
  };
}

export function runIdempotentStorm(data) {
  const headers = { Authorization: `Bearer ${data.token}`, 'Content-Type': 'application/json' };
  const res = http.post(
    `${JAVA_BASE}/api/v1/finance/payments/allocate`,
    JSON.stringify({
      invoiceId: data.invIdempId,
      amount: 25000,
      idempotencyKey: `K6-SAME-IDEMP-${data.runTag}`,
      remark: `VU-${__VU} 并发同幂等键收款`,
    }),
    { headers }
  );
  idempLatencyMs.add(res.timings.duration);
  server5xxRate.add(res.status >= 500);

  if (res.status === 200) {
    const wasIdemp = res.json('data.wasIdempotent');
    if (wasIdemp === true) {
      idempReplays.add(1);
    } else {
      idempFreshWrites.add(1);
    }
  }
  check(res, {
    'idemp storm HTTP 200': (r) => r.status === 200 && r.json('success') === true,
  });
}

export function runOverpaymentStorm(data) {
  const headers = { Authorization: `Bearer ${data.token}`, 'Content-Type': 'application/json' };
  const res = http.post(
    `${JAVA_BASE}/api/v1/finance/payments/allocate`,
    JSON.stringify({
      invoiceId: data.invOverpayId,
      amount: 25000,
      idempotencyKey: `K6-OVER-${data.runTag}-VU${__VU}`,
      remark: `VU-${__VU} 并发核销竞态`,
    }),
    { headers, responseCallback: expected200Or409 }
  );
  overpayLatencyMs.add(res.timings.duration);
  server5xxRate.add(res.status >= 500);

  if (res.status === 200) {
    overpaySucceeded.add(1);
  } else if (res.status === 409) {
    overpayBlocked409.add(1);
  }
  check(res, {
    'overpay storm HTTP 200 or 409': (r) => r.status === 200 || r.status === 409,
  });
}

export function runReversalStorm(data) {
  const headers = { Authorization: `Bearer ${data.token}`, 'Content-Type': 'application/json' };
  const res = http.post(
    `${JAVA_BASE}/api/v1/finance/payments/${data.seedLedgerId}/reverse`,
    JSON.stringify({
      idempotencyKey: `K6-REV-${data.runTag}-VU${__VU}`,
      reason: `VU-${__VU} 并发红冲竞态`,
    }),
    { headers, responseCallback: expected200Or409 }
  );
  reversalLatencyMs.add(res.timings.duration);
  server5xxRate.add(res.status >= 500);

  if (res.status === 200) {
    reversalSucceeded.add(1);
  } else if (res.status === 409) {
    reversalBlocked409.add(1);
  }
  check(res, {
    'reversal storm HTTP 200 or 409': (r) => r.status === 200 || r.status === 409,
  });
}

export function teardown(data) {
  const headers = { Authorization: `Bearer ${data.token}`, 'Content-Type': 'application/json' };

  // 账务借贷守恒最终核验（在复位沙箱前读取真实账单与不可变流水）
  const invRes = http.get(`${JAVA_BASE}/api/v1/finance/invoices?caseId=${CASE_A_ID}`, { headers });
  const ledRes = http.get(`${JAVA_BASE}/api/v1/finance/ledger?caseId=${CASE_A_ID}`, { headers });
  const invoices = invRes.json('data') || [];
  const ledger = ledRes.json('data') || [];

  const invIdemp = invoices.find((i) => i.invoiceId === data.invIdempId);
  const invOverpay = invoices.find((i) => i.invoiceId === data.invOverpayId);
  const invRev = invoices.find((i) => i.invoiceId === data.invReversalId);

  const ledIdemp = ledger.filter((l) => l.invoiceId === data.invIdempId);
  const ledOverpay = ledger.filter((l) => l.invoiceId === data.invOverpayId);
  const ledRev = ledger.filter((l) => l.invoiceId === data.invReversalId);

  const idempOk =
    Boolean(invIdemp) &&
    Number(invIdemp.paidAmount) === 25000 &&
    ledIdemp.filter((l) => l.entryType === 'RECEIPT').length === 1;

  const overpayNet = ledOverpay.reduce((acc, l) => acc + Number(l.amount), 0);
  const overpayOk =
    Boolean(invOverpay) &&
    Number(invOverpay.paidAmount) === 100000 &&
    invOverpay.status === 'PAID' &&
    ledOverpay.filter((l) => l.entryType === 'RECEIPT').length === 4 &&
    Math.abs(overpayNet - 100000) < 0.01;

  const revNet = ledRev.reduce((acc, l) => acc + Number(l.amount), 0);
  const redInks = ledRev.filter(
    (l) => l.entryType === 'REVERSAL_RED_INK' && l.refLedgerId === data.seedLedgerId
  );
  const reversalOk =
    Boolean(invRev) &&
    Number(invRev.paidAmount) === 0 &&
    invRev.status === 'ISSUED' &&
    redInks.length === 1 &&
    Math.abs(revNet) < 0.01;

  accountingConserved.add(idempOk);
  accountingConserved.add(overpayOk);
  accountingConserved.add(reversalOk);

  check(null, {
    'audit: idempotent receipt exactly 1 row & ¥25,000': () => idempOk,
    'audit: overpayment capped at ¥100,000 (4 rows, 0 divergence)': () => overpayOk,
    'audit: red-ink reversal exactly 1 row & net ¥0': () => reversalOk,
  });

  // 自动复位 Staging 沙箱，确保下轮运行零残留
  http.post(`${JAVA_BASE}/api/v1/auth/demo-reset`);
}

function mCount(m, name) {
  return m[name] ? m[name].values.count : 0;
}

function mStat(m, name, stat) {
  if (!m[name] || !m[name].values || m[name].values[stat] === undefined) return null;
  return Number(m[name].values[stat].toFixed(2));
}

export function handleSummary(data) {
  const m = data.metrics || {};
  const thresholdsPassed = Object.values(m).every(
    (metric) =>
      !metric.thresholds ||
      Object.values(metric.thresholds).every((t) => t.ok === true)
  );

  const summary = {
    script: 'k6_finance_concurrency.js',
    generated_at: new Date().toISOString(),
    environment_note: '本机 WSL2 Staging 单机环回并发压测（lexvault_staging + 自动复位，3×20 VUs 竞态冲击）',
    profile: {
      vus_per_scenario: 20,
      scenarios_count: 3,
      total_race_requests: 60,
    },
    scenarios: {
      idempotent_receipt_storm: {
        vus: 20,
        fresh_writes: mCount(m, 'idemp_fresh_writes'),
        idempotent_replays: mCount(m, 'idemp_replays'),
        p95_ms: mStat(m, 'idemp_storm_ms', 'p(95)'),
        avg_ms: mStat(m, 'idemp_storm_ms', 'avg'),
      },
      overpayment_race_storm: {
        vus: 20,
        succeeded_receipts: mCount(m, 'overpay_succeeded'),
        blocked_overpayments_409: mCount(m, 'overpay_blocked_409'),
        p95_ms: mStat(m, 'overpay_storm_ms', 'p(95)'),
        avg_ms: mStat(m, 'overpay_storm_ms', 'avg'),
      },
      red_ink_reversal_storm: {
        vus: 20,
        succeeded_reversals: mCount(m, 'reversal_succeeded'),
        blocked_duplicate_reversals_409: mCount(m, 'reversal_blocked_409'),
        p95_ms: mStat(m, 'reversal_storm_ms', 'p(95)'),
        avg_ms: mStat(m, 'reversal_storm_ms', 'avg'),
      },
    },
    accounting_conserved_rate: m.accounting_conserved_rate
      ? Number(m.accounting_conserved_rate.values.rate.toFixed(4))
      : 0,
    server_5xx_rate: m.server_5xx_rate ? Number(m.server_5xx_rate.values.rate.toFixed(5)) : 0,
    thresholds_passed: thresholdsPassed,
  };

  return {
    [SUMMARY_OUT]: JSON.stringify(summary, null, 2),
    stdout:
      `\n=== k6 Finance Concurrency & Red-Ink Race Gate (3×20 VUs, Staging Loopback) ===\n` +
      `Idempotent Storm : fresh=${summary.scenarios.idempotent_receipt_storm.fresh_writes}, replays=${summary.scenarios.idempotent_receipt_storm.idempotent_replays}, P95=${summary.scenarios.idempotent_receipt_storm.p95_ms}ms\n` +
      `Overpayment Race : ok=${summary.scenarios.overpayment_race_storm.succeeded_receipts}, 409=${summary.scenarios.overpayment_race_storm.blocked_overpayments_409}, P95=${summary.scenarios.overpayment_race_storm.p95_ms}ms\n` +
      `Red-Ink Reversal : ok=${summary.scenarios.red_ink_reversal_storm.succeeded_reversals}, 409=${summary.scenarios.red_ink_reversal_storm.blocked_duplicate_reversals_409}, P95=${summary.scenarios.red_ink_reversal_storm.p95_ms}ms\n` +
      `Accounting Conserved=${summary.accounting_conserved_rate * 100}% | 5xx=${summary.server_5xx_rate} | Gate=${thresholdsPassed ? 'PASS' : 'FAIL'} -> ${SUMMARY_OUT}\n`,
  };
}
