import React, { useState } from 'react';
import { ArrowRight, KeyRound, Scale, ShieldCheck, Sparkles, UserCheck } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { ApiError } from '@/lib/api';
import { Badge, Button, Input } from '@/components/ui/primitives';
import { formatCurrency, roleLabel } from '@/lib/utils';

export function LoginView() {
  const { demoAccounts, loginWithPassword, switchDemoAccount, switching } = useAuth();
  const [email, setEmail] = useState('zhangwei@starlaw.cn');
  const [password, setPassword] = useState('LexVault@2026');
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await loginWithPassword(email.trim(), password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '登录失败，请检查后端服务是否启动');
    }
  };

  const handleQuickSwitch = async (targetEmail: string) => {
    setError(null);
    try {
      await switchDemoAccount({ email: targetEmail });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '演示切角失败，请确认 core-java (8080) 已运行');
    }
  };

  return (
    <div className="min-h-screen bg-[#091220] text-white flex flex-col lg:flex-row">
      {/* Left: Chambers Editorial Architectural Thesis */}
      <div className="relative flex-1 flex flex-col justify-between p-8 lg:p-14 border-b lg:border-b-0 lg:border-r border-[#1E304C] overflow-hidden">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.07]"
          style={{
            backgroundImage:
              'linear-gradient(to right, #94A3B8 1px, transparent 1px), linear-gradient(to bottom, #94A3B8 1px, transparent 1px)',
            backgroundSize: '48px 48px',
          }}
        />
        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-[#B58428]/60 bg-[#14243D] text-[#E5B85C]">
            <Scale className="h-5 w-5" />
          </div>
          <div>
            <div className="font-legal text-lg font-bold tracking-wide text-white">LexVault</div>
            <div className="font-data text-[10px] uppercase tracking-[0.2em] text-[#94A3B8]">
              星辰律师事务所 · PostgreSQL 17 Legal OS
            </div>
          </div>
        </div>

        <div className="relative z-10 my-12 max-w-xl space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#B58428]/40 bg-[#B58428]/10 px-3 py-1 text-xs text-[#E7CFA0]">
            <ShieldCheck className="h-3.5 w-3.5" />
            PostgreSQL 17 多模一体化引擎 · FORCE RLS 法律防火墙
          </div>
          <h1 className="font-legal text-3xl lg:text-4xl font-bold leading-snug tracking-tight text-white">
            智能案件协作、合规台账与
            <span className="text-[#E5B85C]">可溯源法律 RAG</span> 审理台
          </h1>
          <p className="text-sm leading-relaxed text-[#A8B8CD]">
            在一个事务引擎内统一承载 3 跳递归股权冲突核查、不可变红冲账务、`daterange` 时态法条混合检索、
            事务级 <code className="font-data text-[#E7CFA0]">SET LOCAL</code> 行级安全隔离与 HITL 人工审批落库闭环。
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
            {[
              { label: '数据库安全底座', value: 'FORCE RLS', sub: '连接池 SET LOCAL 零串号' },
              { label: '时态混合检索', value: '98% Recall@5', sub: '单 SQL HNSW + GIN + RRF' },
              { label: '财务审计合规', value: '不可变红冲', sub: 'FOR UPDATE + 幂等键核销' },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-lg border border-[#1E314E] bg-[#0E1A2D]/80 p-3.5"
              >
                <div className="text-[11px] text-[#8EA2BC]">{item.label}</div>
                <div className="mt-1 font-data text-sm font-semibold text-white">{item.value}</div>
                <div className="mt-0.5 text-[11px] text-[#64748B]">{item.sub}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 flex flex-wrap items-center gap-4 text-[11px] font-data text-[#64748B]">
          <span>Java Core :8080 (Source of Truth)</span>
          <span>•</span>
          <span>Python AI :8000 (RAG & Agent)</span>
          <span>•</span>
          <span>PG17 pgvector + Redis 7</span>
        </div>
      </div>

      {/* Right: Auth & One-Click Defense Persona Switcher */}
      <div className="w-full lg:w-[460px] shrink-0 bg-[#F4F6F9] text-[#0F1D32] flex flex-col justify-center p-8 lg:p-10">
        <div className="space-y-6">
          <div>
            <h2 className="font-legal text-2xl font-bold text-[#0F1D32]">执业身份认证</h2>
            <p className="mt-1 text-xs text-[#52657E]">
              所有请求将通过 JWT 签发身份并在 PostgreSQL 事务起点注入 `SET LOCAL` 行级安全上下文。
            </p>
          </div>

          {error && (
            <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs text-[#B91C1C]">
              {error}
            </div>
          )}

          {/* Golden Demo Accounts for Live Defense */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[#334863] flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-[#B58428]" />
                答辩快捷切换演示身份（签发真实 JWT）
              </span>
              <Badge variant="brass">Demo Mode</Badge>
            </div>
            <div className="space-y-2">
              {(demoAccounts.length > 0
                ? demoAccounts
                : [
                    {
                      lawyerId: '22222222-2222-2222-2222-222222222201',
                      firmId: '11111111-1111-1111-1111-111111111111',
                      fullName: '张伟',
                      email: 'zhangwei@starlaw.cn',
                      role: 'PARTNER',
                      department: '商事争议与并购部',
                      hourlyRate: 2800,
                    },
                    {
                      lawyerId: '22222222-2222-2222-2222-222222222202',
                      firmId: '11111111-1111-1111-1111-111111111111',
                      fullName: '李敏',
                      email: 'limin@starlaw.cn',
                      role: 'ASSOCIATE',
                      department: '公司业务部',
                      hourlyRate: 1500,
                    },
                    {
                      lawyerId: '22222222-2222-2222-2222-222222222203',
                      firmId: '11111111-1111-1111-1111-111111111111',
                      fullName: '王合规',
                      email: 'wangcompliance@starlaw.cn',
                      role: 'RISK_OFFICER',
                      department: '风控合规部',
                      hourlyRate: 2000,
                    },
                  ]
              ).map((acc) => {
                const clearance =
                  acc.role === 'PARTNER'
                    ? '普通案 + 绝密并购案 (Project Falcon) 全权主办'
                    : acc.role === 'ASSOCIATE'
                      ? '仅普通案协办 · 绝密案被 RLS 内核硬隔离'
                      : '全所非绝密案风控审计 · 绝密案仍受保密墙拦截';
                return (
                  <button
                    key={acc.email}
                    type="button"
                    disabled={switching}
                    onClick={() => handleQuickSwitch(acc.email)}
                    className="group w-full rounded-lg border border-[#DCE2EA] bg-white p-3 text-left transition-all hover:border-[#0F1D32] hover:shadow-sm cursor-pointer disabled:opacity-50"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <UserCheck className="h-4 w-4 text-[#0F1D32]" />
                        <span className="font-semibold text-sm text-[#0F1D32]">{acc.fullName}</span>
                        <Badge
                          variant={
                            acc.role === 'PARTNER'
                              ? 'navy'
                              : acc.role === 'RISK_OFFICER'
                                ? 'brass'
                                : 'default'
                          }
                        >
                          {roleLabel(acc.role)}
                        </Badge>
                      </div>
                      <ArrowRight className="h-3.5 w-3.5 text-[#94A3B8] transition-transform group-hover:translate-x-0.5 group-hover:text-[#0F1D32]" />
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[11px] text-[#52657E]">
                      <span>{acc.department}</span>
                      <span className="font-data">{formatCurrency(acc.hourlyRate)}/h</span>
                    </div>
                    <div className="mt-1 text-[11px] text-[#64748B]">{clearance}</div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Standard BCrypt Login Form */}
          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-[#DCE2EA]" />
            </div>
            <div className="relative flex justify-center text-[11px]">
              <span className="bg-[#F4F6F9] px-2 text-[#64748B]">或使用邮箱与 BCrypt 密码登录</span>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">执业邮箱</label>
              <Input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="zhangwei@starlaw.cn"
                required
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">
                登录密码 <span className="font-data text-[#94A3B8]">(演示统一密码 LexVault@2026)</span>
              </label>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <Button type="submit" size="lg" className="w-full" disabled={switching}>
              <KeyRound className="h-4 w-4" />
              {switching ? '正在验证并签发 JWT...' : '登录工作台'}
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
