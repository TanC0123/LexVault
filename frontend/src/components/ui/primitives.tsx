import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { ArrowRight, ChevronDown, Compass, X } from 'lucide-react';
import { cn } from '@/lib/utils';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-[13px] font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#5469D4]/35 disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
  {
    variants: {
      variant: {
        default:
          'bg-[#0A2540] text-white hover:bg-[#16385B] shadow-[0_1px_2px_rgba(10,37,64,0.16)]',
        brand:
          'bg-[#5469D4] text-white hover:bg-[#4356BC] shadow-[0_2px_6px_rgba(84,105,212,0.28)]',
        brass:
          'bg-[#B47B2B] text-white hover:bg-[#9A661F] shadow-[0_1px_3px_rgba(180,123,43,0.25)]',
        destructive:
          'bg-[#DF1B41] text-white hover:bg-[#C01436] shadow-[0_1px_3px_rgba(223,27,65,0.22)]',
        emerald:
          'bg-[#0E7C66] text-white hover:bg-[#0B6653] shadow-[0_1px_3px_rgba(14,124,102,0.22)]',
        outline:
          'border border-[#D8E1EB] bg-white text-[#0A2540] hover:bg-[#F6F9FC] hover:border-[#B9C6D6] shadow-[0_1px_2px_rgba(10,37,64,0.03)]',
        ghost: 'text-[#425466] hover:bg-[#EEF2F7] hover:text-[#0A2540]',
        subtle: 'bg-[#EEF2FF] text-[#4356BC] hover:bg-[#E0E7FF]',
      },
      size: {
        default: 'h-9.5 px-4 py-2',
        sm: 'h-8 px-3 text-xs rounded-md',
        lg: 'h-11 px-5 text-sm font-semibold rounded-xl',
        icon: 'h-9 w-9',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button ref={ref} className={cn(buttonVariants({ variant, size, className }))} {...props} />
  ),
);
Button.displayName = 'Button';

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11.5px] font-medium border transition-colors',
  {
    variants: {
      variant: {
        default: 'bg-[#F1F5F9] text-[#425466] border-[#E3E8EE]',
        navy: 'bg-[#EEF2FF] text-[#3B4FB8] border-[#D8E0FF]',
        brass: 'bg-[#FDF6E7] text-[#9A6B21] border-[#F2DCAD]',
        crimson: 'bg-[#FEF2F2] text-[#C81E1E] border-[#FECACA]',
        jade: 'bg-[#ECFDF5] text-[#0E7C66] border-[#A7F3D0]',
        amber: 'bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]',
        outline: 'bg-white text-[#425466] border-[#DCE3EC]',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant, className }))} {...props} />;
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'rounded-2xl border border-[#E3E8EE] bg-white lex-card-shadow',
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'flex items-center justify-between gap-4 border-b border-[#EEF2F6] px-6 py-4',
        className,
      )}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn('text-[15px] font-semibold text-[#0A2540] tracking-[-0.01em]', className)}
      {...props}
    />
  );
}

export function CardContent({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('p-6', className)} {...props} />;
}

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        'flex h-10 w-full rounded-lg border border-[#D8E1EB] bg-white px-3.5 py-2 text-[13.5px] text-[#0A2540] placeholder:text-[#8792A2] transition-colors focus-visible:outline-none focus-visible:border-[#5469D4] focus-visible:ring-3 focus-visible:ring-[#5469D4]/15 disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = 'Input';

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(
      'flex w-full rounded-lg border border-[#D8E1EB] bg-white px-3.5 py-2.5 text-[13.5px] leading-relaxed text-[#0A2540] placeholder:text-[#8792A2] transition-colors focus-visible:outline-none focus-visible:border-[#5469D4] focus-visible:ring-3 focus-visible:ring-[#5469D4]/15 disabled:cursor-not-allowed disabled:opacity-50',
      className,
    )}
    {...props}
  />
));
Textarea.displayName = 'Textarea';

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(
      'flex h-10 w-full rounded-lg border border-[#D8E1EB] bg-white px-3 py-2 text-[13.5px] text-[#0A2540] transition-colors focus-visible:outline-none focus-visible:border-[#5469D4] focus-visible:ring-3 focus-visible:ring-[#5469D4]/15 disabled:cursor-not-allowed disabled:opacity-50',
      className,
    )}
    {...props}
  />
));
Select.displayName = 'Select';

/**
 * Unified Editorial Page Hero used at the top of every page for 100% visual consistency.
 */
export function PageHero({
  eyebrow,
  title,
  description,
  actions,
  children,
}: {
  eyebrow: string;
  title: string;
  description: React.ReactNode;
  actions?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <section className="relative overflow-hidden rounded-2xl border border-[#E3E8EE] bg-white px-6 py-6 sm:px-8 sm:py-7 lex-card-shadow">
      <div className="pointer-events-none absolute inset-0 lex-brand-aura" />
      <div className="pointer-events-none absolute top-0 left-0 right-0 h-[3px] bg-gradient-to-r from-[#5469D4] via-[#38BDF8] to-[#C6923A] opacity-85" />
      <div className="relative flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="max-w-3xl space-y-2">
          <div className="inline-flex items-center gap-2 text-xs font-semibold tracking-wide text-[#5469D4]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#5469D4]" />
            <span>{eyebrow}</span>
          </div>
          <h1 className="font-legal text-2xl sm:text-[28px] font-bold tracking-[-0.02em] text-[#0A2540] leading-snug">
            {title}
          </h1>
          <p className="text-[13.5px] sm:text-sm leading-relaxed text-[#425466]">{description}</p>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
      </div>
      {children && (
        <div className="relative mt-6 border-t border-[#EEF2F6] pt-4">{children}</div>
      )}
    </section>
  );
}

