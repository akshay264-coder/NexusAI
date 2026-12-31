import React, { useEffect, useState } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import {
  Download,
  AlertTriangle,
  ArrowRight,
  ArrowDown,
  Upload,
} from 'lucide-react';
import { api } from '../services/api';
import { ExecutiveSummary, NavTab, SummaryMetricEntry } from '../types';
import {
  AlertBanner,
  Button,
  Card,
  ErrorBanner,
  Input,
  LoadingState,
  Select,
  StatusBadge,
  TermExplain,
  useToast,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

const PLAIN_GLOSSARY: Record<string, string> = {
  'Revenue (sales)': 'Total money earned from selling products or services in this period.',
  'Profit or loss': 'What is left after paying all costs and expenses. Negative means a loss.',
  'Cash on hand': 'Money available right now to pay bills, salaries, and suppliers.',
  'Total debt': 'All short-term and long-term borrowed money the company owes.',
  'Current ratio': 'How many times short-term assets can pay bills due within a year (above 1.5x is comfortable).',
  'Stock buffer': 'How many days you can keep selling using stock already in the warehouse.',
};

function fmtMoney(val: number | null | undefined, currency: string): string {
  if (val === null || val === undefined || Number.isNaN(val)) return 'Cannot calculate';
  const sign = val < 0 ? '-' : '';
  const av = Math.abs(val);
  if (av >= 1_000_000_000) return `${sign}${currency} ${(av / 1_000_000_000).toFixed(2)}B`;
  if (av >= 1_000_000) return `${sign}${currency} ${(av / 1_000_000).toFixed(2)}M`;
  if (av >= 1_000) return `${sign}${currency} ${(av / 1_000).toFixed(1)}K`;
  return `${sign}${currency} ${av.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

interface ActualCardProps {
  metric: SummaryMetricEntry;
}

const ActualMetricCard: React.FC<ActualCardProps> = ({ metric }) => {
  const [showDetails, setShowDetails] = useState(false);
  const isCalc = metric.status === 'calculated' && metric.value !== null;
  const displayVal = !isCalc
    ? 'Cannot calculate'
    : metric.unit === 'ratio'
    ? `${metric.value!.toFixed(2)}x`
    : fmtMoney(metric.value, metric.currency);

  const deltaTone =
    metric.abs_delta === null
      ? 'text-nexus-muted'
      : metric.key === 'debt'
      ? metric.abs_delta > 0
        ? 'text-[var(--status-critical)]'
        : 'text-[var(--status-positive)]'
      : metric.abs_delta < 0
      ? 'text-[var(--status-critical)]'
      : 'text-[var(--status-positive)]';

  const explanation = PLAIN_GLOSSARY[metric.label] || metric.plain_explanation;

  return (
    <div className="rounded-xl bg-nexus-surface border border-nexus-border p-4 flex flex-col justify-between gap-2.5 min-w-0">
      <div className="space-y-1">
        <div className="text-xs font-medium text-nexus-muted">
          <TermExplain term={metric.label} explanation={explanation} />
        </div>
        <div
          className={`text-xl font-semibold tabular-nums tracking-tight ${
            isCalc ? 'text-nexus-text' : 'text-[var(--status-warning)] text-base'
          }`}
        >
          {displayVal}
        </div>
        {isCalc && metric.previous_period ? (
          <div className={`text-[11px] font-mono tabular-nums ${deltaTone}`}>
            {metric.abs_delta !== null
              ? metric.unit === 'ratio'
                ? `${metric.abs_delta >= 0 ? '+' : ''}${metric.abs_delta.toFixed(2)}x vs ${metric.previous_period}`
                : `${metric.abs_delta >= 0 ? '+' : ''}${fmtMoney(metric.abs_delta, metric.currency)} (${metric.pct_delta !== null ? `${metric.pct_delta >= 0 ? '+' : ''}${metric.pct_delta.toFixed(1)}%` : 'n/a'}) vs ${metric.previous_period}`
              : `No ${metric.previous_period} value to compare`}
          </div>
        ) : !isCalc ? (
          <div className="text-[11px] text-[var(--status-warning)]">
            Missing: {metric.missing_fields.join(', ') || 'required field'}
          </div>
        ) : (
          <div className="text-[11px] text-nexus-muted">No earlier period uploaded yet</div>
        )}
      </div>

      <div className="pt-2 border-t border-nexus-border text-[11px]">
        <button
          type="button"
          aria-expanded={showDetails}
          onClick={() => setShowDetails((s) => !s)}
          className="text-nexus-muted hover:text-nexus-accent underline underline-offset-2"
        >
          {showDetails ? 'Hide formula & source' : 'Formula & source'}
        </button>
        {showDetails && (
          <div className="mt-2 space-y-1 text-nexus-text bg-nexus-elevated/60 rounded-md p-2.5 border border-nexus-border">
            <div>
              <span className="text-nexus-muted">Formula: </span>
              <span className="font-mono text-[10px] break-all">{metric.formula}</span>
            </div>
            <div>
              <span className="text-nexus-muted">Source: </span>
              <span className="font-mono text-[10px]">
                {metric.source_file ? `${metric.source_file} (${metric.source_row || metric.period || '-'})` : 'Missing file'}
              </span>
            </div>
            <div>
              <span className="text-nexus-muted">Period &amp; currency: </span>
              <span className="font-mono text-[10px]">
                {metric.period || '-'} &middot; {metric.currency}
              </span>
            </div>
            {metric.assumptions.length > 0 && (
              <div className="text-nexus-muted leading-snug">
                <span className="font-medium text-nexus-text">Assumptions: </span>
                {metric.assumptions.join(' ')}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

interface SummaryPageProps {
  onNavigate?: (tab: NavTab) => void;
}

export const SummaryPage: React.FC<SummaryPageProps> = ({ onNavigate }) => {
  const { chartTheme } = useTheme();
  const { pushToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<ExecutiveSummary | null>(null);
  const [period, setPeriod] = useState<string>('');
  const [supplierId, setSupplierId] = useState<string>('');
  const [daysInput, setDaysInput] = useState<string>('30');
  const [showEstDetails, setShowEstDetails] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const loadSummary = async (opts?: {
    nextPeriod?: string;
    nextSupplier?: string;
    nextDays?: number;
  }) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.fetchExecutiveSummary({
        period: opts?.nextPeriod ?? (period || undefined),
        supplier_id: opts?.nextSupplier ?? (supplierId || undefined),
        disruption_days: opts?.nextDays ?? (Number(daysInput) || 30),
      });
      setSummary(data);
      if (!opts?.nextPeriod && data.selected_period) setPeriod(data.selected_period);
      if (!opts?.nextSupplier && data.estimated_loss.supplier_id) setSupplierId(data.estimated_loss.supplier_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load executive summary.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSummary({ nextDays: 30 });
  }, []);

  const handleDownloadPdf = async () => {
    setDownloadingPdf(true);
    try {
      const { blob, filename } = await api.downloadSummaryPdf({
        period: period || undefined,
        supplier_id: supplierId || undefined,
        disruption_days: Math.max(1, Math.min(365, Number(daysInput) || 30)),
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      pushToast(`Downloaded ${filename}`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to download one-page PDF summary.');
    } finally {
      setDownloadingPdf(false);
    }
  };

  if (loading && !summary) return <LoadingState message="Preparing your plain-English summary..." />;
  if (error && !summary) return <ErrorBanner message={error} onRetry={() => loadSummary()} />;
  if (!summary) return null;

  const est = summary.estimated_loss;
  const currency = summary.currency;

  const trendData = summary.trend.map((t) => ({
    period: t.period,
    Revenue: t.revenue !== null ? Number((t.revenue / 1_000_000).toFixed(2)) : null,
    Profit: t.profit_or_loss !== null ? Number((t.profit_or_loss / 1_000_000).toFixed(2)) : null,
    Cash: t.cash !== null ? Number((t.cash / 1_000_000).toFixed(2)) : null,
  }));

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Header Controls: Mobile-Stacked */}
      <div className="rounded-xl bg-nexus-surface border border-nexus-border p-4 sm:p-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="space-y-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg sm:text-xl font-semibold text-nexus-text tracking-tight truncate">
              {summary.company_name}
            </h2>
            <span className="px-2 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] text-nexus-muted">
              {currency}
            </span>
            {summary.is_demo && <StatusBadge status="DEMO DATA" hideIcon />}
          </div>
          <p className="text-xs text-nexus-muted">
            Plain-English brief separating what actually happened from hypothetical supplier risk.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {summary.available_periods.length > 0 && (
            <div className="flex items-center gap-1.5">
              <label htmlFor="summary-period" className="text-xs text-nexus-muted shrink-0">
                Period
              </label>
              <Select
                id="summary-period"
                value={period}
                onChange={(e) => {
                  const next = e.target.value;
                  setPeriod(next);
                  loadSummary({ nextPeriod: next });
                }}
                className="w-32 py-1.5 text-xs font-mono"
              >
                {summary.available_periods.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </Select>
            </div>
          )}

          <Button size="sm" loading={downloadingPdf} onClick={handleDownloadPdf}>
            <Download className="h-3.5 w-3.5" strokeWidth={1.75} />
            Download 1-page PDF
          </Button>
        </div>
      </div>

      {/* 4 Plain-English Answer Cards */}
      <section aria-label="Four plain-English executive answers" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl bg-nexus-surface border border-nexus-border p-4 space-y-1.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-nexus-accent">
            1. What happened?
          </div>
          <p className="text-xs sm:text-[13px] text-nexus-text leading-relaxed">
            {summary.answers.what_happened}
          </p>
        </div>

        <div className="rounded-xl bg-nexus-surface border border-nexus-border p-4 space-y-1.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-nexus-accent">
            2. How much money is affected?
          </div>
          <p className="text-xs sm:text-[13px] text-nexus-text leading-relaxed">
            {summary.answers.how_much_money}
          </p>
        </div>

        <div className="rounded-xl bg-nexus-surface border border-nexus-border p-4 space-y-1.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-nexus-accent">
            3. Why?
          </div>
          <p className="text-xs sm:text-[13px] text-nexus-text leading-relaxed">
            {summary.answers.why}
          </p>
        </div>

        <div className="rounded-xl bg-nexus-surface border border-nexus-border p-4 space-y-1.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-nexus-accent">
            4. What should we do?
          </div>
          <ul className="space-y-1 text-xs text-nexus-text leading-relaxed">
            {summary.answers.what_should_we_do.map((act, idx) => (
              <li key={idx} className="flex gap-1.5">
                <span className="text-nexus-accent font-mono shrink-0">{idx + 1}.</span>
                <span>{act}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Section A: ACTUAL RESULTS */}
      <section aria-label="Actual financial results" className="space-y-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-nexus-text tracking-tight">
              Actual results
            </h3>
            <p className="text-xs text-nexus-muted">
              From uploaded financial records
              {summary.selected_period ? ` for ${summary.selected_period}` : ''}
              {summary.previous_period ? ` compared with ${summary.previous_period}` : ''}.
            </p>
          </div>
          <span className="px-2 py-0.5 rounded bg-nexus-elevated border border-nexus-border text-[10px] font-mono uppercase text-nexus-muted">
            Recorded facts
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <ActualMetricCard metric={summary.actual_results.revenue} />
          <ActualMetricCard metric={summary.actual_results.profit_or_loss} />
          <ActualMetricCard metric={summary.actual_results.cash} />
          <ActualMetricCard metric={summary.actual_results.debt} />
          <ActualMetricCard metric={summary.actual_results.current_ratio} />
        </div>
      </section>

      {/* Section B: ESTIMATED LOSS (Strictly Separate!) */}
      <section
        aria-label="Estimated supplier loss"
        className="rounded-xl bg-nexus-surface border border-nexus-border border-l-4 border-l-[var(--status-critical)] p-4 sm:p-5 space-y-4"
      >
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-nexus-text">
                Estimated loss (if supplier stops)
              </h3>
              <span className="px-2 py-0.5 rounded bg-[var(--status-critical-bg)] border border-[var(--status-critical-border)] text-[var(--status-critical)] text-[10px] font-semibold uppercase tracking-wide">
                Estimate &middot; not actual loss
              </span>
            </div>
            <p className="text-xs text-nexus-muted">
              {summary.causal_note}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Select
              aria-label="Choose supplier for estimate"
              value={supplierId}
              onChange={(e) => {
                const next = e.target.value;
                setSupplierId(next);
                loadSummary({ nextSupplier: next });
              }}
              className="w-52 py-1.5 text-xs"
            >
              {summary.available_suppliers.length === 0 ? (
                <option value="">No suppliers uploaded</option>
              ) : (
                summary.available_suppliers.map((s) => (
                  <option key={s.supplier_id} value={s.supplier_id}>
                    {s.name} ({s.supplier_id})
                  </option>
                ))
              )}
            </Select>

            <div className="flex items-center gap-1.5">
              <label htmlFor="est-days" className="text-nexus-muted shrink-0">
                Outage days
              </label>
              <Input
                id="est-days"
                type="number"
                min={1}
                max={365}
                value={daysInput}
                onChange={(e) => setDaysInput(e.target.value)}
                onBlur={() => {
                  const d = Math.max(1, Math.min(365, Math.round(Number(daysInput) || 30)));
                  setDaysInput(String(d));
                  loadSummary({ nextDays: d });
                }}
                className="w-20 py-1.5 text-xs font-mono tabular-nums"
              />
            </div>

            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                const d = Math.max(1, Math.min(365, Math.round(Number(daysInput) || 30)));
                setDaysInput(String(d));
                loadSummary({ nextDays: d });
              }}
            >
              Update
            </Button>
          </div>
        </div>

        {est.status === 'calculated' ? (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-nexus-border">
            <div>
              <div className="text-[11px] text-nexus-muted uppercase tracking-wide">
                Estimated sales at risk
              </div>
              <div className="text-2xl font-semibold text-[var(--status-critical)] tabular-nums mt-0.5">
                {fmtMoney(est.estimated_revenue_at_risk, currency)}
              </div>
              <div className="text-[11px] text-nexus-muted mt-0.5">
                If {est.supplier_name} stops for {est.disruption_days} days
              </div>
            </div>
            <div>
              <div className="text-[11px] text-nexus-muted uppercase tracking-wide">
                <TermExplain term="Stock buffer" explanation={PLAIN_GLOSSARY['Stock buffer']} />
              </div>
              <div className="text-2xl font-semibold text-nexus-text tabular-nums mt-0.5">
                {est.buffer_days} days
              </div>
              <div className="text-[11px] text-nexus-muted mt-0.5">
                {est.part_name || est.part_id}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-nexus-muted uppercase tracking-wide">
                Gap without supply
              </div>
              <div className="text-2xl font-semibold text-nexus-text tabular-nums mt-0.5">
                {est.net_downtime_days} days
              </div>
              <div className="text-[11px] text-nexus-muted mt-0.5">
                {est.product_name || 'Linked product'}
              </div>
            </div>
          </div>
        ) : (
          <div className="pt-2 border-t border-nexus-border text-xs text-[var(--status-warning)] flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" strokeWidth={1.75} />
            <span>
              <strong>Cannot calculate estimated loss.</strong> Missing: {est.missing_fields.join(', ')}.
            </span>
          </div>
        )}

        <div className="pt-2 border-t border-nexus-border text-[11px]">
          <button
            type="button"
            aria-expanded={showEstDetails}
            onClick={() => setShowEstDetails((s) => !s)}
            className="text-nexus-muted hover:text-nexus-accent underline underline-offset-2"
          >
            {showEstDetails ? 'Hide estimate formula & assumptions' : 'Estimate formula, source & assumptions'}
          </button>
          {showEstDetails && (
            <div className="mt-2 rounded-md bg-nexus-elevated/60 border border-nexus-border p-3 space-y-1 text-nexus-text">
              <div>
                <span className="text-nexus-muted">Formula: </span>
                <span className="font-mono text-[10px]">{est.formula}</span>
              </div>
              <div>
                <span className="text-nexus-muted">Source: </span>
                <span className="font-mono text-[10px]">
                  {est.source_file ? `${est.source_file} (${est.source_row || '-'})` : 'Missing'}
                </span>
              </div>
              <div>
                <span className="text-nexus-muted">Period &amp; currency: </span>
                <span className="font-mono text-[10px]">
                  {est.period || '-'} &middot; {est.currency}
                </span>
              </div>
              {est.assumptions.length > 0 && (
                <div className="text-nexus-muted">
                  <span className="font-medium text-nexus-text">Assumptions: </span>
                  {est.assumptions.join(' ')}
                </div>
              )}
            </div>
          )}
        </div>
      </section>

      {/* Two Simple Charts: Trend + Risk Path */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card
          title="Trend over time"
          subtitle={`Actual recorded figures in millions (${currency}). Missing periods are left blank.`}
        >
          {trendData.length === 0 ? (
            <p className="text-xs text-nexus-muted py-12 text-center">
              No financial periods uploaded yet.
            </p>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.gridStroke} vertical={false} />
                  <XAxis dataKey="period" tick={{ fill: chartTheme.axisTick, fontSize: 11 }} />
                  <YAxis tick={{ fill: chartTheme.axisTick, fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: chartTheme.tooltipBg,
                      borderColor: chartTheme.tooltipBorder,
                      color: chartTheme.tooltipText,
                      fontSize: 12,
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line type="monotone" dataKey="Revenue" stroke={chartTheme.primary} strokeWidth={2} connectNulls={false} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="Profit" stroke={chartTheme.positive} strokeWidth={2} connectNulls={false} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="Cash" stroke={chartTheme.warning} strokeWidth={2} connectNulls={false} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card
          title="Risk path (how an outage hits sales)"
          subtitle="Hypothetical path for the selected supplier above"
        >
          {summary.risk_path.length === 0 ? (
            <p className="text-xs text-nexus-muted py-12 text-center">
              Cannot draw risk path yet. Upload suppliers, inventory, and link files first.
            </p>
          ) : (
            <div className="flex flex-col gap-2 py-2">
              {summary.risk_path.map((hop, idx) => {
                const borderTone =
                  hop.tone === 'critical'
                    ? 'border-l-[var(--status-critical)]'
                    : hop.tone === 'warning'
                    ? 'border-l-[var(--status-warning)]'
                    : 'border-l-[var(--status-positive)]';
                return (
                  <React.Fragment key={hop.step}>
                    <div className={`rounded-md bg-nexus-elevated/60 border border-nexus-border border-l-4 ${borderTone} px-3 py-2 flex items-center justify-between gap-3`}>
                      <div className="min-w-0">
                        <div className="text-[10px] font-mono uppercase text-nexus-muted">
                          Step {hop.step} &middot; {hop.label}
                        </div>
                        <div className="text-xs font-semibold text-nexus-text truncate">
                          {hop.entity}
                        </div>
                      </div>
                      <span className="text-[11px] text-nexus-muted text-right shrink-0">
                        {hop.detail}
                      </span>
                    </div>
                    {idx < summary.risk_path.length - 1 && (
                      <div className="flex justify-center text-nexus-muted">
                        <ArrowDown className="h-3.5 w-3.5 sm:hidden" strokeWidth={1.75} />
                        <ArrowRight className="h-3.5 w-3.5 hidden sm:block rotate-90" strokeWidth={1.75} />
                      </div>
                    )}
                  </React.Fragment>
                );
              })}
            </div>
          )}
        </Card>
      </div>

      {/* Explicit Missing Data Notice */}
      {summary.missing_data.length > 0 && (
        <AlertBanner tone="warning" title="Missing data (never guessed or set to zero):">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mt-1">
            <ul className="list-disc pl-4 space-y-0.5 text-xs">
              {summary.missing_data.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
            {onNavigate && (
              <Button size="sm" variant="secondary" onClick={() => onNavigate('data-sources')}>
                <Upload className="h-3.5 w-3.5" strokeWidth={1.75} />
                Upload files
              </Button>
            )}
          </div>
        </AlertBanner>
      )}
    </div>
  );
};
