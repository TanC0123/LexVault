import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-md text-xs font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B58428]/50 disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
  {
    variants: {
      variant: {
        default: 'bg-[#0F1D32] text-white hover:bg-[#1A2D4A] shadow-xs',
        brass: 'bg-[#B58428] text-white hover:bg-[#9A6D1C] shadow-xs',
        destructive: 'bg-[#B91C1C] text-white hover:bg-[#991B1B] shadow-xs',
        emerald: 'bg-[#0F766E] text-white hover:bg-[#115E59] shadow-xs',
        outline: 'border border-[#CBD5E1] bg-white text-[#0F1D32] hover:bg-[#F8FAFC] hover:border-[#94A3B8]',
        ghost: 'text-[#334863] hover:bg-[#E8EEF5] hover:text-[#0F1D32]',
        subtle: 'bg-[#EEF2F7] text-[#1E3350] hover:bg-[#E2E8F0]',
      },
      size: {
        default: 'h-8 px-3 py-1.5',
        sm: 'h-7 px-2.5 text-[11px]',
        lg: 'h-9 px-4 text-sm',
        icon: 'h-8 w-8',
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
  'inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-medium border transition-colors',
  {
    variants: {
      variant: {
        default: 'bg-[#EEF2F7] text-[#1E3350] border-[#D5DEE8]',
        navy: 'bg-[#0F1D32] text-white border-[#0F1D32]',
        brass: 'bg-[#FBF4E4] text-[#8A6116] border-[#E7CFA0]',
        crimson: 'bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]',
        jade: 'bg-[#F0FDFA] text-[#0F766E] border-[#99F6E4]',
        amber: 'bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]',
        outline: 'bg-white text-[#334863] border-[#CBD5E1]',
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
        'rounded-lg border border-[#DCE2EA] bg-white shadow-[0_1px_2px_rgba(15,29,50,0.04)]',
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn('flex items-center justify-between gap-3 border-b border-[#E8EDF3] px-4 py-3', className)}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h3 className={cn('text-sm font-semibold text-[#0F1D32] tracking-tight', className)} {...props} />;
}

export function CardContent({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('p-4', className)} {...props} />;
}

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        'flex h-8 w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs text-[#0F1D32] placeholder:text-[#94A3B8] focus-visible:outline-none focus-visible:border-[#0F1D32] focus-visible:ring-2 focus-visible:ring-[#0F1D32]/12 disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = 'Input';

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        'flex w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs text-[#0F1D32] placeholder:text-[#94A3B8] focus-visible:outline-none focus-visible:border-[#0F1D32] focus-visible:ring-2 focus-visible:ring-[#0F1D32]/12 disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    />
  ),
);
Textarea.displayName = 'Textarea';

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...props }, ref) => (
    <select
      ref={ref}
      className={cn(
        'flex h-8 w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs text-[#0F1D32] focus-visible:outline-none focus-visible:border-[#0F1D32] focus-visible:ring-2 focus-visible:ring-[#0F1D32]/12 disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    />
  ),
);
Select.displayName = 'Select';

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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#091220]/55 p-4 backdrop-blur-[2px]">
      <div
        className={cn(
          'w-full rounded-xl border border-[#CBD5E1] bg-white shadow-2xl overflow-hidden',
          maxWidth,
        )}
      >
        <div className="flex items-start justify-between border-b border-[#E8EDF3] bg-[#F8FAFC] px-5 py-3.5">
          <div>
            <h3 className="font-legal text-base font-bold text-[#0F1D32]">{title}</h3>
            {subtitle && <p className="mt-0.5 text-xs text-[#52657E]">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md px-2 py-1 text-xs text-[#64748B] hover:bg-[#E2E8F0] hover:text-[#0F1D32] cursor-pointer"
          >
            关闭
          </button>
        </div>
        <div className="max-h-[78vh] overflow-y-auto p-5 lex-scroll">{children}</div>
      </div>
    </div>
  );
}
