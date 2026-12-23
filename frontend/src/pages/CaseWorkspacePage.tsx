import React, { useCallback, useEffect, useRef, useState } from 'react';
import { FileUp, Lock, RefreshCw } from 'lucide-react';
import { api, ApiError, streamRagChat } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { DEFENSE_GUIDES, GOLDEN_CASES, type ModuleKey } from '@/lib/defenseConfig';
import { DossierReaderPanel } from '@/components/workspace/DossierReaderPanel';
import {
  TemporalRagChatPanel,
  type WorkspaceChatMessage,
} from '@/components/workspace/TemporalRagChatPanel';
import {
  Badge,
  Button,
  Card,
  DefenseGuideStrip,
  Input,
  Modal,
  PageHero,
  Select,
} from '@/components/ui/primitives';
import { caseTypeLabel, cn } from '@/lib/utils';
import type {
  CaseSummary,
  CitationItem,
  DocumentChunkView,
  DocumentSummary,
} from '@/types/api';

interface CaseWorkspacePageProps {
  selectedCaseId: string;
  onSelectCaseId: (caseId: string) => void;
  pendingJumpLabel?: { label: string; nonce: number } | null;
  onNavigate: (next: ModuleKey) => void;
}

/**
 * Focused Temporal Legal RAG & Dossier Reader Page (Page 3 of 7).
 * Cleanly separated from HITL Agent Review so both pages stay spacious and calm.
 */
