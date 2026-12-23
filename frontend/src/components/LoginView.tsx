import React, { useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  KeyRound,
  Scale,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { ApiError } from '@/lib/api';
import { describeActorClearance, FALLBACK_GOLDEN_ACCOUNTS } from '@/lib/defenseConfig';
import { Badge, Button, Input } from '@/components/ui/primitives';
import { cn, formatCurrency, roleLabel } from '@/lib/utils';

interface LoginViewProps {
  onBackHome: () => void;
  onLoginSuccess: () => void;
}

/**
 * Clean, authentic enterprise sign-in page (Layer 1).
 * Standard email/password login takes center stage; the 3-actor defense quick switcher
 * stays neatly tucked inside a collapsible drawer so the page looks like a real law-firm portal.
 */
export function LoginView({ onBackHome, onLoginSuccess }: LoginViewProps) {
  const { demoAccounts, loginWithPassword, switchDemoAccount, switching } = useAuth();
  const [email, setEmail] = useState('zhangwei@starlaw.cn');
  const [password, setPassword] = useState('LexVault@2026');
  const [error, setError] = useState<string | null>(null);
  const [quickDrawerOpen, setQuickDrawerOpen] = useState(false);

  const accounts = demoAccounts.length > 0 ? demoAccounts : FALLBACK_GOLDEN_ACCOUNTS;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await loginWithPassword(email.trim(), password);
      onLoginSuccess();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '登录失败，请检查后端服务是否已启动');
    }
  };

  const handleQuickSwitch = async (targetEmail: string) => {
    setError(null);
    try {
      await switchDemoAccount({ email: targetEmail });
      onLoginSuccess();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '身份切换失败，请确认核心服务已运行');
    }
  };

  return (
    <div className="relative min-h-screen bg-[#F6F9FC] text-[#0A2540] flex flex-col justify-between overflow-hidden">
      {/* Subtle architectural guide rails & top luminous aura */}
      <div className="pointer-events-none fixed inset-0 lex-editorial-grid opacity-75" />
      <div className="pointer-events-none absolute top-0 left-0 right-0 h-[360px] lex-brand-aura" />
      <div className="pointer-events-none absolute top-0 left-0 right-0 h-[3px] bg-gradient-to-r from-[#635BFF] via-[#EC4899] to-[#F59E0B]" />

      {/* Minimal Top Bar */}
      <header className="relative z-10 mx-auto flex h-18 w-full max-w-[1200px] items-center justify-between px-6 sm:px-10">
        <button
          type="button"
          onClick={onBackHome}
          className="inline-flex items-center gap-2 text-xs font-medium text-[#425466] hover:text-[#635BFF] transition-colors cursor-pointer"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          返回品牌介绍首页
        </button>

        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#0A2540] text-[#F5C16C]">
            <Scale className="h-3.5 w-3.5" />
          </div>
          <span className="font-legal text-sm font-bold text-[#0A2540]">LexVault</span>
        </div>
      </header>

      {/* Centered Enterprise Sign-In Card */}
      <main className="relative z-10 flex flex-1 items-center justify-center px-5 py-10">
        <div className="w-full max-w-[450px] space-y-6">
          <div className="overflow-hidden rounded-2xl border border-[#DCE4EE] bg-white p-8 sm:p-9 lex-elevated-shadow space-y-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-[#F5F7FF] border border-[#D8E0FF] px-3 py-0.5 text-[11px] font-semibold text-[#4F46E5]">
                <ShieldCheck className="h-3.5 w-3.5" />
                星辰律师事务所 · 安全执业认证
              </div>
              <h1 className="font-legal text-2xl font-bold text-[#0A2540]">登录您的执业账号</h1>
              <p className="text-xs leading-relaxed text-[#697386]">
                登录成功后将签发真实 JWT，并在每个 PostgreSQL 事务起点自动注入{' '}
                <code className="font-data text-[#4F46E5]">SET LOCAL</code> 行级安全上下文。
              </p>
            </div>

            {error && (
              <div className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs leading-relaxed text-[#C81E1E]">
                {error}
              </div>
            )}

            {/* Primary Enterprise Email + Password Form */}
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                  执业邮箱
                </label>
                <Input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="zhangwei@starlaw.cn"
                  required
                />
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label className="text-xs font-medium text-[#425466]">登录密码</label>
                  <span className="font-data text-[11px] text-[#8792A2]">
                    统一密码 LexVault@2026
                  </span>
                </div>
                <Input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>

              <Button
                type="submit"
                variant="brand"
                size="lg"
                className="w-full bg-[#635BFF] hover:bg-[#4F46E5]"
                disabled={switching}
              >
                <KeyRound className="h-4 w-4" />
                {switching ? '正在验证并进入工作台...' : '登录执业工作台'}
              </Button>
            </form>

            {/* Collapsible Defense Quick-Switch Drawer (Hidden by default for real enterprise feel) */}
            <div className="border-t border-[#EEF2F6] pt-4">
              <button
                type="button"
                onClick={() => setQuickDrawerOpen((v) => !v)}
                className="flex w-full items-center justify-between rounded-xl bg-[#F9FBFD] border border-[#E3E8EE] px-4 py-2.5 text-xs font-medium text-[#425466] hover:border-[#635BFF]/50 hover:text-[#0A2540] transition-colors cursor-pointer"
              >
                <span className="flex items-center gap-2">
                  <Sparkles className="h-3.5 w-3.5 text-[#635BFF]" />
                  答辩评委快捷切换通道（3 位演示律师）
                </span>
                <ChevronDown
                  className={cn(
                    'h-4 w-4 text-[#8792A2] transition-transform',
                    quickDrawerOpen && 'rotate-180',
                  )}
                />
              </button>

              {quickDrawerOpen && (
                <div className="mt-3 space-y-2.5">
                  {accounts.map((acc) => (
                    <button
                      key={acc.email}
                      type="button"
                      disabled={switching}
                      onClick={() => handleQuickSwitch(acc.email)}
                      className="group w-full rounded-xl border border-[#E3E8EE] bg-white p-3.5 text-left transition-all hover:border-[#635BFF] hover:bg-[#F9FBFF] cursor-pointer disabled:opacity-50"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-[#0A2540]">{acc.fullName}</span>
                          <Badge
                            variant={
                              acc.role === 'PARTNER'
                                ? 'navy'
                                : acc.role === 'RISK_OFFICER'
                                  ? 'brass'
                                  : 'jade'
                            }
                          >
                            {roleLabel(acc.role)}
                          </Badge>
                          <span className="font-data text-[11px] text-[#8792A2]">
                            {formatCurrency(acc.hourlyRate)}/h
                          </span>
                        </div>
                        <ArrowRight className="h-3.5 w-3.5 text-[#8792A2] group-hover:translate-x-0.5 group-hover:text-[#635BFF] transition-transform" />
                      </div>
                      <div className="mt-1 text-[11px] text-[#697386]">
                        {describeActorClearance(acc.role)}
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <p className="text-center text-xs text-[#8792A2]">
            登录进入后支持随时点击顶部「复原数据」或刷新恢复 S001 金标准演练状态
          </p>
        </div>
      </main>

      <footer className="relative z-10 py-4 text-center text-[11px] text-[#8792A2]">
        © 2026 星辰律师事务所 · LexVault
      </footer>
    </div>
  );
}
