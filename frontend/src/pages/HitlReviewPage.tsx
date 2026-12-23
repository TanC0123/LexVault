import { useCallback, useEffect, useState } from 'react';
import { Lock, RefreshCw } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { DEFENSE_GUIDES, GOLDEN_CASES, type ModuleKey } from '@/lib/defenseConfig';
import { HitlReviewPanel, type AgentTaskType } from '@/components/workspace/HitlReviewPanel';
import {
  Badge,
  Button,
  Card,
  DefenseGuideStrip,
  PageHero,
  Select,
} from '@/components/ui/primitives';
import { caseTypeLabel, cn, shortId } from '@/lib/utils';
import type {
  AgentReviewResponse,
  AgentSessionListItem,
  CaseSummary,
  CheckpointView,
  MilestoneResponse,
  ProposalView,
} from '@/types/api';

interface HitlReviewPageProps {
  selectedCaseId: string;
  onSelectCaseId: (caseId: string) => void;
  onJumpToReaderAnchor: (caseId: string, label: string) => void;
  onNavigate: (next: ModuleKey) => void;
}

export function HitlReviewPage({
  selectedCaseId,
  onSelectCaseId,
  onJumpToReaderAnchor,
  onNavigate,
}: HitlReviewPageProps) {
  const { sessionEpoch } = useAuth();
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [agentTaskType, setAgentTaskType] = useState<AgentTaskType>('FULL_REVIEW');
  const [runningAgent, setRunningAgent] = useState(false);
  const [agentRun, setAgentRun] = useState<AgentReviewResponse | null>(null);
  const [sessions, setSessions] = useState<AgentSessionListItem[]>([]);
  const [checkpoints, setCheckpoints] = useState<CheckpointView[]>([]);
  const [proposals, setProposals] = useState<ProposalView[]>([]);
  const [milestones, setMilestones] = useState<MilestoneResponse[]>([]);
  const [processingProposalId, setProcessingProposalId] = useState<string | null>(null);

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
        text: err instanceof ApiError ? err.message : '加载案件列表失败',
      });
    }
  }, [selectedCaseId, onSelectCaseId]);

  useEffect(() => {
    loadCases();
  }, [loadCases, sessionEpoch]);

  const loadArtifacts = useCallback(async (caseId: string) => {
    if (!caseId) return;
    setLoading(true);
    try {
      const [props, mss, sess] = await Promise.all([
        api.listProposals(caseId),
        api.listMilestones(caseId),
        api.aiListCaseSessions(caseId).catch(() => []),
      ]);
      setProposals(props);
      setMilestones(mss);
      setSessions(sess);
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载审查提案与诉讼日程失败',
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setAgentRun(null);
    setCheckpoints([]);
    setNotice(null);
    if (selectedCaseId) loadArtifacts(selectedCaseId);
  }, [selectedCaseId, loadArtifacts, sessionEpoch]);

  const handleRunAgent = async () => {
    if (!selectedCaseId || runningAgent) return;
    setRunningAgent(true);
    setNotice(null);
    try {
      const res = await api.aiRunCaseReview({
        case_id: selectedCaseId,
        task_type: agentTaskType,
        as_of_date: '2025-05-01',
      });
      setAgentRun(res);
      setCheckpoints(res.checkpoints);
      setNotice({
        type: 'ok',
        text: `智能审查完成（4 步检查点已落盘 PostgreSQL），共生成 ${res.proposals.length} 条待审批建议。`,
      });
      await loadArtifacts(selectedCaseId);
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '执行智能审查失败',
      });
    } finally {
      setRunningAgent(false);
    }
  };

  const handleRecoverSession = async (sessionId: string) => {
    if (!sessionId) return;
    try {
      const data = await api.aiGetAgentSession(sessionId);
      setCheckpoints((data.checkpoints as unknown as CheckpointView[]) || []);
      setNotice({
        type: 'ok',
        text: `已从 PostgreSQL 恢复审查会话 #${shortId(sessionId)} 的 ${data.checkpoints.length} 步检查点。`,
      });
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '恢复检查点失败',
      });
    }
  };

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
            ? `审批通过：${res.actionSummary}（已由 Java 核心服务原子落库并记录 source_proposal_id）`
            : `已驳回提案 #${shortId(proposalId)}`,
      });
      if (selectedCaseId) await loadArtifacts(selectedCaseId);
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? `[${err.code}] ${err.message}` : '提案审批失败',
      });
    } finally {
      setProcessingProposalId(null);
    }
  };

  const handleToggleMilestone = async (ms: MilestoneResponse) => {
    if (!selectedCaseId) return;
    try {
      await api.updateMilestoneStatus(
        selectedCaseId,
        ms.milestoneId,
        ms.status === 'COMPLETED' ? 'PENDING' : 'COMPLETED',
      );
      setMilestones(await api.listMilestones(selectedCaseId));
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '更新诉讼节点失败',
      });
    }
  };

  const activeCase = cases.find((c) => c.caseId === selectedCaseId) || null;
  const guide = DEFENSE_GUIDES.hitl;

  return (
    <div className="space-y-6">
      <PageHero
        eyebrow="AI 审查与人工把关闭环"
        title="4 步检查点审查与 HITL 人工审批"
        description="Python AI 代理执行全量审查并将每步推理检查点持久化至 PostgreSQL，严禁直接修改核心业务表；所有建议经由执业律师核验批准后，由 Java 核心服务原子落库至诉讼日程或工时表。"
        actions={
          <Button
            variant="outline"
            onClick={() => selectedCaseId && loadArtifacts(selectedCaseId)}
            disabled={loading}
          >
            <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />
            刷新队列
          </Button>
        }
      >
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs font-semibold text-[#697386]">当前审查案件</span>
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
        <Card className="p-14 text-center text-sm text-[#697386]">
          当前执业身份暂无授权可见案件。
        </Card>
      ) : (
        <HitlReviewPanel
          agentTaskType={agentTaskType}
          onChangeTaskType={setAgentTaskType}
          runningAgent={runningAgent}
          onRunAgent={handleRunAgent}
          agentRun={agentRun}
          sessions={sessions}
          onRecoverSession={handleRecoverSession}
          checkpoints={checkpoints}
          proposals={proposals}
          processingProposalId={processingProposalId}
          onProposalDecision={handleProposalDecision}
          onJumpByLabel={(label) => onJumpToReaderAnchor(selectedCaseId, label)}
          milestones={milestones}
          onToggleMilestone={handleToggleMilestone}
        />
      )}
    </div>
  );
}
