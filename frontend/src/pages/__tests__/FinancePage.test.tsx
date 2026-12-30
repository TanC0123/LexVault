import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { FinancePage } from '@/pages/FinancePage';
import { ApiError } from '@/lib/api';
import type { InvoiceResponse, KpiDashboardResponse, PaymentLedgerRow } from '@/types/api';

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    sessionEpoch: 1,
  }),
}));

vi.mock('@/components/EChart', () => ({
  EChart: () => <div data-testid="mock-echart" />,
}));

const mockApi = vi.hoisted(() => ({
  listTimeEntries: vi.fn(),
  listInvoices: vi.fn(),
  listLedger: vi.fn(),
  getKpiSummary: vi.fn(),
  allocatePayment: vi.fn(),
  reversePayment: vi.fn(),
  approveTimeEntry: vi.fn(),
}));

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api');
  return {
    ...actual,
    api: mockApi,
  };
});

const DEMO_INVOICE: InvoiceResponse = {
  invoiceId: '88888888-8888-8888-8888-888888888801',
  firmId: '11111111-1111-1111-1111-111111111111',
  caseId: '44444444-4444-4444-4444-444444444401',
  caseNo: 'LX-2026-CL-001',
  caseTitle: '星河智能科技买卖合同违约纠纷案',
  agreementId: null,
  invoiceNo: 'INV-2026-0001',
  totalAmount: 200000,
  paidAmount: 50000,
  remainingAmount: 150000,
  status: 'PARTIAL_PAID',
  dueDate: '2026-06-30',
  issuedAt: '2026-03-01T10:00:00Z',
};

const DEMO_LEDGER: PaymentLedgerRow[] = [
  {
    ledgerId: '99999999-1111-1111-1111-111111111101',
    firmId: '11111111-1111-1111-1111-111111111111',
    caseId: '44444444-4444-4444-4444-444444444401',
    invoiceId: DEMO_INVOICE.invoiceId,
    invoiceNo: DEMO_INVOICE.invoiceNo,
    entryType: 'RECEIPT',
    amount: 50000,
    idempotencyKey: 'PAY-INIT-0001',
    refLedgerId: null,
    operatorId: '22222222-2222-2222-2222-222222222201',
    operatorName: '张伟',
    remark: '首期收款核销',
    receivedAt: '2026-03-05T14:00:00Z',
  },
  {
    ledgerId: '99999999-1111-1111-1111-111111111102',
    firmId: '11111111-1111-1111-1111-111111111111',
    caseId: '44444444-4444-4444-4444-444444444401',
    invoiceId: DEMO_INVOICE.invoiceId,
    invoiceNo: DEMO_INVOICE.invoiceNo,
    entryType: 'RECEIPT',
    amount: 20000,
    idempotencyKey: 'PAY-ERR-0002',
    refLedgerId: null,
    operatorId: '22222222-2222-2222-2222-222222222201',
    operatorName: '张伟',
    remark: '误录重复收款',
    receivedAt: '2026-03-06T10:00:00Z',
  },
  {
    ledgerId: '99999999-1111-1111-1111-111111111103',
    firmId: '11111111-1111-1111-1111-111111111111',
    caseId: '44444444-4444-4444-4444-444444444401',
    invoiceId: DEMO_INVOICE.invoiceId,
    invoiceNo: DEMO_INVOICE.invoiceNo,
    entryType: 'REVERSAL_RED_INK',
    amount: -20000,
    idempotencyKey: 'REV-ERR-0002',
    refLedgerId: '99999999-1111-1111-1111-111111111102',
    operatorId: '22222222-2222-2222-2222-222222222201',
    operatorName: '张伟',
    remark: '红冲误录流水',
    receivedAt: '2026-03-06T10:05:00Z',
  },
];

const DEMO_KPI: KpiDashboardResponse = {
  dataSource: 'mv_firm_kpi_summary',
  refreshCommandHint: 'REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary',
  realtimeTotals: {
    activeInvoiceCount: 1,
    realtimeInvoicedAmount: 200000,
    realtimePaidAmount: 50000,
  },
  lawyerSummaries: [],
};

