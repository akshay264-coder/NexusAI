import React from 'react';
import { AlertTriangle, Loader2, Inbox } from 'lucide-react';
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

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
}> = ({ children, className = '', title, subtitle, action }) => (
  <section className={`rounded-xl bg-[#111827] border border-[#1F2937] p-5 ${className}`}>
    {(title || action) && (
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div>
          {title && <h3 className="text-sm font-semibold text-white tracking-tight">{title}</h3>}
          {subtitle && <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>}
        </div>
        {action && <div>{action}</div>}
      </div>
    )}
    {children}
  </section>
);

export const StatusBadge: React.FC<{
  status: string;
  className?: string;
}> = ({ status, className = '' }) => {
  const norm = status.toUpperCase();
  let styles = 'bg-slate-800 text-slate-300 border-slate-700';
  if (['HEALTHY', 'SAFE', 'LOW', 'COMPLETED', 'PASSED', 'VERIFIED', 'ADEQUATE', 'PROCESSED'].includes(norm)) {
    styles = 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
  } else if (['MODERATE', 'MEDIUM', 'GREY', 'WARNING', 'RUNNING', 'ANALYZING'].includes(norm)) {
    styles = 'bg-amber-500/10 text-amber-400 border-amber-500/30';
  } else if (['CRITICAL', 'HIGH', 'DISTRESS', 'FAILED', 'REJECTED', 'ELEVATED'].includes(norm)) {
    styles = 'bg-rose-500/10 text-rose-400 border-rose-500/30';
  } else if (['CREATED', 'PENDING', 'PENDING_APPROVAL'].includes(norm)) {
    styles = 'bg-sky-500/10 text-sky-400 border-sky-500/30';
  }

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${styles} ${className}`}
    >
      {status}
    </span>
  );
};

export const ProvenanceBadge: React.FC<{ type?: ProvenanceType | string }> = ({ type = 'CALCULATED' }) => {
  const styles: Record<string, string> = {
    SOURCE_SUPPORTED: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
    CALCULATED: 'bg-sky-500/10 text-sky-400 border-sky-500/30',
    INFERRED: 'bg-amber-500/10 text-amber-400 border-amber-500/30 border-dashed',
    ASSUMED: 'bg-purple-500/10 text-purple-300 border-purple-500/30 border-dashed',
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono border ${styles[type] || styles.CALCULATED}`}>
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
  <div className="p-4 rounded-xl bg-[#111827] border border-[#1F2937] hover:border-slate-700 transition">
    <div className="flex items-center justify-between gap-2">
      <span className="text-[11px] text-slate-400 uppercase tracking-wider font-medium">{label}</span>
      {icon}
    </div>
    <div className="mt-2.5 flex items-baseline justify-between gap-2">
      <span className="text-2xl font-bold text-white tabular-nums">{value}</span>
      {badge && <StatusBadge status={badge} />}
    </div>
    {detail && <p className="mt-1.5 text-xs text-slate-400 truncate">{detail}</p>}
  </div>
);

export const LoadingState: React.FC<{ message?: string }> = ({ message = 'Loading intelligence data...' }) => (
  <div className="flex flex-col items-center justify-center py-12 text-slate-400 gap-3" role="status">
    <Loader2 className="h-6 w-6 animate-spin text-sky-400" />
    <span className="text-sm">{message}</span>
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div
    role="alert"
    className="rounded-xl bg-rose-950/30 border border-rose-500/40 p-4 flex flex-wrap items-center justify-between gap-3 text-rose-200"
  >
    <div className="flex items-center gap-2.5 text-sm">
      <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-xs font-medium text-rose-200 transition"
      >
        Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; description: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="rounded-xl bg-[#111827] border border-[#1F2937] p-10 text-center flex flex-col items-center gap-2">
    <Inbox className="h-8 w-8 text-slate-500" />
    <h4 className="text-sm font-semibold text-white">{title}</h4>
    <p className="text-xs text-slate-400 max-w-md">{description}</p>
    {action && <div className="mt-3">{action}</div>}
  </div>
);
