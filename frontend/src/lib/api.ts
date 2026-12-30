import { decodeEngineTraceHeader, pushEngineTrace } from '@/lib/xray';
import type {
  AgentReviewResponse,
  AgentSessionListItem,
  AiHealthResponse,
  AllocatePaymentResponse,
  ApiResponse,
  AuditTraceLogRow,
  AuthenticatedLawyer,
  BillingAgreementResponse,
  CaseIntakeResponse,
  CaseMemberResponse,
  CaseSummary,
  CitationItem,
  ClientResponse,
  ConcurrencyReport,
  ConcurrentDemoResponse,
  ConflictCheckRecord,
  DemoAccountSummary,
  DocumentChunkView,
  DocumentSummary,
  DocumentUploadResponse,
  EngineTracePayload,
  EntityRelationResponse,
  IngestPollResult,
  InvoiceResponse,
  KpiDashboardResponse,
  MilestoneResponse,
  OutboxEventRow,
  OutboxRelaySummary,
  PaymentLedgerRow,
  ProposalApprovalResult,
  ProposalView,
  QaGateSummary,
  RagChatResponse,
  RagEvalReport,
  ReversePaymentResponse,
  RlsProbeResponse,
  RlsSecurityReport,
  ScaleIndexReport,
  ScaleSeedSummary,
  TimeEntryResponse,
  TokenResponse,
} from '@/types/api';

