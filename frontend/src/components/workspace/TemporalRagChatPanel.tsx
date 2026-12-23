import React, { useRef, useState } from 'react';
import { Calendar, Send, ShieldCheck, Sparkles, Trash2 } from 'lucide-react';
import { Badge, Button, Card, CardHeader, CardTitle, Input } from '@/components/ui/primitives';
import { cn } from '@/lib/utils';
import type { CitationItem } from '@/types/api';

export interface WorkspaceChatMessage {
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

interface TemporalRagChatPanelProps {
  asOfDate: string;
  onChangeAsOfDate: (date: string) => void;
  includeStatutes: boolean;
  onToggleStatutes: (val: boolean) => void;
  useCache: boolean;
  onToggleCache: (val: boolean) => void;
  messages: WorkspaceChatMessage[];
  streaming: boolean;
  onSendQuery: (query: string) => void;
  onClearCache: () => void;
  onCitationClick: (cit: CitationItem) => void;
  onJumpByLabel: (label: string, citations?: CitationItem[]) => void;
}

export function TemporalRagChatPanel({
  asOfDate,
  onChangeAsOfDate,
  includeStatutes,
  onToggleStatutes,
  useCache,
  onToggleCache,
  messages,
  streaming,
  onSendQuery,
  onClearCache,
  onCitationClick,
  onJumpByLabel,
}: TemporalRagChatPanelProps) {
  const [chatInput, setChatInput] = useState('');
  const [expandedStatuteId, setExpandedStatuteId] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const handleCitation = (cit: CitationItem) => {
    if (cit.source_type === 'STATUTE') {
      setExpandedStatuteId((prev) => (prev === cit.source_id ? null : cit.source_id));
      return;
    }
    onCitationClick(cit);
  };

  const renderRichAnswer = (msg: WorkspaceChatMessage) => {
    const parts = msg.content.split(/(\[[^\]]+\])/g);
    return (
      <div className="whitespace-pre-wrap text-[13.5px] leading-[1.75] text-[#0A2540]">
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
                onClick={() => onJumpByLabel(inner, msg.citations)}
                className={cn(
                  'mx-0.5 inline-flex items-center rounded-md px-1.5 py-0.5 font-data text-[11px] font-semibold transition-colors cursor-pointer',
                  isVerified
                    ? 'bg-[#FDF6E7] text-[#9A6B21] border border-[#F2DCAD] hover:bg-[#B47B2B] hover:text-white'
                    : 'bg-[#F1F5F9] text-[#425466] border border-[#DCE3EC]',
                )}
                title="点击定位左侧原文段落或展开法条"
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
    <Card className="xl:col-span-7 flex flex-col overflow-hidden h-[700px]">
      <CardHeader className="flex-col items-stretch gap-3 bg-[#F9FBFD]">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4.5 w-4.5 text-[#B47B2B]" />
            时态法律检索与智能审理对话
          </CardTitle>
          <Button
            size="sm"
            variant="ghost"
            onClick={onClearCache}
            title="清空语义缓存以对比冷热响应延迟"
          >
            <Trash2 className="h-3.5 w-3.5" />
            清空缓存
          </Button>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="flex items-center gap-1.5 text-xs font-medium text-[#425466]">
              <Calendar className="h-3.5 w-3.5 text-[#5469D4]" />
              适用基准日
            </span>
            <Input
              type="date"
              value={asOfDate}
              onChange={(e) => onChangeAsOfDate(e.target.value)}
              className="h-8 w-36 text-xs font-data"
            />
            <div className="inline-flex rounded-lg border border-[#E3E8EE] bg-white p-0.5 text-[11px]">
              <button
                type="button"
                onClick={() => onChangeAsOfDate('2023-05-01')}
                className={cn(
                  'rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer',
                  asOfDate === '2023-05-01'
                    ? 'bg-[#EEF2FF] text-[#3B4FB8]'
                    : 'text-[#697386] hover:text-[#0A2540]',
                )}
              >
                旧公司法 (2023)
              </button>
              <button
                type="button"
                onClick={() => onChangeAsOfDate('2025-05-01')}
                className={cn(
                  'rounded-md px-2.5 py-1 font-medium transition-colors cursor-pointer',
                  asOfDate === '2025-05-01'
                    ? 'bg-[#EEF2FF] text-[#3B4FB8]'
                    : 'text-[#697386] hover:text-[#0A2540]',
                )}
              >
                新公司法 (2025)
              </button>
            </div>
          </div>

          <div className="flex items-center gap-4 text-xs text-[#425466]">
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={includeStatutes}
                onChange={(e) => onToggleStatutes(e.target.checked)}
                className="accent-[#5469D4]"
              />
              联合法规库
            </label>
            <label className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={useCache}
                onChange={(e) => onToggleCache(e.target.checked)}
                className="accent-[#5469D4]"
              />
              语义缓存
            </label>
          </div>
        </div>
      </CardHeader>

      <div className="flex-1 overflow-y-auto p-5 space-y-4 lex-scroll bg-[#F6F9FC]/60">
        {messages.length === 0 ? (
          <div className="mx-auto max-w-xl py-8 space-y-5">
            <div className="text-center space-y-2">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-[#EEF2FF] text-[#4F46E5]">
                <Sparkles className="h-5 w-5" />
              </div>
              <h4 className="font-legal text-lg font-bold text-[#0A2540]">
                开始案件法律检索与条款审理
              </h4>
              <p className="text-xs leading-relaxed text-[#697386]">
                基于当前案发基准日自动匹配有效法条，点击回答中的引用标签即可在左侧原文触发 3 秒金色高亮。
              </p>
            </div>
            <div className="space-y-2.5">
              {QUICK_PROMPTS.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => onSendQuery(item.query)}
                  className="w-full rounded-xl border border-[#E3E8EE] bg-white p-4 text-left transition-all hover:border-[#5469D4] hover:bg-[#F9FBFF] lex-card-shadow-hover cursor-pointer"
                >
                  <div className="text-[13.5px] font-semibold text-[#0A2540]">{item.label}</div>
                  <div className="mt-1 text-xs leading-relaxed text-[#697386]">{item.query}</div>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={cn(
                'rounded-2xl p-4 sm:p-5',
                msg.role === 'user'
                  ? 'ml-10 bg-[#0A2540] text-white'
                  : 'mr-4 border border-[#E3E8EE] bg-white lex-card-shadow',
              )}
            >
              {msg.role === 'user' ? (
                <div>
                  <div className="text-[13.5px] leading-relaxed">{msg.content}</div>
                  <div className="mt-1.5 font-data text-[11px] text-[#94A3B8]">
                    适用基准日：{msg.asOfDate}
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  {msg.rlsBlockedNotice && (
                    <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs text-[#C81E1E]">
                      <ShieldCheck className="mr-1.5 inline h-4 w-4" />
                      {msg.rlsBlockedNotice}
                    </div>
                  )}

                  {msg.streaming && !msg.content ? (
                    <div className="text-sm text-[#697386] animate-pulse">
                      正在检索本案卷宗与有效法规并生成可溯源回答...
                    </div>
                  ) : (
                    renderRichAnswer(msg)
                  )}

                  {msg.citations && msg.citations.length > 0 && (
                    <div className="border-t border-[#EEF2F6] pt-3 space-y-2">
                      <div className="text-[11px] font-semibold text-[#697386]">
                        引用来源依据（点击卷宗定位左侧原文 · 点击法条展开条文）
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {msg.citations.map((cit) => {
                          const isDoc = cit.source_type === 'CASE_DOC';
                          const isExpanded = expandedStatuteId === cit.source_id;
                          return (
                            <button
                              key={`${msg.id}-${cit.source_id}`}
                              type="button"
                              onClick={() => handleCitation(cit)}
                              className={cn(
                                'inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-all cursor-pointer',
                                isDoc
                                  ? 'border-[#F2DCAD] bg-[#FDF6E7] text-[#9A6B21] hover:bg-[#B47B2B] hover:text-white'
                                  : isExpanded
                                    ? 'border-[#5469D4] bg-[#5469D4] text-white'
                                    : 'border-[#DCE3EC] bg-[#F9FBFD] text-[#0A2540] hover:border-[#5469D4]',
                              )}
                            >
                              <span>{isDoc ? '📍' : '⚖️'}</span>
                              <span>{cit.citation_label}</span>
                              <span className="font-data text-[10.5px] opacity-75">
                                {cit.rerank_score.toFixed(2)}
                              </span>
                            </button>
                          );
                        })}
                      </div>

                      {msg.citations.map(
                        (cit) =>
                          cit.source_type === 'STATUTE' &&
                          expandedStatuteId === cit.source_id && (
                            <div
                              key={`exp-${cit.source_id}`}
                              className="rounded-xl border border-[#DCE3EC] bg-[#F9FBFD] p-3.5 text-xs text-[#425466]"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2 font-semibold text-[#0A2540]">
                                <span>
                                  《{cit.law_name}》{cit.version_tag} · {cit.article_no}
                                </span>
                                <Badge variant="jade">基准日 {msg.asOfDate} 有效</Badge>
                              </div>
                              <p className="mt-1.5 leading-relaxed">{cit.content}</p>
                            </div>
                          ),
                      )}
                    </div>
                  )}

                  {!msg.streaming && (
                    <div className="flex flex-wrap items-center gap-2.5 border-t border-[#EEF2F6] pt-2.5 font-data text-[11px] text-[#697386]">
                      <span
                        className={cn(
                          'rounded-full px-2.5 py-0.5',
                          msg.cacheHit
                            ? 'bg-[#ECFDF5] text-[#0E7C66] font-semibold'
                            : 'bg-[#F1F5F9] text-[#425466]',
                        )}
                      >
                        {msg.cacheHit
                          ? `Redis ${msg.cacheMode} (${msg.latencyMs ?? 0}ms · 0 Token)`
                          : `PG 混合检索 (${msg.latencyMs ?? 0}ms)`}
                      </span>
                      {msg.verifiedLabels && (
                        <span>已核验引用 {msg.verifiedLabels.length} 处</span>
                      )}
                      {msg.strippedLabels && msg.strippedLabels.length > 0 && (
                        <span className="text-[#C81E1E]">
                          已拦截幻觉引用 {msg.strippedLabels.length} 处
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

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!chatInput.trim()) return;
          onSendQuery(chatInput);
          setChatInput('');
        }}
        className="border-t border-[#EEF2F6] bg-white p-4 flex items-center gap-3"
      >
        <Input
          value={chatInput}
          onChange={(e) => setChatInput(e.target.value)}
          placeholder="输入法律问题或条款审理指令，支持实时流式作答与原文溯源..."
          disabled={streaming}
        />
        <Button
          type="submit"
          variant="brand"
          disabled={streaming || !chatInput.trim()}
          className="h-10 px-5"
        >
          <Send className="h-4 w-4" />
          发送
        </Button>
      </form>
    </Card>
  );
}
