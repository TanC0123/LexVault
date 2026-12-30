import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { getAuthToken } from '@/lib/api';
import { FALLBACK_GOLDEN_ACCOUNTS, GOLDEN_LAWYER_IDS } from '@/lib/defenseConfig';
import type { AuthenticatedLawyer } from '@/types/api';

const mockApi = vi.hoisted(() => ({
  listDemoAccounts: vi.fn(),
  me: vi.fn(),
  login: vi.fn(),
  demoSwitch: vi.fn(),
  resetDemoSandbox: vi.fn(),
  aiClearCache: vi.fn(),
}));

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api');
  return {
    ...actual,
    api: mockApi,
  };
});

const ZHANG: AuthenticatedLawyer = {
  lawyerId: GOLDEN_LAWYER_IDS.ZHANG_WEI,
  firmId: '11111111-1111-1111-1111-111111111111',
  barNo: '11101201610000101',
  fullName: '张伟',
  email: 'zhangwei@starlaw.cn',
  role: 'PARTNER',
  department: '商事争议与并购部',
  hourlyRate: 2800,
};

const LI: AuthenticatedLawyer = {
  lawyerId: GOLDEN_LAWYER_IDS.LI_MIN,
  firmId: '11111111-1111-1111-1111-111111111111',
  barNo: '11101202010000202',
  fullName: '李敏',
  email: 'limin@starlaw.cn',
  role: 'ASSOCIATE',
  department: '公司业务部',
  hourlyRate: 1500,
};

function Harness() {
  const { lawyer, loading, sessionEpoch, loginWithPassword, switchDemoAccount, logout } = useAuth();
  if (loading) return <div>loading</div>;
  return (
    <div>
      <div data-testid="lawyer-name">{lawyer ? `${lawyer.fullName}:${lawyer.role}` : 'ANON'}</div>
      <div data-testid="session-epoch">{sessionEpoch}</div>
      <button type="button" onClick={() => loginWithPassword('zhangwei@starlaw.cn', 'LexVault@2026')}>
        login-zhang
      </button>
      <button type="button" onClick={() => switchDemoAccount({ lawyerId: GOLDEN_LAWYER_IDS.LI_MIN })}>
        switch-li
      </button>
      <button type="button" onClick={logout}>
        logout
      </button>
    </div>
  );
}

describe('AuthContext 登录态切换与 Token 隔离单测', () => {
  beforeEach(() => {
    mockApi.listDemoAccounts.mockResolvedValue(FALLBACK_GOLDEN_ACCOUNTS);
    mockApi.resetDemoSandbox.mockResolvedValue({ resetExecuted: true, detailJson: '{}' });
    mockApi.aiClearCache.mockResolvedValue({ deleted_keys: 0 });
  });

  it('登录、快捷切换角色与登出均正确更新 JWT 存储并递增 sessionEpoch', async () => {
    const user = userEvent.setup();
    mockApi.login.mockResolvedValueOnce({
      accessToken: 'jwt-zhang',
      tokenType: 'Bearer',
      expiresInSeconds: 3600,
      lawyer: ZHANG,
    });
    mockApi.demoSwitch.mockResolvedValueOnce({
      accessToken: 'jwt-li',
      tokenType: 'Bearer',
      expiresInSeconds: 3600,
      lawyer: LI,
    });

    render(
      <AuthProvider>
        <Harness />
      </AuthProvider>,
    );

    expect(await screen.findByTestId('lawyer-name')).toHaveTextContent('ANON');
    expect(screen.getByTestId('session-epoch')).toHaveTextContent('0');

    await user.click(screen.getByRole('button', { name: 'login-zhang' }));
    await waitFor(() => {
      expect(screen.getByTestId('lawyer-name')).toHaveTextContent('张伟:PARTNER');
      expect(screen.getByTestId('session-epoch')).toHaveTextContent('1');
      expect(getAuthToken()).toBe('jwt-zhang');
    });

    await user.click(screen.getByRole('button', { name: 'switch-li' }));
    await waitFor(() => {
      expect(screen.getByTestId('lawyer-name')).toHaveTextContent('李敏:ASSOCIATE');
      expect(screen.getByTestId('session-epoch')).toHaveTextContent('2');
      expect(getAuthToken()).toBe('jwt-li');
    });

    await user.click(screen.getByRole('button', { name: 'logout' }));
    await waitFor(() => {
      expect(screen.getByTestId('lawyer-name')).toHaveTextContent('ANON');
      expect(screen.getByTestId('session-epoch')).toHaveTextContent('3');
      expect(getAuthToken()).toBeNull();
    });
  });

  it('本地残留失效 Token 时自动清理并回落未登录态', async () => {
    localStorage.setItem('lexvault_jwt_token', 'expired-token');
    mockApi.me.mockRejectedValueOnce(new Error('401 Unauthorized'));

    render(
      <AuthProvider>
        <Harness />
      </AuthProvider>,
    );

    expect(await screen.findByTestId('lawyer-name')).toHaveTextContent('ANON');
    expect(getAuthToken()).toBeNull();
  });
});
