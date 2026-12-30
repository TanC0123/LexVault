import React, { useEffect, useRef, useState } from 'react';
import {
  Activity,
  BarChart3,
  BookOpenCheck,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  GitBranch,
  Home,
  LogOut,
  RotateCcw,
  Scale,
  ShieldCheck,
  Wallet,
  Zap,
} from 'lucide-react';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { LandingPage } from '@/pages/LandingPage';
import { LoginView } from '@/components/LoginView';
import { EngineXRay } from '@/components/EngineXRay';
import { CasesConflictPage } from '@/pages/CasesConflictPage';
import { ConcurrencyLabPage } from '@/pages/ConcurrencyLabPage';
import { CaseWorkspacePage } from '@/pages/CaseWorkspacePage';
import { HitlReviewPage } from '@/pages/HitlReviewPage';
import { FinancePage } from '@/pages/FinancePage';
import { SecurityLabPage } from '@/pages/SecurityLabPage';
import { BenchmarksPage } from '@/pages/BenchmarksPage';
import { Badge, Button } from '@/components/ui/primitives';
import { GOLDEN_CASES, type ModuleKey } from '@/lib/defenseConfig';
import { cn, roleLabel } from '@/lib/utils';

type AppView = 'landing' | 'login' | 'workbench';

const NAV_ITEMS: Array<{
  key: ModuleKey;
  title: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { key: 'conflicts', title: '股权穿透', icon: GitBranch },
  { key: 'concurrency', title: '并发抢单', icon: Zap },
  { key: 'rag', title: '时态审理', icon: BookOpenCheck },
  { key: 'hitl', title: 'AI 审批', icon: Bot },
  { key: 'finance', title: '红冲财务', icon: Wallet },
  { key: 'security', title: '保密墙', icon: ShieldCheck },
  { key: 'benchmarks', title: '系统评测', icon: BarChart3 },
];

