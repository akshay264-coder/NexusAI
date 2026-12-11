import React, { useEffect, useMemo, useState } from 'react';
import { Search, ArrowUpDown, Globe, AlertCircle, AlertOctagon, CheckCircle2 } from 'lucide-react';
import { api } from '../services/api';
import {
  GraphNodeDetail,
  SupplierRecord,
  SupplierRiskItem,
  SupplierRiskReport,
  TraversalResult,
} from '../types';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  LoadingState,
  ResponsiveTable,
  Select,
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
          icon={<Globe className="h-4 w-4 text-nexus-accent" />}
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
                <Search className="h-3.5 w-3.5 text-nexus-muted absolute left-2.5 top-2.5" aria-hidden="true" />
                <Input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search supplier or country..."
                  aria-label="Search suppliers"
                  className="pl-8 py-1.5 w-48 sm:w-56"
                />
              </div>
              <Select
                value={tierFilter}
                onChange={(e) => setTierFilter(e.target.value)}
                aria-label="Filter by risk tier"
                className="w-32 py-1.5"
              >
                <option value="ALL">All Tiers</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </Select>
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  setSortKey((k) =>
                    k === 'criticality_score'
                      ? 'spend_share_pct'
                      : k === 'spend_share_pct'
                      ? 'lead_time_days'
                      : 'criticality_score'
                  )
                }
              >
                <ArrowUpDown className="h-3 w-3" />
                Sort: {sortKey.replace('_', ' ')}
              </Button>
            </div>
          }
        >
          {filtered.length === 0 ? (
            <EmptyState title="No Matching Suppliers" description="Adjust search or tier filter criteria." />
          ) : (
            <ResponsiveTable caption="Supplier Risk Directory">
              <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                <tr>
                  <th className="py-2.5 px-3 font-semibold">Supplier</th>
                  <th className="py-2.5 px-3 font-semibold">Country</th>
                  <th className="py-2.5 px-3 font-semibold">Spend Share</th>
                  <th className="py-2.5 px-3 font-semibold">Lead Time</th>
                  <th className="py-2.5 px-3 font-semibold">Sourcing</th>
                  <th className="py-2.5 px-3 font-semibold">Criticality</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-nexus-border">
                {filtered.map((s) => (
                  <tr
                    key={s.supplier_id}
                    onClick={() => selectSupplier(s.supplier_id)}
                    className={`cursor-pointer transition-colors ${
                      selectedId === s.supplier_id ? 'bg-[var(--accent-soft)]' : 'hover:bg-nexus-hover'
                    }`}
                  >
                    <td className="py-2.5 px-3">
                      <div className="font-semibold text-nexus-text">{s.name}</div>
                      <div className="text-[10px] font-mono text-nexus-muted">{s.supplier_id}</div>
                    </td>
                    <td className="py-2.5 px-3 text-nexus-muted">{s.country}</td>
                    <td className="py-2.5 px-3 text-nexus-text font-mono tabular-nums">
                      {formatNumber(s.spend_share_pct, 1)}%
                    </td>
                    <td className="py-2.5 px-3 text-nexus-muted font-mono tabular-nums">{s.lead_time_days}d</td>
                    <td className="py-2.5 px-3">
                      {s.single_source ? (
                        <span className="inline-flex items-center gap-1 text-[var(--status-critical)] font-medium">
                          <AlertOctagon className="h-3 w-3" aria-hidden="true" />
                          Single Source
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[var(--status-positive)] font-medium">
                          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                          Dual/Multi
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-nexus-text tabular-nums">{formatNumber(s.criticality_score, 0)}</span>
                        <StatusBadge status={s.criticality_tier} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </ResponsiveTable>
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
                <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                  <div className="text-nexus-muted">Annual Spend</div>
                  <div className="text-sm font-bold text-nexus-text mt-0.5 tabular-nums">
                    {selectedRaw ? formatCurrency(selectedRaw.annual_spend_usd, true) : 'Unavailable'}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                  <div className="text-nexus-muted">Credit / Reliability</div>
                  <div className="text-sm font-bold text-nexus-text mt-0.5 tabular-nums">
                    {selectedRaw ? `${selectedRaw.financial_rating} (${Math.round(selectedRaw.reliability_score * 100)}%)` : '—'}
                  </div>
                </div>
              </div>

              <div>
                <div className="text-nexus-muted font-semibold mb-1.5">Identified Risk Factors</div>
                <ul className="space-y-1.5">
                  {selectedRank.risk_factors.map((rf, i) => (
                    <li key={i} className="flex items-start gap-1.5 text-[var(--status-warning)] leading-relaxed">
                      <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                      <span>{rf}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <div className="text-nexus-muted font-semibold mb-1.5">
                  Connected Graph Entities ({traceResult?.reachable_nodes.length ?? nodeDetail?.neighbors.length ?? 0})
                </div>
                <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
                  {(traceResult?.reachable_nodes ?? nodeDetail?.neighbors ?? []).map((n) => (
                    <div
                      key={n.id}
                      className="p-2 rounded-lg bg-nexus-elevated border border-nexus-border flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-nexus-text font-medium truncate">{n.name}</div>
                        <div className="text-[10px] font-mono text-nexus-muted">{n.id}</div>
                      </div>
                      <span className="px-1.5 py-0.5 rounded bg-nexus-surface border border-nexus-border text-[10px] font-mono text-nexus-accent shrink-0">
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
