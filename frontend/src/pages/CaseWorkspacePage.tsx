import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  FileText,
  FileUp,
  History,
  Lock,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  Users,
  X,
  Zap,
} from 'lucide-react';
import { api, ApiError, streamRagChat } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  CardTitle,
  Input,
  Modal,
  Select,
  Textarea,
} from '@/components/ui/primitives';
import {
  caseTypeLabel,
  cn,
  docCategoryLabel,
  formatDate,
  formatDateTime,
  roleLabel,
  shortId,
} from '@/lib/utils';
import type {
  AgentReviewResponse,
  AgentSessionListItem,
  CaseMemberResponse,
  CaseSummary,
  CheckpointView,
  CitationItem,
  DocumentChunkView,
  DocumentSummary,
  MilestoneResponse,
  ProposalView,
} from '@/types/api';

interface CaseWorkspacePageProps {
  initialCaseId?: string | null;
}

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  asOfDate?: string;
  citations?: CitationItem[];
  verifiedLabels?: string[];
  strippedLabels?: string[];
  cacheHit?: boolean;
  cacheMode?: string;
  latencyMs?: number;
  tokenIn?: number;
  tokenOut?: number;
  rlsBlockedNotice?: string | null;
  streaming?: boolean;
}

const QUICK_PROMPTS = [
  {
    label: '违约金条款 + 民法典核查',
    query: '请结合本案合同违约金条款（45%）与《民法典》相关法条，分析是否过高及可否请求调减。',
  },
  {
    label: '新旧《公司法》认缴期限对比',
    query: '有限责任公司股东认缴注册资本的法定期限要求是什么？请引用适用基准日有效法条。',
  },
  {
    label: '民事一审判决上诉法定期限',
    query: '如果不服第一审判决或裁定，法定上诉期限分别是多少日？',
  },
];