function AuthenticatedShell({
  activeTab,
  onChangeTab,
  onBackToLanding,
}: {
  activeTab: ModuleKey;
  onChangeTab: (tab: ModuleKey) => void;
  onBackToLanding: () => void;
}) {
  const {
    lawyer,
    demoAccounts,
    switchDemoAccount,
    switching,
    resetDemoSandbox,
    resetting,
    autoResetOnReload,
    setAutoResetOnReload,
    resetBanner,
    clearResetBanner,
    logout,
  } = useAuth();

  const [selectedCaseId, setSelectedCaseId] = useState<string>(GOLDEN_CASES.COMMERCIAL_DISPUTE);
  const [pendingJumpLabel, setPendingJumpLabel] = useState<{ label: string; nonce: number } | null>(
    null,
  );
  const [xrayOpen, setXrayOpen] = useState<boolean>(false);
  const [accountMenuOpen, setAccountMenuOpen] = useState<boolean>(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setAccountMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleNavigate = (next: ModuleKey) => {
    onChangeTab(next);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleOpenCaseWorkspace = (caseId: string) => {
    setSelectedCaseId(caseId);
    handleNavigate('rag');
  };

  const handleJumpToReaderAnchor = (caseId: string, label: string) => {
    if (caseId) setSelectedCaseId(caseId);
    setPendingJumpLabel({ label, nonce: Date.now() });
    handleNavigate('rag');
  };

  return (
    <div className="relative min-h-screen bg-[#F6F9FC] text-[#0A2540]">
      <div className="pointer-events-none fixed inset-0 lex-editorial-grid opacity-60" />

      {/* 统一的企业级顶部吸顶导航栏 */}
      <header className="sticky top-0 z-30 border-b border-[#E3E8EE] bg-white/92 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1400px] items-center justify-between gap-3 px-5 sm:px-8">
          {/* 品牌 Logo（随时点击可返回品牌门面展示首页） */}
          <button
            type="button"
            onClick={onBackToLanding}
            title="返回品牌门面首页"
            className="flex items-center gap-2.5 text-left cursor-pointer shrink-0 group"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0A2540] text-[#F5C16C] shadow-[0_2px_6px_rgba(10,37,64,0.16)] group-hover:bg-[#16385B] transition-colors">
              <Scale className="h-4.5 w-4.5" />
            </div>
            <div className="leading-tight">
              <div className="font-legal text-base font-bold tracking-tight text-[#0A2540]">
                LexVault
              </div>
              <div className="text-[11px] font-medium text-[#697386]">星辰律师事务所</div>
            </div>
          </button>

          {/* 7 个清爽低密度的主业务导航项 */}
          <nav aria-label="主业务导航" className="hidden xl:flex items-center gap-0.5">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => handleNavigate(item.key)}
                  className={cn(
                    'relative inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors cursor-pointer',
                    isActive
                      ? 'text-[#0A2540] bg-[#F5F7FF]'
                      : 'text-[#425466] hover:text-[#0A2540] hover:bg-[#F6F9FC]',
                  )}
                >
                  <Icon
                    className={cn('h-3.5 w-3.5', isActive ? 'text-[#635BFF]' : 'text-[#8792A2]')}
                  />
                  <span>{item.title}</span>
                  {isActive && (
                    <span className="absolute bottom-[-13px] left-2.5 right-2.5 h-[2.5px] rounded-full bg-[#635BFF]" />
                  )}
                </button>
              );
            })}
          </nav>

          {/* 右侧工具操作区 */}
          <div className="flex items-center gap-2 shrink-0">
            <Button
              size="sm"
              variant="outline"
              disabled={resetting}
              onClick={() => resetDemoSandbox()}
              title="一键复原至 S001 金标准初始演练状态（保留 84 万压测库）"
              className="h-9 px-3"
            >
              <RotateCcw className={cn('h-3.5 w-3.5 text-[#635BFF]', resetting && 'animate-spin')} />
              <span className="hidden sm:inline">{resetting ? '复原中...' : '复原数据'}</span>
            </Button>

            <Button
              size="sm"
              variant={xrayOpen ? 'brand' : 'outline'}
              onClick={() => setXrayOpen((v) => !v)}
              className={cn('h-9 px-3', xrayOpen && 'bg-[#635BFF] hover:bg-[#4F46E5]')}
            >
              <span
                className={cn(
                  'h-2 w-2 rounded-full',
                  xrayOpen ? 'bg-emerald-300' : 'bg-[#0E9F6E]',
                )}
              />
              <Activity className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">引擎解说</span>
            </Button>

            {/* 执业律师账号与 3 角色切换菜单 */}
            <div className="relative" ref={menuRef}>
              <button
                type="button"
                onClick={() => setAccountMenuOpen((v) => !v)}
                className="flex items-center gap-2 rounded-xl border border-[#E3E8EE] bg-white py-1.5 pl-2 pr-2.5 text-left transition-colors hover:border-[#C7D2E0] hover:bg-[#F9FBFD] cursor-pointer"
              >
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#EEF2FF] text-xs font-bold text-[#4F46E5]">
                  {lawyer?.fullName?.slice(0, 1) || '律'}
                </div>
                <div className="hidden sm:block leading-tight">
                  <div className="text-xs font-semibold text-[#0A2540]">{lawyer?.fullName}</div>
                  <div className="text-[10.5px] text-[#697386]">{roleLabel(lawyer?.role)}</div>
                </div>
                <ChevronDown
                  className={cn(
                    'h-3.5 w-3.5 text-[#8792A2] transition-transform',
                    accountMenuOpen && 'rotate-180',
                  )}
                />
              </button>

              {accountMenuOpen && (
                <div className="absolute right-0 mt-2 w-76 overflow-hidden rounded-2xl border border-[#E3E8EE] bg-white lex-elevated-shadow z-50">
                  <div className="border-b border-[#EEF2F6] bg-[#F9FBFD] px-4 py-3.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[#0A2540]">
                        {lawyer?.fullName}
                      </span>
                      <Badge variant="jade">RLS 已激活</Badge>
                    </div>
                    <div className="mt-0.5 text-xs text-[#425466]">
                      {roleLabel(lawyer?.role)} · {lawyer?.department}
                    </div>
                    <div className="mt-1 font-data text-[11px] text-[#8792A2]">
                      {lawyer?.email}
                    </div>
                  </div>

                  {demoAccounts.length > 0 && (
                    <div className="p-2">
                      <div className="px-2.5 py-1.5 text-[11px] font-semibold text-[#697386]">
                        切换核心执业视角（签发真实 JWT）
                      </div>
                      <div className="space-y-0.5">
                        {demoAccounts.map((acc) => {
                          const isCurrent = acc.lawyerId === lawyer?.lawyerId;
                          return (
                            <button
                              key={acc.lawyerId}
                              type="button"
                              disabled={switching || isCurrent}
                              onClick={async () => {
                                await switchDemoAccount({ lawyerId: acc.lawyerId });
                                setAccountMenuOpen(false);
                              }}
                              className={cn(
                                'flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs transition-colors cursor-pointer',
                                isCurrent
                                  ? 'bg-[#EEF2FF] text-[#4F46E5] font-semibold cursor-default'
                                  : 'text-[#0A2540] hover:bg-[#F6F9FC]',
                              )}
                            >
                              <div>
                                <div>{acc.fullName}</div>
                                <div className="text-[11px] font-normal text-[#697386]">
                                  {roleLabel(acc.role)} · {acc.department}
                                </div>
                              </div>
                              {isCurrent && <Check className="h-4 w-4 text-[#4F46E5]" />}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  <div className="border-t border-[#EEF2F6] px-4 py-3 bg-[#F9FBFD]/60">
                    <label className="flex items-center justify-between gap-2 text-xs text-[#425466] cursor-pointer">
                      <span>浏览器刷新自动复原演练数据</span>
                      <input
                        type="checkbox"
                        checked={autoResetOnReload}
                        onChange={(e) => setAutoResetOnReload(e.target.checked)}
                        className="h-4 w-4 accent-[#635BFF]"
                      />
                    </label>
                  </div>

                  <div className="border-t border-[#EEF2F6] p-2 space-y-0.5">
                    <button
                      type="button"
                      onClick={() => {
                        setAccountMenuOpen(false);
                        onBackToLanding();
                      }}
                      className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-[#425466] hover:bg-[#F6F9FC] hover:text-[#0A2540] cursor-pointer"
                    >
                      <Home className="h-3.5 w-3.5" />
                      返回品牌介绍首页
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setAccountMenuOpen(false);
                        logout();
                        onBackToLanding();
                      }}
                      className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-[#C81E1E] hover:bg-[#FEF2F2] cursor-pointer"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      退出登录
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* 平板 / 笔记本紧凑横向导航条 */}
        <div className="flex xl:hidden items-center gap-1 overflow-x-auto border-t border-[#EEF2F6] px-4 py-2 lex-scroll">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => handleNavigate(item.key)}
                className={cn(
                  'inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer',
                  isActive
                    ? 'bg-[#EEF2FF] text-[#4F46E5] font-semibold'
                    : 'text-[#425466] hover:bg-[#F6F9FC]',
                )}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.title}
              </button>
            );
          })}
        </div>
      </header>

      {/* 宽敞的编辑风主内容画布 */}
      <main
        className={cn(
          'relative z-10 mx-auto max-w-[1380px] px-5 sm:px-8 py-8 transition-all',
          xrayOpen ? 'pb-[430px]' : 'pb-24',
        )}
      >
        {resetBanner && (
          <div className="mb-6 flex items-center justify-between gap-3 rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-5 py-3 text-xs sm:text-sm text-[#0E7C66]">
            <span className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {resetBanner}
            </span>
            <button
              type="button"
              onClick={clearResetBanner}
              className="text-xs font-medium underline cursor-pointer shrink-0"
            >
              知道了
            </button>
          </div>
        )}

        {activeTab === 'conflicts' && (
          <CasesConflictPage
            onOpenCaseWorkspace={handleOpenCaseWorkspace}
            onNavigate={handleNavigate}
          />
        )}
        {activeTab === 'concurrency' && <ConcurrencyLabPage onNavigate={handleNavigate} />}
        {activeTab === 'rag' && (
          <CaseWorkspacePage
            selectedCaseId={selectedCaseId}
            onSelectCaseId={setSelectedCaseId}
            pendingJumpLabel={pendingJumpLabel}
            onNavigate={handleNavigate}
          />
        )}
        {activeTab === 'hitl' && (
          <HitlReviewPage
            selectedCaseId={selectedCaseId}
            onSelectCaseId={setSelectedCaseId}
            onJumpToReaderAnchor={handleJumpToReaderAnchor}
            onNavigate={handleNavigate}
          />
        )}
        {activeTab === 'finance' && <FinancePage onNavigate={handleNavigate} />}
        {activeTab === 'security' && <SecurityLabPage onNavigate={handleNavigate} />}
        {activeTab === 'benchmarks' && <BenchmarksPage onNavigate={handleNavigate} />}
      </main>

      <EngineXRay open={xrayOpen} onToggle={() => setXrayOpen((v) => !v)} />
    </div>
  );
}

