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
  GitBranch,
  Lock,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
  Zap,
} from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Modal,
  Select,
} from '@/components/ui/primitives';
import { cn, formatDateTime, relationTypeLabel } from '@/lib/utils';
import type {
  CaseIntakeResponse,
  ClientResponse,
  ConcurrentDemoResponse,
  ConflictCheckRecord,
  ConflictHitPath,
  EntityRelationResponse,
} from '@/types/api';

interface CasesConflictPageProps {
  onOpenCaseWorkspace: (caseId: string) => void;
}

const DEMO_ENTITIES = {
  XINGHE_TECH: '33333333-3333-3333-3333-333333333301',
  XINGHE_ROBOT: '33333333-3333-3333-3333-333333333302',
  HONGYUAN: '33333333-3333-3333-3333-333333333303',
  BLUE_WHALE: '33333333-3333-3333-3333-333333333304',
  YUNDIAN: '33333333-3333-3333-3333-333333333305',
  CHENXI: '33333333-3333-3333-3333-333333333308',
  DINGSHENG: '33333333-3333-3333-3333-333333333309',
};

function genCaseNo(prefix = 'LX-2026-INT') {
  const rand = Math.floor(1000 + Math.random() * 9000);
  return `${prefix}-${rand}`;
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

export function CasesConflictPage({ onOpenCaseWorkspace }: CasesConflictPageProps) {
  const { sessionEpoch } = useAuth();
  const [clients, setClients] = useState<ClientResponse[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<ClientResponse[] | null>(null);
  const [relations, setRelations] = useState<EntityRelationResponse[]>([]);
  const [checks, setChecks] = useState<ConflictCheckRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [bannerError, setBannerError] = useState<string | null>(null);

  // Intake form state
  const [caseNo, setCaseNo] = useState(() => genCaseNo('LX-2026-COM'));
  const [title, setTitle] = useState('星河机器人诉宏远精密供应链违约案');
  const [caseType, setCaseType] = useState('COMMERCIAL_LITIGATION');
  const [clientEntityId, setClientEntityId] = useState(DEMO_ENTITIES.XINGHE_ROBOT);
  const [opponentEntityId, setOpponentEntityId] = useState(DEMO_ENTITIES.HONGYUAN);
  const [isConfidential, setIsConfidential] = useState(false);
  const [submittingIntake, setSubmittingIntake] = useState(false);
  const [intakeResult, setIntakeResult] = useState<CaseIntakeResponse | null>(null);

  // Concurrent race demo state
  const [raceEntityA, setRaceEntityA] = useState(DEMO_ENTITIES.CHENXI);
  const [raceEntityB, setRaceEntityB] = useState(DEMO_ENTITIES.DINGSHENG);
  const [runningRace, setRunningRace] = useState(false);
  const [raceResult, setRaceResult] = useState<ConcurrentDemoResponse | null>(null);

  // Modals
  const [clientModalOpen, setClientModalOpen] = useState(false);
  const [newClientName, setNewClientName] = useState('');
  const [newClientType, setNewClientType] = useState<'COMPANY' | 'INDIVIDUAL'>('COMPANY');
  const [newClientIndustry, setNewClientIndustry] = useState('');
  const [newClientCreditCode, setNewClientCreditCode] = useState('');

  const [relModalOpen, setRelModalOpen] = useState(false);
  const [relFromId, setRelFromId] = useState('');
  const [relToId, setRelToId] = useState('');
  const [relType, setRelType] = useState('PARENT_SUBSIDIARY');
  const [relEquity, setRelEquity] = useState('60');

  const [activeBottomTab, setActiveBottomTab] = useState<'checks' | 'clients' | 'relations'>('checks');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setBannerError(null);
    try {
      const [cList, rList, chkList] = await Promise.all([
        api.listClients(undefined, 80),
        api.listRelations(),
        api.listConflictChecks(25),
      ]);
      setClients(cList);
      setRelations(rList);
      setChecks(chkList);
      if (!relFromId && cList.length >= 2) {
        setRelFromId(cList[0].entityId);
        setRelToId(cList[1].entityId);
      }
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '加载客户与利益冲突数据失败');
    } finally {
      setLoading(false);
    }
  }, [relFromId]);

  useEffect(() => {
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
      setActiveBottomTab('clients');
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
      const refreshedChecks = await api.listConflictChecks(25);
      setChecks(refreshedChecks);
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '利益冲突核查提交失败');
    } finally {
      setSubmittingIntake(false);
    }
  };

  const applyPreset = (preset: '2hop' | 'confidential' | 'clear') => {
    setIntakeResult(null);
    if (preset === '2hop') {
      setClientEntityId(DEMO_ENTITIES.HONGYUAN);
      setOpponentEntityId(DEMO_ENTITIES.XINGHE_ROBOT);
      setTitle('宏远精密诉星河机器人（关联子公司）货款纠纷案');
      setCaseType('COMMERCIAL_LITIGATION');
      setIsConfidential(false);
      setCaseNo(genCaseNo('LX-2026-BLK'));
    } else if (preset === 'confidential') {
      setClientEntityId(DEMO_ENTITIES.YUNDIAN);
      setOpponentEntityId(DEMO_ENTITIES.BLUE_WHALE);
      setTitle('云巅半导体反收购蓝鲸资本合规咨询案');
      setCaseType('M_AND_A');
      setIsConfidential(false);
      setCaseNo(genCaseNo('LX-2026-SEC'));
    } else {
      setClientEntityId(DEMO_ENTITIES.CHENXI);
      setOpponentEntityId(DEMO_ENTITIES.DINGSHENG);
      setTitle('晨曦新能源与鼎盛物流长期运输框架协议纠纷案');
      setCaseType('COMMERCIAL_LITIGATION');
      setIsConfidential(false);
      setCaseNo(genCaseNo('LX-2026-CLR'));
    }
  };

  const handleRunConcurrentRace = async () => {
    setBannerError(null);
    setRunningRace(true);
    try {
      const res = await api.runConcurrentDemo({
        entityAId: raceEntityA,
        entityBId: raceEntityB,
        titlePrefix: '咨询锁并发抢单演练',
        caseType: 'COMMERCIAL_LITIGATION',
      });
      setRaceResult(res);
      const refreshedChecks = await api.listConflictChecks(25);
      setChecks(refreshedChecks);
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '并发抢单演示执行失败');
    } finally {
      setRunningRace(false);
    }
  };

  const handleCreateClient = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createClient({
        entityType: newClientType,
        legalName: newClientName.trim(),
        industry: newClientIndustry.trim() || undefined,
        creditCode: newClientCreditCode.trim() || undefined,
        isActiveClient: true,
      });
      setNewClientName('');
      setNewClientIndustry('');
      setNewClientCreditCode('');
      setClientModalOpen(false);
      await loadAll();
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '注册客户主体失败');
    }
  };

  const handleCreateRelation = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createRelation({
        fromEntityId: relFromId,
        toEntityId: relToId,
        relationType: relType,
        equityRatio: relEquity ? parseFloat(relEquity) : null,
      });
      setRelModalOpen(false);
      await loadAll();
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '添加股权关联边失败');
    }
  };

  const handleDeleteRelation = async (relationId: string) => {
    try {
      await api.deleteRelation(relationId);
      await loadAll();
    } catch (err) {
      setBannerError(err instanceof ApiError ? err.message : '删除关联边失败');
    }
  };

  // Highlighted conflict entities & edges for React Flow
  const conflictHits = useMemo(
    () => parseConflictPaths(intakeResult?.conflictPaths),
    [intakeResult],
  );

  const highlightedEntityIds = useMemo(() => {
    const ids = new Set<string>();
    if (intakeResult?.resultStatus === 'CONFLICT_BLOCKED') {
      ids.add(clientEntityId);
      ids.add(opponentEntityId);
      for (const hit of conflictHits) {
        if (Array.isArray(hit.path_ids)) {
          for (const id of hit.path_ids) ids.add(String(id));
        }
        // Also match by path_names against loaded clients
        if (Array.isArray(hit.path_names)) {
          for (const name of hit.path_names) {
            const match = clients.find((c) => c.legalName === name);
            if (match) ids.add(match.entityId);
          }
        }
      }
    }
    return ids;
  }, [intakeResult, conflictHits, clientEntityId, opponentEntityId, clients]);

  // Build deterministic, legible React Flow layout (capped to focused entities at 5k+ scale)
  const { rfNodes, rfEdges } = useMemo(() => {
    const visibleClientMap = new Map<string, ClientResponse>();
    // 1. Always include golden demo entities, selected intake parties, and conflict-highlighted nodes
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
    // 2. Fill up to 16 focused nodes from recent clients if fewer than 16
    for (const c of clients) {
      if (visibleClientMap.size >= 16) break;
      if (!visibleClientMap.has(c.entityId)) {
        visibleClientMap.set(c.entityId, c);
      }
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
      if (hasOutgoing.has(c.entityId) && !hasIncoming.has(c.entityId)) {
        parents.push(c);
      } else if (hasIncoming.has(c.entityId)) {
        children.push(c);
      } else {
        standalone.push(c);
      }
    }

    const orderedRows = [parents, children, standalone].filter((row) => row.length > 0);
    const nodes: Node[] = [];
    let currentY = 24;

    orderedRows.forEach((row) => {
      const cols = Math.min(row.length, 4);
      row.forEach((client, idx) => {
        const col = idx % cols;
        const subRow = Math.floor(idx / cols);
        const isConflict = highlightedEntityIds.has(client.entityId);
        const isSelectedParty =
          client.entityId === clientEntityId || client.entityId === opponentEntityId;

        nodes.push({
          id: client.entityId,
          position: { x: 24 + col * 235, y: currentY + subRow * 108 },
          data: {
            label: (
              <div className="text-left">
                <div className="flex items-center justify-between gap-1">
                  <span className="text-[11px] font-semibold leading-tight text-[#0F1D32] truncate max-w-[165px]">
                    {client.legalName}
                  </span>
                  {isConflict && (
                    <span className="inline-block h-2 w-2 rounded-full bg-[#B91C1C] shrink-0" />
                  )}
                </div>
                <div className="mt-1 flex items-center justify-between text-[10px] text-[#64748B]">
                  <span>{client.industry || client.entityType}</span>
                  {client.entityId === clientEntityId && (
                    <span className="rounded bg-[#0F1D32] px-1 text-[9px] text-white">委托方</span>
                  )}
                  {client.entityId === opponentEntityId && (
                    <span className="rounded bg-[#B58428] px-1 text-[9px] text-white">相对方</span>
                  )}
                </div>
              </div>
            ),
          },
          style: {
            width: 210,
            padding: '8px 10px',
            borderRadius: 8,
            background: isConflict ? '#FEF2F2' : isSelectedParty ? '#FBF7EE' : '#FFFFFF',
            border: isConflict
              ? '2px solid #B91C1C'
              : isSelectedParty
                ? '1.5px solid #B58428'
                : '1px solid #CBD5E1',
            boxShadow: isConflict
              ? '0 0 0 3px rgba(185, 28, 28, 0.14)'
              : '0 1px 2px rgba(15, 29, 50, 0.06)',
          },
        });
      });
      currentY += Math.ceil(row.length / Math.min(row.length, 4)) * 120 + 28;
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
          color: isConflictEdge ? '#B91C1C' : '#334863',
        },
        style: {
          stroke: isConflictEdge ? '#B91C1C' : '#475569',
          strokeWidth: isConflictEdge ? 2.4 : 1.5,
        },
        labelStyle: {
          fontSize: 10,
          fill: isConflictEdge ? '#991B1B' : '#334863',
          fontWeight: 600,
        },
        labelBgStyle: {
          fill: isConflictEdge ? '#FEF2F2' : '#F8FAFC',
          fillOpacity: 0.95,
        },
      };
    });

    // If intake blocked or selected parties have direct conflict, also show virtual opposing edge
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
        style: { stroke: '#B91C1C', strokeWidth: 2, strokeDasharray: '5 4' },
        labelStyle: { fontSize: 10, fill: '#FFFFFF', fontWeight: 700 },
        labelBgStyle: { fill: '#B91C1C', rx: 4, ry: 4 },
      });
    }

    return { rfNodes: nodes, rfEdges: edges };
  }, [clients, relations, highlightedEntityIds, clientEntityId, opponentEntityId, intakeResult]);

  const displayedClients = searchResults ?? clients;

  return (
    <div className="space-y-4">
      {/* Page Header */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="navy">模块 1 · WITH RECURSIVE + pg_advisory_xact_lock</Badge>
            <Badge variant="brass">pg_trgm 模糊查重</Badge>
          </div>
          <h1 className="mt-1.5 font-legal text-2xl font-bold text-[#0F1D32]">
            利益冲突穿透雷达与并发安全立项
          </h1>
          <p className="mt-0.5 text-xs text-[#52657E]">
            通过 PostgreSQL 3 跳递归股权穿透（带环路免疫）与事务级咨询锁序列化对立双方立项，命中绝密案时自动执行保密墙脱敏。
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <form onSubmit={handleFuzzySearch} className="flex items-center gap-1.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#94A3B8]" />
              <Input
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  if (!e.target.value.trim()) setSearchResults(null);
                }}
                placeholder="pg_trgm 模糊查重（如 星河）"
                className="w-52 pl-8"
              />
            </div>
            <Button type="submit" variant="outline">
              查重
            </Button>
          </form>
          <Button variant="outline" onClick={() => setClientModalOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            登记主体
          </Button>
          <Button variant="outline" onClick={() => setRelModalOpen(true)}>
            <GitBranch className="h-3.5 w-3.5" />
            新增股权关系
          </Button>
          <Button variant="ghost" onClick={loadAll} disabled={loading}>
            <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} />
          </Button>
        </div>
      </div>

      {bannerError && (
        <div className="flex items-center justify-between rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-2.5 text-xs text-[#B91C1C]">
          <span>{bannerError}</span>
          <button
            type="button"
            onClick={() => setBannerError(null)}
            className="text-[11px] underline cursor-pointer"
          >
            关闭
          </button>
        </div>
      )}

      {/* Main Split: Left Equity Graph (7 cols) + Right Intake & Concurrency Lab (5 cols) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Equity & Affiliate Graph via React Flow */}
        <Card className="xl:col-span-7 flex flex-col overflow-hidden">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-[#0F1D32]" />
              <CardTitle>全所客户股权与关联方冲突穿透图谱</CardTitle>
              <Badge variant="outline">{clients.length} 主体 · {relations.length} 关系边</Badge>
            </div>
            <div className="flex items-center gap-2 text-[11px] text-[#64748B]">
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-[#B91C1C]" />
                冲突穿透路径
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-[#B58428]" />
                当前拟立项双方
              </span>
            </div>
          </CardHeader>
          <div className="h-[440px] w-full bg-[#F8FAFC]">
            <ReactFlow
              nodes={rfNodes}
              edges={rfEdges}
              fitView
              fitViewOptions={{ padding: 0.16 }}
              nodesConnectable={false}
            >
              <Background color="#CBD5E1" gap={20} size={1} />
              <Controls showInteractive={false} />
            </ReactFlow>
          </div>
        </Card>

        {/* Right Column: Conflict-Safe Case Intake + Concurrent Race Demo */}
        <div className="xl:col-span-5 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-[#B58428]" />
                利益冲突核查与原子立项
              </CardTitle>
              <span className="font-data text-[10px] text-[#64748B]">
                sp_check_and_create_case_conflict_safe()
              </span>
            </CardHeader>
            <CardContent className="space-y-3">
              {/* Quick defense presets */}
              <div className="flex flex-wrap gap-1.5">
                <Button
                  type="button"
                  size="sm"
                  variant="subtle"
                  onClick={() => applyPreset('2hop')}
                >
                  演练1：2跳母子公司拦截
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="subtle"
                  onClick={() => applyPreset('confidential')}
                >
                  演练2：绝密案脱敏拦截
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="subtle"
                  onClick={() => applyPreset('clear')}
                >
                  演练3：正常无冲突立项
                </Button>
              </div>

              <form onSubmit={handleIntakeSubmit} className="space-y-2.5">
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="mb-1 block text-[11px] font-medium text-[#334863]">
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
                    <label className="mb-1 block text-[11px] font-medium text-[#334863]">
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

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="mb-1 block text-[11px] font-medium text-[#334863]">案号</label>
                    <Input value={caseNo} onChange={(e) => setCaseNo(e.target.value)} required />
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-medium text-[#334863]">
                      案件类型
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
                  <label className="mb-1 block text-[11px] font-medium text-[#334863]">
                    案件名称
                  </label>
                  <Input value={title} onChange={(e) => setTitle(e.target.value)} required />
                </div>

                <div className="flex items-center justify-between pt-1">
                  <label className="flex items-center gap-2 text-xs text-[#334863] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={isConfidential}
                      onChange={(e) => setIsConfidential(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-[#CBD5E1] accent-[#0F1D32]"
                    />
                    <Lock className="h-3.5 w-3.5 text-[#B58428]" />
                    启用绝密案件保密墙（Chinese Wall）
                  </label>

                  <Button type="submit" disabled={submittingIntake}>
                    {submittingIntake ? '正在递归穿透核查...' : '执行冲突核查并立项'}
                  </Button>
                </div>
              </form>

              {/* Intake Verdict Banner */}
              {intakeResult && (
                <div
                  className={cn(
                    'rounded-lg border p-3 text-xs',
                    intakeResult.resultStatus === 'CLEAR'
                      ? 'border-[#99F6E4] bg-[#F0FDFA] text-[#0F766E]'
                      : 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]',
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-semibold">
                      {intakeResult.resultStatus === 'CLEAR' ? (
                        <CheckCircle2 className="h-4 w-4 text-[#0F766E]" />
                      ) : (
                        <AlertTriangle className="h-4 w-4 text-[#B91C1C]" />
                      )}
                      {intakeResult.resultStatus === 'CLEAR'
                        ? '核查通过 (CLEAR) · 案件已原子落库并自动授主办权限'
                        : '利益冲突拦截 (CONFLICT_BLOCKED) · 已阻断立项'}
                    </div>
                    {intakeResult.createdCaseId && (
                      <Button
                        size="sm"
                        variant="emerald"
                        onClick={() => onOpenCaseWorkspace(intakeResult.createdCaseId!)}
                      >
                        进入 AI 审理台
                        <ArrowRight className="h-3 w-3" />
                      </Button>
                    )}
                  </div>

                  {conflictHits.length > 0 && (
                    <div className="mt-2 space-y-1.5">
                      {conflictHits.map((hit, i) => (
                        <div
                          key={i}
                          className="rounded border border-[#FECACA] bg-white/80 p-2 font-data text-[11px] text-[#7F1D1D]"
                        >
                          <div className="flex flex-wrap items-center gap-1.5 font-sans font-semibold">
                            <span>冲突在办案：{hit.existing_case_no || '关联案件'}</span>
                            <span>·</span>
                            <span>{hit.existing_case_title || JSON.stringify(hit)}</span>
                            {hit.is_confidential && (
                              <Badge variant="crimson">保密墙已脱敏</Badge>
                            )}
                          </div>
                          {Array.isArray(hit.path_names) && hit.path_names.length > 0 && (
                            <div className="mt-1 text-[11px] text-[#991B1B]">
                              穿透路径：{hit.path_names.join(' → ')}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Live Concurrency Race Demo */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-[#B58428]" />
                并发抢单压测（pg_advisory_xact_lock 验证）
              </CardTitle>
              <Badge variant="brass">CyclicBarrier 双线程</Badge>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <p className="text-[11px] text-[#52657E]">
                后端同时释放两个线程分别代理 A 诉 B 与 B 诉 A，由 PostgreSQL 规范化实体对咨询锁串行仲裁，保证严格「1 放行 + 1 拦截」。
              </p>
              <div className="grid grid-cols-2 gap-2">
                <Select value={raceEntityA} onChange={(e) => setRaceEntityA(e.target.value)}>
                  {clients.map((c) => (
                    <option key={c.entityId} value={c.entityId}>
                      A: {c.legalName}
                    </option>
                  ))}
                </Select>
                <Select value={raceEntityB} onChange={(e) => setRaceEntityB(e.target.value)}>
                  {clients.map((c) => (
                    <option key={c.entityId} value={c.entityId}>
                      B: {c.legalName}
                    </option>
                  ))}
                </Select>
              </div>
              <Button
                variant="brass"
                className="w-full"
                onClick={handleRunConcurrentRace}
                disabled={runningRace || raceEntityA === raceEntityB}
              >
                <Zap className="h-3.5 w-3.5" />
                {runningRace ? '双线程并发起跑中...' : '触发双线程并发对立立项压测'}
              </Button>

              {raceResult && (
                <div className="space-y-2 rounded-lg border border-[#DCE2EA] bg-[#F8FAFC] p-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-[#0F1D32]">
                      放行 {raceResult.clearCount} · 拦截 {raceResult.blockedCount}
                    </span>
                    <Badge variant={raceResult.advisoryLockVerified ? 'jade' : 'crimson'}>
                      {raceResult.advisoryLockVerified
                        ? '咨询锁防穿透验证通过'
                        : '双方已存在历史在办冲突（全拦截）'}
                    </Badge>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {raceResult.outcomes.map((o) => (
                      <div
                        key={o.caseNo}
                        className={cn(
                          'rounded border p-2 text-[11px]',
                          o.resultStatus === 'CLEAR'
                            ? 'border-[#99F6E4] bg-[#F0FDFA]'
                            : 'border-[#FECACA] bg-[#FEF2F2]',
                        )}
                      >
                        <div className="flex items-center justify-between font-semibold">
                          <span className="truncate">{o.branchName}</span>
                          <Badge variant={o.resultStatus === 'CLEAR' ? 'jade' : 'crimson'}>
                            {o.resultStatus}
                          </Badge>
                        </div>
                        <div className="mt-1 font-data text-[10px] text-[#52657E]">
                          {o.caseNo} · {o.elapsedMs} ms
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Bottom Tabbed Audit & Registry Tables */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            {(
              [
                ['checks', `利益冲突审查记录 (${checks.length})`],
                ['clients', `客户主体名录 (${displayedClients.length})`],
                ['relations', `股权关联边 (${relations.length})`],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setActiveBottomTab(key)}
                className={cn(
                  'rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer',
                  activeBottomTab === key
                    ? 'bg-[#0F1D32] text-white'
                    : 'text-[#52657E] hover:bg-[#EEF2F7] hover:text-[#0F1D32]',
                )}
              >
                {label}
              </button>
            ))}
          </div>
          {searchResults && (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setSearchQuery('');
                setSearchResults(null);
              }}
            >
              清除查重过滤
            </Button>
          )}
        </CardHeader>

        <div className="overflow-x-auto">
          {activeBottomTab === 'checks' && (
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] text-[#52657E] border-b border-[#E8EDF3]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">核查时间</th>
                  <th className="px-4 py-2.5 font-medium">申请律师</th>
                  <th className="px-4 py-2.5 font-medium">拟委托方 vs 相对方</th>
                  <th className="px-4 py-2.5 font-medium">裁决结果</th>
                  <th className="px-4 py-2.5 font-medium">穿透路径 / 案件入口</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F7]">
                {checks.map((chk) => {
                  const paths = parseConflictPaths(chk.hitPaths);
                  return (
                    <tr key={chk.checkId} className="hover:bg-[#F8FAFC]">
                      <td className="px-4 py-2.5 font-data text-[11px] text-[#52657E]">
                        {formatDateTime(chk.checkedAt)}
                      </td>
                      <td className="px-4 py-2.5 font-medium">{chk.applicantLawyerName}</td>
                      <td className="px-4 py-2.5">
                        <span className="font-medium text-[#0F1D32]">{chk.clientEntityName}</span>
                        <span className="mx-1.5 text-[#94A3B8]">vs</span>
                        <span className="text-[#334863]">{chk.opponentEntityName}</span>
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={chk.resultStatus === 'CLEAR' ? 'jade' : 'crimson'}>
                          {chk.resultStatus}
                        </Badge>
                      </td>
                      <td className="px-4 py-2.5 text-[11px]">
                        {chk.caseId ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => onOpenCaseWorkspace(chk.caseId!)}
                          >
                            打开案件审理台
                          </Button>
                        ) : paths.length > 0 ? (
                          <span className="text-[#991B1B]">
                            {paths[0].existing_case_title || JSON.stringify(paths[0])}
                          </span>
                        ) : (
                          <span className="text-[#94A3B8]">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}

          {activeBottomTab === 'clients' && (
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] text-[#52657E] border-b border-[#E8EDF3]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">主体法定名称</th>
                  <th className="px-4 py-2.5 font-medium">类型</th>
                  <th className="px-4 py-2.5 font-medium">行业</th>
                  <th className="px-4 py-2.5 font-medium">统一社会信用代码</th>
                  <th className="px-4 py-2.5 font-medium">pg_trgm 相似度</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F7]">
                {displayedClients.map((c) => (
                  <tr key={c.entityId} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-2.5 font-medium text-[#0F1D32]">{c.legalName}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant="outline">{c.entityType}</Badge>
                    </td>
                    <td className="px-4 py-2.5 text-[#52657E]">{c.industry || '—'}</td>
                    <td className="px-4 py-2.5 font-data text-[11px] text-[#52657E]">
                      {c.creditCode || '—'}
                    </td>
                    <td className="px-4 py-2.5 font-data text-[11px]">
                      {c.similarityScore != null ? (
                        <Badge variant="brass">{(c.similarityScore * 100).toFixed(1)}%</Badge>
                      ) : (
                        '—'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {activeBottomTab === 'relations' && (
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] text-[#52657E] border-b border-[#E8EDF3]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">源主体 (From)</th>
                  <th className="px-4 py-2.5 font-medium">关系类型</th>
                  <th className="px-4 py-2.5 font-medium">目标主体 (To)</th>
                  <th className="px-4 py-2.5 font-medium">持股比例</th>
                  <th className="px-4 py-2.5 font-medium text-right">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F7]">
                {relations.map((r) => (
                  <tr key={r.relationId} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-2.5 font-medium">{r.fromEntityName}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant="brass">{relationTypeLabel(r.relationType)}</Badge>
                    </td>
                    <td className="px-4 py-2.5 font-medium">{r.toEntityName}</td>
                    <td className="px-4 py-2.5 font-data">
                      {r.equityRatio != null ? `${r.equityRatio}%` : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => handleDeleteRelation(r.relationId)}
                        className="text-[#B91C1C] hover:bg-[#FEF2F2]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        移除
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>

      {/* Create Client Modal */}
      <Modal
        open={clientModalOpen}
        onClose={() => setClientModalOpen(false)}
        title="登记客户 / 相对方主体"
        subtitle="入库时自动归一化名称并维护 PostgreSQL pg_trgm GIN 查重索引"
      >
        <form onSubmit={handleCreateClient} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">主体法定全称</label>
            <Input
              value={newClientName}
              onChange={(e) => setNewClientName(e.target.value)}
              placeholder="如：星河人工智能研究院有限公司"
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">主体类型</label>
              <Select
                value={newClientType}
                onChange={(e) => setNewClientType(e.target.value as 'COMPANY' | 'INDIVIDUAL')}
              >
                <option value="COMPANY">企业法人 (COMPANY)</option>
                <option value="INDIVIDUAL">自然人 (INDIVIDUAL)</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">所属行业</label>
              <Input
                value={newClientIndustry}
                onChange={(e) => setNewClientIndustry(e.target.value)}
                placeholder="如：半导体 / 医药"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">统一社会信用代码</label>
            <Input
              value={newClientCreditCode}
              onChange={(e) => setNewClientCreditCode(e.target.value)}
              placeholder="可选"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setClientModalOpen(false)}>
              取消
            </Button>
            <Button type="submit">保存主体</Button>
          </div>
        </form>
      </Modal>

      {/* Create Relation Modal */}
      <Modal
        open={relModalOpen}
        onClose={() => setRelModalOpen(false)}
        title="新增股权 / 关联方关系边"
        subtitle="写入 entity_relations 表，即时参与 WITH RECURSIVE 3 跳冲突穿透"
      >
        <form onSubmit={handleCreateRelation} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">控制 / 关联发起方</label>
            <Select value={relFromId} onChange={(e) => setRelFromId(e.target.value)}>
              {clients.map((c) => (
                <option key={c.entityId} value={c.entityId}>
                  {c.legalName}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">被控制 / 目标方</label>
            <Select value={relToId} onChange={(e) => setRelToId(e.target.value)}>
              {clients.map((c) => (
                <option key={c.entityId} value={c.entityId}>
                  {c.legalName}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">关系类型</label>
              <Select value={relType} onChange={(e) => setRelType(e.target.value)}>
                <option value="PARENT_SUBSIDIARY">母子控股</option>
                <option value="ACTUAL_CONTROLLER">实际控制</option>
                <option value="AFFILIATE">关联参股</option>
                <option value="GUARANTOR">连带担保</option>
                <option value="SPOUSE">近亲属</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">持股比例 (%)</label>
              <Input
                type="number"
                step="0.01"
                min="0"
                max="100"
                value={relEquity}
                onChange={(e) => setRelEquity(e.target.value)}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setRelModalOpen(false)}>
              取消
            </Button>
            <Button type="submit" disabled={!relFromId || !relToId || relFromId === relToId}>
              写入关系边
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
