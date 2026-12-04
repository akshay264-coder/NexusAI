import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { HelpCircle, AlertTriangle } from 'lucide-react';
import { api } from '../services/api';
import { FinancialAnalysisReport, MetricResult } from '../types';
import {
  Card,
  ErrorBanner,
  LoadingState,
  StatCard,
  StatusBadge,
  formatCurrency,
  formatNumber,
} from '../components/common/UI';

const MetricTile: React.FC<{ label: string; metric: MetricResult; period: string }> = ({
  label,
  metric,
  period,
}) => {
  const [showFormula, setShowFormula] = useState(false);

  const formattedValue = !metric.is_available
    ? 'Unavailable'
    : metric.unit === 'USD'
    ? formatCurrency(metric.value, true)
    : metric.unit === 'percentage'
    ? `${formatNumber(metric.value, 1)}%`
    : metric.unit === 'days'
    ? `${formatNumber(metric.value, 1)} days`
    : `${formatNumber(metric.value, 2)}x`;

  return (
    <div className="p-4 rounded-lg bg-[#0B0F17] border border-[#1F2937] space-y-2">
      <div className="flex items-start justify-between gap-2">
        <div>
          <span className="text-xs font-medium text-slate-300">{label}</span>
          <span className="block text-[10px] text-slate-500 font-mono">{period} &bull; Calculated</span>
        </div>
        <div className="flex items-center gap-1.5">
          {metric.risk_signal && <StatusBadge status={metric.risk_signal} />}
          <button
            type="button"
            onClick={() => setShowFormula((s) => !s)}
            className="text-slate-400 hover:text-sky-400 p-0.5"
            aria-label={`Toggle formula for ${label}`}
            title="Show formula and explanation"
          >
            <HelpCircle className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <div className={`text-xl font-bold tabular-nums ${metric.is_available ? 'text-white' : 'text-amber-400'}`}>
        {formattedValue}
      </div>

      {!metric.is_available && (
        <p className="text-[11px] text-amber-300/90">Missing source inputs; not treated as zero.</p>
      )}

      {showFormula && (
        <div className="pt-2 border-t border-[#1F2937] text-[11px] space-y-1 text-slate-400">
          <div className="font-mono text-sky-400">{metric.formula}</div>
          <p>{metric.explanation}</p>
        </div>
      )}
    </div>
  );
};