export function CaseWorkspacePage({
  selectedCaseId,
  onSelectCaseId,
  pendingJumpLabel,
  onNavigate,
}: CaseWorkspacePageProps) {
  const { sessionEpoch } = useAuth();
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loadingCaseData, setLoadingCaseData] = useState(false);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>('');
  const [chunks, setChunks] = useState<DocumentChunkView[]>([]);
  const [highlightAnchor, setHighlightAnchor] = useState<{ anchor: string; nonce: number } | null>(
    null,
  );
  const pendingScrollAnchorRef = useRef<string | null>(null);

  const [asOfDate, setAsOfDate] = useState<string>('2025-05-01');
  const [includeStatutes, setIncludeStatutes] = useState<boolean>(true);
  const [useCache, setUseCache] = useState<boolean>(true);
  const [messages, setMessages] = useState<WorkspaceChatMessage[]>([]);
  const [streaming, setStreaming] = useState<boolean>(false);

  // Upload Document Modal
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadCategory, setUploadCategory] = useState('CONTRACT');
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadUpgradeDocId, setUploadUpgradeDocId] = useState('');
  const [uploadingDoc, setUploadingDoc] = useState(false);
  const [ingestStatusText, setIngestStatusText] = useState<string | null>(null);

  const loadCases = useCallback(async () => {
    try {
      const list = await api.listCases();
      setCases(list);
      if (!selectedCaseId || !list.some((c) => c.caseId === selectedCaseId)) {
        const golden = list.find((c) => c.caseId === GOLDEN_CASES.COMMERCIAL_DISPUTE);
        onSelectCaseId(golden?.caseId || list[0]?.caseId || '');
      }
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载可见案件列表失败',
      });
    }
  }, [selectedCaseId, onSelectCaseId]);

  useEffect(() => {
    loadCases();
  }, [loadCases, sessionEpoch]);

  const loadDocuments = useCallback(async (caseId: string) => {
    if (!caseId) {
      setDocuments([]);
      setChunks([]);
      return;
    }
    setLoadingCaseData(true);
    try {
      const docs = await api.listDocuments(caseId);
      setDocuments(docs);
      setSelectedDocId((prev) =>
        prev && docs.some((d) => d.docId === prev) ? prev : docs[0]?.docId || '',
      );
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载案件卷宗失败',
      });
    } finally {
      setLoadingCaseData(false);
    }
  }, []);

  useEffect(() => {
    setMessages([]);
    setNotice(null);
    if (selectedCaseId) loadDocuments(selectedCaseId);
  }, [selectedCaseId, loadDocuments, sessionEpoch]);

  const triggerHighlightAnchor = useCallback((anchor: string) => {
    const el = document.querySelector(`[data-chunk-anchor="${anchor}"]`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      setHighlightAnchor({ anchor, nonce: Date.now() });
      return true;
    }
    return false;
  }, []);

  const loadChunks = useCallback(async (caseId: string, docId: string) => {
    if (!caseId || !docId) {
      setChunks([]);
      return;
    }
    try {
      setChunks(await api.listDocumentChunks(caseId, docId));
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载结构化文书段落失败',
      });
    }
  }, []);

  useEffect(() => {
    if (selectedCaseId && selectedDocId) {
      loadChunks(selectedCaseId, selectedDocId);
    } else {
      setChunks([]);
    }
  }, [selectedCaseId, selectedDocId, loadChunks]);

  useEffect(() => {
    if (pendingJumpLabel) {
      const m = pendingJumpLabel.label.match(/P\.?(\d+)\s*§\s*(\d+)/i);
      if (m) {
        const anchor = `P${m[1]}-S${m[2]}`;
        if (!triggerHighlightAnchor(anchor)) {
          pendingScrollAnchorRef.current = anchor;
        }
      }
    }
  }, [pendingJumpLabel, triggerHighlightAnchor]);

  useEffect(() => {
    if (pendingScrollAnchorRef.current && chunks.length > 0) {
      const target = pendingScrollAnchorRef.current;
      pendingScrollAnchorRef.current = null;
      requestAnimationFrame(() => triggerHighlightAnchor(target));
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
    }
  };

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
    if (m) triggerHighlightAnchor(`P${m[1]}-S${m[2]}`);
  };

  const sendRagQuery = async (queryText: string) => {
    const q = queryText.trim();
    if (!q || streaming) return;

    const assistantId = `a-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, role: 'user', content: q, asOfDate },
      { id: assistantId, role: 'assistant', content: '', asOfDate, citations: [], streaming: true },
    ]);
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
              prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + delta } : m)),
            );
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
                content: `请求失败：${err instanceof ApiError ? err.message : '请确认 AI 服务 (8000) 已启动'}`,
                streaming: false,
              }
            : m,
        ),
      );
    } finally {
      setStreaming(false);
    }
  };

  const handleUploadDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId || !uploadFile) return;
    setUploadingDoc(true);
    setIngestStatusText('1/3 正在上传文件、计算 SHA-256 指纹并同事务写入 Outbox...');
    setNotice(null);

    try {
      const uploaded = await api.uploadDocument(selectedCaseId, {
        file: uploadFile,
        docCategory: uploadCategory,
        title: uploadTitle.trim() || undefined,
        docId: uploadUpgradeDocId || undefined,
      });

      setIngestStatusText(
        `2/3 已落盘 v${uploaded.versionNo}，正在经由 Redis Stream 触发 AI Worker 异步向量化...`,
      );
      await api.relayOutboxNow().catch(() => null);
      const poll = await api.aiPollIngestOnce().catch(() => null);

      setIngestStatusText(`3/3 完成！处理 ${poll?.succeeded ?? 0} 条事件，状态更新为 INDEXED。`);
      setUploadModalOpen(false);
      setUploadFile(null);
      setUploadTitle('');
      setUploadUpgradeDocId('');
      setNotice({
        type: 'ok',
        text: `文书《${uploaded.title}》v${uploaded.versionNo} 上传并完成跨服务异步切片向量化。`,
      });
      await loadDocuments(selectedCaseId);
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

  const activeCase = cases.find((c) => c.caseId === selectedCaseId) || null;
  const guide = DEFENSE_GUIDES.rag;

  return (
    <div className="space-y-6">
      <PageHero
        eyebrow="时态法规与可溯源审理"
        title="卷宗阅读与时态法律 RAG 审理台"
        description="基于案发基准日自动匹配当时有效法条（支持 2018 vs 2023 新旧《公司法》实时切换），点击 AI 回答中的引用标签即可在左侧原文触发 3 秒金色光束定位。"
        actions={
          <>
            <Button
              variant="brand"
              className="bg-[#635BFF] hover:bg-[#4F46E5]"
              onClick={() => setUploadModalOpen(true)}
              disabled={!selectedCaseId}
            >
              <FileUp className="h-4 w-4" />
              上传卷宗 / 升版
            </Button>
            <Button
              variant="outline"
              size="icon"
              onClick={() => selectedCaseId && loadDocuments(selectedCaseId)}
              disabled={loadingCaseData}
              title="刷新卷宗"
            >
              <RefreshCw className={cn('h-4 w-4', loadingCaseData && 'animate-spin')} />
            </Button>
          </>
        }
      >
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs font-semibold text-[#697386]">当前审理案件</span>
          <Select
            value={selectedCaseId}
            onChange={(e) => onSelectCaseId(e.target.value)}
            className="h-9.5 w-full sm:w-[400px] font-medium"
          >
            {cases.map((c) => (
              <option key={c.caseId} value={c.caseId}>
                {c.isConfidential ? '🔒 [绝密] ' : ''}
                {c.caseNo} · {c.title}
              </option>
            ))}
          </Select>

          {activeCase && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-[#425466]">
              <Badge variant="outline">{caseTypeLabel(activeCase.caseType)}</Badge>
              {activeCase.isConfidential && (
                <Badge variant="crimson">
                  <Lock className="h-3 w-3" />
                  绝密保密墙
                </Badge>
              )}
              <span className="hidden xl:inline text-[#697386]">
                {activeCase.clientName} <span className="mx-1">vs</span> {activeCase.opponentName}
              </span>
            </div>
          )}
        </div>
      </PageHero>

      <DefenseGuideStrip
        summary={guide.summary}
        steps={guide.steps}
        nextStepLabel={guide.nextModule?.label}
        onNextStep={guide.nextModule ? () => onNavigate(guide.nextModule!.key) : undefined}
      />

      {notice && (
        <div
          className={cn(
            'flex items-center justify-between rounded-xl border px-5 py-3.5 text-sm',
            notice.type === 'ok'
              ? 'border-[#A7F3D0] bg-[#ECFDF5] text-[#0E7C66]'
              : 'border-[#FECACA] bg-[#FEF2F2] text-[#C81E1E]',
          )}
        >
          <span>{notice.text}</span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="text-xs font-medium underline cursor-pointer"
          >
            关闭
          </button>
        </div>
      )}

      {cases.length === 0 ? (
        <Card className="p-14 text-center space-y-2">
          <p className="text-base font-semibold text-[#0A2540]">当前执业身份暂无授权可见案件</p>
          <p className="text-sm text-[#697386]">
            请在右上角切换执业律师身份，或前往「股权穿透」发起新案件受理。
          </p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-stretch">
          <DossierReaderPanel
            documents={documents}
            selectedDocId={selectedDocId}
            onSelectDoc={setSelectedDocId}
            chunks={chunks}
            highlightAnchor={highlightAnchor}
          />
          <TemporalRagChatPanel
            asOfDate={asOfDate}
            onChangeAsOfDate={setAsOfDate}
            includeStatutes={includeStatutes}
            onToggleStatutes={setIncludeStatutes}
            useCache={useCache}
            onToggleCache={setUseCache}
            messages={messages}
            streaming={streaming}
            onSendQuery={sendRagQuery}
            onClearCache={async () => {
              const res = await api.aiClearCache().catch(() => null);
              if (res) {
                setNotice({
                  type: 'ok',
                  text: `Redis 语义缓存已清空（删除 ${res.deleted_keys} 条缓存键），下次提问将走冷检索路径。`,
                });
              }
            }}
            onCitationClick={handleCitationClick}
            onJumpByLabel={handleJumpByLabel}
          />
        </div>
      )}

      <Modal
        open={uploadModalOpen}
        onClose={() => !uploadingDoc && setUploadModalOpen(false)}
        title="上传案件文书 / 版本升级"
        subtitle="同事务计算 SHA-256 指纹、失效旧版切片并经由 Outbox 队列自动异步解析向量化"
      >
        <form onSubmit={handleUploadDocument} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#425466]">
              选择文书文件（支持 .pdf / .docx / .txt / .md）
            </label>
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-[#425466] file:mr-3 file:rounded-lg file:border-0 file:bg-[#0A2540] file:px-3.5 file:py-2 file:text-xs file:font-medium file:text-white hover:file:bg-[#16385B] cursor-pointer"
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-3.5">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#425466]">文书类别</label>
              <Select value={uploadCategory} onChange={(e) => setUploadCategory(e.target.value)}>
                <option value="CONTRACT">商事合同</option>
                <option value="PLEADING">起诉状 / 答辩状</option>
                <option value="EVIDENCE">证据材料</option>
                <option value="RULING">判决 / 裁定书</option>
              </Select>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#425466]">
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
            <label className="mb-1.5 block text-xs font-medium text-[#425466]">
              文书标题（留空则使用原文件名）
            </label>
            <Input
              value={uploadTitle}
              onChange={(e) => setUploadTitle(e.target.value)}
              placeholder="如：补充起诉状及违约证据清单"
            />
          </div>

          {ingestStatusText && (
            <div className="rounded-xl border border-[#F2DCAD] bg-[#FDF6E7] px-4 py-3 text-xs leading-relaxed text-[#9A6B21]">
              {ingestStatusText}
            </div>
          )}

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setUploadModalOpen(false)}
              disabled={uploadingDoc}
            >
              取消
            </Button>
            <Button
              type="submit"
              variant="brand"
              className="bg-[#635BFF] hover:bg-[#4F46E5]"
              disabled={uploadingDoc || !uploadFile}
            >
              <FileUp className="h-4 w-4" />
              {uploadingDoc ? '正在上传并建索引...' : '上传并自动向量化'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
