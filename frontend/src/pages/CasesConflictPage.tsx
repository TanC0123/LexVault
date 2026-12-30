import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from '@xyflow/react';
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CheckCircle2,
  ClipboardList,
  Lock,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { DEFENSE_GUIDES, GOLDEN_ENTITIES, type ModuleKey } from '@/lib/defenseConfig';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DefenseGuideStrip,
  Input,
  PageHero,
  Select,
  SubTabs,
} from '@/components/ui/primitives';
import { cn, formatDateTime, relationTypeLabel } from '@/lib/utils';
import type {
  CaseIntakeResponse,
  CaseSummary,
  ClientResponse,
  ConflictCheckRecord,
  ConflictHitPath,
  EntityRelationResponse,
} from '@/types/api';

interface CasesConflictPageProps {
  onOpenCaseWorkspace: (caseId: string) => void;
  onNavigate: (next: ModuleKey) => void;
}

const AVATAR_PALETTE = [
  'bg-[#635BFF] text-white',
  'bg-[#EC4899] text-white',
  'bg-[#F59E0B] text-white',
  'bg-[#0E7C66] text-white',
  'bg-[#3B82F6] text-white',
];

function genCaseNo(prefix = 'LX-2026-INT') {
  return `${prefix}-${Math.floor(1000 + Math.random() * 9000)}`;
}

function parseConflictPaths(raw: unknown): ConflictHitPath[] {
  if (!raw) return [];
  if (Array.isArray(raw)) return raw as ConflictHitPath[];
  if (typeof raw === 'object' && raw !== null) {
    const obj = raw as Record<string, unknown>;
    if (Array.isArray(obj.hits)) return obj.hits as ConflictHitPath[];
    if (Array.isArray(obj.paths)) return obj.paths as ConflictHitPath[];
    return [obj as ConflictHitPath];
  }
  return [];
}

function extractEntityNameFromStep(step: string): string {
  const parts = step.split('->');
  return parts[parts.length - 1].trim();
}

function formatRelationStep(step: string): string {
  return step
    .replace(/^PARENT_SUBSIDIARY\s*->\s*/i, '母子控股 → ')
    .replace(/^ACTUAL_CONTROLLER\s*->\s*/i, '实控人 → ')
    .replace(/^AFFILIATE\s*->\s*/i, '关联方 → ')
    .replace(/^GUARANTOR\s*->\s*/i, '担保方 → ')
    .replace(/^SPOUSE\s*->\s*/i, '配偶关联 → ');
}

function conflictReasonLabel(reason?: string): string {
  switch (reason) {
    case 'OPPONENT_IS_EXISTING_CLIENT':
      return '拟相对方命中本所在办老客户（或其股权关联方）';
    case 'CLIENT_IS_EXISTING_OPPONENT':
      return '拟委托方正处于本所在办案对手方（或其股权关联方）';
    default:
      return reason || '命中利益冲突规则';
  }
}

