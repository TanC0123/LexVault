import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { LoginView } from '@/components/LoginView';
import { ApiError } from '@/lib/api';
import { FALLBACK_GOLDEN_ACCOUNTS } from '@/lib/defenseConfig';

const mockLoginWithPassword = vi.fn();
const mockSwitchDemoAccount = vi.fn();

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    demoAccounts: FALLBACK_GOLDEN_ACCOUNTS,
    loginWithPassword: mockLoginWithPassword,
    switchDemoAccount: mockSwitchDemoAccount,
    switching: false,
  }),
}));

describe('LoginView 登录与角色快捷切换组件单测', () => {
  it('默认填充张伟执业邮箱并成功提交标准密码登录', async () => {
    const user = userEvent.setup();
    const onBackHome = vi.fn();
    const onLoginSuccess = vi.fn();
    mockLoginWithPassword.mockResolvedValueOnce(undefined);

    render(<LoginView onBackHome={onBackHome} onLoginSuccess={onLoginSuccess} />);

    const emailInput = screen.getByPlaceholderText('zhangwei@starlaw.cn') as HTMLInputElement;
    expect(emailInput.value).toBe('zhangwei@starlaw.cn');

    await user.click(screen.getByRole('button', { name: /登录执业工作台/ }));

    await waitFor(() => {
      expect(mockLoginWithPassword).toHaveBeenCalledWith('zhangwei@starlaw.cn', 'LexVault@2026');
      expect(onLoginSuccess).toHaveBeenCalledTimes(1);
    });
  });

  it('凭证错误时精准展示后端返回的 ApiError 提示且不触发成功回调', async () => {
    const user = userEvent.setup();
    const onLoginSuccess = vi.fn();
    mockLoginWithPassword.mockRejectedValueOnce(new ApiError('执业邮箱或密码错误', 401, 'INVALID_CREDENTIALS'));

    render(<LoginView onBackHome={vi.fn()} onLoginSuccess={onLoginSuccess} />);

    await user.click(screen.getByRole('button', { name: /登录执业工作台/ }));

    expect(await screen.findByText('执业邮箱或密码错误')).toBeInTheDocument();
    expect(onLoginSuccess).not.toHaveBeenCalled();
  });

  it('默认收起评委快捷切换抽屉，展开后可一键切换至执业律师李敏', async () => {
    const user = userEvent.setup();
    const onLoginSuccess = vi.fn();
    mockSwitchDemoAccount.mockResolvedValueOnce(undefined);

    render(<LoginView onBackHome={vi.fn()} onLoginSuccess={onLoginSuccess} />);

    expect(screen.queryByText('李敏')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /答辩评委快捷切换通道/ }));
    expect(screen.getByText('张伟')).toBeInTheDocument();
    expect(screen.getByText('李敏')).toBeInTheDocument();
    expect(screen.getByText('王合规')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /李敏/ }));

    await waitFor(() => {
      expect(mockSwitchDemoAccount).toHaveBeenCalledWith({ email: 'limin@starlaw.cn' });
      expect(onLoginSuccess).toHaveBeenCalledTimes(1);
    });
  });
});
