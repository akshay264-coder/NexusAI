import React, { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { Play, Plus, GitCompare, Info } from 'lucide-react';
import { api } from '../services/api';
import {
  CrossDomainPropagationResult,
  ScenarioComparisonResult,
  ScenarioParameters,
  ScenarioSimulationResult,
} from '../types';
import {
  Card,
  ErrorBanner,
  LoadingState,
  StatCard,
  formatCurrency,
  formatNumber,
} from '../components/common/UI';

const DEFAULT_PARAMS: ScenarioParameters = {
  scenario_name: 'Taiwan Semiconductor 45-Day Halt',
  scenario_type: 'SUPPLIER_FAILURE',
  affected_supplier_id: 'SUP-001',
  disruption_duration_days: 45,
  material_price_increase_pct: 0,
  expedited_shipping_cost_usd: 0,
  demand_fluctuation_pct: 0,
  alternative_supplier_available: false,
  alternative_supplier_cost_premium_pct: 25,
  alternative_supplier_lead_time_delay_days: 7,
};

export const ScenarioLabPage: React.FC = () => {
  const [params, setParams] = useState<ScenarioParameters>(DEFAULT_PARAMS);
  const [result, setResult] = useState<ScenarioSimulationResult | null>(null);
  const [propagation, setPropagation] = useState<CrossDomainPropagationResult | null>(null);
  const [queue, setQueue] = useState<ScenarioParameters[]>([
    DEFAULT_PARAMS,
    {
      ...DEFAULT_PARAMS,
      scenario_name: 'Mitigated Dual-Source Strategy',
      alternative_supplier_available: true,
      alternative_supplier_lead_time_delay_days: 5,
      alternative_supplier_cost_premium_pct: 20,
    },
  ]);
  const [comparison, setComparison] = useState<ScenarioComparisonResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const [simRes, propRes] = await Promise.all([
        api.runScenario(params),
        api.fetchPropagation(params.affected_supplier_id || 'SUP-001', params.disruption_duration_days),
      ]);
      setResult(simRes);
      setPropagation(propRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scenario simulation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleAddToComparison = () => {
    setQueue((prev) => [...prev, { ...params }]);
  };

  const handleCompare = async () => {
    if (queue.length === 0) return;
    setComparing(true);
    setError(null);
    try {
      const comp = await api.compareScenarios(queue);
      setComparison(comp);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scenario comparison failed.');
    } finally {
      setComparing(false);
    }
  };

  const chartData = result
    ? [
        {
          metric: 'Net Income',
          Baseline: Math.round(result.baseline.net_income_usd / 1_000_000),
          Stressed: Math.round(result.stressed.net_income_usd / 1_000_000),
        },
        {
          metric: 'Working Capital',
          Baseline: Math.round(result.baseline.working_capital_usd / 1_000_000),
          Stressed: Math.round(result.stressed.working_capital_usd / 1_000_000),
        },
        {
          metric: 'Cash Balance',
          Baseline: Math.round(result.baseline.cash_balance_usd / 1_000_000),
          Stressed: Math.round(result.stressed.cash_balance_usd / 1_000_000),
        },
      ]
    : [];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      <div className="rounded-xl bg-blue-950/20 border border-blue-500/30 px-4 py-2.5 text-xs text-sky-200 flex items-center gap-2">
        <Info className="h-4 w-4 text-sky-400 shrink-0" />
        Deterministic stress-test models compute conditional impacts under explicit assumptions; outputs are decision-support estimates, not guaranteed forecasts.
      </div>

      {/* Configuration Form */}
      <Card title="Scenario Configuration" subtitle="Configure supply shock, demand fluctuation, cost surge, and mitigation parameters">
        <form onSubmit={handleRun} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label htmlFor="sc-name" className="block text-xs text-slate-300 mb-1">Scenario Name</label>
              <input
                id="sc-name"
                type="text"
                value={params.scenario_name}
                onChange={(e) => setParams({ ...params, scenario_name: e.target.value })}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              />
            </div>

            <div>
              <label htmlFor="sc-type" className="block text-xs text-slate-300 mb-1">Disruption Type</label>
              <select
                id="sc-type"
                value={params.scenario_type}
                onChange={(e) => setParams({ ...params, scenario_type: e.target.value })}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              >
                <option value="SUPPLIER_FAILURE">Supplier Shutdown</option>
                <option value="COMPONENT_SHORTAGE">Component Shortage</option>
                <option value="PORT_CLOSURE">Port Closure</option>
                <option value="PRICE_SURGE">Material Price Increase</option>
                <option value="FREIGHT_SURGE">Freight Cost Increase</option>
                <option value="ALTERNATIVE_SUPPLIER">Alternative Supplier Activation</option>
                <option value="DEMAND_FLUCTUATION">Demand Fluctuation</option>
                <option value="COMBINED_DISRUPTION">Combined Disruption</option>
              </select>
            </div>

            <div>
              <label htmlFor="sc-supplier" className="block text-xs text-slate-300 mb-1">Affected Supplier</label>
              <select
                id="sc-supplier"
                value={params.affected_supplier_id || 'SUP-001'}
                onChange={(e) => setParams({ ...params, affected_supplier_id: e.target.value })}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              >
                <option value="SUP-001">SUP-001 — Pacific Silicon Foundry</option>
                <option value="SUP-002">SUP-002 — Kyoto Precision Optics</option>
                <option value="SUP-003">SUP-003 — Shenzhen High-Density PCB</option>
                <option value="SUP-004">SUP-004 — Rheinland Advanced Polymers</option>
                <option value="SUP-005">SUP-005 — Dongguan Lithium Cell</option>
              </select>
            </div>

            <div>
              <label htmlFor="sc-days" className="block text-xs text-slate-300 mb-1">Duration (Days)</label>
              <input
                id="sc-days"
                type="number"
                min={1}
                max={365}
                value={params.disruption_duration_days}
                onChange={(e) => setParams({ ...params, disruption_duration_days: Number(e.target.value) || 1 })}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              />
            </div>

            <div>
              <label htmlFor="sc-demand" className="block text-xs text-slate-300 mb-1">Demand Fluctuation (%)</label>
              <input
                id="sc-demand"
                type="number"
                min={-90}
                max={300}
                value={params.demand_fluctuation_pct}
                onChange={(e) => setParams({ ...params, demand_fluctuation_pct: Number(e.target.value) || 0 })}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              />
            </div>

            <div>
              <label htmlFor="sc-price" className="block text-xs text-slate-300 mb-1">Material Price Surge (%)</label>
              <input
                id="sc-price"
                type="number"
                min={-50}
                max={500}
                value={params.material_price_increase_pct}
                onChange={(e) => setParams({ ...params, material_price_increase_pct: Number(e.target.value) || 0 })}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              />
            </div>

            <div>
              <label htmlFor="sc-ship" className="block text-xs text-slate-300 mb-1">Expedited Freight ($)</label>
              <input
                id="sc-ship"
                type="number"
                min={0}
                value={params.expedited_shipping_cost_usd}
                onChange={(e) => setParams({ ...params, expedited_shipping_cost_usd: Number(e.target.value) || 0 })}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              />
            </div>

            <div className="flex items-center gap-2 pt-5">
              <input
                id="sc-alt"
                type="checkbox"
                checked={params.alternative_supplier_available}
                onChange={(e) => setParams({ ...params, alternative_supplier_available: e.target.checked })}
                className="rounded border-slate-600"
              />
              <label htmlFor="sc-alt" className="text-xs text-slate-200">
                Activate Alternative Supplier
              </label>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold inline-flex items-center gap-1.5"
            >
              <Play className="h-3.5 w-3.5" />
              {loading ? 'Running Simulation...' : 'Run Scenario'}
            </button>
            <button
              type="button"
              onClick={handleAddToComparison}
              className="px-3.5 py-2 rounded-lg bg-[#0B0F17] border border-[#1F2937] hover:border-slate-600 text-xs text-slate-200 inline-flex items-center gap-1.5"
            >
              <Plus className="h-3.5 w-3.5" />
              Queue for Comparison ({queue.length})
            </button>
            <button
              type="button"
              onClick={handleCompare}
              disabled={comparing || queue.length === 0}
              className="px-3.5 py-2 rounded-lg bg-emerald-600/20 border border-emerald-500/40 hover:bg-emerald-600/30 text-xs text-emerald-300 font-medium inline-flex items-center gap-1.5"
            >
              <GitCompare className="h-3.5 w-3.5" />
              {comparing ? 'Comparing...' : 'Compare Queued Scenarios'}
            </button>
          </div>
        </form>
      </Card>

      {loading && <LoadingState message="Executing deterministic stress test..." />}

      {result && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              label="Net Downtime"
              value={`${formatNumber(result.net_downtime_days, 1)} days`}
              detail={`Buffer: ${result.available_buffer_days}d (${result.bottleneck_part_name})`}
              badge={result.net_downtime_days > 0 ? 'ELEVATED' : 'ADEQUATE'}
            />
            <StatCard
              label="Revenue Delta"
              value={formatCurrency(result.delta_revenue_usd, true)}
              detail={`${formatNumber(result.delta_revenue_pct, 1)}% vs baseline`}
              badge={result.delta_revenue_usd < 0 ? 'CRITICAL' : 'LOW'}
            />
            <StatCard
              label="Net Income Delta"
              value={formatCurrency(result.delta_net_income_usd, true)}
              detail={`${formatNumber(result.delta_net_income_pct, 1)}% vs baseline`}
            />
            <StatCard
              label="Stressed Current Ratio"
              value={`${formatNumber(result.stressed.current_ratio)}x`}
              detail={`Baseline: ${formatNumber(result.baseline.current_ratio)}x`}
              badge={result.stressed.current_ratio < 1.0 ? 'CRITICAL' : 'MODERATE'}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card title="Baseline vs. Stressed Financial Impact ($ Millions)">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                    <XAxis dataKey="metric" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} unit="M" />
                    <Tooltip contentStyle={{ backgroundColor: '#0B0F17', borderColor: '#1F2937', fontSize: 12 }} />
                    <Legend />
                    <Bar dataKey="Baseline" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Stressed" fill="#F43F5E" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Liquidity Assessment & Mitigation Options" subtitle={result.liquidity_impact_assessment}>
              <ul className="list-disc list-inside text-xs text-slate-300 space-y-2 mb-4">
                {result.mitigation_options.map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
              {propagation && (
                <div className="pt-3 border-t border-[#1F2937] text-xs">
                  <div className="text-slate-400 font-medium mb-1">Graph Propagation Summary</div>
                  <p className="text-slate-300">{propagation.root_cause_summary}</p>
                </div>
              )}
            </Card>
          </div>
        </>
      )}

      {comparison && (
        <Card title="Side-by-Side Scenario Comparison" subtitle={comparison.comparison_summary}>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1F2937]">
                <tr>
                  <th className="py-2 pr-3 font-medium">Scenario</th>
                  <th className="py-2 pr-3 font-medium">Downtime</th>
                  <th className="py-2 pr-3 font-medium">Revenue Delta</th>
                  <th className="py-2 pr-3 font-medium">Net Income Delta</th>
                  <th className="py-2 pr-3 font-medium">Working Capital Delta</th>
                  <th className="py-2 font-medium">Stressed Current Ratio</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937]">
                {comparison.scenarios.map((sc, idx) => (
                  <tr key={idx}>
                    <td className="py-2.5 pr-3 font-semibold text-white">{sc.scenario_name}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{sc.net_downtime_days}d</td>
                    <td className="py-2.5 pr-3 font-mono text-rose-400">{formatCurrency(sc.delta_revenue_usd, true)}</td>
                    <td className="py-2.5 pr-3 font-mono text-amber-300">{formatCurrency(sc.delta_net_income_usd, true)}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{formatCurrency(sc.delta_working_capital_usd, true)}</td>
                    <td className="py-2.5 font-mono text-white">{formatNumber(sc.stressed.current_ratio)}x</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};
