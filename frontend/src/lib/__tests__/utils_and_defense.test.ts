import { describe, expect, it } from 'vitest';
import { ApiError, getAuthToken, setAuthToken } from '@/lib/api';
import {
  describeActorClearance,
  FALLBACK_GOLDEN_ACCOUNTS,
  GOLDEN_LAWYER_IDS,
  selectGoldenDemoAccounts,
} from '@/lib/defenseConfig';
import {
  caseTypeLabel,
  docCategoryLabel,
  formatCurrency,
  formatDate,
  relationTypeLabel,
  roleLabel,
  shortId,
} from '@/lib/utils';
import type { DemoAccountSummary } from '@/types/api';

describe('utils & defenseConfig 纯函数单测', () => {
  it('formatCurrency 正确格式化合法数值与异常空值', () => {
    expect(formatCurrency(50000)).toBe('¥50,000.00');
    expect(formatCurrency('1234.5')).toBe('¥1,234.50');
    expect(formatCurrency(-385000)).toBe('-¥385,000.00');
    expect(formatCurrency(null)).toBe('¥0.00');
    expect(formatCurrency('not-a-number')).toBe('¥0.00');
  });

  it('roleLabel / caseTypeLabel / relationTypeLabel / docCategoryLabel 映射完整', () => {
    expect(roleLabel('PARTNER')).toBe('主管合伙人');
    expect(roleLabel('ASSOCIATE')).toBe('执业律师');
    expect(roleLabel('RISK_OFFICER')).toBe('风控合规官');
    expect(roleLabel(undefined)).toBe('未认证');

    expect(caseTypeLabel('M_AND_A')).toBe('并购重组');
    expect(caseTypeLabel('COMMERCIAL_LITIGATION')).toBe('商事诉讼');
    expect(relationTypeLabel('PARENT_SUBSIDIARY')).toBe('母子控股');
    expect(docCategoryLabel('CONTRACT')).toBe('商事合同');
  });

  it('formatDate 与 shortId 处理边界输入', () => {
    expect(formatDate('2026-06-30T10:00:00Z')).toBe('2026-06-30');
    expect(formatDate(null)).toBe('—');
    expect(shortId('44444444-4444-4444-4444-444444444402')).toBe('44444444');
    expect(shortId(undefined)).toBe('—');
  });

  it('selectGoldenDemoAccounts 严格按 张伟 -> 李敏 -> 王合规 排序并兜底回退', () => {
    const shuffled: DemoAccountSummary[] = [
      FALLBACK_GOLDEN_ACCOUNTS[2],
      {
        lawyerId: '99999999-9999-9999-9999-999999999999',
        firmId: '11111111-1111-1111-1111-111111111111',
        fullName: '压测律师',
        email: 'scale@starlaw.cn',
        role: 'ASSOCIATE',
        department: '压测部',
        hourlyRate: 1000,
      },
      FALLBACK_GOLDEN_ACCOUNTS[0],
      FALLBACK_GOLDEN_ACCOUNTS[1],
    ];
    const selected = selectGoldenDemoAccounts(shuffled);
    expect(selected.map((a) => a.lawyerId)).toEqual([
      GOLDEN_LAWYER_IDS.ZHANG_WEI,
      GOLDEN_LAWYER_IDS.LI_MIN,
      GOLDEN_LAWYER_IDS.WANG_COMPLIANCE,
    ]);
    expect(selectGoldenDemoAccounts([])).toEqual(FALLBACK_GOLDEN_ACCOUNTS);
  });

  it('describeActorClearance 准确区分三类角色保密墙权限边界', () => {
    expect(describeActorClearance('PARTNER')).toContain('Project Falcon');
    expect(describeActorClearance('ASSOCIATE')).toContain('RLS 内核硬隔离');
    expect(describeActorClearance('RISK_OFFICER')).toContain('绝密并购案仍受保密墙保护');
  });

  it('setAuthToken / getAuthToken 与 ApiError 行为正确', () => {
    expect(getAuthToken()).toBeNull();
    setAuthToken('jwt-demo-token');
    expect(getAuthToken()).toBe('jwt-demo-token');
    setAuthToken(null);
    expect(getAuthToken()).toBeNull();

    const err = new ApiError('超额核销被拦截', 409, 'OVERPAYMENT_NOT_ALLOWED');
    expect(err.status).toBe(409);
    expect(err.code).toBe('OVERPAYMENT_NOT_ALLOWED');
    expect(err.message).toBe('超额核销被拦截');
  });
});