const TOKEN_STORAGE_KEY = 'lexvault_jwt_token';

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = 'API_ERROR') {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setAuthToken(token: string | null) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean; silentTrace?: boolean } = {},
): Promise<T> {
  const { skipAuth, silentTrace, headers: rawHeaders, ...rest } = options;
  const headers = new Headers(rawHeaders);

  if (!skipAuth) {
    const token = getAuthToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }
  if (rest.body && !(rest.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const method = (rest.method || 'GET').toUpperCase();
  const res = await fetch(path, { ...rest, headers });

  if (!silentTrace) {
    const traceHeader = res.headers.get('X-Engine-Trace') || res.headers.get('x-engine-trace');
    const decoded = decodeEngineTraceHeader(traceHeader);
    if (decoded) {
      pushEngineTrace({
        method,
        path,
        status: res.status,
        transport: 'REST',
        trace: decoded,
      });
    }
  }

  const contentType = res.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    const text = await res.text();
    if (!res.ok) {
      throw new ApiError(text || `HTTP ${res.status}`, res.status);
    }
    return text as unknown as T;
  }

  const json = (await res.json()) as ApiResponse<T> & { detail?: { code?: string; message?: string } | string };

  if (!res.ok || json.success === false) {
    const detailMsg =
      typeof json.detail === 'object' && json.detail
        ? json.detail.message
        : typeof json.detail === 'string'
          ? json.detail
          : undefined;
    const detailCode = typeof json.detail === 'object' && json.detail ? json.detail.code : undefined;
    throw new ApiError(
      json.message || detailMsg || `请求失败 (HTTP ${res.status})`,
      res.status,
      json.code || detailCode || `HTTP_${res.status}`,
    );
  }

  return json.data;
}

// ---------------------------------------------------------------------------
// 时态法律 RAG 流式 SSE 客户端（接口路径：/api/v1/ai/rag/chat/stream）
// ---------------------------------------------------------------------------
export interface StreamRagParams {
  query: string;
  case_id?: string | null;
  as_of_date: string;
  top_k?: number;
  include_statutes?: boolean;
  use_cache?: boolean;
}

export interface StreamRagDonePayload {
  answer: string;
  verified_citation_labels: string[];
  stripped_hallucinated_labels: string[];
  cache_hit: boolean;
  cache_mode: string;
  llm_provider?: string;
  token_in: number;
  token_out: number;
  latency_ms: number;
  rls_blocked_notice?: string | null;
}

export interface StreamRagCallbacks {
  onCitations?: (payload: {
    citations: CitationItem[];
    cache_hit: boolean;
    cache_mode: string;
    rls_blocked_notice?: string | null;
  }) => void;
  onDelta?: (delta: string) => void;
  onDone?: (payload: StreamRagDonePayload) => void;
  onTrace?: (trace: EngineTracePayload) => void;
}

export async function streamRagChat(
  params: StreamRagParams,
  callbacks: StreamRagCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const path = '/api/v1/ai/rag/chat/stream';
  const res = await fetch(path, {
    method: 'POST',
    headers,
    body: JSON.stringify(params),
    signal,
  });

  if (!res.ok || !res.body) {
    const errText = await res.text().catch(() => '');
    throw new ApiError(errText || `SSE 连接失败 (HTTP ${res.status})`, res.status);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  const dispatchBlock = (block: string) => {
    const lines = block.split(/\r?\n/);
    let eventName = 'message';
    const dataLines: string[] = [];
    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;
    const rawData = dataLines.join('\n');
    try {
      const parsed = JSON.parse(rawData);
      if (eventName === 'citations') {
        callbacks.onCitations?.(parsed);
      } else if (eventName === 'delta') {
        callbacks.onDelta?.(parsed.content ?? '');
      } else if (eventName === 'done') {
        callbacks.onDone?.(parsed);
      } else if (eventName === 'trace') {
        pushEngineTrace({
          method: 'POST',
          path,
          status: 200,
          transport: 'SSE',
          trace: parsed as EngineTracePayload,
        });
        callbacks.onTrace?.(parsed as EngineTracePayload);
      }
    } catch {
      // 忽略末尾格式不完整的 SSE 心跳分片
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let sepIdx: number;
    while ((sepIdx = buffer.indexOf('\n\n')) !== -1) {
      const block = buffer.slice(0, sepIdx).trim();
      buffer = buffer.slice(sepIdx + 2);
      if (block) dispatchBlock(block);
    }
  }
  if (buffer.trim()) {
    dispatchBlock(buffer.trim());
  }
}

// ---------------------------------------------------------------------------
// 领域 API 统一门面（与 Java 8080 核心服务及 Python 8000 AI 服务契约 100% 对齐）
// ---------------------------------------------------------------------------
export const api = {
  // 身份认证与演示沙箱
  login: (email: string, password: string) =>
    request<TokenResponse>('/api/v1/auth/login', {
      method: 'POST',
      skipAuth: true,
      body: JSON.stringify({ email, password }),
    }),
  listDemoAccounts: () =>
    request<DemoAccountSummary[]>('/api/v1/auth/demo-accounts', {
      skipAuth: true,
    }),
  demoSwitch: (payload: { lawyerId?: string; email?: string }) =>
    request<TokenResponse>('/api/v1/auth/demo-switch', {
      method: 'POST',
      skipAuth: true,
      body: JSON.stringify(payload),
    }),
  resetDemoSandbox: () =>
    request<{ resetExecuted: boolean; detailJson: string }>('/api/v1/auth/demo-reset', {
      method: 'POST',
      skipAuth: true,
    }),
  me: () => request<AuthenticatedLawyer>('/api/v1/auth/me'),

  // 客户主体与股权关联图谱
  listClients: (q?: string, limit = 50) => {
    const qs = new URLSearchParams({ limit: String(limit) });
    if (q && q.trim()) qs.set('q', q.trim());
    return request<ClientResponse[]>(`/api/v1/clients?${qs.toString()}`);
  },
  createClient: (body: {
    entityType: 'COMPANY' | 'INDIVIDUAL';
    legalName: string;
    creditCode?: string;
    industry?: string;
    isActiveClient?: boolean;
  }) =>
    request<ClientResponse>('/api/v1/clients', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  listRelations: () => request<EntityRelationResponse[]>('/api/v1/clients/relations'),
  createRelation: (body: {
    fromEntityId: string;
    toEntityId: string;
    relationType: string;
    equityRatio?: number | null;
  }) =>
    request<EntityRelationResponse>('/api/v1/clients/relations', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  deleteRelation: (relationId: string) =>
    request<null>(`/api/v1/clients/relations/${relationId}`, { method: 'DELETE' }),

  // 利益冲突核查与并发立项
  intakeCase: (body: {
    caseNo: string;
    title: string;
    caseType: string;
    clientEntityId: string;
    opponentEntityId: string;
    isConfidential: boolean;
  }) =>
    request<CaseIntakeResponse>('/api/v1/conflicts/intake', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  listConflictChecks: (limit = 30) =>
    request<ConflictCheckRecord[]>(`/api/v1/conflicts/checks?limit=${limit}`),
  runConcurrentDemo: (body: {
    entityAId: string;
    entityBId: string;
    titlePrefix?: string;
    caseType?: string;
    secondLawyerId?: string;
  }) =>
    request<ConcurrentDemoResponse>('/api/v1/conflicts/concurrent-demo', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // 案件管理、保密墙成员与诉讼日程节点
  listCases: () => request<CaseSummary[]>('/api/v1/cases'),
  getCase: (caseId: string) => request<CaseSummary>(`/api/v1/cases/${caseId}`),
  updateCaseStatus: (caseId: string, status: string) =>
    request<CaseSummary>(`/api/v1/cases/${caseId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  listCaseMembers: (caseId: string) =>
    request<CaseMemberResponse[]>(`/api/v1/cases/${caseId}/members`),
  grantCaseMember: (
    caseId: string,
    body: { lawyerId: string; memberRole: string; canViewFinance: boolean },
  ) =>
    request<CaseMemberResponse[]>(`/api/v1/cases/${caseId}/members`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  revokeCaseMember: (caseId: string, lawyerId: string) =>
    request<null>(`/api/v1/cases/${caseId}/members/${lawyerId}`, { method: 'DELETE' }),
  listMilestones: (caseId: string) =>
    request<MilestoneResponse[]>(`/api/v1/cases/${caseId}/milestones`),
  createMilestone: (
    caseId: string,
    body: { stageName: string; title: string; dueDate: string; priority: string },
  ) =>
    request<MilestoneResponse>(`/api/v1/cases/${caseId}/milestones`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  updateMilestoneStatus: (caseId: string, milestoneId: string, status: string) =>
    request<MilestoneResponse>(`/api/v1/cases/${caseId}/milestones/${milestoneId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),

  // 案件文书管理与 Transactional Outbox 事件
  listDocuments: (caseId: string) =>
    request<DocumentSummary[]>(`/api/v1/cases/${caseId}/documents`),
  listDocumentChunks: (caseId: string, docId: string) =>
    request<DocumentChunkView[]>(`/api/v1/cases/${caseId}/documents/${docId}/chunks`),
  uploadDocument: (
    caseId: string,
    params: { file: File; docCategory: string; title?: string; docId?: string },
  ) => {
    const form = new FormData();
    form.append('file', params.file);
    const qs = new URLSearchParams({ docCategory: params.docCategory });
    if (params.title) qs.set('title', params.title);
    if (params.docId) qs.set('docId', params.docId);
    return request<DocumentUploadResponse>(
      `/api/v1/cases/${caseId}/documents/upload?${qs.toString()}`,
      { method: 'POST', body: form },
    );
  },
  listOutboxEvents: (limit = 20) =>
    request<OutboxEventRow[]>(`/api/v1/outbox/events?limit=${limit}`),
  relayOutboxNow: () =>
    request<OutboxRelaySummary>('/api/v1/outbox/relay-now', { method: 'POST' }),

  // 工时、合同计费、红冲账务与经营 KPI
  listTimeEntries: (caseId?: string) =>
    request<TimeEntryResponse[]>(
      `/api/v1/finance/time-entries${caseId ? `?caseId=${caseId}` : ''}`,
    ),
  createTimeEntry: (body: {
    caseId: string;
    workDate: string;
    billableHours: number;
    description: string;
  }) =>
    request<TimeEntryResponse>('/api/v1/finance/time-entries', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  approveTimeEntry: (entryId: string) =>
    request<TimeEntryResponse>(`/api/v1/finance/time-entries/${entryId}/approve`, {
      method: 'POST',
    }),
  listAgreements: (caseId?: string) =>
    request<BillingAgreementResponse[]>(
      `/api/v1/finance/agreements${caseId ? `?caseId=${caseId}` : ''}`,
    ),
  createAgreement: (body: {
    caseId: string;
    billingMode: string;
    contractAmount: number;
    signedAt?: string;
  }) =>
    request<BillingAgreementResponse>('/api/v1/finance/agreements', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  listInvoices: (caseId?: string) =>
    request<InvoiceResponse[]>(`/api/v1/finance/invoices${caseId ? `?caseId=${caseId}` : ''}`),
  createInvoice: (body: {
    caseId: string;
    agreementId?: string | null;
    invoiceNo: string;
    totalAmount: number;
    dueDate: string;
    timeEntryIds?: string[];
  }) =>
    request<InvoiceResponse>('/api/v1/finance/invoices', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  listLedger: (caseId?: string) =>
    request<PaymentLedgerRow[]>(`/api/v1/finance/ledger${caseId ? `?caseId=${caseId}` : ''}`),
  allocatePayment: (body: {
    invoiceId: string;
    amount: number;
    idempotencyKey: string;
    remark?: string;
  }) =>
    request<AllocatePaymentResponse>('/api/v1/finance/payments/allocate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  reversePayment: (ledgerId: string, body: { idempotencyKey: string; reason: string }) =>
    request<ReversePaymentResponse>(`/api/v1/finance/payments/${ledgerId}/reverse`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  getKpiSummary: () => request<KpiDashboardResponse>('/api/v1/finance/kpi-summary'),

  // HITL 人工审批提案队列（Java 核心写边界）
  listProposals: (caseId?: string, status?: string) => {
    const qs = new URLSearchParams();
    if (caseId) qs.set('caseId', caseId);
    if (status) qs.set('status', status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<ProposalView[]>(`/api/v1/proposals${suffix}`);
  },
  approveProposal: (proposalId: string, comment?: string) =>
    request<ProposalApprovalResult>(`/api/v1/proposals/${proposalId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ comment }),
    }),
  rejectProposal: (proposalId: string, comment?: string) =>
    request<ProposalApprovalResult>(`/api/v1/proposals/${proposalId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ comment }),
    }),

  // FORCE RLS 保密墙红蓝攻防实验室与审计流水
  runRlsProbe: (body: { mode: 'MISSING_WHERE_FULL_SCAN' | 'DIRECT_CASE_ID_ATTACK'; targetCaseId?: string }) =>
    request<RlsProbeResponse>('/api/v1/security/rls-probe', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  listAuditLogs: (category?: string, limit = 40) => {
    const qs = new URLSearchParams({ limit: String(limit) });
    if (category && category !== 'ALL') qs.set('category', category);
    return request<AuditTraceLogRow[]>(`/api/v1/security/audit-logs?${qs.toString()}`);
  },

  // Python AI 审理与压测报告服务（端口 8000）
  aiHealth: () => request<AiHealthResponse>('/api/v1/ai/health', { skipAuth: true }),
  aiPollIngestOnce: () =>
    request<IngestPollResult>('/api/v1/ai/ingest/poll-once', { method: 'POST' }),
  aiRagChatSync: (body: StreamRagParams) =>
    request<RagChatResponse>('/api/v1/ai/rag/chat', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  aiClearCache: () =>
    request<{ deleted_keys: number }>('/api/v1/ai/rag/cache', { method: 'DELETE' }),
  aiRunCaseReview: (body: {
    case_id: string;
    task_type: 'FULL_REVIEW' | 'CONTRACT_RISK' | 'DEADLINE_EXTRACT' | 'TIME_ENTRY_DRAFT';
    as_of_date: string;
    instructions?: string;
    session_id?: string | null;
  }) =>
    request<AgentReviewResponse>('/api/v1/ai/agents/review', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  aiGetAgentSession: (sessionId: string) =>
    request<{
      session_id: string;
      checkpoints: Array<Record<string, unknown>>;
      proposals: Array<Record<string, unknown>>;
    }>(`/api/v1/ai/agents/sessions/${sessionId}`),
  aiListCaseSessions: (caseId: string) =>
    request<AgentSessionListItem[]>(`/api/v1/ai/agents/cases/${caseId}/sessions`),
  aiGetRagReport: () =>
    request<RagEvalReport>('/api/v1/ai/benchmarks/rag-report', { skipAuth: true }),
  aiGetScaleIndexReport: () =>
    request<ScaleIndexReport>('/api/v1/ai/benchmarks/scale-index-report', { skipAuth: true }),
  aiGetConcurrencyReport: () =>
    request<ConcurrencyReport>('/api/v1/ai/benchmarks/concurrency-report', { skipAuth: true }),
  aiGetRlsSecurityReport: () =>
    request<RlsSecurityReport>('/api/v1/ai/benchmarks/rls-security-report', { skipAuth: true }),
  aiGetScaleSummary: () =>
    request<ScaleSeedSummary>('/api/v1/ai/benchmarks/scale-summary', { skipAuth: true }),
  aiGetQaGateSummary: () =>
    request<QaGateSummary>('/api/v1/ai/benchmarks/qa-gate', { skipAuth: true }),
};
