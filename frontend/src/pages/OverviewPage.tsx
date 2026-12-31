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
import { ArrowRight } from 'lucide-react';
import { api } from '../services/api';
import {
  CrossDomainPropagationResult,
  FinancialAnalysisReport,
  Investigation,
  NavTab,
  OperationalAnalysisReport,
  SupplierRiskReport,
} from '../types';
import {
  AlertBanner,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  OverviewSkeleton,
  ProvenanceBadge,
  ResponsiveTable,
  StatusBadge,
  formatCurrency,
  formatNumber,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

interface OverviewPageProps {
  onNavigate: (tab: NavTab, options?: { entityId?: string | null }) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ onNavigate }) => {
  const { chartTheme } = useTheme();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [financial, setFinancial] = useState<FinancialAnalysisReport | null>(null);
  const [suppliers, setSuppliers] = useState<SupplierRiskReport | null>(null);
  const [operational, setOperational] = useState<OperationalAnalysisReport | null>(null);
  const [propagation, setPropagation] = useState<CrossDomainPropagationResult | null>(null);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [fin, sup, ops, invs] = await Promise.all([
        api.fetchFinancialAnalysis(),
        api.fetchSupplierRisk(),
        api.fetchOperationalReport(),
        api.fetchInvestigations(),
      ]);
      setFinancial(fin);
      setSuppliers(sup);
      setOperational(ops);
      setInvestigations(invs);

      // Derive riskiest supplier dynamically from API rankings (never hardcode SUP-001)
      const ranked = [...(sup?.supplier_rankings || [])].sort(
        (a, b) =>
          (b.criticality_score ?? 0) - (a.criticality_score ?? 0) ||
          (b.spend_share_pct ?? 0) - (a.spend_share_pct ?? 0)
      );
      const topSupplier = ranked[0];
      if (topSupplier) {
        try {
          const prop = await api.fetchPropagation(topSupplier.supplier_id, 45);
          setPropagation(prop);
        } catch {
          setPropagation(null);
        }
      } else {
        setPropagation(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load executive overview data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  if (loading) return <OverviewSkeleton />;
  if (error) return <ErrorBanner message={error} onRetry={loadData} />;

  const highRiskSuppliers =
    suppliers?.supplier_rankings.filter((s) => s.criticality_tier === 'CRITICAL' || s.criticality_tier === 'HIGH')
      .length ?? 0;

  const riskiestSupplier = [...(suppliers?.supplier_rankings || [])].sort(
    (a, b) =>
      (b.criticality_score ?? 0) - (a.criticality_score ?? 0) ||
      (b.spend_share_pct ?? 0) - (a.spend_share_pct ?? 0)
  )[0] || null;

  const supplierParts = riskiestSupplier
    ? (operational?.parts_at_stockout_risk || [])
        .filter((p) => p.supplier_id === riskiestSupplier.supplier_id)
        .sort((a, b) => a.days_of_supply - b.days_of_supply)
    : [];
  const soonestPart = supplierParts[0] || null;
  const daysUntilStockout = soonestPart ? soonestPart.days_of_supply : null;
  const moneyAtRisk =
    propagation && typeof propagation.total_financial_exposure_usd === 'number'
      ? propagation.total_financial_exposure_usd
      : null;

  const supplierChartData =
    suppliers?.supplier_rankings.map((s) => ({
      name: s.name.split(' ').slice(0, 2).join(' '),
      criticality: s.criticality_score,
      spendShare: s.spend_share_pct,
    })) ?? [];

  const inventoryChartData =
    operational?.parts_at_stockout_risk.map((p) => ({
      name: p.part_id,
      daysOfSupply: p.days_of_supply,
      leadTimeExposure: p.lead_time_exposure_days,
    })) ?? [];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Synthetic Demonstration Data Banner */}
      <AlertBanner tone="info" title="Synthetic Enterprise Baseline:">
        Metrics below reflect reproducible demonstration records for{' '}
        <strong>{financial?.entity_name || 'Apex Global Technologies'}</strong> ({financial?.period || '2024-Q4'}).
      </AlertBanner>

      {/* Primary Focus Card: Single Biggest Supplier Risk */}
      <section
        aria-label="Highest supplier risk summary"
        className="rounded-xl bg-nexus-surface border border-nexus-border border-l-4 border-l-[var(--status-critical)] p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6"
      >
        {riskiestSupplier ? (
          <>
            <div className="space-y-2 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-medium uppercase tracking-wider text-nexus-muted">
                  Biggest supplier risk
                </span>
                <StatusBadge status={riskiestSupplier.criticality_tier} hideIcon />
              </div>
              <div className="flex flex-wrap items-baseline gap-2.5">
                <h2 className="text-xl sm:text-2xl font-semibold text-nexus-text tracking-tight">
                  {riskiestSupplier.name}
                </h2>
                <span className="font-mono text-xs text-nexus-muted tabular-nums">
                  {riskiestSupplier.supplier_id}
                </span>
              </div>
              <p className="text-xs text-nexus-muted leading-relaxed max-w-xl">
                {riskiestSupplier.country}
                {riskiestSupplier.single_source ? ', single-source supplier' : ''}
                {riskiestSupplier.lead_time_days ? `, ${riskiestSupplier.lead_time_days}d lead time` : ''}.{' '}
                {soonestPart
                  ? `Soonest exposed part: ${soonestPart.part_name} (${soonestPart.part_id}).`
                  : 'No matching inventory record returned for this supplier.'}
              </p>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center gap-5 shrink-0">
              <div className="grid grid-cols-2 gap-6 sm:gap-8 border-t sm:border-t-0 sm:border-l border-nexus-border pt-4 sm:pt-0 sm:pl-6">
                <div>
                  <div className="text-[10px] font-medium uppercase tracking-wider text-nexus-muted">
                    Money at risk
                  </div>
                  <div className="text-2xl font-semibold text-nexus-text tabular-nums mt-1">
                    {moneyAtRisk !== null ? formatCurrency(moneyAtRisk, true) : 'Unavailable'}
                  </div>
                  <div className="text-[11px] text-nexus-muted mt-0.5">
                    {moneyAtRisk !== null ? '45d disruption estimate' : 'API returned no value'}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] font-medium uppercase tracking-wider text-nexus-muted">
                    Days to stockout
                  </div>
                  <div className="text-2xl font-semibold text-[var(--status-critical)] tabular-nums mt-1">
                    {daysUntilStockout !== null ? `${formatNumber(daysUntilStockout, 1)}d` : 'Unavailable'}
                  </div>
                  <div className="text-[11px] text-nexus-muted mt-0.5">
                    {daysUntilStockout !== null ? 'Current buffer cover' : 'API returned no value'}
                  </div>
                </div>
              </div>

              <div className="flex flex-col gap-2 shrink-0">
                <Button
                  size="md"
                  onClick={() => onNavigate('graph', { entityId: riskiestSupplier.supplier_id })}
                >
                  See why
                  <ArrowRight className="h-3.5 w-3.5" strokeWidth={2} />
                </Button>
                <div className="flex items-center justify-center gap-3 text-[11px]">
                  <button
                    type="button"
                    onClick={() => onNavigate('investigations')}
                    className="text-nexus-accent hover:underline font-medium"
                  >
                    Investigate
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate('scenarios')}
                    className="text-nexus-muted hover:text-nexus-text"
                  >
                    Scenarios
                  </button>
                </div>
              </div>
            </div>
          </>
        ) : (
          <div className="text-xs text-nexus-muted">
            Supplier ranking data is unavailable from the API. Upload or verify supplier records to identify top exposure.
          </div>
        )}
      </section>

      {/* Secondary Supporting Metrics (visually subdued) */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <h3 className="text-[11px] font-medium uppercase tracking-wider text-nexus-muted">
            Supporting metrics
          </h3>
          <span className="font-mono text-[11px] text-nexus-muted">
            {financial?.entity_name || 'Enterprise'} ({financial?.period || 'Current'})
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-2.5">
          {[
            {
              label: 'Total suppliers',
              value: String(suppliers?.total_suppliers ?? 0),
              sub: `HHI ${formatNumber(suppliers?.herfindahl_hirschman_index, 0)}`,
            },
            {
              label: 'High-risk vendors',
              value: String(highRiskSuppliers),
              sub: `${suppliers?.single_source_count ?? 0} single-source`,
            },
            {
              label: 'Min buffer (all parts)',
              value: `${formatNumber(operational?.minimum_days_of_supply, 1)}d`,
              sub: operational?.critical_bottleneck_part || 'No bottleneck',
            },
            {
              label: 'Financial risk',
              value: formatNumber(financial?.composite_financial_risk_score, 1),
              sub: financial?.risk_level || 'Unavailable',
            },
            {
              label: 'Current ratio',
              value: `${formatNumber(financial?.liquidity.current_ratio.value)}x`,
              sub: 'Liquidity cover',
            },
            {
              label: 'Investigations',
              value: String(investigations.length),
              sub: `${investigations.filter((i) => i.status === 'COMPLETED').length} completed`,
            },
          ].map((m) => (
            <div
              key={m.label}
              className="p-3.5 rounded-lg bg-nexus-elevated/60 border border-nexus-border/80 min-w-0"
            >
              <div className="text-[11px] text-nexus-muted truncate">{m.label}</div>
              <div className="text-lg font-semibold text-nexus-text tabular-nums mt-1">
                {m.value}
              </div>
              <div className="text-[11px] text-nexus-muted truncate mt-0.5">{m.sub}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Financial & Operational Analytical Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title="Supplier Criticality & Spend Concentration"
          subtitle="Criticality index (0–100) vs. annual procurement spend share (%)"
          action={
            <Button variant="ghost" size="sm" onClick={() => onNavigate('suppliers')}>
              Details <ArrowRight className="h-3 w-3" />
            </Button>
          }
        >
          {supplierChartData.length === 0 ? (
            <EmptyState title="No Supplier Data" description="No supplier records available from backend." />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={supplierChartData} margin={{ top: 8, right: 12, left: -12, bottom: 28 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.gridStroke} vertical={false} />
                  <XAxis
                    dataKey="name"
                    tick={{ fill: chartTheme.axisTick, fontSize: 10 }}
                    interval={0}
                    angle={-15}
                    textAnchor="end"
                  />
                  <YAxis tick={{ fill: chartTheme.axisTick, fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: chartTheme.tooltipBg,
                      borderColor: chartTheme.tooltipBorder,
                      color: chartTheme.tooltipText,
                      fontSize: 12,
                      borderRadius: 8,
                      fontVariantNumeric: 'tabular-nums',
                    }}
                  />
                  <Bar dataKey="criticality" name="Criticality Score" fill={chartTheme.primary} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="spendShare" name="Spend Share (%)" fill={chartTheme.warning} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card
          title="Inventory Buffer vs. Lead-Time Exposure"
          subtitle="Days of supply compared against uncovered reorder lead-time gap (days)"
          action={
            <Button variant="ghost" size="sm" onClick={() => onNavigate('operations')}>
              Details <ArrowRight className="h-3 w-3" />
            </Button>
          }
        >
          {inventoryChartData.length === 0 ? (
            <EmptyState title="No Inventory Data" description="No operational inventory records available." />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={inventoryChartData} margin={{ top: 8, right: 12, left: -12, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.gridStroke} vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: chartTheme.axisTick, fontSize: 11 }} />
                  <YAxis tick={{ fill: chartTheme.axisTick, fontSize: 11 }} unit="d" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: chartTheme.tooltipBg,
                      borderColor: chartTheme.tooltipBorder,
                      color: chartTheme.tooltipText,
                      fontSize: 12,
                      borderRadius: 8,
                      fontVariantNumeric: 'tabular-nums',
                    }}
                  />
                  <Bar dataKey="daysOfSupply" name="Days of Supply" fill={chartTheme.positive} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="leadTimeExposure" name="Lead-Time Gap (d)" fill={chartTheme.critical} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      {/* Live Cross-Domain Propagation Chain */}
      <Card
        title="Cross-Domain Risk Propagation Path"
        subtitle={propagation?.root_cause_summary || 'Trace how a supplier shock cascades into corporate liquidity.'}
        action={
          <Button variant="ghost" size="sm" onClick={() => onNavigate('graph')}>
            Inspect in Knowledge Graph <ArrowRight className="h-3 w-3" />
          </Button>
        }
      >
        {!propagation || propagation.propagation_chain.length === 0 ? (
          <EmptyState title="No Propagation Path" description="Run a propagation trace from the Knowledge Graph." />
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-7 gap-2.5">
            {propagation.propagation_chain.map((hop) => (
              <div
                key={`${hop.hop_order}-${hop.entity_id}`}
                className="p-3 rounded-md bg-nexus-elevated/70 border border-nexus-border flex flex-col justify-between gap-2 min-w-0"
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-[10px] font-mono font-medium text-nexus-muted uppercase truncate">
                    {hop.domain}
                  </span>
                  <ProvenanceBadge type={hop.provenance_type} />
                </div>
                <div>
                  <div className="text-xs font-medium text-nexus-text truncate" title={hop.entity_name}>
                    {hop.entity_name}
                  </div>
                  <div className="text-[11px] text-[var(--status-warning)] font-mono font-medium mt-1 tabular-nums">
                    {hop.quantitative_delta}
                  </div>
                </div>
                <p className="text-[11px] text-nexus-muted line-clamp-2 leading-relaxed">{hop.metric_impact}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Recent Multi-Agent Investigations */}
      <Card
        title="Recent Multi-Agent Investigations"
        subtitle="Persisted investigations coordinated through the LangGraph workflow"
        action={
          <Button variant="ghost" size="sm" onClick={() => onNavigate('investigations')}>
            Open Workspace <ArrowRight className="h-3 w-3" />
          </Button>
        }
      >
        {investigations.length === 0 ? (
          <EmptyState
            title="No Investigations Yet"
            description="Launch an investigation to coordinate Financial, Supplier, Operational, Scenario, Critic, and Report agents."
            action={
              <Button size="sm" onClick={() => onNavigate('investigations')}>
                Start First Investigation
              </Button>
            }
          />
        ) : (
          <ResponsiveTable caption="Recent Multi-Agent Investigations">
            <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
              <tr>
                <th className="py-2.5 px-3 font-semibold">Title</th>
                <th className="py-2.5 px-3 font-semibold">Target Entity</th>
                <th className="py-2.5 px-3 font-semibold">Status</th>
                <th className="py-2.5 px-3 font-semibold">Risk Level</th>
                <th className="py-2.5 px-3 font-semibold">Updated</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexus-border">
              {investigations.slice(0, 5).map((inv) => (
                <tr key={inv.id} className="hover:bg-nexus-hover transition-colors">
                  <td className="py-2.5 px-3 font-medium text-nexus-text">{inv.title}</td>
                  <td className="py-2.5 px-3 text-nexus-muted">{inv.target_entity}</td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={inv.status} />
                  </td>
                  <td className="py-2.5 px-3">
                    {inv.risk_level ? <StatusBadge status={inv.risk_level} /> : <span className="text-nexus-muted">—</span>}
                  </td>
                  <td className="py-2.5 px-3 text-nexus-muted font-mono tabular-nums">
                    {new Date(inv.updated_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </ResponsiveTable>
        )}
      </Card>
    </div>
  );
};
