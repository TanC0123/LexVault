import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(amount: number | string | null | undefined): string {
  const num = typeof amount === 'string' ? parseFloat(amount) : Number(amount ?? 0);
  if (Number.isNaN(num)) return '¥0.00';
  return new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency: 'CNY',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  return value.slice(0, 10);
}

export function shortId(uuid: string | null | undefined, len = 8): string {
  if (!uuid) return '—';
  return uuid.slice(0, len);
}

export function roleLabel(role: string | null | undefined): string {
  switch (role) {
    case 'PARTNER':
      return '主管合伙人';
    case 'SENIOR':
      return '资深律师';
    case 'ASSOCIATE':
      return '执业律师';
    case 'RISK_OFFICER':
      return '风控合规官';
    case 'ADMIN':
      return '系统管理员';
    default:
      return role || '未认证';
  }
}

export function caseTypeLabel(caseType: string): string {
  switch (caseType) {
    case 'COMMERCIAL_LITIGATION':
      return '商事诉讼';
    case 'M_AND_A':
      return '并购重组';
    case 'LABOR':
      return '劳动争议';
    case 'IP':
      return '知识产权';
    case 'CORPORATE_ADVISORY':
      return '常年顾问';
    default:
      return caseType;
  }
}

export function relationTypeLabel(rel: string): string {
  switch (rel) {
    case 'PARENT_SUBSIDIARY':
      return '母子控股';
    case 'ACTUAL_CONTROLLER':
      return '实际控制';
    case 'AFFILIATE':
      return '关联参股';
    case 'GUARANTOR':
      return '连带担保';
    case 'SPOUSE':
      return '近亲属';
    default:
      return rel;
  }
}

export function docCategoryLabel(cat: string): string {
  switch (cat) {
    case 'CONTRACT':
      return '商事合同';
    case 'PLEADING':
      return '诉讼文书';
    case 'EVIDENCE':
      return '证据卷宗';
    case 'RULING':
      return '裁判文书';
    default:
      return cat;
  }
}
