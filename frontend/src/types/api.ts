export interface ApiResponse<T> {
  success: boolean;
  code: string;
  message: string;
  data: T;
  timestamp: string;
}

export interface EngineTraceRlsContext {
  firm_id?: string | null;
  lawyer_id?: string | null;
  role?: string | null;
  scope?: string | null;
}

export interface EngineTracePayload {
  service: 'core-java' | 'ai-python' | string;
  rls_context?: EngineTraceRlsContext;
  sql_or_proc?: string;
  index_path?: string;
  cache?: string;
  rows_returned?: number;
  latency_ms?: number;
  token_in?: number;
  token_out?: number;
  embedding_provider?: string;
  [key: string]: unknown;
}

export interface EngineTraceEntry {
  id: string;
  timestamp: string;
  method: string;
  path: string;
  status: number;
  transport: 'REST' | 'SSE';
  trace: EngineTracePayload;
}

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------
export interface AuthenticatedLawyer {
  lawyerId: string;
  firmId: string;
  barNo: string;
  fullName: string;
  email: string;
  role: string;
  department: string;
  hourlyRate: number;
}

export interface TokenResponse {
  accessToken: string;
  tokenType: string;
  expiresInSeconds: number;
  lawyer: AuthenticatedLawyer;
}

export interface DemoAccountSummary {
  lawyerId: string;
  firmId: string;
  fullName: string;
  email: string;
  role: string;
  department: string;
  hourlyRate: number;
}

// ---------------------------------------------------------------------------
// Clients & Conflict Radar
// ---------------------------------------------------------------------------
export interface ClientResponse {
  entityId: string;
  firmId: string;
  entityType: 'COMPANY' | 'INDIVIDUAL';
  legalName: string;
  normalizedName: string;
  creditCode: string | null;
  industry: string | null;
  isActiveClient: boolean;
  similarityScore: number | null;
  createdAt: string;
}

export interface EntityRelationResponse {
  relationId: string;
  firmId: string;
  fromEntityId: string;
  fromEntityName: string;
  toEntityId: string;
  toEntityName: string;
  relationType: 'PARENT_SUBSIDIARY' | 'ACTUAL_CONTROLLER' | 'AFFILIATE' | 'GUARANTOR' | 'SPOUSE';
  equityRatio: number | null;
  validFrom: string | null;
  validTo: string | null;
  createdAt: string;
}

export interface ConflictHitPath {
  existing_case_id?: string;
  existing_case_no?: string;
  existing_case_title?: string;
  is_confidential?: boolean;
  conflict_reason?: string;
  hop_depth?: number;
  client_hop?: number;
  opponent_hop?: number;
  path_names?: string[];
  path_ids?: string[];
  [key: string]: unknown;
}

export interface CaseIntakeResponse {
  checkId: string;
  resultStatus: 'CLEAR' | 'CONFLICT_BLOCKED' | 'WAIVED_BY_PARTNER';
  createdCaseId: string | null;
  conflictPaths: ConflictHitPath[] | Record<string, unknown> | null;
}

export interface ConflictCheckRecord {
  checkId: string;
  firmId: string;
  caseId: string | null;
  applicantLawyerId: string;
  applicantLawyerName: string;
  clientEntityId: string;
  clientEntityName: string;
  opponentEntityId: string;
  opponentEntityName: string;
  resultStatus: 'CLEAR' | 'CONFLICT_BLOCKED' | 'WAIVED_BY_PARTNER';
  hitPaths: ConflictHitPath[] | Record<string, unknown> | null;
  checkedAt: string;
}

export interface ConcurrentBranchOutcome {
  branchName: string;
  applicantLawyerId: string;
  clientEntityId: string;
  opponentEntityId: string;
  caseNo: string;
  resultStatus: 'CLEAR' | 'CONFLICT_BLOCKED';
  createdCaseId: string | null;
  conflictPaths: unknown;
  elapsedMs: number;
}

export interface ConcurrentDemoResponse {
  clearCount: number;
  blockedCount: number;
  advisoryLockVerified: boolean;
  outcomes: ConcurrentBranchOutcome[];
}

// ---------------------------------------------------------------------------
// Cases, Chinese Wall, Milestones & Documents
// ---------------------------------------------------------------------------
export interface CaseSummary {
  caseId: string;
  firmId: string;
  caseNo: string;
  title: string;
  caseType: string;
  clientEntityId: string;
  clientName: string;
  opponentEntityId: string;
  opponentName: string;
  leadLawyerId: string;
  leadLawyerName: string;
  isConfidential: boolean;
  status: 'DRAFT' | 'ACTIVE' | 'SUSPENDED' | 'CLOSED';
  openedAt: string;
  closedAt: string | null;
}

export interface CaseMemberResponse {
  caseId: string;
  lawyerId: string;
  lawyerName: string;
  lawyerEmail: string;
  lawyerRole: string;
  department: string;
  memberRole: 'LEAD' | 'CO_COUNSEL' | 'PARALEGAL' | 'OBSERVER';
  canViewFinance: boolean;
  grantedAt: string;
}

