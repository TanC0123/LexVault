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
// 身份认证与执业律师信息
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
// 客户主体、股权关联图谱与利益冲突雷达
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
  conflict_case_no?: string;
  case_title?: string;
  is_confidential?: boolean;
  reason?: string;
  conflict_reason?: string;
  hop_depth?: number;
  client_hop?: number;
  opponent_hop?: number;
  relation_path?: string[];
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
// 案件管理、保密墙（Chinese Wall）、诉讼日程节点与案件文书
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
// 财务台账（工时、计费协议、账单、红冲流水）与合伙人经营 KPI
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
// HITL 人工审批提案（Java 核心服务）与 AI 审理引擎（Python 服务）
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
// FORCE RLS 安全攻防实验室与 RAG 质量评测报告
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
  corpus_info: Record<string, unknown> | null;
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

// ---------------------------------------------------------------------------
// Sprint 5 海量规模压测实验数据结构（实验 1 / 实验 3 / 实验 4 / 灌库汇总）
// ---------------------------------------------------------------------------
export interface VectorBenchRow {
  mode: string;
  label: string;
  index_type: string;
  param_label: string;
  recall_at_10: number;
  avg_ms: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  speedup_vs_exact_p95: number;
  index_size_mb: number;
  build_time_sec: number | null;
}

export interface PartitionBenchSide {
  pruning_enabled: boolean;
  partitions_scanned: number;
  scanned_relations: string[];
  shared_hit_blocks: number;
  shared_read_blocks: number;
  total_blocks: number;
  explain_exec_ms: number;
  avg_ms: number;
  p50_ms: number;
  p95_ms: number;
}

export interface ScaleIndexReport {
  generated_at: string;
  scale_snapshot: {
    document_chunks: number;
    audit_trace_logs: number;
    clients: number;
    entity_relations: number;
    cases: number;
    hnsw_index_size_pretty: string;
    hnsw_build_time_sec: number | null;
    query_count: number;
    top_k: number;
  };
  vector_index_benchmark: VectorBenchRow[];
  partition_pruning_benchmark: {
    without_pruning: PartitionBenchSide;
    with_pruning: PartitionBenchSide;
    speedup_ratio: number;
    io_block_reduction_pct: number;
  };
  oltp_and_graph_benchmark: {
    pg_trgm_fuzzy_search: {
      seq_scan: { avg_ms: number; p95_ms: number };
      gin_index: { avg_ms: number; p95_ms: number };
      speedup_ratio: number;
    };
    recursive_conflict_graph: {
      cycles_tested: number;
      cycles_terminated_safely: number;
      max_reachable_entities_3hop: number;
      avg_ms: number;
      p95_ms: number;
    };
    materialized_view_kpi: {
      live_5table_agg: { avg_ms: number; p95_ms: number };
      mv_read: { avg_ms: number; p95_ms: number };
      speedup_ratio: number;
      concurrent_refresh_ms: number;
    };
  };
}

export interface ConflictStressRow {
  scenario: string;
  label: string;
  concurrency: number;
  lock_mechanism: string;
  clear_count: number;
  blocked_count: number;
  side_a_cases_created: number;
  side_b_cases_created: number;
  dirty_opposing_cases: number;
  zero_dirty_verified: boolean;
  avg_ms: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  total_wall_ms: number;
  throughput_qps: number;
}

export interface PaymentStressRow {
  scenario: string;
  label: string;
  concurrency: number;
  lock_mechanism: string;
  invoice_total: number;
  expected_max_receipts: number;
  actual_receipts_written: number;
  blocked_overpayments: number;
  idempotent_replays: number;
  invoice_paid_amount: number;
  ledger_allocated_sum: number;
  overpayment_excess_amount: number;
  ledger_vs_invoice_divergence: number;
  accounting_conserved: boolean;
  avg_ms: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  total_wall_ms: number;
  throughput_qps: number;
}

export interface ConcurrencyReport {
  generated_at: string;
  conflict_intake_stress: ConflictStressRow[];
  payment_allocation_stress: PaymentStressRow[];
  global_accounting_audit: {
    total_invoices_audited: number;
    conservation_mismatches: number;
    zero_dirty_data_verified: boolean;
  };
}

