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
import {
  ArrowRight,
  Cpu,
  DollarSign,
  Factory,
  Search,
  ShieldAlert,
  Share2,
  Sliders,
} from 'lucide-react';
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
  StatCard,
  StatusBadge,
  formatCurrency,
  formatNumber,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

interface OverviewPageProps {
  onNavigate: (tab: NavTab) => void;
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
      const [fin, sup, ops, prop, invs] = await Promise.all([
        api.fetchFinancialAnalysis(),
        api.fetchSupplierRisk(),
        api.fetchOperationalReport(),
        api.fetchPropagation('SUP-001', 45),
        api.fetchInvestigations(),
      ]);
      setFinancial(fin);
      setSuppliers(sup);
      setOperational(ops);
      setPropagation(prop);
      setInvestigations(invs);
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

      {/* Executive Header Strip */}
      <div
        className="rounded-xl bg-nexus-surface border border-nexus-border px-5 sm:px-6 py-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4"
      >
        <div className="space-y-1 min-w-0">
          <div className="text-[11px] font-mono text-nexus-muted uppercase tracking-wider">
            {financial?.entity_name || 'Enterprise Workspace'} &middot; {financial?.period || 'Current Period'}
          </div>
          <h2 className="text-lg font-semibold text-nexus-text tracking-tight">
            Cross-Domain Financial &amp; Supply Chain Command
          </h2>
          <p className="text-xs text-nexus-muted max-w-2xl leading-relaxed">
            Real-time synthesis of deterministic liquidity ratios, supplier concentration (HHI), operational buffer
            runways, and multi-hop knowledge graph exposure.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button size="sm" onClick={() => onNavigate('investigations')}>
            <Search className="h-3.5 w-3.5" strokeWidth={1.75} />
            New Investigation
          </Button>
          <Button variant="secondary" size="sm" onClick={() => onNavigate('graph')}>
            <Share2 className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} />
            Explore Graph
          </Button>
          <Button variant="secondary" size="sm" onClick={() => onNavigate('scenarios')}>
            <Sliders className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} />
            Scenario Lab
          </Button>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
        <StatCard
          label="Total Suppliers"
          value={String(suppliers?.total_suppliers ?? 0)}
          detail={`HHI: ${formatNumber(suppliers?.herfindahl_hirschman_index, 0)}`}
          badge={suppliers?.hhi_market_concentration}
          icon={<Factory className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />}
        />
        <StatCard
          label="High-Risk Suppliers"
          value={String(highRiskSuppliers)}
          detail={`${suppliers?.single_source_count ?? 0} single-source vendors`}
          badge={highRiskSuppliers > 0 ? 'HIGH' : 'LOW'}
          icon={<ShieldAlert className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />}
        />
        <StatCard
          label="Min Inventory Buffer"
          value={`${formatNumber(operational?.minimum_days_of_supply, 1)}d`}
          detail={operational?.critical_bottleneck_part || 'No bottleneck'}
          badge={operational && operational.minimum_days_of_supply < 20 ? 'CRITICAL' : 'MODERATE'}
          icon={<Cpu className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />}
        />
        <StatCard
          label="Scenario Exposure"
          value={formatCurrency(propagation?.total_financial_exposure_usd, true)}
          detail={propagation?.origin_supplier_name || '45d Tier-1 halt'}
          badge="ELEVATED"
          icon={<DollarSign className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />}
        />
        <StatCard
          label="Financial Risk Score"
          value={`${formatNumber(financial?.composite_financial_risk_score, 1)}`}
          detail={`Current Ratio: ${formatNumber(financial?.liquidity.current_ratio.value)}x`}
          badge={financial?.risk_level}
          icon={<DollarSign className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />}
        />
        <StatCard
          label="Investigations"
          value={String(investigations.length)}
          detail={`${investigations.filter((i) => i.status === 'COMPLETED').length} completed`}
          icon={<Search className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />}
        />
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