export const FinancialPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<FinancialAnalysisReport | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.fetchFinancialAnalysis();
      setReport(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load financial analysis.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Computing deterministic financial ratios..." />;
  if (error || !report) return <ErrorBanner message={error || 'Financial report unavailable.'} onRetry={load} />;

  const marginData = [
    { name: 'Gross Margin', value: report.profitability.gross_profit_margin.value ?? 0 },
    { name: 'Operating Margin', value: report.profitability.operating_profit_margin.value ?? 0 },
    { name: 'Net Margin', value: report.profitability.net_profit_margin.value ?? 0 },
    { name: 'ROA', value: report.profitability.return_on_assets.value ?? 0 },
    { name: 'ROE', value: report.profitability.return_on_equity.value ?? 0 },
  ];

  const cycleData = [
    { name: 'DSO', days: report.efficiency.days_sales_outstanding.value ?? 0 },
    { name: 'DIO', days: report.efficiency.days_inventory_outstanding.value ?? 0 },
    { name: 'DPO', days: report.efficiency.days_payable_outstanding.value ?? 0 },
    { name: 'CCC', days: report.efficiency.cash_conversion_cycle.value ?? 0 },
  ];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Entity & Period"
          value={report.period}
          detail={report.entity_name}
          badge={report.risk_level}
        />
        <StatCard
          label="Composite Risk Score"
          value={`${formatNumber(report.composite_financial_risk_score, 1)} / 100`}
          detail="Lower score indicates stronger solvency"
          badge={report.risk_level}
        />
        <StatCard
          label="Working Capital"
          value={formatCurrency(report.liquidity.working_capital.value, true)}
          detail={`Current Ratio: ${formatNumber(report.liquidity.current_ratio.value)}x`}
          badge={report.liquidity.current_ratio.risk_signal || undefined}
        />
        <StatCard
          label="Altman Z-Score"
          value={report.altman_z_score.is_available ? formatNumber(report.altman_z_score.z_score) : 'Unavailable'}
          detail={report.altman_z_score.model_type}
          badge={report.altman_z_score.zone}
        />
      </div>

      {report.key_vulnerabilities.length > 0 && (
        <div className="rounded-xl bg-amber-950/20 border border-amber-500/30 p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-amber-300">
            <AlertTriangle className="h-4 w-4" />
            Identified Financial Vulnerabilities
          </div>
          <ul className="list-disc list-inside text-xs text-slate-300 space-y-1">
            {report.key_vulnerabilities.map((v, idx) => (
              <li key={idx}>{v}</li>
            ))}
          </ul>
        </div>
      )}

      <Card title="Liquidity Ratios" subtitle={report.liquidity.liquidity_health_summary}>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <MetricTile label="Current Ratio" metric={report.liquidity.current_ratio} period={report.period} />
          <MetricTile label="Quick Ratio" metric={report.liquidity.quick_ratio} period={report.period} />
          <MetricTile label="Cash Ratio" metric={report.liquidity.cash_ratio} period={report.period} />
          <MetricTile label="Working Capital" metric={report.liquidity.working_capital} period={report.period} />
        </div>
      </Card>

      <Card title="Profitability & Returns" subtitle={report.profitability.profitability_health_summary}>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <MetricTile label="Gross Margin" metric={report.profitability.gross_profit_margin} period={report.period} />
          <MetricTile label="Operating Margin" metric={report.profitability.operating_profit_margin} period={report.period} />
          <MetricTile label="Net Profit Margin" metric={report.profitability.net_profit_margin} period={report.period} />
          <MetricTile label="Return on Assets" metric={report.profitability.return_on_assets} period={report.period} />
          <MetricTile label="Return on Equity" metric={report.profitability.return_on_equity} period={report.period} />
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Efficiency & Working Capital Cycle" subtitle={report.efficiency.efficiency_summary}>
          <div className="grid grid-cols-2 gap-3 mb-4">
            <MetricTile label="DSO" metric={report.efficiency.days_sales_outstanding} period={report.period} />
            <MetricTile label="DIO" metric={report.efficiency.days_inventory_outstanding} period={report.period} />
            <MetricTile label="DPO" metric={report.efficiency.days_payable_outstanding} period={report.period} />
            <MetricTile label="Cash Conversion Cycle" metric={report.efficiency.cash_conversion_cycle} period={report.period} />
          </div>
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cycleData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} unit="d" />
                <Tooltip contentStyle={{ backgroundColor: '#0B0F17', borderColor: '#1F2937', fontSize: 12 }} />
                <Bar dataKey="days" name="Days" fill="#38BDF8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Solvency & Margin Profile" subtitle={report.solvency.solvency_summary}>
          <div className="grid grid-cols-2 gap-3 mb-4">
            <MetricTile label="Debt-to-Equity" metric={report.solvency.debt_to_equity} period={report.period} />
            <MetricTile label="Debt-to-Assets" metric={report.solvency.debt_to_assets} period={report.period} />
          </div>
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={marginData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#0B0F17', borderColor: '#1F2937', fontSize: 12 }} />
                <Bar dataKey="value" name="Percent (%)" fill="#10B981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Altman Z-Score Model Applicability & Limitations */}
      <Card title="Altman Z-Score Model & Applicability Limitations" subtitle={report.altman_z_score.formula}>
        <p className="text-xs text-slate-300 mb-3">{report.altman_z_score.interpretation}</p>
        <div className="text-xs font-medium text-slate-400 mb-1.5">Model Limitations:</div>
        <ul className="list-disc list-inside text-xs text-slate-400 space-y-1">
          {report.altman_z_score.limitations.map((lim, i) => (
            <li key={i}>{lim}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
};
