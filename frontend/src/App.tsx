import React, { useState } from 'react';
import {
  BarChart3,
  Bot,
  ChevronRight,
  GitBranch,
  LogOut,
  Scale,
  ShieldAlert,
  Terminal,
  UserCheck,
  Wallet,
} from 'lucide-react';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { LoginView } from '@/components/LoginView';
import { EngineXRay } from '@/components/EngineXRay';
import { CasesConflictPage } from '@/pages/CasesConflictPage';
import { CaseWorkspacePage } from '@/pages/CaseWorkspacePage';
import { FinancePage } from '@/pages/FinancePage';
import { SecurityLabPage } from '@/pages/SecurityLabPage';
import { BenchmarksPage } from '@/pages/BenchmarksPage';
import { Badge, Button, Select } from '@/components/ui/primitives';
import { cn, roleLabel } from '@/lib/utils';

type ModuleKey = 'conflicts' | 'workspace' | 'finance' | 'security' | 'benchmarks';

const NAV_ITEMS: Array<{
  key: ModuleKey;
  title: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}> = [
  {
    key: 'conflicts',
    title: '立项与冲突雷达',
    subtitle: '3跳递归图谱 · 咨询锁抢单',
    icon: GitBranch,
  },
  {
    key: 'workspace',
    title: 'AI 卷宗审理台',
    subtitle: '时态 RAG · 溯源高亮 · HITL',
    icon: Bot,
    badge: '核心',
  },
  {
    key: 'finance',
    title: '工时与红冲财务',
    subtitle: '不可变流水 · 无锁 KPI',
    icon: Wallet,
  },
  {
    key: 'security',
    title: 'RLS 红蓝演练舱',
    subtitle: 'FORCE RLS 防火墙攻防',
    icon: ShieldAlert,
    badge: '高潮',
  },
  {
    key: 'benchmarks',
    title: '评测与压测实验室',
    subtitle: '60题 RAG 评测 · 4组实验',
    icon: BarChart3,
  },
];

