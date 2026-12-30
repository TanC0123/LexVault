/**
 * LexVault L3 性能门禁脚本 1：核心读写接口 Warm-up + SLO 混合负载测试（Grafana k6）
 *
 * 严格隔离铁律：
 *   - 默认仅指向 Staging 隔离端口（Java :18081 / Python AI :18001）
 *   - setup() 强制校验 /api/v1/ai/health 的 postgres_db === 'lexvault_staging' 且 redis_db === 1
 *   - 口径声明：本机 WSL2 Staging 单机环回压测（5s 预热 + 25s 主压测，峰值 15 VUs）
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend } from 'k6/metrics';

const JAVA_BASE = (__ENV.QA_JAVA_BASE_URL || 'http://127.0.0.1:18081').replace(/\/$/, '');
const AI_BASE = (__ENV.QA_AI_BASE_URL || 'http://127.0.0.1:18001').replace(/\/$/, '');
const DEMO_PASSWORD = __ENV.QA_DEMO_PASSWORD || 'LexVault@2026';
const SUMMARY_OUT = __ENV.K6_SUMMARY_OUT || 'tests_qa/perf/results/k6_core_read_slo_summary.json';

const javaCasesRlsMs = new Trend('java_cases_rls_ms', true);
const javaClientsTrgmMs = new Trend('java_clients_trgm_ms', true);
const javaKpiMvMs = new Trend('java_kpi_mv_ms', true);
const aiRagSearchMs = new Trend('ai_rag_search_ms', true);

export const options = {
  scenarios: {
    warmup: {
      executor: 'constant-vus',
      vus: 4,
      duration: '5s',
      exec: 'coreReadMix',
      tags: { phase: 'warmup' },
    },
    steady_slo: {
      executor: 'ramping-vus',
      startTime: '5s',
      startVUs: 5,
      stages: [
        { duration: '5s', target: 15 },
        { duration: '15s', target: 15 },
        { duration: '5s', target: 0 },
      ],
      exec: 'coreReadMix',
      tags: { phase: 'steady' },
    },
  },
  thresholds: {
    'http_req_failed{phase:steady}': ['rate<0.01'],
    'http_req_duration{phase:steady}': ['p(95)<250'],
    'java_cases_rls_ms{phase:steady}': ['p(95)<150'],
    'java_clients_trgm_ms{phase:steady}': ['p(95)<150'],
    'java_kpi_mv_ms{phase:steady}': ['p(95)<150'],
    'ai_rag_search_ms{phase:steady}': ['p(95)<300'],
    'checks{phase:steady}': ['rate==1'],
  },
};

function loginAs(email) {
  const res = http.post(
    `${JAVA_BASE}/api/v1/auth/login`,
    JSON.stringify({ email, password: DEMO_PASSWORD }),
    { headers: { 'Content-Type': 'application/json' }, tags: { phase: 'setup' } }
  );
  if (res.status !== 200) {
    throw new Error(`Staging login failed for ${email}: HTTP ${res.status} ${res.body}`);
  }
  return res.json('data.accessToken');
}

export function setup() {
  const healthRes = http.get(`${AI_BASE}/api/v1/ai/health`, { tags: { phase: 'setup' } });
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

  return {
    partnerToken: loginAs('zhangwei@starlaw.cn'),
    associateToken: loginAs('limin@starlaw.cn'),
    pgDb,
    redisDb,
  };
}

export function coreReadMix(data) {
  const isPartner = __VU % 2 === 1;
  const token = isPartner ? data.partnerToken : data.associateToken;
  const headers = {
    Authorization: `Bearer ${token}`,
    'Content-Type': 'application/json',
  };

  // 1. FORCE RLS 案件列表
  const rCases = http.get(`${JAVA_BASE}/api/v1/cases`, { headers });
  javaCasesRlsMs.add(rCases.timings.duration);
  check(rCases, {
    'cases 200': (r) => r.status === 200 && r.json('success') === true,
    'cases RLS isolation': (r) => {
      const list = r.json('data') || [];
      if (isPartner) return list.length >= 2;
      return list.every((c) => c.caseId !== '44444444-4444-4444-4444-444444444402');
    },
  });

  // 2. pg_trgm 客户模糊搜索
  const rClients = http.get(`${JAVA_BASE}/api/v1/clients?q=${encodeURIComponent('星河')}&limit=20`, { headers });
  javaClientsTrgmMs.add(rClients.timings.duration);
  check(rClients, {
    'clients trgm 200': (r) => r.status === 200 && (r.json('data') || []).length >= 1,
  });

  // 3. 无锁物化视图 KPI 汇总
  const rKpi = http.get(`${JAVA_BASE}/api/v1/finance/kpi-summary`, { headers });
  javaKpiMvMs.add(rKpi.timings.duration);
  check(rKpi, {
    'kpi mv 200': (r) => r.status === 200 && r.json('success') === true,
  });

  // 4. PostgreSQL 单 SQL 时态混合法律检索（HNSW + GIN + GiST + RRF + Rerank）
  const rRag = http.post(
    `${AI_BASE}/api/v1/ai/rag/search`,
    JSON.stringify({
      query: '有限责任公司注册资本认缴出资期限',
      as_of_date: isPartner ? '2025-05-01' : '2023-05-01',
      top_k: 5,
      include_statutes: true,
      rerank: true,
    }),
    { headers }
  );
  aiRagSearchMs.add(rRag.timings.duration);
  check(rRag, {
    'rag search 200': (r) => r.status === 200 && (r.json('data.hits') || []).length >= 1,
  });

  sleep(0.15);
}

function metricVal(metrics, name, stat) {
  const m = metrics[name];
  if (!m || !m.values || m.values[stat] === undefined) return null;
  return Number(m.values[stat].toFixed(2));
}

export function handleSummary(data) {
  const m = data.metrics || {};
  const steadyDur = m['http_req_duration{phase:steady}'] || m.http_req_duration;
  const steadyFail = m['http_req_failed{phase:steady}'] || m.http_req_failed;
  const steadyChecks = m['checks{phase:steady}'] || m.checks;

  const summary = {
    script: 'k6_core_read_slo.js',
    generated_at: new Date().toISOString(),
    environment_note: '本机 WSL2 Staging 单机环回压测（lexvault_staging + Redis DB 1，零触碰主栈）',
    profile: {
      warmup: '4 VUs × 5s',
      steady_load: 'Ramp 5 -> 15 VUs × 25s (total 30s)',
      peak_vus: 15,
      duration_sec: 30,
    },
    totals: {
      http_reqs: m.http_reqs ? m.http_reqs.values.count : 0,
      rps: metricVal(m, 'http_reqs', 'rate'),
      steady_error_rate: steadyFail ? Number(steadyFail.values.rate.toFixed(5)) : 0,
      steady_check_pass_rate: steadyChecks ? Number(steadyChecks.values.rate.toFixed(4)) : 0,
    },
    latency_ms: {
      overall_steady_avg: steadyDur ? Number(steadyDur.values.avg.toFixed(2)) : null,
      overall_steady_p95: steadyDur ? Number(steadyDur.values['p(95)'].toFixed(2)) : null,
      java_cases_rls_p95: metricVal(m, 'java_cases_rls_ms{phase:steady}', 'p(95)'),
      java_clients_trgm_p95: metricVal(m, 'java_clients_trgm_ms{phase:steady}', 'p(95)'),
      java_kpi_mv_p95: metricVal(m, 'java_kpi_mv_ms{phase:steady}', 'p(95)'),
      ai_rag_search_p95: metricVal(m, 'ai_rag_search_ms{phase:steady}', 'p(95)'),
    },
    thresholds_passed: Object.values(m).every(
      (metric) =>
        !metric.thresholds ||
        Object.values(metric.thresholds).every((t) => t.ok === true)
    ),
  };

  return {
    [SUMMARY_OUT]: JSON.stringify(summary, null, 2),
    stdout:
      `\n=== k6 Core Read SLO Summary (Staging Loopback, Peak 15 VUs / 30s) ===\n` +
      `Reqs=${summary.totals.http_reqs} (${summary.totals.rps} req/s) | ErrorRate=${summary.totals.steady_error_rate} | ` +
      `Overall P95=${summary.latency_ms.overall_steady_p95}ms\n` +
      `Cases RLS P95=${summary.latency_ms.java_cases_rls_p95}ms | Clients Trgm P95=${summary.latency_ms.java_clients_trgm_p95}ms | ` +
      `KPI MV P95=${summary.latency_ms.java_kpi_mv_p95}ms | AI RAG P95=${summary.latency_ms.ai_rag_search_p95}ms\n` +
      `Gate=${summary.thresholds_passed ? 'PASS' : 'FAIL'} -> ${SUMMARY_OUT}\n`,
  };
}
