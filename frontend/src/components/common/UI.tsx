import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Inbox,
  Info,
  Loader2,
  X,
} from 'lucide-react';
import { ProvenanceType } from '../../types';

export function formatCurrency(value: number | null | undefined, compact = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unavailable';
  if (compact) {
    const abs = Math.abs(value);
    const sign = value < 0 ? '-' : '';
    if (abs >= 1_000_000_000) return `${sign}$${(abs / 1_000_000_000).toFixed(2)}B`;
    if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
    if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
  }
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatNumber(value: number | null | undefined, decimals = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unavailable';
  return value.toLocaleString('en-US', { maximumFractionDigits: decimals });
}

/* ---------------- Buttons & Form Controls ---------------- */

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
type ButtonSize = 'sm' | 'md';

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: ButtonVariant;
    size?: ButtonSize;
    loading?: boolean;
  }
> = ({ variant = 'primary', size = 'md', loading = false, className = '', children, disabled, type = 'button', ...rest }) => {
  const base =
    'inline-flex items-center justify-center gap-1.5 font-medium rounded-md transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring-focus)] focus-visible:ring-offset-1 focus-visible:ring-offset-nexus-surface disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap';
  const sizes: Record<ButtonSize, string> = {
    sm: 'px-2.5 py-1.5 text-xs',
    md: 'px-3.5 py-2 text-xs sm:text-[13px]',
  };
  const variants: Record<ButtonVariant, string> = {
    primary: 'bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText',
    secondary:
      'bg-nexus-surface hover:bg-nexus-elevated text-nexus-text border border-nexus-border hover:border-nexus-borderStrong',
    ghost: 'bg-transparent hover:bg-nexus-elevated text-nexus-muted hover:text-nexus-text',
    danger: 'bg-[var(--status-critical)] hover:opacity-90 text-white',
  };
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`${base} ${sizes[size]} ${variants[variant]} ${className}`}
      {...rest}
    >
      {loading && <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" />}
      {children}
    </button>
  );
};

export const Input: React.FC<React.InputHTMLAttributes<HTMLInputElement>> = ({ className = '', ...rest }) => (
  <input
    className={`w-full rounded-md bg-nexus-surface border border-nexus-border px-3 py-1.5 text-xs sm:text-[13px] text-nexus-text placeholder:text-nexus-muted focus:border-nexus-borderStrong focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring-focus)] transition-colors duration-150 ${className}`}
    {...rest}
  />
);

export const Select: React.FC<React.SelectHTMLAttributes<HTMLSelectElement>> = ({ className = '', children, ...rest }) => (
  <select
    className={`w-full rounded-md bg-nexus-surface border border-nexus-border px-3 py-1.5 text-xs sm:text-[13px] text-nexus-text focus:border-nexus-borderStrong focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring-focus)] transition-colors duration-150 ${className}`}
    {...rest}
  >
    {children}
  </select>
);

export const Tabs: React.FC<{
  items: Array<{ id: string; label: string; count?: number }>;
  activeId: string;
  onChange: (id: string) => void;
}> = ({ items, activeId, onChange }) => (
  <div role="tablist" className="inline-flex flex-wrap gap-0.5 p-0.5 rounded-md bg-nexus-elevated border border-nexus-border">
    {items.map((item) => {
      const active = item.id === activeId;
      return (
        <button
          key={item.id}
          type="button"
          role="tab"
          aria-selected={active}
          onClick={() => onChange(item.id)}
          className={`px-2.5 py-1 rounded text-xs font-medium transition-colors duration-150 inline-flex items-center gap-1.5 ${
            active
              ? 'bg-nexus-surface text-nexus-text border border-nexus-border'
              : 'text-nexus-muted hover:text-nexus-text border border-transparent'
          }`}
        >
          <span>{item.label}</span>
          {item.count !== undefined && (
            <span className="px-1.5 rounded text-[10px] font-mono tabular-nums bg-nexus-elevated text-nexus-muted">
              {item.count}
            </span>
          )}
        </button>
      );
    })}
  </div>
);

