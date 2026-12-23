import {
  AlertTriangle,
  Bot,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  History,
  Sparkles,
  X,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Select,
} from '@/components/ui/primitives';
import { cn, formatDate, formatDateTime, shortId } from '@/lib/utils';
import type {
  AgentReviewResponse,
  AgentSessionListItem,
  CheckpointView,
  MilestoneResponse,
  ProposalView,
} from '@/types/api';

export type AgentTaskType =
  | 'FULL_REVIEW'
  | 'CONTRACT_RISK'
  | 'DEADLINE_EXTRACT'
  | 'TIME_ENTRY_DRAFT';

interface HitlReviewPanelProps {
  agentTaskType: AgentTaskType;
  onChangeTaskType: (next: AgentTaskType) => void;
  runningAgent: boolean;
  onRunAgent: () => void;
  agentRun: AgentReviewResponse | null;
  sessions: AgentSessionListItem[];
  onRecoverSession: (sessionId: string) => void;
  checkpoints: CheckpointView[];
  proposals: ProposalView[];
  processingProposalId: string | null;
  onProposalDecision: (proposalId: string, action: 'approve' | 'reject') => void;
  onJumpByLabel: (label: string) => void;
  milestones: MilestoneResponse[];
  onToggleMilestone: (ms: MilestoneResponse) => void;
}

