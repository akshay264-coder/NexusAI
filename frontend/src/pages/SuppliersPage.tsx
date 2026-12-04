import React, { useEffect, useMemo, useState } from 'react';
import { Search, ArrowUpDown, Globe, AlertCircle } from 'lucide-react';
import { api } from '../services/api';
import {
  GraphNodeDetail,
  SupplierRecord,
  SupplierRiskItem,
  SupplierRiskReport,
  TraversalResult,
} from '../types';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatCard,
  StatusBadge,
  formatCurrency,
  formatNumber,
} from '../components/common/UI';

export const SuppliersPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<SupplierRiskReport | null>(null);
  const [rawSuppliers, setRawSuppliers] = useState<SupplierRecord[]>([]);
  const [search, setSearch] = useState('');
  const [tierFilter, setTierFilter] = useState<string>('ALL');
  const [sortKey, setSortKey] = useState<'criticality_score' | 'spend_share_pct' | 'lead_time_days'>('criticality_score');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [nodeDetail, setNodeDetail] = useState<GraphNodeDetail | null>(null);
  const [traceResult, setTraceResult] = useState<TraversalResult | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [rep, ds] = await Promise.all([api.fetchSupplierRisk(), api.fetchDefaultDatasets()]);
      setReport(rep);
      setRawSuppliers(ds.suppliers);
      if (rep.supplier_rankings.length > 0 && !selectedId) {
        selectSupplier(rep.supplier_rankings[0].supplier_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load supplier intelligence.');
    } finally {
      setLoading(false);
    }
  };

  const selectSupplier = async (supplierId: string) => {
    setSelectedId(supplierId);
    setDetailLoading(true);
    try {
      const [nd, tr] = await Promise.all([
        api.fetchGraphNode(supplierId),
        api.traceGraphEntity(supplierId, 'downstream', 4),
      ]);
      setNodeDetail(nd);
      setTraceResult(tr);
    } catch {
      setNodeDetail(null);
      setTraceResult(null);
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = useMemo(() => {
    if (!report) return [];
    return report.supplier_rankings
      .filter((s) => {
        const matchesQuery =
          s.name.toLowerCase().includes(search.toLowerCase()) ||
          s.supplier_id.toLowerCase().includes(search.toLowerCase()) ||
          s.country.toLowerCase().includes(search.toLowerCase());
        const matchesTier = tierFilter === 'ALL' || s.criticality_tier === tierFilter;
        return matchesQuery && matchesTier;
      })
      .sort((a, b) => b[sortKey] - a[sortKey]);
  }, [report, search, tierFilter, sortKey]);

  if (loading) return <LoadingState message="Analyzing supplier concentration and dependencies..." />;
  if (error || !report) return <ErrorBanner message={error || 'Supplier report unavailable.'} onRetry={load} />;

  const selectedRaw = rawSuppliers.find((r) => r.supplier_id === selectedId);
  const selectedRank: SupplierRiskItem | undefined = report.supplier_rankings.find(
    (r) => r.supplier_id === selectedId
  );

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Total Annual Spend"
          value={formatCurrency(report.total_annual_spend_usd, true)}
          detail={`${report.total_suppliers} active suppliers`}
        />
        <StatCard
          label="Concentration (HHI)"
          value={formatNumber(report.herfindahl_hirschman_index, 0)}
          detail="DOJ/FTC > 2500 = High"
          badge={report.hhi_market_concentration}
        />
        <StatCard
          label="Single-Source Spend"
          value={`${formatNumber(report.single_source_spend_pct, 1)}%`}
          detail={`${report.single_source_count} single-source vendors`}
          badge={report.single_source_spend_pct > 50 ? 'HIGH' : 'MODERATE'}
        />
        <StatCard
          label="Geographic Hubs"
          value={String(report.geographic_distribution.length)}
          detail={report.geographic_distribution[0]?.country || 'Global'}
          icon={<Globe className="h-4 w-4 text-sky-400" />}
        />
      </div>

      {/* Directory + Detail Split */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card
          className="xl:col-span-2"
          title="Supplier Risk Directory"
          subtitle={report.risk_summary}
          action={
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search supplier or country..."
                  aria-label="Search suppliers"
                  className="pl-8 pr-3 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-white placeholder-slate-500 focus:outline-none focus:border-sky-500"
                />
              </div>
              <select
                value={tierFilter}
                onChange={(e) => setTierFilter(e.target.value)}
                aria-label="Filter by risk tier"
                className="px-2.5 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-slate-200"
              >
                <option value="ALL">All Tiers</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </select>
              <button
                type="button"
                onClick={() =>
                  setSortKey((k) =>
                    k === 'criticality_score'
                      ? 'spend_share_pct'
                      : k === 'spend_share_pct'
                      ? 'lead_time_days'
                      : 'criticality_score'
                  )
                }
                className="px-2.5 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-slate-300 inline-flex items-center gap-1 hover:border-slate-600"
              >
                <ArrowUpDown className="h-3 w-3" />
                Sort: {sortKey.replace('_', ' ')}
              </button>
            </div>
          }
        >
          {filtered.length === 0 ? (
            <EmptyState title="No Matching Suppliers" description="Adjust search or tier filter criteria." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-[#1F2937]">
                  <tr>
                    <th className="py-2.5 pr-3 font-medium">Supplier</th>
                    <th className="py-2.5 pr-3 font-medium">Country</th>
                    <th className="py-2.5 pr-3 font-medium">Spend Share</th>
                    <th className="py-2.5 pr-3 font-medium">Lead Time</th>
                    <th className="py-2.5 pr-3 font-medium">Single Source</th>
                    <th className="py-2.5 font-medium">Criticality</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1F2937]">
                  {filtered.map((s) => (
                    <tr
                      key={s.supplier_id}
                      onClick={() => selectSupplier(s.supplier_id)}
                      className={`cursor-pointer transition ${
                        selectedId === s.supplier_id ? 'bg-blue-600/10' : 'hover:bg-[#0B0F17]/70'
                      }`}
                    >
                      <td className="py-2.5 pr-3">
                        <div className="font-semibold text-white">{s.name}</div>
                        <div className="text-[10px] font-mono text-slate-500">{s.supplier_id}</div>
                      </td>
                      <td className="py-2.5 pr-3 text-slate-300">{s.country}</td>
                      <td className="py-2.5 pr-3 text-white font-mono">{formatNumber(s.spend_share_pct, 1)}%</td>
                      <td className="py-2.5 pr-3 text-slate-300">{s.lead_time_days}d</td>
                      <td className="py-2.5 pr-3">
                        {s.single_source ? (
                          <span className="text-rose-400 font-medium">Yes</span>
                        ) : (
                          <span className="text-emerald-400">Dual/Multi</span>
                        )}
                      </td>
                      <td className="py-2.5">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-slate-200">{formatNumber(s.criticality_score, 0)}</span>
                          <StatusBadge status={s.criticality_tier} />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        {/* Supplier Dependency Detail Panel */}
        <Card
          title={selectedRank ? selectedRank.name : 'Supplier Details'}
          subtitle={selectedRaw ? `${selectedRaw.category} • Tier ${selectedRaw.tier}` : 'Select a supplier row'}
        >
          {detailLoading ? (
            <LoadingState message="Loading graph dependencies..." />
          ) : !selectedRank ? (
            <EmptyState title="No Supplier Selected" description="Click any supplier to inspect graph dependencies." />
          ) : (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="p-2.5 rounded-lg bg-[#0B0F17] border border-[#1F2937]">
                  <div className="text-slate-400">Annual Spend</div>
                  <div className="text-sm font-bold text-white mt-0.5">
                    {selectedRaw ? formatCurrency(selectedRaw.annual_spend_usd, true) : 'Unavailable'}
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-[#0B0F17] border border-[#1F2937]">
                  <div className="text-slate-400">Credit / Reliability</div>
                  <div className="text-sm font-bold text-white mt-0.5">
                    {selectedRaw ? `${selectedRaw.financial_rating} (${Math.round(selectedRaw.reliability_score * 100)}%)` : '—'}
                  </div>
                </div>
              </div>

              <div>
                <div className="text-slate-400 font-medium mb-1.5">Risk Factors</div>
                <ul className="space-y-1">
                  {selectedRank.risk_factors.map((rf, i) => (
                    <li key={i} className="flex items-start gap-1.5 text-amber-300">
                      <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                      <span>{rf}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <div className="text-slate-400 font-medium mb-1.5">
                  Connected Graph Entities ({traceResult?.reachable_nodes.length ?? nodeDetail?.neighbors.length ?? 0})
                </div>
                <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
                  {(traceResult?.reachable_nodes ?? nodeDetail?.neighbors ?? []).map((n) => (
                    <div
                      key={n.id}
                      className="p-2 rounded bg-[#0B0F17] border border-[#1F2937] flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-white font-medium truncate">{n.name}</div>
                        <div className="text-[10px] font-mono text-slate-500">{n.id}</div>
                      </div>
                      <span className="px-1.5 py-0.5 rounded bg-slate-800 text-[10px] font-mono text-sky-400 shrink-0">
                        {n.node_type}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