/**
 * Clean Stripe-style segmented / pill sub-navigation bar for splitting dense workspaces into calm views.
 */
export function SubTabs<T extends string>({
  items,
  value,
  onChange,
  className,
}: {
  items: ReadonlyArray<{
    id: T;
    label: string;
    icon?: React.ComponentType<{ className?: string }>;
    badge?: string | number;
  }>;
  value: T;
  onChange: (next: T) => void;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'inline-flex flex-wrap items-center gap-1 rounded-xl border border-[#E3E8EE] bg-[#F6F9FC] p-1',
        className,
      )}
    >
      {items.map((item) => {
        const Icon = item.icon;
        const active = value === item.id;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => onChange(item.id)}
            className={cn(
              'inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-[13px] font-medium transition-all cursor-pointer',
              active
                ? 'bg-white text-[#0A2540] shadow-[0_1px_3px_rgba(10,37,64,0.08)]'
                : 'text-[#425466] hover:text-[#0A2540]',
            )}
          >
            {Icon && (
              <Icon
                className={cn('h-3.5 w-3.5', active ? 'text-[#5469D4]' : 'text-[#8792A2]')}
              />
            )}
            <span>{item.label}</span>
            {item.badge !== undefined && item.badge !== 0 && (
              <span
                className={cn(
                  'rounded-full px-1.5 py-0.2 text-[11px] font-semibold',
                  active
                    ? 'bg-[#EEF2FF] text-[#4F46E5]'
                    : 'bg-[#E3E8EE]/80 text-[#425466]',
                )}
              >
                {item.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = 'max-w-lg',
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  React.useEffect(() => {
    if (!open) return;
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0A2540]/35 p-4 backdrop-blur-[3px]">
      <div
        className={cn(
          'w-full rounded-2xl border border-[#E3E8EE] bg-white lex-elevated-shadow overflow-hidden',
          maxWidth,
        )}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[#EEF2F6] bg-[#F9FBFD] px-6 py-4.5">
          <div>
            <h3 className="font-legal text-lg font-bold text-[#0A2540]">{title}</h3>
            {subtitle && (
              <p className="mt-1 text-xs leading-relaxed text-[#425466]">{subtitle}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭弹窗"
            className="rounded-lg p-1.5 text-[#697386] hover:bg-[#EEF2F6] hover:text-[#0A2540] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="max-h-[78vh] overflow-y-auto p-6 lex-scroll">{children}</div>
      </div>
    </div>
  );
}

/**
 * Compact, collapsible 3-step Defense Rehearsal Guide Strip.
 * Keeps every page focused and gives the presenter a clear, repeatable flow.
 */
export function DefenseGuideStrip({
  summary,
  steps,
  nextStepLabel,
  onNextStep,
}: {
  summary: string;
  steps: string[];
  nextStepLabel?: string;
  onNextStep?: () => void;
}) {
  const [expanded, setExpanded] = React.useState(false);

  return (
    <div className="rounded-xl border border-[#DCE5F6] bg-[#F5F8FF]/85 px-4 py-3 text-xs">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="flex w-full items-center justify-between gap-3 text-left cursor-pointer"
      >
        <div className="flex items-center gap-2 min-w-0">
          <Compass className="h-4 w-4 shrink-0 text-[#635BFF]" />
          <span className="font-semibold text-[#4F46E5] shrink-0">答辩引导</span>
          <span className="truncate text-[#425466]">{summary}</span>
        </div>
        <span className="inline-flex shrink-0 items-center gap-1 font-medium text-[#635BFF]">
          {expanded ? '收起指引' : '查看操作步骤'}
          <ChevronDown
            className={cn('h-3.5 w-3.5 transition-transform', expanded && 'rotate-180')}
          />
        </span>
      </button>

      {expanded && (
        <div className="mt-3 space-y-3 border-t border-[#E3EBF9] pt-3">
          <ol className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            {steps.map((step, idx) => (
              <li
                key={idx}
                className="flex items-start gap-2 rounded-lg bg-white/95 border border-[#E3E8EE] px-3 py-2.5 text-[#334155] leading-relaxed"
              >
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#EEF2FF] font-data text-[11px] font-bold text-[#4F46E5]">
                  {idx + 1}
                </span>
                <span>{step}</span>
              </li>
            ))}
          </ol>

          {nextStepLabel && onNextStep && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={onNextStep}
                className="inline-flex items-center gap-1.5 rounded-lg bg-white border border-[#D8E0FF] px-3.5 py-1.5 text-xs font-semibold text-[#4F46E5] hover:bg-[#EEF2FF] transition-colors cursor-pointer"
              >
                {nextStepLabel}
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