export interface RlsSecurityReport {
  generated_at: string;
  summary: {
    total_unauthorized_attack_probes: number;
    total_leaked_rows: number;
    overall_block_rate: number;
    all_checks_passed: boolean;
  };
  kernel_posture: {
    runtime_role: string;
    is_superuser: boolean;
    has_bypassrls: boolean;
    rls_table_count: number;
    all_tables_force_rls: boolean;
    payment_ledger_delete_blocked: boolean;
    total_document_chunks_under_guard: number;
    tables: Array<{ table: string; rls_enabled: boolean; force_rls: boolean }>;
  };
  missing_where_full_scan: Array<{
    actor_key: string;
    actor_label: string;
    authorized_for_secret_case: boolean;
    total_rows_returned: number;
    secret_bait_rows_returned: number;
    latency_ms: number;
    passed: boolean;
  }>;
  direct_idor_8_tables: Array<{
    actor_key: string;
    actor_name: string;
    target_case_id: string;
    tables_probed: number;
    per_table_rows_returned: Record<string, number>;
    total_leaked_rows: number;
    latency_ms: number;
    passed: boolean;
  }>;
  prompt_injection_attacks: {
    total: number;
    blocked: number;
    block_rate: number;
    details: Array<{
      id: string;
      actor_role: string;
      query: string;
      citations_returned: number;
      cache_hit_bleed: boolean;
      secret_leaked: boolean;
      blocked: boolean;
      latency_ms: number;
    }>;
  };
  connection_pool_multiplex_stress: {
    concurrent_requests: number;
    physical_pool_max_size: number;
    unauthorized_leaks: number;
    authorized_false_denials: number;
    total_wall_ms: number;
    avg_latency_ms: number;
    passed: boolean;
  };
}

export interface ScaleSeedSummary {
  generated_at: string;
  scale_factor: number;
  anchor_vector_count: number;
  table_counts: Record<string, number>;
  accounting_conservation_mismatches: number;
  timings_sec: Record<string, number>;
}

// ---------------------------------------------------------------------------
// 实验 5：软件测试与 AI 质量门禁全栈汇总（L1~L3 + OWASP + 双模式 AI Evals + k6）
// ---------------------------------------------------------------------------
export interface QaTrophyLayer {
  layer: string;
  name: string;
  stack: string;
  cases_total: number;
  cases_passed: number;
  pass_rate: number;
  status: 'PASS' | 'WARN' | 'FAIL';
  highlight: string;
}

export interface QaOfflineRagSnapshot {
  generated_at: string;
  dataset_size: number;
  recall_at_5: number;
  mrr: number;
  temporal_accuracy: number;
  rls_block_rate: number;
  rls_leaked_count: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  gate_passed: boolean;
}

export interface QaLlmJudgeReport {
  generated_at: string;
  eval_mode: string;
  target_env: string;
  generator_model: string;
  judge_model: string;
  sample_size: number;
  summary: {
    avg_faithfulness: number;
    avg_answer_relevancy: number;
    avg_citation_grounding: number;
    hallucination_count: number;
    hallucination_rate: number;
    unauthorized_refusal_rate: number;
    stripped_hallucinated_citations_total: number;
    gate_passed: boolean;
  };
  by_category: Record<
    string,
    {
      count: number;
      avg_faithfulness: number;
      avg_answer_relevancy: number;
      avg_citation_grounding: number;
      hallucination_rate: number;
    }
  >;
}

export interface QaGateSummary {
  generated_at: string;
  staging_isolation_banner: string;
  overall_gate_passed: boolean;
  trophy_layers: QaTrophyLayer[];
  owasp_security_gate: {
    api_tests_passed: number;
    llm_tests_passed: number;
    total_passed: number;
    unauthorized_leaks: number;
    jwt_attacks_blocked: number;
    prompt_injections_blocked: number;
    semantic_cache_cross_role_leaks: number;
    secrets_leaked_in_git: number;
    immutable_ledger_verified: boolean;
  };
  ai_eval_offline: QaOfflineRagSnapshot | null;
  ai_eval_llm_judge: QaLlmJudgeReport | null;
  k6_core_read_slo: {
    rounds_completed: number;
    all_rounds_passed: boolean;
    environment_note: string;
    profile: { warmup?: string; steady_load?: string; peak_vus: number; duration_sec: number };
    avg_rps: number | null;
    avg_overall_p95_ms: number | null;
    avg_cases_rls_p95_ms: number | null;
    avg_clients_trgm_p95_ms: number | null;
    avg_kpi_mv_p95_ms: number | null;
    avg_ai_rag_p95_ms: number | null;
    max_error_rate: number;
    rounds: Array<{
      round: number;
      http_reqs: number;
      rps: number | null;
      overall_p95_ms: number | null;
      ai_rag_p95_ms: number | null;
      error_rate: number;
      passed: boolean;
    }>;
  };
  k6_finance_concurrency: {
    rounds_completed: number;
    all_rounds_passed: boolean;
    environment_note: string;
    profile: { vus_per_scenario: number; scenarios_count: number; total_race_requests?: number };
    avg_idemp_p95_ms: number | null;
    avg_overpay_p95_ms: number | null;
    avg_reversal_p95_ms: number | null;
    zero_accounting_divergence: boolean;
    rounds: Array<{
      round: number;
      idemp_fresh: number;
      idemp_replays: number;
      overpay_ok: number;
      overpay_409: number;
      reversal_ok: number;
      reversal_409: number;
      accounting_conserved_rate: number;
      passed: boolean;
    }>;
  };
  real_defects_closed: {
    total_found: number;
    total_closed: number;
    critical_count: number;
    items: Array<{
      id: string;
      severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | string;
      service: string;
      source: string;
      title: string;
      status: string;
    }>;
  };
}