function AuthenticatedShell() {
  const { lawyer, demoAccounts, switchDemoAccount, switching, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<ModuleKey>('conflicts');
  const [selectedWorkspaceCaseId, setSelectedWorkspaceCaseId] = useState<string | null>(null);
  const [xrayOpen, setXrayOpen] = useState<boolean>(false);

  const handleOpenCaseWorkspace = (caseId: string) => {
    setSelectedWorkspaceCaseId(caseId);
    setActiveTab('workspace');
  };

  const currentNav = NAV_ITEMS.find((i) => i.key === activeTab)!;

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#F4F6F9]">
      {/* Left Judicial Chambers Navigation Rail */}
      <aside className="w-[236px] shrink-0 bg-[#0F1D32] text-white flex flex-col border-r border-[#1C2F4C]">
        {/* Brand Seal */}
        <div className="px-4 py-4 border-b border-[#1C2F4C] flex items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#B58428]/60 bg-[#162742] text-[#E5B85C]">
            <Scale className="h-4.5 w-4.5" />
          </div>
          <div className="min-w-0">
            <div className="font-legal text-base font-bold tracking-wide text-white leading-none">
              LexVault
            </div>
            <div className="mt-1 font-data text-[10px] text-[#8EA2BC] truncate">
              星辰律师事务所 · PG17
            </div>
          </div>
        </div>

        {/* 5 Core Workbench Modules */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-1">
          <div className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-widest text-[#64748B]">
            五大业务与安全工作台
          </div>
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setActiveTab(item.key)}
                className={cn(
                  'group relative w-full flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-left transition-all cursor-pointer',
                  isActive
                    ? 'bg-[#1A2E4D] text-white shadow-xs'
                    : 'text-[#A8B8CD] hover:bg-[#15253E] hover:text-white',
                )}
              >
                {isActive && (
                  <span className="absolute left-0 top-2 bottom-2 w-1 rounded-r bg-[#E5B85C]" />
                )}
                <Icon
                  className={cn(
                    'h-4 w-4 shrink-0',
                    isActive ? 'text-[#E5B85C]' : 'text-[#7E94B0] group-hover:text-[#CBD5E1]',
                  )}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-xs font-semibold truncate">{item.title}</span>
                    {item.badge && (
                      <span
                        className={cn(
                          'rounded px-1 py-0.2 text-[9px] font-semibold',
                          item.badge === '高潮'
                            ? 'bg-rose-500/20 text-rose-300'
                            : 'bg-[#B58428]/25 text-[#E7CFA0]',
                        )}
                      >
                        {item.badge}
                      </span>
                    )}
                  </div>
                  <div className="text-[10px] text-[#7E94B0] truncate">{item.subtitle}</div>
                </div>
              </button>
            );
          })}
        </nav>

        {/* Bottom Current Lawyer Identity Card */}
        <div className="border-t border-[#1C2F4C] bg-[#0B1627] p-3 space-y-2.5">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <UserCheck className="h-3.5 w-3.5 text-[#E5B85C] shrink-0" />
                <span className="text-xs font-semibold text-white truncate">
                  {lawyer?.fullName}
                </span>
              </div>
              <div className="mt-0.5 text-[10px] text-[#8EA2BC] truncate">
                {roleLabel(lawyer?.role)} · {lawyer?.department}
              </div>
              <div className="mt-0.5 font-data text-[10px] text-[#64748B] truncate">
                {lawyer?.email}
              </div>
            </div>
            <button
              type="button"
              onClick={logout}
              title="退出登录"
              className="rounded p-1 text-[#7E94B0] hover:bg-[#162742] hover:text-white cursor-pointer"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="rounded bg-[#112036] px-2 py-1 font-data text-[10px] text-emerald-300 flex items-center justify-between">
            <span>PG RLS: SET LOCAL</span>
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          </div>
        </div>
      </aside>

      {/* Main Content + Bottom Engine X-Ray Drawer */}
      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        {/* Top Command Bar */}
        <header className="h-12 shrink-0 border-b border-[#DCE2EA] bg-white px-5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs text-[#52657E] min-w-0">
            <span className="font-semibold text-[#0F1D32]">LexVault</span>
            <ChevronRight className="h-3.5 w-3.5 text-[#94A3B8]" />
            <span className="font-medium text-[#0F1D32] truncate">{currentNav.title}</span>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Global Instant Demo Persona Switcher */}
            {demoAccounts.length > 0 && (
              <div className="flex items-center gap-1.5">
                <span className="hidden sm:inline text-[11px] text-[#64748B]">切换演示律师:</span>
                <Select
                  value={lawyer?.lawyerId || ''}
                  disabled={switching}
                  onChange={(e) => {
                    if (e.target.value) {
                      switchDemoAccount({ lawyerId: e.target.value });
                    }
                  }}
                  className="h-7 w-44 text-xs"
                >
                  {demoAccounts.map((acc) => (
                    <option key={acc.lawyerId} value={acc.lawyerId}>
                      {acc.fullName} · {roleLabel(acc.role)}
                    </option>
                  ))}
                </Select>
              </div>
            )}

            <Badge variant="outline" className="hidden md:inline-flex font-data">
              lexvault_app
            </Badge>

            <Button
              size="sm"
              variant={xrayOpen ? 'brass' : 'default'}
              onClick={() => setXrayOpen((v) => !v)}
            >
              <Terminal className="h-3.5 w-3.5" />
              Engine X-Ray
            </Button>
          </div>
        </header>

        {/* Scrollable Active Workbench Canvas */}
        <main className="flex-1 overflow-y-auto p-4 lg:p-5 lex-scroll">
          {activeTab === 'conflicts' && (
            <CasesConflictPage onOpenCaseWorkspace={handleOpenCaseWorkspace} />
          )}
          {activeTab === 'workspace' && (
            <CaseWorkspacePage initialCaseId={selectedWorkspaceCaseId} />
          )}
          {activeTab === 'finance' && <FinancePage />}
          {activeTab === 'security' && <SecurityLabPage />}
          {activeTab === 'benchmarks' && (
            <BenchmarksPage onNavigate={(target) => setActiveTab(target)} />
          )}
        </main>

        {/* Persistent Engine X-Ray Drawer */}
        <EngineXRay open={xrayOpen} onToggle={() => setXrayOpen((v) => !v)} />
      </div>
    </div>
  );
}

function AppRouter() {
  const { lawyer, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#091220] text-white">
        <div className="flex items-center gap-3 font-data text-xs text-[#94A3B8]">
          <Scale className="h-5 w-5 text-[#E5B85C] animate-pulse" />
          正在初始化 LexVault 安全上下文...
        </div>
      </div>
    );
  }

  return lawyer ? <AuthenticatedShell /> : <LoginView />;
}

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}