/* ---------------- Surfaces & Data Cards ---------------- */

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ children, className = '', title, subtitle, action }) => (
  <section
    className={`rounded-xl bg-nexus-surface border border-nexus-border ${className}`}
  >
    {(title || action) && (
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 sm:px-6 py-4 border-b border-nexus-border">
        <div className="min-w-0">
          {title && <h3 className="text-[13px] sm:text-sm font-semibold text-nexus-text tracking-tight">{title}</h3>}
          {subtitle && <p className="text-xs text-nexus-muted mt-0.5 leading-relaxed">{subtitle}</p>}
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
    )}
    <div className="p-5 sm:p-6">{children}</div>
  </section>
);

export const StatusBadge: React.FC<{
  status: string;
  className?: string;
  hideIcon?: boolean;
}> = ({ status, className = '', hideIcon = false }) => {
  const norm = status.toUpperCase();
  let tone = 'bg-nexus-elevated text-nexus-muted border-nexus-border';
  let Icon: React.ComponentType<{ className?: string; strokeWidth?: string | number }> | null = Clock;

  if (
    ['HEALTHY', 'SAFE', 'LOW', 'COMPLETED', 'PASSED', 'VERIFIED', 'ADEQUATE', 'PROCESSED', 'UNCONCENTRATED'].some((k) =>
      norm.includes(k)
    )
  ) {
    tone =
      'bg-[var(--status-positive-bg)] text-[var(--status-positive)] border-[var(--status-positive-border)]';
    Icon = CheckCircle2;
  } else if (
    ['MODERATE', 'MEDIUM', 'GREY', 'WARNING', 'RUNNING', 'ANALYZING', 'DEMO', 'ARCHIVAL'].some((k) => norm.includes(k))
  ) {
    tone =
      'bg-[var(--status-warning-bg)] text-[var(--status-warning)] border-[var(--status-warning-border)]';
    Icon = AlertTriangle;
  } else if (
    ['CRITICAL', 'HIGH', 'DISTRESS', 'FAILED', 'REJECTED', 'ELEVATED', 'UNAVAILABLE'].some((k) => norm.includes(k))
  ) {
    tone =
      'bg-[var(--status-critical-bg)] text-[var(--status-critical)] border-[var(--status-critical-border)]';
    Icon = AlertOctagon;
  } else if (['CREATED', 'PENDING', 'LIVE'].some((k) => norm.includes(k))) {
    tone = 'bg-nexus-elevated text-nexus-text border-nexus-borderStrong';
    Icon = Clock;
  }

  return (
    <span
      className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[11px] font-medium border whitespace-nowrap ${tone} ${className}`}
    >
      {!hideIcon && Icon && <Icon className="h-3 w-3 shrink-0" strokeWidth={1.75} aria-hidden="true" />}
      <span>{status}</span>
    </span>
  );
};

export const ProvenanceBadge: React.FC<{ type?: ProvenanceType | string }> = ({ type = 'CALCULATED' }) => {
  const styles: Record<string, string> = {
    SOURCE_SUPPORTED:
      'bg-[var(--status-positive-bg)] text-[var(--status-positive)] border-[var(--status-positive-border)]',
    CALCULATED: 'bg-nexus-elevated text-nexus-text border-nexus-borderStrong',
    INFERRED:
      'bg-[var(--status-warning-bg)] text-[var(--status-warning)] border-[var(--status-warning-border)] border-dashed',
    ASSUMED:
      'bg-nexus-elevated text-nexus-muted border-nexus-borderStrong border-dashed',
  };
  return (
    <span
      className={`inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-mono border whitespace-nowrap ${
        styles[type] || styles.CALCULATED
      }`}
    >
      {type}
    </span>
  );
};

export const StatCard: React.FC<{
  label: string;
  value: string;
  detail?: string;
  badge?: string;
  icon?: React.ReactNode;
}> = ({ label, value, detail, badge, icon }) => (
  <div
    className="h-full p-5 rounded-xl bg-nexus-surface border border-nexus-border hover:border-nexus-borderStrong transition-colors duration-150 flex flex-col justify-between gap-2.5 min-w-0"
  >
    <div className="flex items-center justify-between gap-2">
      <span className="text-[10px] uppercase tracking-wider text-nexus-muted font-medium truncate">{label}</span>
      {icon && <span className="shrink-0 text-nexus-muted">{icon}</span>}
    </div>
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <span className="text-2xl leading-none font-semibold text-nexus-text tabular-nums tracking-tight">{value}</span>
      {badge && <StatusBadge status={badge} hideIcon />}
    </div>
    {detail && <p className="text-[11px] text-nexus-muted truncate">{detail}</p>}
  </div>
);

/* ---------------- Responsive Accessible Table ---------------- */

export const ResponsiveTable: React.FC<{
  caption: string;
  children: React.ReactNode;
  className?: string;
}> = ({ caption, children, className = '' }) => (
  <div
    tabIndex={0}
    role="region"
    aria-label={caption}
    className={`table-scroll-region rounded-lg border border-nexus-border ${className}`}
  >
    <table className="w-full text-left text-xs border-collapse [&_th]:py-2.5 [&_td]:py-2.5 [&_th]:whitespace-nowrap">{children}</table>
  </div>
);

/* ---------------- Feedback, Skeletons & Alerts ---------------- */

export const AlertBanner: React.FC<{
  tone?: 'info' | 'warning' | 'critical';
  title?: string;
  children: React.ReactNode;
}> = ({ tone = 'info', title, children }) => {
  const toneStyles = {
    info: 'bg-nexus-elevated border-nexus-border text-nexus-text',
    warning: 'bg-[var(--status-warning-bg)] border-[var(--status-warning-border)] text-nexus-text',
    critical: 'bg-[var(--status-critical-bg)] border-[var(--status-critical-border)] text-nexus-text',
  };
  const Icon = tone === 'critical' ? AlertOctagon : tone === 'warning' ? AlertTriangle : Info;
  const iconColor =
    tone === 'critical'
      ? 'text-[var(--status-critical)]'
      : tone === 'warning'
      ? 'text-[var(--status-warning)]'
      : 'text-nexus-muted';

  return (
    <div className={`rounded-md border px-3.5 py-2.5 text-xs flex items-start gap-2.5 ${toneStyles[tone]}`}>
      <Icon className={`h-4 w-4 shrink-0 mt-0.5 ${iconColor}`} strokeWidth={1.75} aria-hidden="true" />
      <div className="min-w-0 leading-relaxed">
        {title && <strong className="font-semibold mr-1.5">{title}</strong>}
        {children}
      </div>
    </div>
  );
};

export const SkeletonBlock: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`nexus-shimmer rounded-lg border border-nexus-border ${className}`} aria-hidden="true" />
);

export const OverviewSkeleton: React.FC = () => (
  <div className="space-y-6 max-w-7xl mx-auto" role="status" aria-label="Loading overview workspace">
    <SkeletonBlock className="h-24 w-full rounded-xl" />
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3.5">
      {Array.from({ length: 6 }).map((_, i) => (
        <SkeletonBlock key={i} className="h-28 w-full rounded-xl" />
      ))}
    </div>
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <SkeletonBlock className="h-72 w-full rounded-xl" />
      <SkeletonBlock className="h-72 w-full rounded-xl" />
    </div>
    <SkeletonBlock className="h-44 w-full rounded-xl" />
  </div>
);

export const EvaluationSkeleton: React.FC = () => (
  <div className="space-y-6 max-w-7xl mx-auto" role="status" aria-label="Loading evaluation workspace">
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <SkeletonBlock key={i} className="h-28 w-full rounded-xl" />
      ))}
    </div>
    <SkeletonBlock className="h-36 w-full rounded-xl" />
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
      <SkeletonBlock className="h-80 w-full rounded-xl" />
      <SkeletonBlock className="h-80 w-full rounded-xl" />
    </div>
  </div>
);

export const ScenarioSkeleton: React.FC = () => (
  <div className="space-y-5" role="status" aria-label="Running scenario simulation">
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <SkeletonBlock key={i} className="h-28 w-full rounded-xl" />
      ))}
    </div>
    <SkeletonBlock className="h-72 w-full rounded-xl" />
  </div>
);

export const PageSkeleton: React.FC<{ message?: string }> = ({ message = 'Loading intelligence data...' }) => (
  <div className="space-y-4 max-w-7xl mx-auto" role="status" aria-label={message}>
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <SkeletonBlock key={i} className="h-28 w-full rounded-xl" />
      ))}
    </div>
    <SkeletonBlock className="h-64 w-full rounded-xl" />
    <div className="flex items-center gap-2 text-xs text-nexus-muted">
      <Loader2 className="h-3.5 w-3.5 animate-spin text-nexus-muted" />
      <span>{message}</span>
    </div>
  </div>
);

export const LoadingState: React.FC<{ message?: string }> = ({ message = 'Loading intelligence data...' }) => (
  <PageSkeleton message={message} />
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div
    role="alert"
    className="rounded-md bg-[var(--status-critical-bg)] border border-[var(--status-critical-border)] px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3 text-nexus-text"
  >
    <div className="flex items-center gap-2 text-xs">
      <AlertOctagon className="h-4 w-4 text-[var(--status-critical)] shrink-0" strokeWidth={1.75} aria-hidden="true" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <Button variant="secondary" size="sm" onClick={onRetry}>
        Retry
      </Button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; description: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="rounded-lg bg-nexus-surface border border-nexus-border p-8 text-center flex flex-col items-center gap-1.5">
    <Inbox className="h-5 w-5 text-nexus-muted mb-1" strokeWidth={1.75} aria-hidden="true" />
    <h4 className="text-[13px] font-semibold text-nexus-text">{title}</h4>
    <p className="text-xs text-nexus-muted max-w-md leading-relaxed">{description}</p>
    {action && <div className="mt-3">{action}</div>}
  </div>
);

/* ---------------- Native Accessible Confirmation Dialog ---------------- */

export const ConfirmDialog: React.FC<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({ open, title, description, confirmLabel = 'Confirm', onConfirm, onCancel }) => {
  const ref = useRef<HTMLDialogElement | null>(null);

  useEffect(() => {
    const dlg = ref.current;
    if (!dlg) return;
    if (open) {
      if (!dlg.open) {
        if (typeof dlg.showModal === 'function') dlg.showModal();
        else dlg.setAttribute('open', '');
      }
    } else if (dlg.open || dlg.hasAttribute('open')) {
      if (typeof dlg.close === 'function') dlg.close();
      else dlg.removeAttribute('open');
    }
  }, [open]);

  if (!open) return null;

  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        onCancel();
      }}
      aria-labelledby="confirm-dialog-title"
      style={{ boxShadow: 'var(--shadow-popover)' }}
      className="rounded-lg bg-nexus-surface border border-nexus-border text-nexus-text p-5 max-w-md w-full"
    >
      <h2 id="confirm-dialog-title" className="text-sm font-semibold text-nexus-text">
        {title}
      </h2>
      <p className="text-xs text-nexus-muted mt-2 leading-relaxed">{description}</p>
      <div className="mt-5 flex justify-end gap-2">
        <Button variant="secondary" size="sm" onClick={onCancel} autoFocus>
          Cancel
        </Button>
        <Button variant="danger" size="sm" onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  );
};

/* ---------------- Toast Notification Context ---------------- */

interface ToastItem {
  id: string;
  message: string;
  tone: 'info' | 'success' | 'error';
}

const ToastContext = createContext<{ pushToast: (message: string, tone?: ToastItem['tone']) => void }>({
  pushToast: () => {},
});

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((message: string, tone: ToastItem['tone'] = 'info') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  }, []);

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}
      <div aria-live="polite" className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm pointer-events-none">
        {toasts.map((t) => (
          <div
            key={t.id}
            style={{ boxShadow: 'var(--shadow-popover)' }}
            className="pointer-events-auto rounded-md bg-nexus-surface border border-nexus-border px-3 py-2 text-xs text-nexus-text flex items-center justify-between gap-3"
          >
            <span className="flex items-center gap-2">
              {t.tone === 'error' ? (
                <AlertOctagon className="h-3.5 w-3.5 text-[var(--status-critical)] shrink-0" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5 text-[var(--status-positive)] shrink-0" />
              )}
              <span>{t.message}</span>
            </span>
            <button
              type="button"
              onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
              className="text-nexus-muted hover:text-nexus-text"
              aria-label="Dismiss notification"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast() {
  return useContext(ToastContext);
}

export interface TermExplainProps {
  term: string;
  explanation: string;
}

export const TermExplain: React.FC<TermExplainProps> = ({ term, explanation }) => {
  const [open, setOpen] = useState(false);
  return (
    <span className="inline-block align-middle">
      <button
        type="button"
        aria-expanded={open}
        aria-label={`Explain ${term}`}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === 'Escape') setOpen(false);
        }}
        className="inline-flex items-center gap-1 text-left underline decoration-dotted decoration-nexus-borderStrong underline-offset-2 hover:text-nexus-accent transition-colors duration-150"
      >
        <span>{term}</span>
      </button>
      {open && (
        <span
          role="note"
          className="block mt-1 text-[11px] font-normal text-nexus-muted bg-nexus-elevated border border-nexus-border rounded px-2 py-1 leading-snug"
        >
          {explanation}
        </span>
      )}
    </span>
  );
};

export interface CalculationDetailsProps {
  label: string;
  formula?: string;
  status?: string;
  inputsUsed?: Record<string, unknown>;
  sources?: Array<{ filename: string; page_or_row: string; field?: string }>;
  assumptions?: string[];
  missingFields?: string[];
}

export const CalculationDetails: React.FC<CalculationDetailsProps> = ({
  label,
  formula,
  status,
  inputsUsed,
  sources,
  assumptions,
  missingFields,
}) => {
  const [open, setOpen] = useState(false);
  const inputEntries = Object.entries(inputsUsed || {});
  const isMissing = status === 'cannot_calculate' || (missingFields && missingFields.length > 0);
  return (
    <div className="mt-1.5 text-[11px]">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="text-nexus-muted hover:text-nexus-accent underline underline-offset-2 transition-colors duration-150"
      >
        {open ? 'Hide calculation details' : `Calculation details${isMissing ? ' (missing data)' : ''}`}
      </button>
      {open && (
        <div
          aria-label={`Calculation details for ${label}`}
          className="mt-2 rounded-md border border-nexus-border bg-nexus-elevated/70 p-2.5 space-y-1.5 text-nexus-text"
        >
          {formula && (
            <div>
              <span className="text-nexus-muted font-medium">Formula: </span>
              <span className="font-mono text-[10px]">{formula}</span>
            </div>
          )}
          {missingFields && missingFields.length > 0 && (
            <div className="text-[var(--status-critical)]">
              <span className="font-medium">Missing: </span>
              <span>{missingFields.join(', ')}</span>
            </div>
          )}
          {inputEntries.length > 0 && (
            <div>
              <span className="text-nexus-muted font-medium">Inputs: </span>
              <span className="font-mono text-[10px] tabular-nums">
                {inputEntries
                  .map(([k, v]) => `${k}=${v === null || v === undefined ? 'missing' : String(v)}`)
                  .join(', ')}
              </span>
            </div>
          )}
          {sources && sources.length > 0 && (
            <div>
              <span className="text-nexus-muted font-medium">Source: </span>
              <span className="font-mono text-[10px]">
                {sources.map((s) => `${s.filename} (${s.page_or_row})`).join('; ')}
              </span>
            </div>
          )}
          {assumptions && assumptions.length > 0 && (
            <div>
              <span className="text-nexus-muted font-medium">Assumptions: </span>
              <span className="text-nexus-muted">{assumptions.join(' ')}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
