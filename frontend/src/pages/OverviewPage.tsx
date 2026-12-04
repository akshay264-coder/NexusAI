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
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  ProvenanceBadge,
  StatCard,
  StatusBadge,
  formatCurrency,
  formatNumber,
} from '../components/common/UI';

interface OverviewPageProps {
  onNavigate: (tab: NavTab) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ onNavigate }) => {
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

  if (loading) return <LoadingState message="Loading enterprise risk intelligence..." />;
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
      {/* Executive Header Strip */}
      <div className="rounded-xl bg-[#111827] border border-[#1F2937] p-6 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="space-y-1">
          <div className="text-xs font-mono text-sky-400 uppercase tracking-wider">
            {financial?.entity_name || 'Enterprise Workspace'} &bull; {financial?.period || 'Current Period'}
          </div>
          <h2 className="text-xl font-bold text-white">Cross-Domain Financial &amp; Supply Chain Command</h2>
          <p className="text-xs text-slate-400 max-w-2xl">
            Live synthesis of deterministic financial ratios, supplier concentration (HHI), operational inventory buffers,
            and multi-hop knowledge graph propagation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => onNavigate('investigations')}
            className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium inline-flex items-center gap-1.5 transition"
          >
            <Search className="h-3.5 w-3.5" />
            New Investigation
          </button>
          <button
            type="button"
            onClick={() => onNavigate('graph')}
            className="px-3.5 py-2 rounded-lg bg-[#0B0F17] hover:bg-slate-800 text-slate-200 border border-[#1F2937] text-xs font-medium inline-flex items-center gap-1.5 transition"
          >
            <Share2 className="h-3.5 w-3.5 text-sky-400" />
            Explore Graph
          </button>
          <button
            type="button"
            onClick={() => onNavigate('scenarios')}
            className="px-3.5 py-2 rounded-lg bg-[#0B0F17] hover:bg-slate-800 text-slate-200 border border-[#1F2937] text-xs font-medium inline-flex items-center gap-1.5 transition"
          >
            <Sliders className="h-3.5 w-3.5 text-amber-400" />
            Scenario Lab
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard
          label="Total Suppliers"
          value={String(suppliers?.total_suppliers ?? 0)}
          detail={`HHI: ${formatNumber(suppliers?.herfindahl_hirschman_index, 0)}`}
          badge={suppliers?.hhi_market_concentration}
          icon={<Factory className="h-4 w-4 text-sky-400" />}
        />
        <StatCard
          label="High-Risk Suppliers"
          value={String(highRiskSuppliers)}
          detail={`${suppliers?.single_source_count ?? 0} single-source vendors`}
          badge={highRiskSuppliers > 0 ? 'HIGH' : 'LOW'}
          icon={<ShieldAlert className="h-4 w-4 text-amber-400" />}
        />
        <StatCard
          label="Min Inventory Buffer"
          value={`${formatNumber(operational?.minimum_days_of_supply, 1)}d`}
          detail={operational?.critical_bottleneck_part || 'No bottleneck detected'}
          badge={operational && operational.minimum_days_of_supply < 20 ? 'CRITICAL' : 'MODERATE'}
          icon={<Cpu className="h-4 w-4 text-sky-400" />}
        />
        <StatCard
          label="Scenario Exposure"
          value={formatCurrency(propagation?.total_financial_exposure_usd, true)}
          detail={propagation?.origin_supplier_name || '45d Tier-1 halt'}
          badge="ELEVATED"
          icon={<DollarSign className="h-4 w-4 text-rose-400" />}
        />
        <StatCard
          label="Financial Risk Score"
          value={`${formatNumber(financial?.composite_financial_risk_score, 1)}`}
          detail={`Current Ratio: ${formatNumber(financial?.liquidity.current_ratio.value)}`}
          badge={financial?.risk_level}
          icon={<DollarSign className="h-4 w-4 text-emerald-400" />}
        />
        <StatCard
          label="Investigations"
          value={String(investigations.length)}
          detail={`${investigations.filter((i) => i.status === 'COMPLETED').length} completed`}
          icon={<Search className="h-4 w-4 text-slate-400" />}
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title="Supplier Criticality & Spend Concentration"
          subtitle="Criticality score (0–100) vs. annual spend share (%)"
          action={
            <button
              type="button"
              onClick={() => onNavigate('suppliers')}
              className="text-xs text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
            >
              Details <ArrowRight className="h-3 w-3" />
            </button>
          }
        >
          {supplierChartData.length === 0 ? (
            <EmptyState title="No Supplier Data" description="No supplier records available from backend." />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={supplierChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                  <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0B0F17', borderColor: '#1F2937', fontSize: 12 }}
                    labelStyle={{ color: '#F8FAFC' }}
                  />
                  <Bar dataKey="criticality" name="Criticality Score" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="spendShare" name="Spend Share (%)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card
          title="Inventory Buffer vs. Lead-Time Exposure"
          subtitle="Days of supply compared against uncovered lead-time gap (days)"
          action={
            <button
              type="button"
              onClick={() => onNavigate('operations')}
              className="text-xs text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
            >
              Details <ArrowRight className="h-3 w-3" />
            </button>
          }
        >
          {inventoryChartData.length === 0 ? (
            <EmptyState title="No Inventory Data" description="No operational inventory records available." />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={inventoryChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                  <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} unit="d" />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0B0F17', borderColor: '#1F2937', fontSize: 12 }}
                    labelStyle={{ color: '#F8FAFC' }}
                  />
                  <Bar dataKey="daysOfSupply" name="Days of Supply" fill="#10B981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="leadTimeExposure" name="Lead-Time Gap (d)" fill="#F43F5E" radius={[4, 4, 0, 0]} />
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
          <button
            type="button"
            onClick={() => onNavigate('graph')}
            className="text-xs text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
          >
            Inspect in Knowledge Graph <ArrowRight className="h-3 w-3" />
          </button>
        }
      >
        {!propagation || propagation.propagation_chain.length === 0 ? (
          <EmptyState title="No Propagation Path" description="Run a propagation trace from the Knowledge Graph." />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-7 gap-3">
            {propagation.propagation_chain.map((hop) => (
              <div
                key={`${hop.hop_order}-${hop.entity_id}`}
                className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937] flex flex-col justify-between gap-2"
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-[10px] font-mono text-sky-400 uppercase">{hop.domain}</span>
                  <ProvenanceBadge type={hop.provenance_type} />
                </div>
                <div>
                  <div className="text-xs font-semibold text-white truncate" title={hop.entity_name}>
                    {hop.entity_name}
                  </div>
                  <div className="text-[11px] text-amber-300 font-mono mt-1">{hop.quantitative_delta}</div>
                </div>
                <p className="text-[11px] text-slate-400 line-clamp-2">{hop.metric_impact}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Recent Investigations */}
      <Card
        title="Recent Multi-Agent Investigations"
        subtitle="Persisted investigations executed through the LangGraph orchestration pipeline"
        action={
          <button
            type="button"
            onClick={() => onNavigate('investigations')}
            className="text-xs text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
          >
            Open Workspace <ArrowRight className="h-3 w-3" />
          </button>
        }
      >
        {investigations.length === 0 ? (
          <EmptyState
            title="No Investigations Yet"
            description="Launch an investigation to coordinate Financial, Supplier, Operational, Scenario, Critic, and Report agents."
            action={
              <button
                type="button"
                onClick={() => onNavigate('investigations')}
                className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium"
              >
                Start First Investigation
              </button>
            }
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1F2937]">
                <tr>
                  <th className="py-2.5 pr-4 font-medium">Title</th>
                  <th className="py-2.5 pr-4 font-medium">Target Entity</th>
                  <th className="py-2.5 pr-4 font-medium">Status</th>
                  <th className="py-2.5 pr-4 font-medium">Risk Level</th>
                  <th className="py-2.5 font-medium">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937]">
                {investigations.slice(0, 5).map((inv) => (
                  <tr key={inv.id} className="hover:bg-[#0B0F17]/60">
                    <td className="py-2.5 pr-4 font-medium text-white">{inv.title}</td>
                    <td className="py-2.5 pr-4 text-slate-300">{inv.target_entity}</td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge status={inv.status} />
                    </td>
                    <td className="py-2.5 pr-4">
                      {inv.risk_level ? <StatusBadge status={inv.risk_level} /> : <span className="text-slate-500">—</span>}
                    </td>
                    <td className="py-2.5 text-slate-400 font-mono">
                      {new Date(inv.updated_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};