export function HitlReviewPanel({
  agentTaskType,
  onChangeTaskType,
  runningAgent,
  onRunAgent,
  agentRun,
  sessions,
  onRecoverSession,
  checkpoints,
  proposals,
  processingProposalId,
  onProposalDecision,
  onJumpByLabel,
  milestones,
  onToggleMilestone,
}: HitlReviewPanelProps) {
  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
      {/* Left: AI Review Agent + PG Checkpoints + HITL Proposals */}
      <div className="xl:col-span-7 space-y-6">
        <Card>
          <CardHeader className="flex-wrap">
            <CardTitle className="flex items-center gap-2">
              <Bot className="h-4.5 w-4.5 text-[#5469D4]" />
              AI 办案审查代理（4 步检查点持久化）
            </CardTitle>
            <Badge variant="outline">仅生成提案 · 严禁直写业务表</Badge>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
              <Select
                value={agentTaskType}
                onChange={(e) => onChangeTaskType(e.target.value as AgentTaskType)}
                className="flex-1"
              >
                <option value="FULL_REVIEW">全量办案审查（风险 + 时效 + 工时草稿）</option>
                <option value="CONTRACT_RISK">仅合同风险条款排查</option>
                <option value="DEADLINE_EXTRACT">仅法定时效与诉讼节点抽取</option>
                <option value="TIME_ENTRY_DRAFT">仅生成律师工时草稿</option>
              </Select>
              <Button variant="brand" onClick={onRunAgent} disabled={runningAgent}>
                {runningAgent ? '正在执行审查...' : '启动智能审查'}
              </Button>
            </div>

            {sessions.length > 0 && (
              <div className="flex items-center gap-2.5 pt-2 border-t border-[#EEF2F6]">
                <History className="h-4 w-4 text-[#8792A2] shrink-0" />
                <Select
                  defaultValue=""
                  onChange={(e) => onRecoverSession(e.target.value)}
                  className="h-9 text-xs"
                >
                  <option value="">
                    从 PostgreSQL 检查点恢复历史审查会话 ({sessions.length})...
                  </option>
                  {sessions.map((s) => (
                    <option key={s.session_id} value={s.session_id}>
                      会话 #{shortId(s.session_id)} · 共 {s.steps_count ?? 4} 步检查点
                    </option>
                  ))}
                </Select>
              </div>
            )}

            {checkpoints.length > 0 && (
              <div className="space-y-2.5 rounded-xl border border-[#E3E8EE] bg-[#F9FBFD] p-4">
                <div className="text-xs font-semibold text-[#425466]">
                  数据库持久化执行轨迹 ({checkpoints.length}/4 步)
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {checkpoints.map((ck) => (
                    <div
                      key={ck.checkpoint_id}
                      className="rounded-lg border border-[#A7F3D0] bg-[#ECFDF5]/70 px-3 py-2 font-data text-xs text-[#0E7C66] truncate"
                    >
                      ✓ 步骤 #{ck.step_no} · {ck.node_name}
                    </div>
                  ))}
                </div>
                {agentRun && (
                  <p className="text-xs leading-relaxed text-[#425466] pt-1">{agentRun.summary}</p>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>人工审批提案队列 ({proposals.length})</CardTitle>
            <span className="text-xs text-[#697386]">律师核验批准后由核心服务原子落库</span>
          </CardHeader>
          <CardContent className="space-y-4">
            {proposals.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#D8E1EB] bg-[#F9FBFD] py-12 px-6 text-center text-sm text-[#697386]">
                当前案件暂无待审提案，请点击上方「启动智能审查」生成结构化审理建议。
              </div>
            ) : (
              proposals.map((prop) => {
                const payload = prop.structuredPayload || {};
                const isPending = prop.status === 'PENDING';
                return (
                  <div
                    key={prop.proposalId}
                    className={cn(
                      'rounded-xl border p-5 space-y-3.5 transition-all',
                      isPending
                        ? 'border-[#F2DCAD] bg-[#FFFDF8]'
                        : prop.status === 'APPROVED'
                          ? 'border-[#A7F3D0] bg-[#ECFDF5]/35'
                          : 'border-[#E3E8EE] bg-[#F9FBFD] opacity-80',
                    )}
                  >
                    <div className="flex flex-wrap items-center gap-2">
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
                        {prop.status === 'APPROVED'
                          ? '已批准入库'
                          : prop.status === 'REJECTED'
                            ? '已驳回'
                            : '待人工审批'}
                      </Badge>
                    </div>

                    <h4 className="text-[14.5px] font-semibold text-[#0A2540]">{prop.title}</h4>

                    <div className="rounded-xl border border-[#EEF2F6] bg-white p-3.5 text-xs text-[#425466] space-y-1.5 leading-relaxed">
                      {prop.proposalType === 'ADD_MILESTONE' && (
                        <>
                          <div>诉讼阶段：{String(payload.stage_name ?? '—')}</div>
                          <div className="font-data">
                            截止日期：{String(payload.due_date ?? '—')} · 级别：
                            {String(payload.priority ?? 'HIGH')}
                          </div>
                        </>
                      )}
                      {prop.proposalType === 'DRAFT_TIME_ENTRY' && (
                        <>
                          <div className="font-data">
                            工作日期：{String(payload.work_date ?? '—')} · 建议工时：
                            {String(payload.billable_hours ?? '—')} h
                          </div>
                          <div>{String(payload.description ?? '')}</div>
                        </>
                      )}
                      {prop.proposalType === 'CONTRACT_RISK_FLAG' && (
                        <>
                          <div className="font-data">
                            风险等级：{String(payload.severity ?? 'HIGH')} · 涉及条款：
                            {String(payload.clause ?? '—')}
                          </div>
                          <div>{String(payload.summary ?? '')}</div>
                          {Boolean(payload.due_date) && (
                            <div className="font-data">
                              建议整改节点：{String(payload.due_date)}
                            </div>
                          )}
                        </>
                      )}
                    </div>

                    {Array.isArray(prop.citations) && prop.citations.length > 0 && (
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-[11px] text-[#697386]">原文溯源：</span>
                        {prop.citations.map((c, idx) => {
                          const label = String(c.citation_label || c.label || '');
                          if (!label) return null;
                          return (
                            <button
                              key={idx}
                              type="button"
                              onClick={() => onJumpByLabel(label)}
                              className="rounded-lg border border-[#F2DCAD] bg-[#FDF6E7] px-2.5 py-1 font-data text-[11px] font-medium text-[#9A6B21] hover:bg-[#B47B2B] hover:text-white cursor-pointer transition-colors"
                            >
                              📍 {label}（跳转阅读原文）
                            </button>
                          );
                        })}
                      </div>
                    )}

                    {isPending ? (
                      <div className="flex items-center gap-3 pt-1">
                        <Button
                          variant="emerald"
                          className="flex-1"
                          disabled={processingProposalId === prop.proposalId}
                          onClick={() => onProposalDecision(prop.proposalId, 'approve')}
                        >
                          <Check className="h-4 w-4" />
                          核验无误 · 批准原子入库
                        </Button>
                        <Button
                          variant="outline"
                          disabled={processingProposalId === prop.proposalId}
                          onClick={() => onProposalDecision(prop.proposalId, 'reject')}
                        >
                          <X className="h-4 w-4" />
                          驳回
                        </Button>
                      </div>
                    ) : (
                      <div className="text-xs text-[#697386]">
                        审批律师：{prop.reviewedByName || '—'} · {formatDateTime(prop.reviewedAt)}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
      </div>

      {/* Right: Live Litigation Milestones Docket */}
      <Card className="xl:col-span-5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Calendar className="h-4.5 w-4.5 text-[#B47B2B]" />
            正式诉讼日程与法定时效 ({milestones.length})
          </CardTitle>
          <Badge variant="outline">HITL 联动落库</Badge>
        </CardHeader>

        <CardContent className="space-y-3.5">
          {milestones.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#D8E1EB] bg-[#F9FBFD] py-12 px-6 text-center text-sm text-[#697386]">
              批准左侧 AI 诉讼时效提案后，正式日程节点将自动原子写入此处并携带提案溯源标识。
            </div>
          ) : (
            milestones.map((ms) => (
              <div
                key={ms.milestoneId}
                className={cn(
                  'rounded-xl border p-4 transition-colors space-y-2.5',
                  ms.status === 'COMPLETED'
                    ? 'border-[#E3E8EE] bg-[#F9FBFD] opacity-75'
                    : ms.priority === 'STATUTORY_REDLINE'
                      ? 'border-[#FECACA] bg-[#FEF2F2]/45'
                      : 'border-[#E3E8EE] bg-white',
                )}
              >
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
                        <AlertTriangle className="h-3 w-3" />
                        法定时效红线
                      </>
                    ) : ms.priority === 'HIGH' ? (
                      '高优先级'
                    ) : (
                      '常规节点'
                    )}
                  </Badge>
                  <span className="text-xs text-[#697386]">{ms.stageName}</span>
                  {ms.sourceProposalId && (
                    <Badge variant="brass" title={`来源提案 ${ms.sourceProposalId}`}>
                      <Sparkles className="h-3 w-3" />
                      AI 审批溯源
                    </Badge>
                  )}
                </div>

                <div
                  className={cn(
                    'text-sm font-semibold leading-snug',
                    ms.status === 'COMPLETED'
                      ? 'line-through text-[#697386]'
                      : 'text-[#0A2540]',
                  )}
                >
                  {ms.title}
                </div>

                <div className="flex items-center justify-between pt-1">
                  <span className="font-data text-xs text-[#425466] flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-[#8792A2]" />
                    截止日：{formatDate(ms.dueDate)}
                  </span>
                  <Button
                    size="sm"
                    variant={ms.status === 'COMPLETED' ? 'outline' : 'emerald'}
                    onClick={() => onToggleMilestone(ms)}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {ms.status === 'COMPLETED' ? '已完成' : '标记完成'}
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