export function CaseWorkspacePage({ initialCaseId }: CaseWorkspacePageProps) {
  const { demoAccounts, sessionEpoch } = useAuth();

  // Cases & selection
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>(initialCaseId || '');
  const [loadingCaseData, setLoadingCaseData] = useState(false);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Left Column: Documents & structured chunks
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>('');
  const [chunks, setChunks] = useState<DocumentChunkView[]>([]);
  const [highlightAnchor, setHighlightAnchor] = useState<{ anchor: string; nonce: number } | null>(
    null,
  );
  const pendingScrollAnchorRef = useRef<string | null>(null);

  // Center Column: Temporal RAG SSE Chat
  const [asOfDate, setAsOfDate] = useState<string>('2025-05-01');
  const [includeStatutes, setIncludeStatutes] = useState<boolean>(true);
  const [useCache, setUseCache] = useState<boolean>(true);
  const [chatInput, setChatInput] = useState<string>('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = useState<boolean>(false);
  const [expandedStatuteId, setExpandedStatuteId] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  // Right Column: HITL Agent, Proposals, Milestones
  const [rightTab, setRightTab] = useState<'agent' | 'milestones'>('agent');
  const [agentTaskType, setAgentTaskType] = useState<
    'FULL_REVIEW' | 'CONTRACT_RISK' | 'DEADLINE_EXTRACT' | 'TIME_ENTRY_DRAFT'
  >('FULL_REVIEW');
  const [runningAgent, setRunningAgent] = useState(false);
  const [agentRun, setAgentRun] = useState<AgentReviewResponse | null>(null);
  const [sessions, setSessions] = useState<AgentSessionListItem[]>([]);
  const [recoveredCheckpoints, setRecoveredCheckpoints] = useState<CheckpointView[]>([]);
  const [proposals, setProposals] = useState<ProposalView[]>([]);
  const [milestones, setMilestones] = useState<MilestoneResponse[]>([]);
  const [processingProposalId, setProcessingProposalId] = useState<string | null>(null);

  // Upload Document Modal
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadCategory, setUploadCategory] = useState('CONTRACT');
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadUpgradeDocId, setUploadUpgradeDocId] = useState('');
  const [uploadingDoc, setUploadingDoc] = useState(false);
  const [ingestStatusText, setIngestStatusText] = useState<string | null>(null);

  // Chinese Wall Members Modal
  const [membersModalOpen, setMembersModalOpen] = useState(false);
  const [members, setMembers] = useState<CaseMemberResponse[]>([]);
  const [grantLawyerId, setGrantLawyerId] = useState('');
  const [grantRole, setGrantRole] = useState('CO_COUNSEL');
  const [grantFinance, setGrantFinance] = useState(false);

  // New Milestone Modal
  const [milestoneModalOpen, setMilestoneModalOpen] = useState(false);
  const [msStage, setMsStage] = useState('一审举证阶段');
  const [msTitle, setMsTitle] = useState('');
  const [msDueDate, setMsDueDate] = useState('2026-12-25');
  const [msPriority, setMsPriority] = useState<'STATUTORY_REDLINE' | 'HIGH' | 'NORMAL'>('HIGH');

  // Sync external initialCaseId if navigated from Module 1
  useEffect(() => {
    if (initialCaseId) {
      setSelectedCaseId(initialCaseId);
    }
  }, [initialCaseId]);

  // Load RLS-visible cases whenever session changes
  const loadCases = useCallback(async () => {
    try {
      const list = await api.listCases();
      setCases(list);
      setSelectedCaseId((prev) => {
        if (prev && list.some((c) => c.caseId === prev)) return prev;
        const golden = list.find((c) => c.caseId === '44444444-4444-4444-4444-444444444401');
        return golden?.caseId || list[0]?.caseId || '';
      });
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载可见案件列表失败',
      });
    }
  }, []);

  useEffect(() => {
    loadCases();
  }, [loadCases, sessionEpoch]);

  // Load documents, proposals, milestones, sessions for selected case
  const loadCaseArtifacts = useCallback(async (caseId: string) => {
    if (!caseId) {
      setDocuments([]);
      setChunks([]);
      setProposals([]);
      setMilestones([]);
      setSessions([]);
      return;
    }
    setLoadingCaseData(true);
    try {
      const [docs, props, mss, sess] = await Promise.all([
        api.listDocuments(caseId),
        api.listProposals(caseId),
        api.listMilestones(caseId),
        api.aiListCaseSessions(caseId).catch(() => []),
      ]);
      setDocuments(docs);
      setProposals(props);
      setMilestones(mss);
      setSessions(sess);
      setSelectedDocId((prev) => {
        if (prev && docs.some((d) => d.docId === prev)) return prev;
        return docs[0]?.docId || '';
      });
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载案件卷宗与协作数据失败',
      });
    } finally {
      setLoadingCaseData(false);
    }
  }, []);

  useEffect(() => {
    setMessages([]);
    setAgentRun(null);
    setRecoveredCheckpoints([]);
    if (selectedCaseId) {
      loadCaseArtifacts(selectedCaseId);
    }
  }, [selectedCaseId, loadCaseArtifacts, sessionEpoch]);

  // Scroll & highlight helper
  const triggerHighlightAnchor = useCallback((anchor: string) => {
    const el = document.querySelector(`[data-chunk-anchor="${anchor}"]`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      setHighlightAnchor({ anchor, nonce: Date.now() });
      return true;
    }
    return false;
  }, []);

  // Load chunks when selectedDocId changes
  const loadChunks = useCallback(
    async (caseId: string, docId: string) => {
      if (!caseId || !docId) {
        setChunks([]);
        return;
      }
      try {
        const list = await api.listDocumentChunks(caseId, docId);
        setChunks(list);
      } catch (err) {
        setNotice({
          type: 'err',
          text: err instanceof ApiError ? err.message : '加载结构化文书段落失败',
        });
      }
    },
    [],
  );

  useEffect(() => {
    if (selectedCaseId && selectedDocId) {
      loadChunks(selectedCaseId, selectedDocId);
    } else {
      setChunks([]);
    }
  }, [selectedCaseId, selectedDocId, loadChunks]);

  // Execute pending scroll after doc switch finishes rendering chunks
  useEffect(() => {
    if (pendingScrollAnchorRef.current && chunks.length > 0) {
      const target = pendingScrollAnchorRef.current;
      pendingScrollAnchorRef.current = null;
      requestAnimationFrame(() => {
        triggerHighlightAnchor(target);
      });
    }
  }, [chunks, triggerHighlightAnchor]);

  const handleCitationClick = (cit: CitationItem) => {
    if (cit.source_type === 'CASE_DOC' && cit.page_no != null && cit.para_index != null) {
      const anchor = `P${cit.page_no}-S${cit.para_index}`;
      if (cit.doc_id && cit.doc_id !== selectedDocId) {
        pendingScrollAnchorRef.current = anchor;
        setSelectedDocId(cit.doc_id);
      } else {
        triggerHighlightAnchor(anchor);
      }
    } else if (cit.source_type === 'STATUTE') {
      setExpandedStatuteId((prev) => (prev === cit.source_id ? null : cit.source_id));
    }
  };

  // Highlight from inline label text inside answer or proposal citations
  const handleJumpByLabel = (label: string, citations?: CitationItem[]) => {
    if (citations) {
      const matched = citations.find(
        (c) => c.citation_label === label || `[${c.citation_label}]` === label,
      );
      if (matched) {
        handleCitationClick(matched);
        return;
      }
    }
    const m = label.match(/P\.?(\d+)\s*§\s*(\d+)/i);
    if (m) {
      triggerHighlightAnchor(`P${m[1]}-S${m[2]}`);
    }
  };

  // Send SSE Temporal RAG Chat
  const sendRagQuery = async (overrideQuery?: string) => {
    const q = (overrideQuery ?? chatInput).trim();
    if (!q || streaming) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: q,
      asOfDate,
    };
    const assistantId = `a-${Date.now()}`;
    const assistantMsg: ChatMessage = {
      id: assistantId,
      role: 'assistant',
      content: '',
      asOfDate,
      citations: [],
      streaming: true,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    if (!overrideQuery) setChatInput('');
    setStreaming(true);
    setNotice(null);

    try {
      await streamRagChat(
        {
          query: q,
          case_id: selectedCaseId || null,
          as_of_date: asOfDate,
          top_k: 6,
          include_statutes: includeStatutes,
          use_cache: useCache,
        },
        {
          onCitations: (payload) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      citations: payload.citations || [],
                      cacheHit: payload.cache_hit,
                      cacheMode: payload.cache_mode,
                      rlsBlockedNotice: payload.rls_blocked_notice ?? null,
                    }
                  : m,
              ),
            );
          },
          onDelta: (delta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + delta } : m,
              ),
            );
            chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
          },
          onDone: (payload) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      content: payload.answer || m.content,
                      verifiedLabels: payload.verified_citation_labels || [],
                      strippedLabels: payload.stripped_hallucinated_labels || [],
                      cacheHit: payload.cache_hit,
                      cacheMode: payload.cache_mode,
                      latencyMs: payload.latency_ms,
                      tokenIn: payload.token_in,
                      tokenOut: payload.token_out,
                      rlsBlockedNotice: payload.rls_blocked_notice ?? m.rlsBlockedNotice,
                      streaming: false,
                    }
                  : m,
              ),
            );
          },
        },
      );
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? {
                ...m,
                content: `请求失败：${err instanceof ApiError ? err.message : '请确认 FastAPI (8000) 已启动'}`,
                streaming: false,
              }
            : m,
        ),
      );
    } finally {
      setStreaming(false);
    }
  };

  // Document Upload + Outbox Relay + Python Ingest Poll (Visible End-to-End Pipeline!)
  const handleUploadDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId || !uploadFile) return;
    setUploadingDoc(true);
    setIngestStatusText('1/3 正在向 Java Core 上传文件、计算 SHA-256 并同事务写入 Outbox...');
    setNotice(null);

    try {
      const uploaded = await api.uploadDocument(selectedCaseId, {
        file: uploadFile,
        docCategory: uploadCategory,
        title: uploadTitle.trim() || undefined,
        docId: uploadUpgradeDocId || undefined,
      });

      setIngestStatusText(
        `2/3 已落盘 v${uploaded.versionNo} (SHA-256 ${uploaded.sha256Hash.slice(0, 10)}...)，正在推送 Redis Stream 并触发 Python Worker 向量化...`,
      );

      await api.relayOutboxNow().catch(() => null);
      const poll = await api.aiPollIngestOnce().catch(() => null);

      setIngestStatusText(
        `3/3 完成！Worker 处理 ${poll?.succeeded ?? 0} 条事件，状态已更新为 INDEXED。`,
      );
      setUploadModalOpen(false);
      setUploadFile(null);
      setUploadTitle('');
      setUploadUpgradeDocId('');
      setNotice({
        type: 'ok',
        text: `文书《${uploaded.title}》v${uploaded.versionNo} 上传并完成跨服务异步切片向量化（失效旧切片 ${uploaded.invalidatedOldChunks} 条）。`,
      });
      await loadCaseArtifacts(selectedCaseId);
      setSelectedDocId(uploaded.docId);
      await loadChunks(selectedCaseId, uploaded.docId);
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '文书上传与向量化失败',
      });
    } finally {
      setUploadingDoc(false);
      setIngestStatusText(null);
    }
  };

  // Trigger manual Outbox -> Worker sync
  const handleManualSyncOutbox = async () => {
    setNotice(null);
    try {
      const relay = await api.relayOutboxNow();
      const poll = await api.aiPollIngestOnce();
      setNotice({
        type: 'ok',
        text: `Outbox Relay 推送 ${relay.sentCount} 条 → Python Worker 消费成功 ${poll.succeeded} 条`,
      });
      if (selectedCaseId) {
        await loadCaseArtifacts(selectedCaseId);
        if (selectedDocId) await loadChunks(selectedCaseId, selectedDocId);
      }
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '同步 Outbox 失败',
      });
    }
  };

  // Run 4-Step PG Checkpoint Agent
  const handleRunAgent = async () => {
    if (!selectedCaseId || runningAgent) return;
    setRunningAgent(true);
    setNotice(null);
    try {
      const res = await api.aiRunCaseReview({
        case_id: selectedCaseId,
        task_type: agentTaskType,
        as_of_date: asOfDate,
      });
      setAgentRun(res);
      setRecoveredCheckpoints(res.checkpoints);
      setNotice({
        type: 'ok',
        text: `办案审查 Agent 执行完成（${res.checkpoints.length} 步 PG Checkpoint 持久化），已生成 ${res.proposals.length} 条待审批 HITL 提案。`,
      });
      const [props, sess] = await Promise.all([
        api.listProposals(selectedCaseId),
        api.aiListCaseSessions(selectedCaseId).catch(() => []),
      ]);
      setProposals(props);
      setSessions(sess);
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '执行 Agent 审查失败',
      });
    } finally {
      setRunningAgent(false);
    }
  };

  // Recover a saved PG Checkpoint session
  const handleRecoverSession = async (sessionId: string) => {
    if (!sessionId) return;
    try {
      const data = await api.aiGetAgentSession(sessionId);
      setRecoveredCheckpoints((data.checkpoints as unknown as CheckpointView[]) || []);
      setNotice({
        type: 'ok',
        text: `已从 PostgreSQL ai_agent_checkpoints 恢复会话 #${shortId(sessionId)} 的 ${data.checkpoints.length} 个检查点。`,
      });
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '恢复 Checkpoint 会话失败',
      });
    }
  };

  // Approve / Reject HITL Proposal -> Java ACID Commit!
  const handleProposalDecision = async (proposalId: string, action: 'approve' | 'reject') => {
    setProcessingProposalId(proposalId);
    setNotice(null);
    try {
      const res =
        action === 'approve'
          ? await api.approveProposal(proposalId, '经主办律师核验溯源条款后批准原子入库')
          : await api.rejectProposal(proposalId, '经人工复核暂不采纳');
      setNotice({
        type: 'ok',
        text:
          action === 'approve'
            ? `HITL 批准成功：${res.actionSummary}（已由 Java ACID 事务正式落库并写入 source_proposal_id）`
            : `已驳回提案 #${shortId(proposalId)}`,
      });
      if (selectedCaseId) {
        const [props, mss] = await Promise.all([
          api.listProposals(selectedCaseId),
          api.listMilestones(selectedCaseId),
        ]);
        setProposals(props);
        setMilestones(mss);
      }
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? `[${err.code}] ${err.message}` : '提案审批失败',
      });
    } finally {
      setProcessingProposalId(null);
    }
  };

  // Chinese Wall Members management
  const openMembersModal = async () => {
    if (!selectedCaseId) return;
    setMembersModalOpen(true);
    try {
      const list = await api.listCaseMembers(selectedCaseId);
      setMembers(list);
      if (!grantLawyerId && demoAccounts.length > 0) {
        setGrantLawyerId(demoAccounts[0].lawyerId);
      }
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载保密墙授权成员失败',
      });
    }
  };

  const handleGrantMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId || !grantLawyerId) return;
    try {
      const updated = await api.grantCaseMember(selectedCaseId, {
        lawyerId: grantLawyerId,
        memberRole: grantRole,
        canViewFinance: grantFinance,
      });
      setMembers(updated);
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '授予保密墙权限失败',
      });
    }
  };

  const handleRevokeMember = async (lawyerId: string) => {
    if (!selectedCaseId) return;
    try {
      await api.revokeCaseMember(selectedCaseId, lawyerId);
      setMembers(await api.listCaseMembers(selectedCaseId));
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '撤销成员权限失败',
      });
    }
  };

  // Milestones manual add / toggle
  const handleCreateMilestone = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId) return;
    try {
      await api.createMilestone(selectedCaseId, {
        stageName: msStage.trim(),
        title: msTitle.trim(),
        dueDate: msDueDate,
        priority: msPriority,
      });
      setMsTitle('');
      setMilestoneModalOpen(false);
      setMilestones(await api.listMilestones(selectedCaseId));
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '新建诉讼节点失败',
      });
    }
  };

  const handleToggleMilestone = async (ms: MilestoneResponse) => {
    if (!selectedCaseId) return;
    const nextStatus = ms.status === 'COMPLETED' ? 'PENDING' : 'COMPLETED';
    try {
      await api.updateMilestoneStatus(selectedCaseId, ms.milestoneId, nextStatus);
      setMilestones(await api.listMilestones(selectedCaseId));
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '更新节点状态失败',
      });
    }
  };

  const activeCase = cases.find((c) => c.caseId === selectedCaseId) || null;
  const activeDoc = documents.find((d) => d.docId === selectedDocId) || null;
  const pendingProposalsCount = proposals.filter((p) => p.status === 'PENDING').length;

  // Render answer text turning [citation_label] into clickable jump chips
  const renderRichAnswer = (msg: ChatMessage) => {
    const parts = msg.content.split(/(\[[^\]]+\])/g);
    return (
      <div className="whitespace-pre-wrap text-xs leading-relaxed text-[#0F1D32]">
        {parts.map((part, idx) => {
          if (part.startsWith('[') && part.endsWith(']')) {
            const inner = part.slice(1, -1);
            const isVerified =
              !msg.verifiedLabels ||
              msg.verifiedLabels.length === 0 ||
              msg.verifiedLabels.some((lbl) => lbl === inner || `[${lbl}]` === part);
            return (
              <button
                key={idx}
                type="button"
                onClick={() => handleJumpByLabel(inner, msg.citations)}
                className={cn(
                  'mx-0.5 inline-flex items-center rounded px-1.5 py-0.5 font-data text-[10px] font-semibold transition-colors cursor-pointer',
                  isVerified
                    ? 'bg-[#FBF4E4] text-[#8A6116] border border-[#E7CFA0] hover:bg-[#B58428] hover:text-white'
                    : 'bg-[#EEF2F7] text-[#334863] border border-[#CBD5E1]',
                )}
                title="点击在左栏原文阅读器定位高亮或展开法条"
              >
                {part}
              </button>
            );
          }
          return <React.Fragment key={idx}>{part}</React.Fragment>;
        })}
      </div>
    );
  };

  return (
    <div className="flex flex-col gap-3 h-full">
      {/* Top Case Selector & Action Strip */}
      <Card className="p-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5 min-w-0">
            <Badge variant="navy">模块 2 · 三栏 AI 审理台</Badge>
            <Select
              value={selectedCaseId}
              onChange={(e) => setSelectedCaseId(e.target.value)}
              className="w-72 sm:w-96 font-medium"
            >
              {cases.map((c) => (
                <option key={c.caseId} value={c.caseId}>
                  {c.isConfidential ? '🔒 [绝密] ' : ''}
                  {c.caseNo} · {c.title}
                </option>
              ))}
            </Select>
            {activeCase && (
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[#52657E]">
                <Badge variant="outline">{caseTypeLabel(activeCase.caseType)}</Badge>
                {activeCase.isConfidential && (
                  <Badge variant="crimson">
                    <Lock className="h-3 w-3" />
                    保密墙绝密案
                  </Badge>
                )}
                <span className="hidden md:inline">
                  委托方：<strong>{activeCase.clientName}</strong> vs {activeCase.opponentName}
                </span>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <Button
              size="sm"
              variant="outline"
              onClick={openMembersModal}
              disabled={!selectedCaseId}
            >
              <Users className="h-3.5 w-3.5" />
              保密墙授权
            </Button>
            <Button
              size="sm"
              variant="brass"
              onClick={() => setUploadModalOpen(true)}
              disabled={!selectedCaseId}
            >
              <FileUp className="h-3.5 w-3.5" />
              上传卷宗 / 升版
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={handleManualSyncOutbox}
              title="触发 Java Outbox Relay -> Redis Stream -> Python Worker 立即建索引"
            >
              <Zap className="h-3.5 w-3.5 text-[#B58428]" />
              同步 Outbox 索引
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => selectedCaseId && loadCaseArtifacts(selectedCaseId)}
              disabled={loadingCaseData}
            >
              <RefreshCw className={cn('h-3.5 w-3.5', loadingCaseData && 'animate-spin')} />
            </Button>
          </div>
        </div>

        {notice && (
          <div
            className={cn(
              'mt-2.5 flex items-center justify-between rounded-md border px-3 py-1.5 text-xs',
              notice.type === 'ok'
                ? 'border-[#99F6E4] bg-[#F0FDFA] text-[#0F766E]'
                : 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]',
            )}
          >
            <span>{notice.text}</span>
            <button
              type="button"
              onClick={() => setNotice(null)}
              className="text-[11px] underline cursor-pointer"
            >
              关闭
            </button>
          </div>
        )}
      </Card>

      {cases.length === 0 ? (
        <Card className="p-10 text-center text-sm text-[#52657E]">
          当前执业身份下暂无 PostgreSQL RLS 授权可见案件。请切换律师身份或前往「立项与冲突雷达」新建案件。
        </Card>
      ) : (
        /* Three-Column Judicial Review Grid */
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-3 min-h-[600px] flex-1">
          {/* LEFT COLUMN (4 cols): Structured Dossier Reader with Source Anchors */}
          <Card className="xl:col-span-4 flex flex-col overflow-hidden max-h-[700px]">
            <CardHeader className="flex-col items-stretch gap-2 bg-[#F8FAFC]">
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-1.5">
                  <FileText className="h-4 w-4 text-[#0F1D32]" />
                  卷宗原文溯源阅读器
                </CardTitle>
                <Badge variant="outline">{documents.length} 份文书</Badge>
              </div>
              {documents.length > 0 && (
                <Select
                  value={selectedDocId}
                  onChange={(e) => setSelectedDocId(e.target.value)}
                  className="text-xs"
                >
                  {documents.map((doc) => (
                    <option key={doc.docId} value={doc.docId}>
                      [{docCategoryLabel(doc.docCategory)}] {doc.title} (v{doc.currentVersionNo} ·{' '}
                      {doc.latestIndexStatus})
                    </option>
                  ))}
                </Select>
              )}
              {activeDoc && (
                <div className="flex flex-wrap items-center justify-between gap-1.5 text-[10px] font-data text-[#52657E]">
                  <span className="truncate">
                    SHA-256: {activeDoc.latestSha256Hash.slice(0, 16)}…
                  </span>
                  <Badge
                    variant={
                      activeDoc.latestIndexStatus === 'INDEXED'
                        ? 'jade'
                        : activeDoc.latestIndexStatus === 'FAILED'
                          ? 'crimson'
                          : 'amber'
                    }
                  >
                    v{activeDoc.currentVersionNo} · {activeDoc.latestIndexStatus}
                  </Badge>
                </div>
              )}
            </CardHeader>

            <div className="flex-1 overflow-y-auto p-3 space-y-2.5 lex-scroll bg-[#FCFDFE]">
              {chunks.length === 0 ? (
                <div className="flex h-48 flex-col items-center justify-center gap-2 text-center text-xs text-[#64748B]">
                  <FileText className="h-7 w-7 text-[#CBD5E1]" />
                  <p>当前文书尚无已向量化切片</p>
                  <p className="text-[11px]">
                    若刚上传新文书，请点击上方「同步 Outbox 索引」触发 Python Worker 解析入库。
                  </p>
                </div>
              ) : (
                chunks.map((chunk) => {
                  const anchor = `P${chunk.pageNo}-S${chunk.paraIndex}`;
                  const isHighlighted = highlightAnchor?.anchor === anchor;
                  const meta = chunk.metadata || {};
                  return (
                    <div
                      key={`${chunk.chunkId}-${isHighlighted ? highlightAnchor?.nonce : 'idle'}`}
                      data-chunk-anchor={anchor}
                      className={cn(
                        'rounded-lg border border-[#DCE2EA] bg-white p-3 transition-all',
                        isHighlighted && 'citation-highlight-active',
                      )}
                    >
                      <div className="mb-1.5 flex items-center justify-between gap-2">
                        <span className="rounded bg-[#0F1D32] px-1.5 py-0.5 font-data text-[10px] font-semibold text-white">
                          卷宗 P.{chunk.pageNo} §{chunk.paraIndex}
                        </span>
                        <div className="flex items-center gap-1">
                          {typeof meta.clause === 'string' && (
                            <Badge variant="brass">条款 {meta.clause}</Badge>
                          )}
                          {typeof meta.risk === 'string' && (
                            <Badge variant="crimson">{meta.risk}</Badge>
                          )}
                          {typeof meta.classification === 'string' && (
                            <Badge variant="crimson">{meta.classification}</Badge>
                          )}
                        </div>
                      </div>
                      <p className="text-xs leading-relaxed text-[#1E293B] whitespace-pre-wrap">
                        {chunk.rawContent}
                      </p>
                    </div>
                  );
                })
              )}
            </div>
          </Card>

          {/* CENTER COLUMN (4 cols): Temporal Hybrid Legal RAG SSE Chat */}
          <Card className="xl:col-span-4 flex flex-col overflow-hidden max-h-[700px]">
            <CardHeader className="flex-col items-stretch gap-2 bg-[#F8FAFC]">
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4 text-[#B58428]" />
                  时态混合检索 Legal RAG
                </CardTitle>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={async () => {
                    const res = await api.aiClearCache().catch(() => null);
                    if (res) {
                      setNotice({
                        type: 'ok',
                        text: `Redis 语义缓存已清空（删除 ${res.deleted_keys} 条缓存键）`,
                      });
                    }
                  }}
                  title="清空 Redis 语义缓存以对比冷/热延迟"
                >
                  <Trash2 className="h-3 w-3" />
                  清缓存
                </Button>
              </div>

              {/* Temporal As-Of Date Switcher */}
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] font-medium text-[#334863] flex items-center gap-1">
                  <Calendar className="h-3 w-3 text-[#B58428]" />
                  基准日:
                </span>
                <Input
                  type="date"
                  value={asOfDate}
                  onChange={(e) => setAsOfDate(e.target.value)}
                  className="h-7 w-32 text-[11px] font-data"
                />
                <button
                  type="button"
                  onClick={() => setAsOfDate('2023-05-01')}
                  className={cn(
                    'rounded px-2 py-0.5 text-[10px] border transition-colors cursor-pointer',
                    asOfDate === '2023-05-01'
                      ? 'bg-[#0F1D32] text-white border-[#0F1D32]'
                      : 'bg-white text-[#52657E] border-[#CBD5E1] hover:border-[#0F1D32]',
                  )}
                >
                  2023-05 (旧公司法)
                </button>
                <button
                  type="button"
                  onClick={() => setAsOfDate('2025-05-01')}
                  className={cn(
                    'rounded px-2 py-0.5 text-[10px] border transition-colors cursor-pointer',
                    asOfDate === '2025-05-01'
                      ? 'bg-[#0F1D32] text-white border-[#0F1D32]'
                      : 'bg-white text-[#52657E] border-[#CBD5E1] hover:border-[#0F1D32]',
                  )}
                >
                  2025-05 (新公司法)
                </button>
              </div>

              <div className="flex items-center gap-3 text-[11px] text-[#52657E]">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeStatutes}
                    onChange={(e) => setIncludeStatutes(e.target.checked)}
                    className="accent-[#0F1D32]"
                  />
                  联合公共时态法规库
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useCache}
                    onChange={(e) => setUseCache(e.target.checked)}
                    className="accent-[#0F1D32]"
                  />
                  Redis 语义缓存
                </label>
              </div>
            </CardHeader>

            {/* Message Feed */}
            <div className="flex-1 overflow-y-auto p-3 space-y-3 lex-scroll bg-[#F4F6F9]/50">
              {messages.length === 0 ? (
                <div className="space-y-2.5 py-4">
                  <div className="text-center text-xs text-[#52657E]">
                    单 SQL 融合 <code className="font-data">pgvector HNSW</code> +{' '}
                    <code className="font-data">GIN</code> +{' '}
                    <code className="font-data">daterange</code> 时态过滤与引用防幻觉守卫
                  </div>
                  <div className="space-y-1.5">
                    {QUICK_PROMPTS.map((item) => (
                      <button
                        key={item.label}
                        type="button"
                        onClick={() => sendRagQuery(item.query)}
                        className="w-full rounded-lg border border-[#DCE2EA] bg-white p-2.5 text-left transition-all hover:border-[#B58428] hover:bg-[#FBF7EE] cursor-pointer"
                      >
                        <div className="text-xs font-semibold text-[#0F1D32]">{item.label}</div>
                        <div className="mt-0.5 text-[11px] text-[#64748B] line-clamp-2">
                          {item.query}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={cn(
                      'rounded-lg p-3',
                      msg.role === 'user'
                        ? 'ml-6 bg-[#0F1D32] text-white'
                        : 'mr-2 border border-[#DCE2EA] bg-white shadow-xs',
                    )}
                  >
                    {msg.role === 'user' ? (
                      <div>
                        <div className="text-xs leading-relaxed">{msg.content}</div>
                        <div className="mt-1 font-data text-[10px] text-[#94A3B8]">
                          适用基准日：{msg.asOfDate}
                        </div>
                      </div>
                    ) : (
                      <div className="space-y-2">
                        {msg.rlsBlockedNotice && (
                          <div className="rounded border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-1.5 text-[11px] text-[#B91C1C]">
                            <ShieldCheck className="mr-1 inline h-3.5 w-3.5" />
                            {msg.rlsBlockedNotice}
                          </div>
                        )}

                        {msg.streaming && !msg.content ? (
                          <div className="text-xs text-[#64748B] animate-pulse">
                            正在执行 PostgreSQL 时态混合检索与 SSE 流式生成...
                          </div>
                        ) : (
                          renderRichAnswer(msg)
                        )}

                        {/* Interactive Citations Strip */}
                        {msg.citations && msg.citations.length > 0 && (
                          <div className="border-t border-[#EEF2F7] pt-2 space-y-1.5">
                            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#64748B]">
                              可溯源引用证据（点击卷宗跳转高亮 / 点击法条查看条文）
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              {msg.citations.map((cit) => {
                                const isDoc = cit.source_type === 'CASE_DOC';
                                const isExpanded = expandedStatuteId === cit.source_id;
                                return (
                                  <button
                                    key={`${msg.id}-${cit.source_id}`}
                                    type="button"
                                    onClick={() => handleCitationClick(cit)}
                                    className={cn(
                                      'inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[10px] font-medium transition-all cursor-pointer',
                                      isDoc
                                        ? 'border-[#E7CFA0] bg-[#FBF4E4] text-[#8A6116] hover:bg-[#B58428] hover:text-white'
                                        : isExpanded
                                          ? 'border-[#0F1D32] bg-[#0F1D32] text-white'
                                          : 'border-[#CBD5E1] bg-[#F8FAFC] text-[#1E3350] hover:border-[#0F1D32]',
                                    )}
                                  >
                                    <span>{isDoc ? '📍' : '⚖️'}</span>
                                    <span>{cit.citation_label}</span>
                                    <span className="font-data opacity-70">
                                      {cit.rerank_score.toFixed(2)}
                                    </span>
                                  </button>
                                );
                              })}
                            </div>

                            {/* Expanded Statute Excerpt */}
                            {msg.citations.map(
                              (cit) =>
                                cit.source_type === 'STATUTE' &&
                                expandedStatuteId === cit.source_id && (
                                  <div
                                    key={`exp-${cit.source_id}`}
                                    className="rounded border border-[#CBD5E1] bg-[#F8FAFC] p-2 text-[11px] text-[#334863]"
                                  >
                                    <div className="flex items-center justify-between font-semibold text-[#0F1D32]">
                                      <span>
                                        《{cit.law_name}》{cit.version_tag} · {cit.article_no}
                                      </span>
                                      <Badge variant="jade">基准日 {msg.asOfDate} 有效</Badge>
                                    </div>
                                    <p className="mt-1 leading-relaxed">{cit.content}</p>
                                  </div>
                                ),
                            )}
                          </div>
                        )}

                        {/* Guardrail & Cache Telemetry Footer */}
                        {!msg.streaming && (
                          <div className="flex flex-wrap items-center gap-2 border-t border-[#EEF2F7] pt-1.5 font-data text-[10px] text-[#64748B]">
                            <span
                              className={cn(
                                'rounded px-1.5 py-0.5',
                                msg.cacheHit
                                  ? 'bg-[#F0FDFA] text-[#0F766E] font-semibold'
                                  : 'bg-[#EEF2F7] text-[#334863]',
                              )}
                            >
                              {msg.cacheHit
                                ? `Redis ${msg.cacheMode} (${msg.latencyMs ?? 0}ms · 0 Token)`
                                : `PG RRF (${msg.latencyMs ?? 0}ms)`}
                            </span>
                            {msg.verifiedLabels && (
                              <span>已校验角标 {msg.verifiedLabels.length}</span>
                            )}
                            {msg.strippedLabels && msg.strippedLabels.length > 0 && (
                              <span className="text-[#B91C1C]">
                                已剥离幻觉角标 {msg.strippedLabels.length}
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))
              )}
              <div ref={chatEndRef} />
            </div>

            {/* Chat Input Bar */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendRagQuery();
              }}
              className="border-t border-[#E8EDF3] bg-white p-2.5 flex items-center gap-2"
            >
              <Input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="输入法律问题或条款核查指令（支持 SSE 流式溯源）..."
                disabled={streaming}
              />
              <Button type="submit" disabled={streaming || !chatInput.trim()}>
                <Send className="h-3.5 w-3.5" />
                发送
              </Button>
            </form>
          </Card>

          {/* RIGHT COLUMN (4 cols): HITL Review Agent + Proposals + Live Litigation Milestones */}
          <Card className="xl:col-span-4 flex flex-col overflow-hidden max-h-[700px]">
            <CardHeader className="bg-[#F8FAFC] py-2.5">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setRightTab('agent')}
                  className={cn(
                    'inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer',
                    rightTab === 'agent'
                      ? 'bg-[#0F1D32] text-white'
                      : 'text-[#52657E] hover:bg-[#E2E8F0]',
                  )}
                >
                  <Bot className="h-3.5 w-3.5" />
                  AI 审查与 HITL 审批
                  {pendingProposalsCount > 0 && (
                    <span className="rounded-full bg-[#B58428] px-1.5 text-[10px] text-white">
                      {pendingProposalsCount}
                    </span>
                  )}
                </button>
                <button
                  type="button"
                  onClick={() => setRightTab('milestones')}
                  className={cn(
                    'inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer',
                    rightTab === 'milestones'
                      ? 'bg-[#0F1D32] text-white'
                      : 'text-[#52657E] hover:bg-[#E2E8F0]',
                  )}
                >
                  <Calendar className="h-3.5 w-3.5" />
                  诉讼日程 ({milestones.length})
                </button>
              </div>
            </CardHeader>

            <div className="flex-1 overflow-y-auto p-3 space-y-3 lex-scroll">
              {rightTab === 'agent' ? (
                <>
                  {/* Agent Trigger & PG Checkpoint Recovery */}
                  <div className="rounded-lg border border-[#DCE2EA] bg-[#F8FAFC] p-3 space-y-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-[#0F1D32] flex items-center gap-1.5">
                        <Bot className="h-4 w-4 text-[#B58428]" />
                        办案审查 Agent（4 步 PG Checkpoint）
                      </span>
                      <Badge variant="outline">只写提案 · 禁写业务表</Badge>
                    </div>
                    <div className="flex items-center gap-2">
                      <Select
                        value={agentTaskType}
                        onChange={(e) =>
                          setAgentTaskType(
                            e.target.value as
                              | 'FULL_REVIEW'
                              | 'CONTRACT_RISK'
                              | 'DEADLINE_EXTRACT'
                              | 'TIME_ENTRY_DRAFT',
                          )
                        }
                        className="flex-1"
                      >
                        <option value="FULL_REVIEW">全量审查（风险 + 时效 + 工时草稿）</option>
                        <option value="CONTRACT_RISK">仅合同风险条款排查</option>
                        <option value="DEADLINE_EXTRACT">仅法定时效与诉讼节点抽取</option>
                        <option value="TIME_ENTRY_DRAFT">仅生成律师工时草稿</option>
                      </Select>
                      <Button onClick={handleRunAgent} disabled={runningAgent}>
                        {runningAgent ? '审查中...' : '启动审查'}
                      </Button>
                    </div>

                    {sessions.length > 0 && (
                      <div className="flex items-center gap-2 pt-1 border-t border-[#E8EDF3]">
                        <History className="h-3.5 w-3.5 text-[#64748B] shrink-0" />
                        <Select
                          defaultValue=""
                          onChange={(e) => handleRecoverSession(e.target.value)}
                          className="h-7 text-[11px]"
                        >
                          <option value="">从 PG Checkpoint 恢复历史会话 ({sessions.length})...</option>
                          {sessions.map((s) => (
                            <option key={s.session_id} value={s.session_id}>
                              会话 #{shortId(s.session_id)} · {s.steps_count ?? 4} 步
                            </option>
                          ))}
                        </Select>
                      </div>
                    )}

                    {/* 4-Step Checkpoint Timeline */}
                    {recoveredCheckpoints.length > 0 && (
                      <div className="space-y-1 pt-1">
                        <div className="text-[10px] font-semibold text-[#52657E]">
                          PostgreSQL 持久化检查点 ({recoveredCheckpoints.length}/4)
                        </div>
                        <div className="grid grid-cols-1 gap-1">
                          {recoveredCheckpoints.map((ck) => (
                            <div
                              key={ck.checkpoint_id}
                              title={ck.node_name}
                              className="rounded border border-[#99F6E4] bg-[#F0FDFA] px-2.5 py-1 font-data text-[10px] text-[#0F766E] truncate"
                            >
                              ✓ #{ck.step_no} {ck.node_name}
                            </div>
                          ))}
                        </div>
                        {agentRun && (
                          <p className="text-[11px] text-[#334863] pt-1">{agentRun.summary}</p>
                        )}
                      </div>
                    )}
                  </div>

                  {/* HITL Proposals List */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-[#0F1D32]">
                        HITL 待审批提案队列 ({proposals.length})
                      </span>
                      <span className="text-[10px] text-[#64748B]">批准后由 Java ACID 原子落库</span>
                    </div>

                    {proposals.length === 0 ? (
                      <div className="rounded-lg border border-dashed border-[#CBD5E1] p-5 text-center text-xs text-[#64748B]">
                        尚无 AI 审查提案，请点击上方「启动审查」生成结构化提案卡片。
                      </div>
                    ) : (
                      proposals.map((prop) => {
                        const payload = prop.structuredPayload || {};
                        const isPending = prop.status === 'PENDING';
                        return (
                          <div
                            key={prop.proposalId}
                            className={cn(
                              'rounded-lg border p-3 space-y-2',
                              isPending
                                ? 'border-[#E7CFA0] bg-[#FFFDF8]'
                                : prop.status === 'APPROVED'
                                  ? 'border-[#99F6E4] bg-[#F0FDFA]/40'
                                  : 'border-[#DCE2EA] bg-[#F8FAFC] opacity-75',
                            )}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <div className="space-y-1">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <Badge
                                    variant={
                                      prop.proposalType === 'CONTRACT_RISK_FLAG'
                                        ? 'crimson'
                                        : prop.proposalType === 'ADD_MILESTONE'
                                          ? 'brass'
                                          : 'navy'
                                    }
                                  >
                                    {prop.proposalType === 'CONTRACT_RISK_FLAG'
                                      ? '合同风险告警'
                                      : prop.proposalType === 'ADD_MILESTONE'
                                        ? '诉讼时效节点'
                                        : '工时草稿建议'}
                                  </Badge>
                                  <Badge
                                    variant={
                                      prop.status === 'APPROVED'
                                        ? 'jade'
                                        : prop.status === 'REJECTED'
                                          ? 'outline'
                                          : 'amber'
                                    }
                                  >
                                    {prop.status}
                                  </Badge>
                                </div>
                                <div className="text-xs font-semibold text-[#0F1D32]">
                                  {prop.title}
                                </div>
                              </div>
                            </div>

                            {/* Structured Payload Summary */}
                            <div className="rounded bg-white/80 border border-[#E8EDF3] p-2 text-[11px] text-[#334863] space-y-0.5 font-data">
                              {prop.proposalType === 'ADD_MILESTONE' && (
                                <>
                                  <div>阶段：{String(payload.stage_name ?? '—')}</div>
                                  <div>
                                    截止日：{String(payload.due_date ?? '—')} · 级别：
                                    {String(payload.priority ?? 'HIGH')}
                                  </div>
                                </>
                              )}
                              {prop.proposalType === 'DRAFT_TIME_ENTRY' && (
                                <>
                                  <div>
                                    日期：{String(payload.work_date ?? '—')} · 工时：
                                    {String(payload.billable_hours ?? '—')} h
                                  </div>
                                  <div className="font-sans">{String(payload.description ?? '')}</div>
                                </>
                              )}
                              {prop.proposalType === 'CONTRACT_RISK_FLAG' && (
                                <>
                                  <div>
                                    风险等级：{String(payload.severity ?? 'HIGH')} · 条款：
                                    {String(payload.clause ?? '—')}
                                  </div>
                                  <div className="font-sans">{String(payload.summary ?? '')}</div>
                                  {Boolean(payload.due_date) && (
                                    <div>整改节点日：{String(payload.due_date)}</div>
                                  )}
                                </>
                              )}
                            </div>

                            {/* Source citation pills */}
                            {Array.isArray(prop.citations) && prop.citations.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {prop.citations.map((c, idx) => {
                                  const label = String(c.citation_label || c.label || '');
                                  if (!label) return null;
                                  return (
                                    <button
                                      key={idx}
                                      type="button"
                                      onClick={() => handleJumpByLabel(label)}
                                      className="rounded border border-[#E7CFA0] bg-[#FBF4E4] px-1.5 py-0.5 font-data text-[10px] text-[#8A6116] hover:bg-[#B58428] hover:text-white cursor-pointer"
                                    >
                                      📍 {label}
                                    </button>
                                  );
                                })}
                              </div>
                            )}

                            {/* Approve / Reject Controls */}
                            {isPending ? (
                              <div className="flex items-center gap-2 pt-1">
                                <Button
                                  size="sm"
                                  variant="emerald"
                                  className="flex-1"
                                  disabled={processingProposalId === prop.proposalId}
                                  onClick={() => handleProposalDecision(prop.proposalId, 'approve')}
                                >
                                  <Check className="h-3.5 w-3.5" />
                                  批准入库
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={processingProposalId === prop.proposalId}
                                  onClick={() => handleProposalDecision(prop.proposalId, 'reject')}
                                >
                                  <X className="h-3.5 w-3.5" />
                                  驳回
                                </Button>
                              </div>
                            ) : (
                              <div className="text-[10px] text-[#64748B]">
                                审批人：{prop.reviewedByName || '—'} ·{' '}
                                {formatDateTime(prop.reviewedAt)}
                              </div>
                            )}
                          </div>
                        );
                      })
                    )}
                  </div>
                </>
              ) : (
                /* Litigation Milestones Live Docket */
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#0F1D32]">
                      正式诉讼节点与法定时效红线
                    </span>
                    <Button size="sm" variant="outline" onClick={() => setMilestoneModalOpen(true)}>
                      <Plus className="h-3 w-3" />
                      新增节点
                    </Button>
                  </div>

                  {milestones.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-[#CBD5E1] p-6 text-center text-xs text-[#64748B]">
                      当前案件暂无诉讼日程节点。可在「AI 审查与 HITL 审批」批准时效提案自动入库，或手动添加。
                    </div>
                  ) : (
                    milestones.map((ms) => (
                      <div
                        key={ms.milestoneId}
                        className={cn(
                          'rounded-lg border p-3 transition-colors',
                          ms.status === 'COMPLETED'
                            ? 'border-[#DCE2EA] bg-[#F8FAFC] opacity-75'
                            : ms.priority === 'STATUTORY_REDLINE'
                              ? 'border-[#FECACA] bg-[#FEF2F2]/50'
                              : 'border-[#DCE2EA] bg-white',
                        )}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Badge
                                variant={
                                  ms.priority === 'STATUTORY_REDLINE'
                                    ? 'crimson'
                                    : ms.priority === 'HIGH'
                                      ? 'amber'
                                      : 'default'
                                }
                              >
                                {ms.priority === 'STATUTORY_REDLINE' ? (
                                  <>
                                    <AlertTriangle className="h-2.5 w-2.5" />
                                    法定时效红线
                                  </>
                                ) : (
                                  ms.priority
                                )}
                              </Badge>
                              <span className="text-[10px] text-[#64748B]">{ms.stageName}</span>
                              {ms.sourceProposalId && (
                                <Badge variant="brass" title={`来源提案 ${ms.sourceProposalId}`}>
                                  <Sparkles className="h-2.5 w-2.5" />
                                  AI HITL 溯源
                                </Badge>
                              )}
                            </div>
                            <div
                              className={cn(
                                'text-xs font-semibold',
                                ms.status === 'COMPLETED'
                                  ? 'line-through text-[#64748B]'
                                  : 'text-[#0F1D32]',
                              )}
                            >
                              {ms.title}
                            </div>
                            <div className="font-data text-[11px] text-[#52657E] flex items-center gap-1">
                              <Clock className="h-3 w-3" />
                              截止日期：{formatDate(ms.dueDate)}
                            </div>
                          </div>

                          <Button
                            size="sm"
                            variant={ms.status === 'COMPLETED' ? 'outline' : 'emerald'}
                            onClick={() => handleToggleMilestone(ms)}
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            {ms.status === 'COMPLETED' ? '已完成' : '标记完成'}
                          </Button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </Card>
        </div>
      )}

      {/* Upload Document Modal */}
      <Modal
        open={uploadModalOpen}
        onClose={() => !uploadingDoc && setUploadModalOpen(false)}
        title="上传案件文书 / 版本升级（Transactional Outbox）"
        subtitle="Java 同事务算 SHA-256 + 失效旧版切片 + 写 Outbox → Redis Stream → Python Worker 自动解析向量化"
      >
        <form onSubmit={handleUploadDocument} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">
              选择文书文件（支持 .pdf / .docx / .txt / .md）
            </label>
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-[#334863] file:mr-3 file:rounded-md file:border-0 file:bg-[#0F1D32] file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-white hover:file:bg-[#1A2D4A] cursor-pointer"
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">文书类别</label>
              <Select value={uploadCategory} onChange={(e) => setUploadCategory(e.target.value)}>
                <option value="CONTRACT">商事合同 (CONTRACT)</option>
                <option value="PLEADING">起诉状/答辩状 (PLEADING)</option>
                <option value="EVIDENCE">证据材料 (EVIDENCE)</option>
                <option value="RULING">判决/裁定书 (RULING)</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">
                升级已有文书版本（可选）
              </label>
              <Select
                value={uploadUpgradeDocId}
                onChange={(e) => setUploadUpgradeDocId(e.target.value)}
              >
                <option value="">作为新文书 v1 上传</option>
                {documents.map((d) => (
                  <option key={d.docId} value={d.docId}>
                    升级《{d.title}》至 v{d.currentVersionNo + 1}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">
              文书标题（留空则使用文件名）
            </label>
            <Input
              value={uploadTitle}
              onChange={(e) => setUploadTitle(e.target.value)}
              placeholder="如：补充起诉状及违约证据清单"
            />
          </div>

          {ingestStatusText && (
            <div className="rounded-md border border-[#E7CFA0] bg-[#FBF4E4] px-3 py-2 text-xs text-[#8A6116]">
              {ingestStatusText}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setUploadModalOpen(false)}
              disabled={uploadingDoc}
            >
              取消
            </Button>
            <Button type="submit" disabled={uploadingDoc || !uploadFile}>
              <FileUp className="h-3.5 w-3.5" />
              {uploadingDoc ? '正在上传并建索引...' : '上传并触发向量化'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Chinese Wall Members Modal */}
      <Modal
        open={membersModalOpen}
        onClose={() => setMembersModalOpen(false)}
        title="案件保密墙授权矩阵 (case_members)"
        subtitle="PostgreSQL FORCE RLS 策略直接以本表为权威授权锚点，撤销后立即全库隐身"
      >
        <div className="space-y-4">
          <div className="divide-y divide-[#EEF2F7] rounded-lg border border-[#DCE2EA]">
            {members.map((m) => (
              <div key={m.lawyerId} className="flex items-center justify-between px-3 py-2.5 text-xs">
                <div>
                  <span className="font-semibold text-[#0F1D32]">{m.lawyerName}</span>
                  <span className="ml-2 text-[#64748B]">
                    {roleLabel(m.lawyerRole)} · {m.department}
                  </span>
                  <div className="mt-0.5 flex items-center gap-1.5">
                    <Badge variant="navy">{m.memberRole}</Badge>
                    {m.canViewFinance && <Badge variant="brass">财务可见</Badge>}
                  </div>
                </div>
                {m.memberRole !== 'LEAD' && (
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-[#B91C1C]"
                    onClick={() => handleRevokeMember(m.lawyerId)}
                  >
                    撤销授权
                  </Button>
                )}
              </div>
            ))}
          </div>

          <form onSubmit={handleGrantMember} className="space-y-2.5 border-t border-[#E8EDF3] pt-3">
            <div className="text-xs font-semibold text-[#0F1D32]">新增 / 更新保密墙成员</div>
            <div className="grid grid-cols-2 gap-2.5">
              <Select value={grantLawyerId} onChange={(e) => setGrantLawyerId(e.target.value)}>
                {demoAccounts.map((acc) => (
                  <option key={acc.lawyerId} value={acc.lawyerId}>
                    {acc.fullName} ({roleLabel(acc.role)})
                  </option>
                ))}
              </Select>
              <Select value={grantRole} onChange={(e) => setGrantRole(e.target.value)}>
                <option value="CO_COUNSEL">协办律师 (CO_COUNSEL)</option>
                <option value="PARALEGAL">律师助理 (PARALEGAL)</option>
                <option value="OBSERVER">观察员 (OBSERVER)</option>
                <option value="LEAD">主办律师 (LEAD)</option>
              </Select>
            </div>
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-1.5 text-xs text-[#334863] cursor-pointer">
                <input
                  type="checkbox"
                  checked={grantFinance}
                  onChange={(e) => setGrantFinance(e.target.checked)}
                  className="accent-[#0F1D32]"
                />
                允许查看本案财务台账
              </label>
              <Button type="submit" size="sm">
                授予访问权
              </Button>
            </div>
          </form>
        </div>
      </Modal>

      {/* New Milestone Modal */}
      <Modal
        open={milestoneModalOpen}
        onClose={() => setMilestoneModalOpen(false)}
        title="新增诉讼节点 / 法定时效"
      >
        <form onSubmit={handleCreateMilestone} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">诉讼阶段</label>
              <Input value={msStage} onChange={(e) => setMsStage(e.target.value)} required />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">截止日期</label>
              <Input
                type="date"
                value={msDueDate}
                onChange={(e) => setMsDueDate(e.target.value)}
                required
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">节点标题</label>
            <Textarea
              rows={2}
              value={msTitle}
              onChange={(e) => setMsTitle(e.target.value)}
              placeholder="如：向法院提交违约金调减补充代理意见"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">优先级</label>
            <Select
              value={msPriority}
              onChange={(e) =>
                setMsPriority(e.target.value as 'STATUTORY_REDLINE' | 'HIGH' | 'NORMAL')
              }
            >
              <option value="STATUTORY_REDLINE">法定时效红线 (STATUTORY_REDLINE)</option>
              <option value="HIGH">高优先级 (HIGH)</option>
              <option value="NORMAL">普通 (NORMAL)</option>
            </Select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setMilestoneModalOpen(false)}>
              取消
            </Button>
            <Button type="submit">创建节点</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