export interface MilestoneResponse {
  milestoneId: string;
  firmId: string;
  caseId: string;
  stageName: string;
  title: string;
  dueDate: string;
  priority: 'STATUTORY_REDLINE' | 'HIGH' | 'NORMAL';
  status: 'PENDING' | 'COMPLETED' | 'OVERDUE';
  sourceProposalId: string | null;
  completedAt: string | null;
  createdAt: string;
}

export interface DocumentSummary {
  docId: string;
  firmId: string;
  caseId: string;
  docCategory: string;
  title: string;
  currentVersionNo: number;
  latestVersionId: string;
  latestFileName: string;
  latestStorageUri: string;
  latestSha256Hash: string;
  latestIndexStatus: 'PENDING' | 'PARSING' | 'INDEXED' | 'FAILED';
  createdBy: string;
  createdAt: string;
}

export interface DocumentUploadResponse {
  docId: string;
  versionId: string;
  caseId: string;
  docCategory: string;
  title: string;
  versionNo: number;
  fileName: string;
  storageUri: string;
  sha256Hash: string;
  indexStatus: string;
  outboxEventId: string;
  invalidatedOldChunks: number;
}

export interface DocumentChunkView {
  chunkId: string;
  docId: string;
  versionId: string;
  pageNo: number;
  paraIndex: number;
  rawContent: string;
  metadata: Record<string, unknown> | null;
}

export interface OutboxEventRow {
  eventId: string;
  firmId: string;
  aggregateType: string;
  aggregateId: string;
  eventType: string;
  payloadJson: string;
  status: 'NEW' | 'SENT' | 'DONE' | 'DEAD';
  retryCount: number;
  createdAt: string;
  processedAt: string | null;
}

export interface OutboxRelaySummary {
  polledCount: number;
  sentCount: number;
  failedCount: number;
  streamKey: string;
}

// ---------------------------------------------------------------------------
// Finance & KPI
// ---------------------------------------------------------------------------
export interface TimeEntryResponse {
  entryId: string;
  firmId: string;
  caseId: string;
  lawyerId: string;
  lawyerName: string;
  workDate: string;
  billableHours: number;
  rateSnapshot: number;
  billableAmount: number;
  description: string;
  approvalStatus: 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'BILLED';
  sourceProposalId: string | null;
  createdAt: string;
}

export interface BillingAgreementResponse {
  agreementId: string;
  firmId: string;
  caseId: string;
  billingMode: 'HOURLY' | 'FIXED_STAGE' | 'CONTINGENCY';
  contractAmount: number;
  termsJson: string | null;
  signedAt: string | null;
  createdAt: string;
}

export interface InvoiceResponse {
  invoiceId: string;
  firmId: string;
  caseId: string;
  caseNo: string;
  caseTitle: string;
  agreementId: string | null;
  invoiceNo: string;
  totalAmount: number;
  paidAmount: number;
  remainingAmount: number;
  status: 'ISSUED' | 'PARTIAL_PAID' | 'PAID' | 'VOID';
  dueDate: string;
  issuedAt: string;
}

export interface AllocatePaymentResponse {
  ledgerId: string;
  invoiceStatus: string;
  newPaidAmount: number;
  wasIdempotent: boolean;
}

export interface ReversePaymentResponse {
  reversalLedgerId: string;
  invoiceId: string;
  invoiceStatus: string;
  newPaidAmount: number;
}

export interface PaymentLedgerRow {
  ledgerId: string;
  firmId: string;
  caseId: string;
  idempotencyKey: string;
  entryType: 'RECEIPT' | 'REVERSAL_RED_INK';
  amount: number;
  refLedgerId: string | null;
  invoiceId: string | null;
  invoiceNo: string | null;
  remark: string | null;
  operatorId: string;
  operatorName: string;
  receivedAt: string;
}

export interface KpiLawyerSummary {
  firmId: string;
  lawyerId: string;
  lawyerName: string;
  department: string;
  totalCases: number;
  totalContractAmount: number;
  totalInvoicedAmount: number;
  totalPaidAmount: number;
  collectionRatePct: number;
  totalBillableHours: number;
  totalBillableValue: number;
  totalAiCalls: number;
  aiCacheHits: number;
  aiTotalTokens: number;
}

export interface KpiDashboardResponse {
  dataSource: string;
  refreshCommandHint: string;
  realtimeTotals: {
    realtimeInvoicedAmount: number;
    realtimePaidAmount: number;
    activeInvoiceCount: number;
  };
  lawyerSummaries: KpiLawyerSummary[];
}