export function CasesConflictPage({ onOpenCaseWorkspace, onNavigate }: CasesConflictPageProps) {
  const { sessionEpoch } = useAuth();
  const [section, setSection] = useState<'intake' | 'registry'>('intake');
  const [clients, setClients] = useState<ClientResponse[]>([]);
  const [activeCases, setActiveCases] = useState<CaseSummary[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<ClientResponse[] | null>(null);
  const [relations, setRelations] = useState<EntityRelationResponse[]>([]);
  const [checks, setChecks] = useState<ConflictCheckRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [bannerError, setBannerError] = useState<string | null>(null);

  const [selectedPreset, setSelectedPreset] = useState<string>('2hop');
  const [caseNo, setCaseNo] = useState(() => genCaseNo('LX-2026-BLK'));
  const [title, setTitle] = useState('宏远精密诉星河机器人（关联子公司）货款纠纷案');
  const [caseType, setCaseType] = useState('COMMERCIAL_LITIGATION');
  const [clientEntityId, setClientEntityId] = useState<string>(GOLDEN_ENTITIES.HONGYUAN);
  const [opponentEntityId, setOpponentEntityId] = useState<string>(GOLDEN_ENTITIES.XINGHE_ROBOT);
  const [isConfidential, setIsConfidential] = useState(false);
  const [submittingIntake, setSubmittingIntake] = useState(false);
  const [intakeResult, setIntakeResult] = useState<CaseIntakeResponse | null>(null);

  const [activeRegistryTab, setActiveRegistryTab] = useState<'checks' | 'clients' | 'relations'>(
    'checks',
  );

  const loadAll = useCallback(async () => {
    setLoading(true);
    setBannerError(null);
    try {
      const [cList, rList, chkList, caseList] = await Promise.all([
        api.listClients(undefined, 80),
        api.listRelations(),
        api.listConflictChecks(25),
        api.listCases().catch(() => [] as CaseSummary[]),
      ]);
      setClients(cList);
      setRelations(rList);
      setChecks(chkList);
      setActiveCases(caseList.filter((cs) => cs.status === 'ACTIVE' || cs.status === 'DRAFT'));
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '加载客户与利益冲突数据失败');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setIntakeResult(null);
    loadAll();
  }, [loadAll, sessionEpoch]);

  const handleFuzzySearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) {
      setSearchResults(null);
      return;
    }
    try {
      const res = await api.listClients(searchQuery.trim(), 30);
      setSearchResults(res);
      setActiveRegistryTab('clients');
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : 'pg_trgm 模糊查重失败');
    }
  };

  const handleIntakeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBannerError(null);
    setSubmittingIntake(true);
    try {
      const res = await api.intakeCase({
        caseNo: caseNo.trim(),
        title: title.trim(),
        caseType,
        clientEntityId,
        opponentEntityId,
        isConfidential,
      });
      setIntakeResult(res);
      setCaseNo(genCaseNo('LX-2026-COM'));
      setChecks(await api.listConflictChecks(25));
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '利益冲突核查提交失败');
    } finally {
      setSubmittingIntake(false);
    }
  };

  const applyPreset = (preset: '2hop' | 'confidential' | 'clear') => {
    setSelectedPreset(preset);
    setIntakeResult(null);
    if (preset === '2hop') {
      setClientEntityId(GOLDEN_ENTITIES.HONGYUAN);
      setOpponentEntityId(GOLDEN_ENTITIES.XINGHE_ROBOT);
      setTitle('宏远精密诉星河机器人（关联子公司）货款纠纷案');
      setCaseType('COMMERCIAL_LITIGATION');
      setIsConfidential(false);
      setCaseNo(genCaseNo('LX-2026-BLK'));
    } else if (preset === 'confidential') {
      setClientEntityId(GOLDEN_ENTITIES.YUNDIAN);
      setOpponentEntityId(GOLDEN_ENTITIES.BLUE_WHALE);
      setTitle('云巅半导体反收购蓝鲸资本合规咨询案');
      setCaseType('M_AND_A');
      setIsConfidential(false);
      setCaseNo(genCaseNo('LX-2026-SEC'));
    } else {
      setClientEntityId(GOLDEN_ENTITIES.CHENXI);
      setOpponentEntityId(GOLDEN_ENTITIES.DINGSHENG);
      setTitle('晨曦新能源与鼎盛物流长期运输框架协议纠纷案');
      setCaseType('COMMERCIAL_LITIGATION');
      setIsConfidential(false);
      setCaseNo(genCaseNo('LX-2026-CLR'));
    }
  };

  const conflictHits = useMemo(
    () => parseConflictPaths(intakeResult?.conflictPaths),
    [intakeResult],
  );

  // Build maps of currently visible active-case clients & opponents (strictly RLS-filtered!)
  const { activeClientCaseMap, activeOpponentCaseMap, goldenVisibleCases } = useMemo(() => {
    const cMap = new Map<string, CaseSummary>();
    const oMap = new Map<string, CaseSummary>();
    for (const cs of activeCases) {
      if (cs.clientEntityId && !cMap.has(cs.clientEntityId)) cMap.set(cs.clientEntityId, cs);
      if (cs.opponentEntityId && !oMap.has(cs.opponentEntityId)) oMap.set(cs.opponentEntityId, cs);
    }
    const golden = activeCases
      .filter((cs) => !cs.caseId.startsWith('a000000'))
      .slice(0, 4);
    return {
      activeClientCaseMap: cMap,
      activeOpponentCaseMap: oMap,
      goldenVisibleCases: golden.length > 0 ? golden : activeCases.slice(0, 3),
    };
  }, [activeCases]);

  const highlightedEntityIds = useMemo(() => {
    const ids = new Set<string>();
    if (intakeResult?.resultStatus === 'CONFLICT_BLOCKED') {
      ids.add(clientEntityId);
      ids.add(opponentEntityId);
      for (const hit of conflictHits) {
        if (Array.isArray(hit.path_ids)) {
          for (const id of hit.path_ids) ids.add(String(id));
        }
        const rawSteps = [
          ...(Array.isArray(hit.path_names) ? hit.path_names : []),
          ...(Array.isArray(hit.relation_path) ? hit.relation_path : []),
        ];
        for (const step of rawSteps) {
          const cleanName = extractEntityNameFromStep(String(step));
          const match = clients.find((c) => c.legalName === cleanName);
          if (match) ids.add(match.entityId);
        }
      }
    }
    return ids;
  }, [intakeResult, conflictHits, clientEntityId, opponentEntityId, clients]);

  const { rfNodes, rfEdges } = useMemo(() => {
    const visibleClientMap = new Map<string, ClientResponse>();
    for (const c of clients) {
      if (
        c.entityId.startsWith('33333333-') ||
        c.entityId === clientEntityId ||
        c.entityId === opponentEntityId ||
        highlightedEntityIds.has(c.entityId)
      ) {
        visibleClientMap.set(c.entityId, c);
      }
    }
    for (const c of clients) {
      if (visibleClientMap.size >= 12) break;
      if (!visibleClientMap.has(c.entityId)) visibleClientMap.set(c.entityId, c);
    }
    const graphClients = Array.from(visibleClientMap.values());
    const graphRelations = relations.filter(
      (r) => visibleClientMap.has(r.fromEntityId) && visibleClientMap.has(r.toEntityId),
    );

    const hasIncoming = new Set(graphRelations.map((r) => r.toEntityId));
    const hasOutgoing = new Set(graphRelations.map((r) => r.fromEntityId));

    const parents: ClientResponse[] = [];
    const children: ClientResponse[] = [];
    const standalone: ClientResponse[] = [];

    for (const c of graphClients) {
      if (hasOutgoing.has(c.entityId) && !hasIncoming.has(c.entityId)) parents.push(c);
      else if (hasIncoming.has(c.entityId)) children.push(c);
      else standalone.push(c);
    }

    const orderedRows = [parents, children, standalone].filter((row) => row.length > 0);
    const nodes: Node[] = [];
    let currentY = 28;

    orderedRows.forEach((row) => {
      const cols = Math.min(row.length, 4);
      row.forEach((client, idx) => {
        const col = idx % cols;
        const subRow = Math.floor(idx / cols);
        const isConflict = highlightedEntityIds.has(client.entityId);
        const isSelectedParty =
          client.entityId === clientEntityId || client.entityId === opponentEntityId;
        const existingClientCase = activeClientCaseMap.get(client.entityId);
        const existingOpponentCase = activeOpponentCaseMap.get(client.entityId);

        nodes.push({
          id: client.entityId,
          position: { x: 24 + col * 245, y: currentY + subRow * 124 },
          data: {
            label: (
              <div className="text-left">
                <div className="flex items-center justify-between gap-1.5">
                  <span className="text-xs font-semibold leading-snug text-[#0A2540] truncate max-w-[170px]">
                    {client.legalName}
                  </span>
                  {isConflict && (
                    <span className="inline-block h-2 w-2 rounded-full bg-[#DF1B41] shrink-0" />
                  )}
                </div>
                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1 text-[11px] text-[#697386]">
                  <span className="truncate max-w-[100px]">{client.industry || client.entityType}</span>
                  <div className="flex flex-wrap items-center gap-1">
                    {existingClientCase && (
                      <span
                        title={`本所在办老客户（${existingClientCase.caseNo}）`}
                        className="rounded-full bg-[#ECFDF5] border border-[#A7F3D0] px-1.5 py-0.2 text-[9.5px] font-semibold text-[#0E7C66]"
                      >
                        本所在办客户
                      </span>
                    )}
                    {existingOpponentCase && !existingClientCase && (
                      <span
                        title={`本所在办案对手方（${existingOpponentCase.caseNo}）`}
                        className="rounded-full bg-[#FEF2F2] border border-[#FECACA] px-1.5 py-0.2 text-[9.5px] font-semibold text-[#B91C1C]"
                      >
                        在办案对手
                      </span>
                    )}
                    {client.entityId === clientEntityId && (
                      <span className="rounded-full bg-[#EEF2FF] px-1.5 py-0.2 text-[9.5px] font-semibold text-[#4F46E5]">
                        拟委托方
                      </span>
                    )}
                    {client.entityId === opponentEntityId && (
                      <span className="rounded-full bg-[#FDF6E7] px-1.5 py-0.2 text-[9.5px] font-semibold text-[#9A6B21]">
                        拟相对方
                      </span>
                    )}
                  </div>
                </div>
              </div>
            ),
          },
          style: {
            width: 224,
            padding: '10px 12px',
            borderRadius: 12,
            background: isConflict
              ? '#FEF2F2'
              : existingClientCase
                ? '#F4FBF8'
                : isSelectedParty
                  ? '#FFFDF8'
                  : '#FFFFFF',
            border: isConflict
              ? '2px solid #DF1B41'
              : existingClientCase
                ? '1.5px solid #10B981'
                : isSelectedParty
                  ? '1.5px solid #635BFF'
                  : '1px solid #E3E8EE',
            boxShadow: isConflict
              ? '0 0 0 4px rgba(223, 27, 65, 0.12)'
              : '0 2px 6px rgba(10, 37, 64, 0.05)',
          },
        });
      });
      currentY += Math.ceil(row.length / Math.min(row.length, 4)) * 126 + 32;
    });

    const edges: Edge[] = graphRelations.map((rel) => {
      const isConflictEdge =
        highlightedEntityIds.has(rel.fromEntityId) && highlightedEntityIds.has(rel.toEntityId);
      const label = `${relationTypeLabel(rel.relationType)}${rel.equityRatio != null ? ` ${rel.equityRatio}%` : ''}`;
      return {
        id: rel.relationId,
        source: rel.fromEntityId,
        target: rel.toEntityId,
        label,
        animated: isConflictEdge,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isConflictEdge ? '#DF1B41' : '#635BFF',
        },
        style: {
          stroke: isConflictEdge ? '#DF1B41' : '#94A3B8',
          strokeWidth: isConflictEdge ? 2.4 : 1.5,
        },
        labelStyle: {
          fontSize: 10.5,
          fill: isConflictEdge ? '#C81E1E' : '#425466',
          fontWeight: 600,
        },
        labelBgStyle: {
          fill: isConflictEdge ? '#FEF2F2' : '#FFFFFF',
          fillOpacity: 0.96,
        },
      };
    });

    if (
      intakeResult?.resultStatus === 'CONFLICT_BLOCKED' &&
      clientEntityId &&
      opponentEntityId &&
      clientEntityId !== opponentEntityId
    ) {
      edges.push({
        id: 'virtual-conflict-pair',
        source: clientEntityId,
        target: opponentEntityId,
        label: '利益冲突拦截',
        animated: true,
        style: { stroke: '#DF1B41', strokeWidth: 2, strokeDasharray: '6 4' },
        labelStyle: { fontSize: 10.5, fill: '#FFFFFF', fontWeight: 700 },
        labelBgStyle: { fill: '#DF1B41', rx: 6, ry: 6 },
      });
    }

    return { rfNodes: nodes, rfEdges: edges };
  }, [
    clients,
    relations,
    highlightedEntityIds,
    clientEntityId,
    opponentEntityId,
    intakeResult,
    activeClientCaseMap,
    activeOpponentCaseMap,
  ]);

  const displayedClients = searchResults ?? clients;
  const guide = DEFENSE_GUIDES.conflicts;

  return (
    <div className="space-y-6">
      <PageHero
        eyebrow="案件立项与股权风控"
        title="利益冲突 3 跳穿透雷达"
        description="受理立项前由数据库递归遍历 3 跳母子公司股权与关联图谱（内置环路免疫）；命中绝密在办案时自动执行保密墙脱敏拦截。"
        actions={
          <Button variant="outline" onClick={loadAll} disabled={loading}>
            <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />
            刷新图谱
          </Button>
        }
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <SubTabs
            value={section}
            onChange={setSection}
            items={[
              { id: 'intake', label: '股权穿透与立项核查', icon: ShieldAlert },
              {
                id: 'registry',
                label: '模糊查重与审查台账',
                icon: ClipboardList,
                badge: checks.length,
              },
            ]}
          />

          <div className="hidden md:flex items-center gap-4 text-xs text-[#697386]">
            <span>
              已加载主体 <strong className="font-data text-[#0A2540]">{clients.length}</strong>
            </span>
            <span className="h-3.5 w-px bg-[#E3E8EE]" />
            <span>
              股权关联边 <strong className="font-data text-[#0A2540]">{relations.length}</strong>
            </span>
          </div>
        </div>
      </PageHero>

      <DefenseGuideStrip
        summary={guide.summary}
        steps={guide.steps}
        nextStepLabel={guide.nextModule?.label}
        onNextStep={guide.nextModule ? () => onNavigate(guide.nextModule!.key) : undefined}
      />

      {bannerError && (
        <div className="flex items-center justify-between rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-5 py-3.5 text-sm text-[#C81E1E]">
          <span>{bannerError}</span>
          <button
            type="button"
            onClick={() => setBannerError(null)}
            className="text-xs font-medium underline cursor-pointer"
          >
            关闭
          </button>
        </div>
      )}

      {section === 'intake' ? (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          <Card className="xl:col-span-7 overflow-hidden">
            <CardHeader className="flex-wrap">
              <div className="flex items-center gap-2.5">
                <Building2 className="h-4.5 w-4.5 text-[#635BFF]" />
                <CardTitle>全所客户股权与关联方穿透图谱</CardTitle>
              </div>
              <div className="flex flex-wrap items-center gap-3.5 text-xs text-[#697386]">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#10B981]" />
                  本所在办客户
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#DF1B41]" />
                  冲突穿透路径
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#635BFF]" />
                  当前拟立项双方
                </span>
              </div>
            </CardHeader>
            <div className="h-[460px] w-full bg-[#F9FBFD]">
              <ReactFlow
                nodes={rfNodes}
                edges={rfEdges}
                fitView
                fitViewOptions={{ padding: 0.16 }}
                nodesConnectable={false}
              >
                <Background color="#CBD5E1" gap={22} size={1} />
                <Controls showInteractive={false} />
              </ReactFlow>
            </div>
            {/* Active Case Baseline Strip (strictly RLS-visible!) */}
            <div className="border-t border-[#EEF2F6] bg-[#F9FBFD] px-5 py-3.5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold text-[#425466]">
                <span>当前律师可见在办案件（利益冲突比对基准 · 受 RLS 隔离）</span>
                <span className="font-normal text-[#8792A2]">
                  立项时存储过程将同时扫描全所含绝密案并自动脱敏
                </span>
              </div>
              <div className="space-y-1.5">
                {goldenVisibleCases.map((cs) => (
                  <div
                    key={cs.caseId}
                    className="flex flex-wrap items-center gap-2 rounded-lg border border-[#E3E8EE] bg-white px-3 py-1.5 text-xs"
                  >
                    <span className="font-data font-semibold text-[#0A2540]">{cs.caseNo}</span>
                    {cs.isConfidential && <Badge variant="crimson">绝密</Badge>}
                    <span className="text-[#425466]">
                      本所代理{' '}
                      <strong className="text-[#0E7C66]">{cs.clientName}</strong>
                      {cs.opponentName && (
                        <>
                          {' '}
                          诉 <strong className="text-[#B91C1C]">{cs.opponentName}</strong>
                        </>
                      )}
                    </span>
                    <span className="text-[11px] text-[#8792A2] truncate max-w-[260px]">
                      （{cs.title}）
                    </span>
                  </div>
                ))}
                {goldenVisibleCases.length === 0 && (
                  <div className="text-xs text-[#8792A2]">
                    当前角色下暂无可见在办案（绝密案已由 PostgreSQL RLS 隐藏，冲突核查仍由内核脱敏校验）
                  </div>
                )}
              </div>
            </div>
          </Card>

          <Card className="xl:col-span-5">
            <CardHeader className="flex-wrap">
              <CardTitle className="flex items-center gap-2">
                <ShieldAlert className="h-4.5 w-4.5 text-[#F59E0B]" />
                利益冲突核查与立项申请
              </CardTitle>
              <Badge variant="outline">WITH RECURSIVE</Badge>
            </CardHeader>

            <CardContent className="space-y-5">
              <div className="rounded-xl border border-[#E3E8EE] bg-[#F9FBFD] p-3.5">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="flex items-center gap-1.5 text-xs font-semibold text-[#425466]">
                    <Sparkles className="h-3.5 w-3.5 text-[#635BFF]" />
                    典型演练场景快捷填入
                  </span>
                  <span className="text-[11px] text-[#8792A2]">一键切换</span>
                </div>
                <Select
                  value={selectedPreset}
                  onChange={(e) => {
                    const v = e.target.value as '2hop' | 'confidential' | 'clear';
                    if (v) applyPreset(v);
                  }}
                  className="h-9 text-xs"
                >
                  <option value="2hop">场景 1：2 跳母子公司股权穿透拦截（宏远精密 vs 星河机器人）</option>
                  <option value="confidential">场景 2：命中绝密并购案保密墙脱敏拦截（云巅半导体 vs 蓝鲸资本）</option>
                  <option value="clear">场景 3：无利益冲突正常受理立项（晨曦新能源 vs 鼎盛物流）</option>
                </Select>
              </div>

              <form onSubmit={handleIntakeSubmit} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                      拟委托方 (Client)
                    </label>
                    <Select
                      value={clientEntityId}
                      onChange={(e) => setClientEntityId(e.target.value)}
                    >
                      {clients.map((c) => (
                        <option key={c.entityId} value={c.entityId}>
                          {c.legalName}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                      拟相对方 (Opponent)
                    </label>
                    <Select
                      value={opponentEntityId}
                      onChange={(e) => setOpponentEntityId(e.target.value)}
                    >
                      {clients.map((c) => (
                        <option key={c.entityId} value={c.entityId}>
                          {c.legalName}
                        </option>
                      ))}
                    </Select>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-[#425466]">案号</label>
                    <Input value={caseNo} onChange={(e) => setCaseNo(e.target.value)} required />
                  </div>
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                      业务类型
                    </label>
                    <Select value={caseType} onChange={(e) => setCaseType(e.target.value)}>
                      <option value="COMMERCIAL_LITIGATION">商事诉讼</option>
                      <option value="M_AND_A">并购重组</option>
                      <option value="LABOR">劳动争议</option>
                      <option value="IP">知识产权</option>
                      <option value="CORPORATE_ADVISORY">常年顾问</option>
                    </Select>
                  </div>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                    案件名称
                  </label>
                  <Input value={title} onChange={(e) => setTitle(e.target.value)} required />
                </div>

                <label className="flex items-center gap-2.5 rounded-xl border border-[#E3E8EE] bg-[#F9FBFD] px-3.5 py-2.5 text-xs text-[#425466] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isConfidential}
                    onChange={(e) => setIsConfidential(e.target.checked)}
                    className="h-4 w-4 rounded border-[#CBD5E1] accent-[#635BFF]"
                  />
                  <Lock className="h-3.5 w-3.5 text-[#F59E0B] shrink-0" />
                  <span>启用绝密案件保密墙（仅授权白名单内律师可见）</span>
                </label>

                <Button
                  type="submit"
                  variant="brand"
                  size="lg"
                  className="w-full bg-[#635BFF] hover:bg-[#4F46E5]"
                  disabled={submittingIntake}
                >
                  {submittingIntake ? '正在递归穿透核查...' : '执行利益冲突核查并立项'}
                </Button>
              </form>

              {intakeResult && (
                <div
                  className={cn(
                    'rounded-xl border p-4 text-xs space-y-3',
                    intakeResult.resultStatus === 'CLEAR'
                      ? 'border-[#A7F3D0] bg-[#ECFDF5] text-[#0E7C66]'
                      : 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]',
                  )}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 font-semibold text-[13px]">
                      {intakeResult.resultStatus === 'CLEAR' ? (
                        <CheckCircle2 className="h-4.5 w-4.5 text-[#0E7C66]" />
                      ) : (
                        <AlertTriangle className="h-4.5 w-4.5 text-[#DF1B41]" />
                      )}
                      {intakeResult.resultStatus === 'CLEAR'
                        ? '核查通过 · 案件已正式立项并授予主办权限'
                        : '利益冲突拦截 · 已阻断立项'}
                    </div>
                    {intakeResult.createdCaseId && (
                      <Button
                        size="sm"
                        variant="emerald"
                        onClick={() => onOpenCaseWorkspace(intakeResult.createdCaseId!)}
                      >
                        进入时态审理
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>

                  {conflictHits.length > 0 && (
                    <div className="space-y-2">
                      {conflictHits.map((hit, i) => {
                        const hitCaseNo = hit.conflict_case_no || hit.existing_case_no || '关联案件';
                        const hitTitle = hit.case_title || hit.existing_case_title || '';
                        const hitReason = hit.reason || hit.conflict_reason;
                        const isRedacted =
                          Boolean(hit.is_confidential) || hitTitle.includes('脱敏');
                        const steps = Array.isArray(hit.relation_path)
                          ? hit.relation_path.map((s) => formatRelationStep(String(s)))
                          : Array.isArray(hit.path_names)
                            ? hit.path_names.map((s) => String(s))
                            : [];
                        return (
                          <div
                            key={i}
                            className="rounded-lg border border-[#FECACA] bg-white p-3 text-xs text-[#7F1D1D] space-y-1.5"
                          >
                            <div className="flex flex-wrap items-center gap-2 font-semibold">
                              <span>冲突在办案：{hitCaseNo}</span>
                              {hitTitle && (
                                <>
                                  <span>·</span>
                                  <span>{hitTitle}</span>
                                </>
                              )}
                              {isRedacted && <Badge variant="crimson">保密墙已脱敏</Badge>}
                            </div>
                            <div className="text-[#991B1B]">
                              拦截原因：{conflictReasonLabel(hitReason)}
                              {typeof hit.hop_depth === 'number' && (
                                <span className="ml-1.5 font-data text-[11px] text-[#B91C1C]">
                                  （穿透深度 {hit.hop_depth} 跳）
                                </span>
                              )}
                            </div>
                            {steps.length > 0 && (
                              <div className="rounded-md bg-[#FEF2F2] px-2.5 py-1.5 font-data text-[11px] text-[#991B1B]">
                                股权穿透链路：{steps.join('  →  ')}
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      ) : (
        <Card className="overflow-hidden">
          <CardHeader className="flex-wrap gap-4">
            <SubTabs
              value={activeRegistryTab}
              onChange={setActiveRegistryTab}
              items={[
                { id: 'checks', label: '利益冲突审查记录', badge: checks.length },
                { id: 'clients', label: '客户主体名录', badge: displayedClients.length },
                { id: 'relations', label: '股权关联关系', badge: relations.length },
              ]}
            />

            <form onSubmit={handleFuzzySearch} className="flex items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#8792A2]" />
                <Input
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    if (!e.target.value.trim()) setSearchResults(null);
                  }}
                  placeholder="pg_trgm 模糊查重（如：星河）"
                  className="h-9 w-60 pl-9 text-xs"
                />
              </div>
              <Button type="submit" size="sm" variant="outline" className="h-9">
                模糊查重
              </Button>
              {searchResults && (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => {
                    setSearchQuery('');
                    setSearchResults(null);
                  }}
                >
                  清除
                </Button>
              )}
            </form>
          </CardHeader>

          <div className="overflow-x-auto">
            {activeRegistryTab === 'checks' && (
              <table className="w-full text-left text-[13px]">
                <thead className="bg-[#F9FBFD] text-xs text-[#697386] border-b border-[#EEF2F6]">
                  <tr>
                    <th className="px-6 py-3.5 font-medium">核查时间</th>
                    <th className="px-6 py-3.5 font-medium">申请律师</th>
                    <th className="px-6 py-3.5 font-medium">拟委托方 vs 相对方</th>
                    <th className="px-6 py-3.5 font-medium">裁决结果</th>
                    <th className="px-6 py-3.5 font-medium">穿透路径 / 案件入口</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F6]">
                  {checks.map((chk) => {
                    const paths = parseConflictPaths(chk.hitPaths);
                    return (
                      <tr key={chk.checkId} className="hover:bg-[#F9FBFD]">
                        <td className="px-6 py-4 font-data text-xs text-[#697386] whitespace-nowrap">
                          {formatDateTime(chk.checkedAt)}
                        </td>
                        <td className="px-6 py-4 font-medium text-[#0A2540]">
                          {chk.applicantLawyerName}
                        </td>
                        <td className="px-6 py-4">
                          <span className="font-medium text-[#0A2540]">{chk.clientEntityName}</span>
                          <span className="mx-2 text-[#8792A2]">vs</span>
                          <span className="text-[#425466]">{chk.opponentEntityName}</span>
                        </td>
                        <td className="px-6 py-4">
                          <Badge variant={chk.resultStatus === 'CLEAR' ? 'jade' : 'crimson'}>
                            {chk.resultStatus === 'CLEAR' ? '通过 CLEAR' : '拦截 BLOCKED'}
                          </Badge>
                        </td>
                        <td className="px-6 py-4 text-xs">
                          {chk.caseId ? (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => onOpenCaseWorkspace(chk.caseId!)}
                            >
                              打开卷宗审理
                            </Button>
                          ) : paths.length > 0 ? (
                            <span className="text-[#C81E1E]">
                              {paths[0].existing_case_title || JSON.stringify(paths[0])}
                            </span>
                          ) : (
                            <span className="text-[#8792A2]">—</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                  {checks.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-6 py-10 text-center text-sm text-[#697386]">
                        暂无审查记录，请在「股权穿透与立项核查」执行一次冲突核查。
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            )}

            {activeRegistryTab === 'clients' && (
              <table className="w-full text-left text-[13px]">
                <thead className="bg-[#F9FBFD] text-xs text-[#697386] border-b border-[#EEF2F6]">
                  <tr>
                    <th className="px-6 py-3.5 font-medium">主体法定名称</th>
                    <th className="px-6 py-3.5 font-medium">类型</th>
                    <th className="px-6 py-3.5 font-medium">所属行业</th>
                    <th className="px-6 py-3.5 font-medium">统一社会信用代码</th>
                    <th className="px-6 py-3.5 font-medium text-right">相似度</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F6]">
                  {displayedClients.map((c, idx) => (
                    <tr key={c.entityId} className="hover:bg-[#F9FBFD]">
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <span
                            className={cn(
                              'flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold',
                              AVATAR_PALETTE[idx % AVATAR_PALETTE.length],
                            )}
                          >
                            {c.legalName.slice(0, 1)}
                          </span>
                          <span className="font-medium text-[#0A2540]">{c.legalName}</span>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <Badge variant="outline">
                          {c.entityType === 'COMPANY' ? '企业法人' : '自然人'}
                        </Badge>
                      </td>
                      <td className="px-6 py-4 text-[#425466]">{c.industry || '—'}</td>
                      <td className="px-6 py-4 font-data text-xs text-[#697386]">
                        {c.creditCode || '—'}
                      </td>
                      <td className="px-6 py-4 text-right font-data text-xs">
                        {c.similarityScore != null ? (
                          <Badge variant="brass">{(c.similarityScore * 100).toFixed(1)}%</Badge>
                        ) : (
                          <span className="text-[#8792A2]">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {activeRegistryTab === 'relations' && (
              <table className="w-full text-left text-[13px]">
                <thead className="bg-[#F9FBFD] text-xs text-[#697386] border-b border-[#EEF2F6]">
                  <tr>
                    <th className="px-6 py-3.5 font-medium">控制 / 发起主体</th>
                    <th className="px-6 py-3.5 font-medium">关联类型</th>
                    <th className="px-6 py-3.5 font-medium">目标主体</th>
                    <th className="px-6 py-3.5 font-medium text-right">持股比例</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F6]">
                  {relations.map((r) => (
                    <tr key={r.relationId} className="hover:bg-[#F9FBFD]">
                      <td className="px-6 py-4 font-medium text-[#0A2540]">{r.fromEntityName}</td>
                      <td className="px-6 py-4">
                        <Badge variant="brass">{relationTypeLabel(r.relationType)}</Badge>
                      </td>
                      <td className="px-6 py-4 font-medium text-[#0A2540]">{r.toEntityName}</td>
                      <td className="px-6 py-4 text-right font-data text-xs text-[#425466]">
                        {r.equityRatio != null ? `${r.equityRatio}%` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </Card>
      )}
    </div>
  );
}
