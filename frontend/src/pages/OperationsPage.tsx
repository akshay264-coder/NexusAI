import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../services/api';
import { InventoryRecord, OperationalAnalysisReport, TraversalResult } from '../types';
import {
  AlertBanner,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  ResponsiveTable,
  StatCard,
  StatusBadge,
  formatCurrency,
  formatNumber,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

export const OperationsPage: React.FC = () => {
  const { chartTheme } = useTheme();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<OperationalAnalysisReport | null>(null);
  const [rawInventory, setRawInventory] = useState<InventoryRecord[]>([]);
  const [selectedPartId, setSelectedPartId] = useState<string | null>(null);
  const [partTrace, setPartTrace] = useState<TraversalResult | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [rep, ds] = await Promise.all([api.fetchOperationalReport(), api.fetchDefaultDatasets()]);
      setReport(rep);
      setRawInventory(ds.inventory);
      if (rep.parts_at_stockout_risk.length > 0 && !selectedPartId) {
        inspectPart(rep.parts_at_stockout_risk[0].part_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load operational analytics.');
    } finally {
      setLoading(false);
    }
  };

  const inspectPart = async (partId: string) => {
    setSelectedPartId(partId);
    try {
      const tr = await api.traceGraphEntity(partId, 'both', 3);
      setPartTrace(tr);
    } catch {
      setPartTrace(null);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Analyzing inventory coverage and bottlenecks..." />;
  if (error || !report) return <ErrorBanner message={error || 'Operational report unavailable.'} onRetry={load} />;

  const chartData = report.parts_at_stockout_risk.map((p) => ({
    part: p.part_id,
    daysOfSupply: p.days_of_supply,
    leadTimeGap: p.lead_time_exposure_days,
  }));

  const selectedPart = report.parts_at_stockout_risk.find((p) => p.part_id === selectedPartId);
  const selectedRaw = rawInventory.find((r) => r.part_id === selectedPartId);

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Inventory Valuation"
          value={formatCurrency(report.inventory_valuation_usd, true)}
          detail={`${report.total_parts_analyzed} critical SKUs tracked`}
        />
        <StatCard
          label="Minimum Buffer"
          value={`${formatNumber(report.minimum_days_of_supply, 1)} days`}
          detail={report.critical_bottleneck_part || 'None'}
          badge={report.minimum_days_of_supply < 20 ? 'CRITICAL' : 'WARNING'}
        />
        <StatCard
          label="Assembly Downtime Threat"
          value={`${formatNumber(report.assembly_downtime_threat_days, 1)} days`}
          detail="Lead time exceeding on-hand DoS"
          badge={report.assembly_downtime_threat_days > 0 ? 'ELEVATED' : 'ADEQUATE'}
        />
        <StatCard
          label="Total Safety Stock"
          value={formatNumber(report.total_safety_stock_units, 0)}
          detail="Target buffer units across lines"
        />
      </div>

      <AlertBanner tone="info" title="Analytical Basis Disclosure:">
        30-day stockout figures represent deterministic normal-approximation lead-time risk estimates under fixed
        daily burn assumptions, rather than empirically calibrated historical failure rates.
      </AlertBanner>

      <Card
        title="Days of Supply vs. Uncovered Lead-Time Exposure"
        subtitle="Uncovered lead-time exposure occurs when supplier reorder lead time exceeds current days of supply."
      >
        <div className="h-60 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.gridStroke} vertical={false} />
              <XAxis dataKey="part" tick={{ fill: chartTheme.axisTick, fontSize: 11 }} />
              <YAxis tick={{ fill: chartTheme.axisTick, fontSize: 11 }} unit="d" />
              <Tooltip
                contentStyle={{
                  backgroundColor: chartTheme.tooltipBg,
                  borderColor: chartTheme.tooltipBorder,
                  color: chartTheme.tooltipText,
                  fontSize: 12,
                  borderRadius: 8,
                }}
              />
              <Bar dataKey="daysOfSupply" name="Days of Supply (DoS)" fill={chartTheme.positive} radius={[4, 4, 0, 0]} />
              <Bar dataKey="leadTimeGap" name="Lead-Time Exposure (d)" fill={chartTheme.critical} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card className="xl:col-span-2" title="Component Inventory & Stockout Risk" subtitle={report.operational_health_summary}>
          {report.parts_at_stockout_risk.length === 0 ? (
            <EmptyState title="No Inventory Records" description="Upload inventory CSVs to analyze stockout risk." />
          ) : (
            <ResponsiveTable caption="Component Inventory and Stockout Risk">
              <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                <tr>
                  <th className="py-2.5 px-3 font-semibold">Component</th>
                  <th className="py-2.5 px-3 font-semibold">DoS</th>
                  <th className="py-2.5 px-3 font-semibold">Reorder Point</th>
                  <th className="py-2.5 px-3 font-semibold">Modeled 30d Risk</th>
                  <th className="py-2.5 px-3 font-semibold">Daily Rev Impact</th>
                  <th className="py-2.5 px-3 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-nexus-border">
                {report.parts_at_stockout_risk.map((p) => (
                  <tr
                    key={p.part_id}
                    onClick={() => inspectPart(p.part_id)}
                    className={`cursor-pointer transition-colors ${
                      selectedPartId === p.part_id ? 'bg-[var(--accent-soft)]' : 'hover:bg-nexus-hover'
                    }`}
                  >
                    <td className="py-2.5 px-3">
                      <div className="font-semibold text-nexus-text">
                        {p.part_name}{' '}
                        {p.is_bottleneck && (
                          <span className="text-[var(--status-critical)] text-[10px] font-mono">(Bottleneck)</span>
                        )}
                      </div>
                      <div className="text-[10px] font-mono text-nexus-muted">
                        {p.part_id} &bull; {p.supplier_id}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-mono text-nexus-text tabular-nums">
                      {formatNumber(p.days_of_supply, 1)}d
                    </td>
                    <td className="py-2.5 px-3 font-mono text-nexus-muted tabular-nums">
                      {formatNumber(p.reorder_point_units, 0)}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-[var(--status-warning)] tabular-nums">
                      {formatNumber(p.stockout_probability_30d * 100, 1)}%
                    </td>
                    <td className="py-2.5 px-3 font-mono text-nexus-text tabular-nums">
                      {formatCurrency(p.daily_revenue_exposure_usd, true)}/d
                    </td>
                    <td className="py-2.5 px-3">
                      <StatusBadge status={p.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </ResponsiveTable>
          )}
        </Card>

        <Card
          title={selectedPart ? selectedPart.part_name : 'Component Detail'}
          subtitle={selectedPart ? `Finished Product: ${selectedPart.finished_product}` : 'Select a component'}
        >
          {!selectedPart ? (
            <EmptyState title="No Component Selected" description="Click any row to inspect stock metrics and dependencies." />
          ) : (
            <div className="space-y-4 text-xs">
              {selectedRaw && (
                <div className="grid grid-cols-2 gap-2.5">
                  <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                    <div className="text-nexus-muted">On-Hand Stock</div>
                    <div className="text-sm font-bold text-nexus-text mt-0.5 tabular-nums">
                      {formatNumber(selectedRaw.current_stock_units, 0)} units
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border">
                    <div className="text-nexus-muted">Daily Burn</div>
                    <div className="text-sm font-bold text-nexus-text mt-0.5 tabular-nums">
                      {formatNumber(selectedRaw.daily_consumption_units, 0)} / day
                    </div>
                  </div>
                </div>
              )}

              <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border space-y-1">
                <div className="font-semibold text-nexus-text">Risk Indicator Interpretation</div>
                <p className="text-nexus-muted leading-relaxed">
                  {selectedPart.lead_time_exposure_days > 0
                    ? `Reorder lead time exceeds current ${selectedPart.days_of_supply}d buffer by ${selectedPart.lead_time_exposure_days} days. An immediate order faces a stockout window before replenishment arrives.`
                    : `Current ${selectedPart.days_of_supply}d buffer covers the replenishment lead time without an immediate gap.`}
                </p>
              </div>

              <div>
                <div className="text-nexus-muted font-semibold mb-1.5">Connected Graph Nodes</div>
                <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                  {(partTrace?.reachable_nodes ?? []).map((n) => (
                    <div
                      key={n.id}
                      className="p-2 rounded-lg bg-nexus-elevated border border-nexus-border flex items-center justify-between gap-2"
                    >
                      <span className="text-nexus-text truncate font-medium">{n.name}</span>
                      <span className="text-[10px] font-mono text-nexus-accent shrink-0">{n.node_type}</span>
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