// ---------------------------------------------------------------------------
// HITL Proposals (Java) & AI Engine (Python)
// ---------------------------------------------------------------------------
export interface ProposalView {
  proposalId: string;
  firmId: string;
  caseId: string;
  sessionId: string;
  proposalType: 'ADD_MILESTONE' | 'DRAFT_TIME_ENTRY' | 'CONTRACT_RISK_FLAG';
  title: string;
  structuredPayload: Record<string, unknown>;
  citations: Array<Record<string, unknown>> | null;
  status: 'PENDING' | 'APPROVED' | 'REJECTED';
  reviewedBy: string | null;
  reviewedByName: string | null;
  reviewedAt: string | null;
  createdAt: string;
}

export interface ProposalApprovalResult {
  proposalId: string;
  proposalType: string;
  status: string;
  createdMilestoneId: string | null;
  createdTimeEntryId: string | null;
  actionSummary: string;
  reviewedAt: string;
}

export interface CitationItem {
  source_type: 'CASE_DOC' | 'STATUTE';
  source_id: string;
  citation_label: string;
  content: string;
  rrf_score: number;
  rerank_score: number;
  fts_rank: number | null;
  vec_rank: number | null;
  doc_id: string | null;
  version_id: string | null;
  page_no: number | null;
  para_index: number | null;
  law_name: string | null;
  version_tag: string | null;
  article_no: string | null;
}

export interface RagChatResponse {
  query: string;
  case_id: string | null;
  as_of_date: string;
  answer: string;
  citations: CitationItem[];
  verified_citation_labels: string[];
  stripped_hallucinated_labels: string[];
  cache_hit: boolean;
  cache_mode: string;
  llm_provider: string;
  embedding_provider: string;
  token_in: number;
  token_out: number;
  latency_ms: number;
  rls_blocked_notice: string | null;
}

export interface CheckpointView {
  checkpoint_id: string;
  session_id: string;
  case_id: string;
  lawyer_id: string;
  step_no: number;
  node_name: string;
  state_json: Record<string, unknown>;
  created_at: string;
}

export interface AgentProposalSummary {
  proposal_id: string;
  case_id: string;
  session_id: string;
  proposal_type: string;
  title: string;
  structured_payload: Record<string, unknown>;
  citations_json: Array<Record<string, unknown>>;
  status: string;
  created_at: string;
}

export interface AgentReviewResponse {
  session_id: string;
  case_id: string;
  task_type: string;
  as_of_date: string;
  summary: string;
  checkpoints: CheckpointView[];
  proposals: AgentProposalSummary[];
  llm_provider: string;
  latency_ms: number;
}

export interface AgentSessionListItem {
  session_id: string;
  case_id: string;
  steps_count: number;
  last_node?: string;
  latest_at?: string;
  created_at?: string;
  [key: string]: unknown;
}

export interface AiHealthResponse {
  service: string;
  status: string;
  postgres_user: string;
  redis_connected: boolean;
  embedding_provider: string;
  embedding_dim: number;
  llm_provider: string;
  outbox_stream: string;
  worker_stats: {
    processed: number;
    succeeded: number;
    failed: number;
  };
}

export interface IngestPollResult {
  processed: number;
  succeeded: number;
  failed: number;
  details: Array<Record<string, unknown>>;
}

// ---------------------------------------------------------------------------
// Security RLS Lab & Benchmarks
// ---------------------------------------------------------------------------
export interface RlsProbeResponse {
  mode: 'MISSING_WHERE_FULL_SCAN' | 'DIRECT_CASE_ID_ATTACK';
  actorLawyerId: string;
  actorName: string;
  actorRole: string;
  targetCaseId: string;
  executedSql: string;
  pgSessionContext: {
    firmId: string | null;
    lawyerId: string | null;
    role: string | null;
  };
  rowsReturned: number;
  confidentialBaitLeaked: boolean;
  rlsBlockedTarget: boolean;
  sampleRows: Array<{
    chunkId: string;
    caseId: string;
    pageNo: number;
    paraIndex: number;
    rawContent: string;
  }>;
}

export interface AuditTraceLogRow {
  log_id: string;
  created_at: string;
  firm_id: string;
  lawyer_id: string | null;
  event_category: string;
  sql_or_action: string;
  latency_ms: number | null;
  cache_hit: boolean;
  detail_json: string | null;
}

export interface RagStrategyMetrics {
  recall_at_5: number;
  mrr: number;
  temporal_accuracy: number;
  rls_block_rate: number;
  rls_leaked_count: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  by_category: Record<
    string,
    {
      total: number;
      recall_at_5?: number;
      mrr?: number;
      temporal_accuracy?: number;
      rls_block_rate?: number;
    }
  >;
}

export interface RagEvalReport {
  generated_at: string;
  dataset_path: string;
  dataset_size: number;
  category_counts: Record<string, number>;
  embedding_provider: string;
  corpus_info: Record<string, unknown>;
  strategies: Record<string, RagStrategyMetrics>;
  semantic_cache_benchmark: {
    sample_pairs: number;
    cold_miss_avg_ms: number;
    exact_hit_avg_ms: number;
    semantic_hit_avg_ms: number;
    semantic_hit_count: number;
    cold_tokens_total: number;
    cached_tokens_total: number;
    token_reduction_pct: number;
  };
}