const VALID_MODULES: ModuleKey[] = [
  'conflicts',
  'concurrency',
  'rag',
  'hitl',
  'finance',
  'security',
  'benchmarks',
];

function parseInitialHash(): { view: AppView; tab: ModuleKey } {
  const hash = window.location.hash.replace(/^#\/?/, '').trim();
  if (hash === 'login') {
    return { view: 'login', tab: 'conflicts' };
  }
  if (hash.startsWith('workbench')) {
    const parts = hash.split('/');
    const maybeTab = parts[1] as ModuleKey | undefined;
    const tab = maybeTab && VALID_MODULES.includes(maybeTab) ? maybeTab : 'conflicts';
    return { view: 'workbench', tab };
  }
  return { view: 'landing', tab: 'conflicts' };
}

function AppRouter() {
  const { lawyer, loading } = useAuth();
  const initial = parseInitialHash();
  // 首次访问根路径默认进入 7 幕品牌门面；进入工作台后写入 URL 哈希，刷新浏览器保持当前页不跳回首页！
  const [view, setView] = useState<AppView>(initial.view);
  const [activeTab, setActiveTab] = useState<ModuleKey>(initial.tab);

  useEffect(() => {
    const targetHash =
      view === 'workbench'
        ? `#workbench/${activeTab}`
        : view === 'login'
          ? '#login'
          : '';
    if (window.location.hash !== targetHash) {
      window.history.replaceState(
        null,
        '',
        targetHash || window.location.pathname + window.location.search,
      );
    }
  }, [view, activeTab]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F6F9FC] text-[#0A2540]">
        <div className="flex items-center gap-3 rounded-2xl border border-[#E3E8EE] bg-white px-6 py-4 lex-card-shadow">
          <Scale className="h-5 w-5 text-[#635BFF] animate-pulse" />
          <span className="text-sm font-medium text-[#425466]">
            正在加载星辰律所 LexVault 平台...
          </span>
        </div>
      </div>
    );
  }

  if (view === 'landing') {
    return (
      <LandingPage
        onGoLogin={() => {
          setView('login');
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
        onEnterWorkbench={() => {
          setView(lawyer ? 'workbench' : 'login');
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
        onQuickBenchmarks={() => {
          setActiveTab('benchmarks');
          setView(lawyer ? 'workbench' : 'login');
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
      />
    );
  }

  if (view === 'login' || !lawyer) {
    return (
      <LoginView
        onBackHome={() => {
          setView('landing');
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
        onLoginSuccess={() => {
          setView('workbench');
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }}
      />
    );
  }

  return (
    <AuthenticatedShell
      activeTab={activeTab}
      onChangeTab={setActiveTab}
      onBackToLanding={() => {
        setView('landing');
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }}
    />
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}
