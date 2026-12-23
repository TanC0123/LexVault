import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, ShieldCheck, Zap } from 'lucide-react';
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
  PageHero,
  Select,
} from '@/components/ui/primitives';
import { cn } from '@/lib/utils';
import type { ClientResponse, ConcurrentDemoResponse } from '@/types/api';

interface ConcurrencyLabPageProps {
  onNavigate: (next: ModuleKey) => void;
}

export function ConcurrencyLabPage({ onNavigate }: ConcurrencyLabPageProps) {
  const { sessionEpoch } = useAuth();
  const [clients, setClients] = useState<ClientResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [raceEntityA, setRaceEntityA] = useState<string>(GOLDEN_ENTITIES.CHENXI);
  const [raceEntityB, setRaceEntityB] = useState<string>(GOLDEN_ENTITIES.DINGSHENG);
  const [runningRace, setRunningRace] = useState(false);
  const [raceResult, setRaceResult] = useState<ConcurrentDemoResponse | null>(null);

  const loadClients = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setClients(await api.listClients(undefined, 80));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '加载客户主体失败');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setRaceResult(null);
    loadClients();
  }, [loadClients, sessionEpoch]);

  const handleRunRace = async () => {
    setError(null);
    setRunningRace(true);
    try {
      const res = await api.runConcurrentDemo({
        entityAId: raceEntityA,
        entityBId: raceEntityB,
        titlePrefix: '咨询锁并发抢单演练',
        caseType: 'COMMERCIAL_LITIGATION',
      });
      setRaceResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '并发抢单演示执行失败');
    } finally {
      setRunningRace(false);
    }
  };

  const guide = DEFENSE_GUIDES.concurrency;

  return (
    <div className="space-y-6">
      <PageHero
        eyebrow="高并发事务仲裁"
        title="双线程并发抢单与数据库咨询锁验证"
        description="模拟两名律师在同一毫秒分别代理对立双方（A 诉 B 与 B 诉 A）抢单立项；通过 PostgreSQL 规范化实体对事务咨询锁（pg_advisory_xact_lock）串行裁决，杜绝 TOCTOU 竞态穿透。"
        actions={
          <Button variant="outline" onClick={loadClients} disabled={loading}>
            <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />
            刷新主体
          </Button>
        }
      />

      <DefenseGuideStrip
        summary={guide.summary}
        steps={guide.steps}
        nextStepLabel={guide.nextModule?.label}
        onNextStep={guide.nextModule ? () => onNavigate(guide.nextModule!.key) : undefined}
      />

      {error && (
        <div className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-5 py-3.5 text-sm text-[#C81E1E]">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left: Clean Parameter & Trigger Card */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Zap className="h-4.5 w-4.5 text-[#F59E0B]" />
              并发起跑配置
            </CardTitle>
            <Badge variant="navy">CyclicBarrier 双线程</Badge>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="rounded-xl border border-[#E3E8EE] bg-[#F9FBFD] p-4 text-xs leading-relaxed text-[#425466] space-y-1.5">
              <div className="font-semibold text-[#0A2540]">为什么普通 SELECT 校验拦不住并发？</div>
              <p>
                在 Read Committed 隔离级别下，两个同毫秒事务都会看到“当前无在办冲突”，导致对立双方同时立项。LexVault 按{' '}
                <code className="font-data text-[#635BFF]">LEAST(A, B) : GREATEST(A, B)</code>{' '}
                规范化加事务级咨询锁，自动消除死锁并严格保证仅放行一笔。
              </p>
            </div>

            <div className="space-y-3.5">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                  对立主体 A
                </label>
                <Select value={raceEntityA} onChange={(e) => setRaceEntityA(e.target.value)}>
                  {clients.map((c) => (
                    <option key={c.entityId} value={c.entityId}>
                      {c.legalName}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                  对立主体 B
                </label>
                <Select value={raceEntityB} onChange={(e) => setRaceEntityB(e.target.value)}>
                  {clients.map((c) => (
                    <option key={c.entityId} value={c.entityId}>
                      {c.legalName}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <Button
              variant="brand"
              size="lg"
              className="w-full bg-[#635BFF] hover:bg-[#4F46E5]"
              onClick={handleRunRace}
              disabled={runningRace || raceEntityA === raceEntityB}
            >
              <Zap className="h-4 w-4" />
              {runningRace ? '双线程同毫秒起跑仲裁中...' : '触发双线程并发对立立项测试'}
            </Button>
          </CardContent>
        </Card>

        {/* Right: Spacious Real-Time Arbitration Board */}
        <Card className="lg:col-span-7">
          <CardHeader className="flex-wrap">
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4.5 w-4.5 text-[#0E7C66]" />
              实时并发仲裁结果面板
            </CardTitle>
            {raceResult && (
              <Badge variant={raceResult.advisoryLockVerified ? 'jade' : 'amber'}>
                {raceResult.advisoryLockVerified
                  ? '验证通过 · 严格 1 放行 + 1 拦截'
                  : '双方已有在办案（点顶栏「复原数据」可再演练）'}
              </Badge>
            )}
          </CardHeader>
          <CardContent>
            {!raceResult ? (
              <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#D8E1EB] bg-[#F9FBFD] py-20 px-6 text-center space-y-2.5">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#EEF2FF] text-[#635BFF]">
                  <Zap className="h-6 w-6" />
                </div>
                <p className="text-sm font-semibold text-[#0A2540]">准备就绪 · 等待触发并发压测</p>
                <p className="max-w-md text-xs leading-relaxed text-[#697386]">
                  已默认选中无历史冲突的「晨曦新能源科技有限公司」与「鼎盛物流集团有限公司」。点击左侧按钮后，后端将同时释放两条对立立项线程并实时回传仲裁详情。
                </p>
              </div>
            ) : (
              <div className="space-y-6">
                <div className="grid grid-cols-2 gap-4">
                  <div className="rounded-2xl border border-[#A7F3D0] bg-[#ECFDF5]/60 p-5">
                    <div className="text-xs font-medium text-[#0E7C66]">放行立项数 (CLEAR)</div>
                    <div className="mt-2 font-data text-3xl font-bold text-[#0E7C66]">
                      {raceResult.clearCount} 笔
                    </div>
                  </div>
                  <div className="rounded-2xl border border-[#FECACA] bg-[#FEF2F2]/60 p-5">
                    <div className="text-xs font-medium text-[#C81E1E]">冲突拦截数 (BLOCKED)</div>
                    <div className="mt-2 font-data text-3xl font-bold text-[#C81E1E]">
                      {raceResult.blockedCount} 笔
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {raceResult.outcomes.map((o) => (
                    <div
                      key={o.caseNo}
                      className={cn(
                        'rounded-2xl border p-5 space-y-2.5',
                        o.resultStatus === 'CLEAR'
                          ? 'border-[#A7F3D0] bg-[#ECFDF5]/40'
                          : 'border-[#FECACA] bg-[#FEF2F2]/40',
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-bold text-[#0A2540] truncate">
                          {o.branchName}
                        </span>
                        <Badge variant={o.resultStatus === 'CLEAR' ? 'jade' : 'crimson'}>
                          {o.resultStatus === 'CLEAR' ? '放行 CLEAR' : '拦截 BLOCKED'}
                        </Badge>
                      </div>
                      <div className="font-data text-xs text-[#425466]">案号：{o.caseNo}</div>
                      <div className="font-data text-xs text-[#697386]">
                        事务仲裁耗时：{o.elapsedMs} ms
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
  );
}