describe('FinancePage 财务核销、超额拦截与不可变红冲单测', () => {
  beforeEach(() => {
    mockApi.listTimeEntries.mockResolvedValue([]);
    mockApi.listInvoices.mockResolvedValue([DEMO_INVOICE]);
    mockApi.listLedger.mockResolvedValue(DEMO_LEDGER);
    mockApi.getKpiSummary.mockResolvedValue(DEMO_KPI);
  });

  it('点击「测试超额拦截 (409)」填入超额金额并在后端拒绝时准确展示 409 错误横幅', async () => {
    const user = userEvent.setup();
    mockApi.allocatePayment.mockRejectedValueOnce(
      new ApiError('核销金额超出账单待收余额', 409, 'OVERPAYMENT_NOT_ALLOWED'),
    );

    render(<FinancePage onNavigate={vi.fn()} />);

    await user.click(await screen.findByRole('button', { name: /收款核销/ }));
    await user.click(screen.getByRole('button', { name: /测试超额拦截 \(409\)/ }));

    const amountInput = screen.getByRole('spinbutton') as HTMLInputElement;
    expect(amountInput.value).toBe('200000');

    await user.click(screen.getByRole('button', { name: /确认核销入账/ }));

    expect(
      await screen.findByText('[OVERPAYMENT_NOT_ALLOWED] 核销金额超出账单待收余额'),
    ).toBeInTheDocument();
  });

  it('幂等重放命中时提示未重复扣款并关闭弹窗刷新台账', async () => {
    const user = userEvent.setup();
    mockApi.allocatePayment.mockResolvedValueOnce({
      ledgerId: '99999999-1111-1111-1111-111111111199',
      invoiceId: DEMO_INVOICE.invoiceId,
      wasIdempotent: true,
      newPaidAmount: 100000,
      invoiceStatus: 'PARTIAL_PAID',
    });

    render(<FinancePage onNavigate={vi.fn()} />);

    await user.click(await screen.findByRole('button', { name: /收款核销/ }));
    await user.click(screen.getByRole('button', { name: /确认核销入账/ }));

    expect(await screen.findByText(/幂等重放命中（未重复扣款）/)).toBeInTheDocument();
    await waitFor(() => {
      expect(mockApi.listInvoices).toHaveBeenCalledTimes(2);
    });
  });

  it('不可变流水页签：已红冲原凭证与红冲凭证禁止再次冲正，未冲正凭证可提交红冲', async () => {
    const user = userEvent.setup();
    mockApi.reversePayment.mockResolvedValueOnce({
      reversalLedgerId: '99999999-1111-1111-1111-111111111104',
      originalLedgerId: '99999999-1111-1111-1111-111111111101',
      invoiceId: DEMO_INVOICE.invoiceId,
      newPaidAmount: 0,
      invoiceStatus: 'ISSUED',
    });

    render(<FinancePage onNavigate={vi.fn()} />);

    await user.click(await screen.findByRole('button', { name: /不可变流水与红冲/ }));

    // 3 笔流水中：1 笔已红冲原凭证、1 笔红冲凭证、仅 1 笔允许点击「错账红冲」
    expect(screen.getByText('已红冲冲正')).toBeInTheDocument();
    expect(screen.getByText('不可再改')).toBeInTheDocument();
    const reverseButtons = screen.getAllByRole('button', { name: /错账红冲/ });
    expect(reverseButtons).toHaveLength(1);

    await user.click(reverseButtons[0]);
    expect(screen.getByText('执行不可变财务红冲')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /确认执行红冲/ }));

    await waitFor(() => {
      expect(mockApi.reversePayment).toHaveBeenCalledWith(
        '99999999-1111-1111-1111-111111111101',
        expect.objectContaining({
          idempotencyKey: expect.stringMatching(/^REV-99999999-/),
          reason: expect.stringContaining('红冲'),
        }),
      );
    });
    expect(await screen.findByText(/红冲凭证已生成：原收款流水永久保留/)).toBeInTheDocument();
  });
});
