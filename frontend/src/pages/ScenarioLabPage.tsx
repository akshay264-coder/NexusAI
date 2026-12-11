import React, { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { Play, Plus, GitCompare } from 'lucide-react';
import { api } from '../services/api';
import {
  CrossDomainPropagationResult,
  ScenarioComparisonResult,
  ScenarioParameters,
  ScenarioSimulationResult,
} from '../types';
import {
  AlertBanner,
  Button,
  Card,
  ErrorBanner,
  Input,
  LoadingState,
  ResponsiveTable,
  Select,
  StatCard,
  formatCurrency,
  formatNumber,
  useToast,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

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
  const { chartTheme } = useTheme();
  const { pushToast } = useToast();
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
      pushToast(`Scenario "${simRes.scenario_name}" simulated.`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scenario simulation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleAddToComparison = () => {
    setQueue((prev) => [...prev, { ...params }]);
    pushToast(`Queued "${params.scenario_name}" for side-by-side comparison.`, 'info');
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

      <AlertBanner tone="info" title="Modeled Stress-Test Disclosure:">
        Deterministic stress-test models compute conditional impacts under explicit mathematical assumptions;
        outputs are structured decision-support estimates, not guaranteed forecasts.
      </AlertBanner>

      {/* Step 1 & 2: Configure & Execute Scenario */}
      <Card
        title="1. Configure Disruption & Mitigation Scenario"
        subtitle="Adjust supply duration, demand shift, material cost inflation, and secondary vendor readiness"
      >
        <form onSubmit={handleRun} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <div>
              <label htmlFor="sc-name" className="block text-nexus-muted font-medium mb-1">
                Scenario Name
              </label>
              <Input
                id="sc-name"
                type="text"
                value={params.scenario_name}
                onChange={(e) => setParams({ ...params, scenario_name: e.target.value })}
              />
            </div>

            <div>
              <label htmlFor="sc-type" className="block text-nexus-muted font-medium mb-1">
                Disruption Type
              </label>
              <Select
                id="sc-type"
                value={params.scenario_type}
                onChange={(e) => setParams({ ...params, scenario_type: e.target.value })}
              >
                <option value="SUPPLIER_FAILURE">Supplier Shutdown</option>
                <option value="COMPONENT_SHORTAGE">Component Shortage</option>
                <option value="PORT_CLOSURE">Port Closure</option>
                <option value="PRICE_SURGE">Material Price Increase</option>
                <option value="FREIGHT_SURGE">Freight Cost Increase</option>
                <option value="ALTERNATIVE_SUPPLIER">Alternative Supplier Activation</option>
                <option value="DEMAND_FLUCTUATION">Demand Fluctuation</option>
                <option value="COMBINED_DISRUPTION">Combined Disruption</option>
              </Select>
            </div>

            <div>
              <label htmlFor="sc-supplier" className="block text-nexus-muted font-medium mb-1">
                Affected Supplier
              </label>
              <Select
                id="sc-supplier"
                value={params.affected_supplier_id || 'SUP-001'}
                onChange={(e) => setParams({ ...params, affected_supplier_id: e.target.value })}
              >
                <option value="SUP-001">SUP-001 — Pacific Silicon Foundry</option>
                <option value="SUP-002">SUP-002 — Kyoto Precision Optics</option>
                <option value="SUP-003">SUP-003 — Shenzhen High-Density PCB</option>
                <option value="SUP-004">SUP-004 — Rheinland Advanced Polymers</option>
                <option value="SUP-005">SUP-005 — Dongguan Lithium Cell</option>
              </Select>
            </div>

            <div>
              <label htmlFor="sc-days" className="block text-nexus-muted font-medium mb-1">
                Duration (Days)
              </label>
              <Input
                id="sc-days"
                type="number"
                min={1}
                max={365}
                value={params.disruption_duration_days}
                onChange={(e) => setParams({ ...params, disruption_duration_days: Number(e.target.value) || 1 })}
              />
            </div>

            <div>
              <label htmlFor="sc-demand" className="block text-nexus-muted font-medium mb-1">
                Demand Fluctuation (%)
              </label>
              <Input
                id="sc-demand"
                type="number"
                min={-90}
                max={300}
                value={params.demand_fluctuation_pct}
                onChange={(e) => setParams({ ...params, demand_fluctuation_pct: Number(e.target.value) || 0 })}
              />
            </div>

            <div>
              <label htmlFor="sc-price" className="block text-nexus-muted font-medium mb-1">
                Material Price Surge (%)
              </label>
              <Input
                id="sc-price"
                type="number"
                min={-50}
                max={500}
                value={params.material_price_increase_pct}
                onChange={(e) => setParams({ ...params, material_price_increase_pct: Number(e.target.value) || 0 })}
              />
            </div>

            <div>
              <label htmlFor="sc-ship" className="block text-nexus-muted font-medium mb-1">
                Expedited Freight ($)
              </label>
              <Input
                id="sc-ship"
                type="number"
                min={0}
                value={params.expedited_shipping_cost_usd}
                onChange={(e) => setParams({ ...params, expedited_shipping_cost_usd: Number(e.target.value) || 0 })}
              />
            </div>

            <div className="flex items-center gap-2 pt-5">
              <input
                id="sc-alt"
                type="checkbox"
                checked={params.alternative_supplier_available}
                onChange={(e) => setParams({ ...params, alternative_supplier_available: e.target.checked })}
                className="h-4 w-4 rounded border-nexus-border"
              />
              <label htmlFor="sc-alt" className="text-xs font-medium text-nexus-text">
                Activate Alternative Supplier
              </label>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-nexus-border">
            <Button type="submit" loading={loading}>
              {!loading && <Play className="h-3.5 w-3.5" />}
              {loading ? 'Running Simulation...' : 'Run Scenario'}
            </Button>
            <Button variant="secondary" onClick={handleAddToComparison}>
              <Plus className="h-3.5 w-3.5" />
              Queue for Comparison ({queue.length})
            </Button>
            <Button
              variant="secondary"
              disabled={comparing || queue.length === 0}
              loading={comparing}
              onClick={handleCompare}
            >
              {!comparing && <GitCompare className="h-3.5 w-3.5 text-[var(--status-positive)]" />}
              {comparing ? 'Comparing...' : 'Compare Queued Scenarios'}
            </Button>
          </div>
        </form>
      </Card>

      {loading && <LoadingState message="Executing deterministic stress test..." />}

      {/* Step 3: Results & Propagation */}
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
            <Card title="2. Baseline vs. Stressed Financial Impact ($ Millions)">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.gridStroke} vertical={false} />
                    <XAxis dataKey="metric" tick={{ fill: chartTheme.axisTick, fontSize: 11 }} />
                    <YAxis tick={{ fill: chartTheme.axisTick, fontSize: 11 }} unit="M" />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: chartTheme.tooltipBg,
                        borderColor: chartTheme.tooltipBorder,
                        color: chartTheme.tooltipText,
                        fontSize: 12,
                        borderRadius: 8,
                      }}
                    />
                    <Legend />
                    <Bar dataKey="Baseline" fill={chartTheme.primary} radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Stressed" fill={chartTheme.critical} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="3. Liquidity Assessment & Mitigation Options" subtitle={result.liquidity_impact_assessment}>
              <ul className="list-disc list-inside text-xs text-nexus-text space-y-2 mb-4 leading-relaxed">
                {result.mitigation_options.map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
              {propagation && (
                <div className="pt-3 border-t border-nexus-border text-xs space-y-1">
                  <div className="text-nexus-muted font-semibold">Graph Propagation Chain</div>
                  <p className="text-nexus-text leading-relaxed">{propagation.root_cause_summary}</p>
                </div>
              )}
            </Card>
          </div>
        </>
      )}

      {/* Step 4 & 5: Comparison & Assumptions */}
      {comparison && (
        <Card title="Side-by-Side Scenario Comparison" subtitle={comparison.comparison_summary}>
          <ResponsiveTable caption="Side-by-Side Scenario Comparison">
            <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
              <tr>
                <th className="py-2.5 px-3 font-semibold">Scenario</th>
                <th className="py-2.5 px-3 font-semibold">Downtime</th>
                <th className="py-2.5 px-3 font-semibold">Revenue Delta</th>
                <th className="py-2.5 px-3 font-semibold">Net Income Delta</th>
                <th className="py-2.5 px-3 font-semibold">Working Capital Delta</th>
                <th className="py-2.5 px-3 font-semibold">Stressed Current Ratio</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexus-border">
              {comparison.scenarios.map((sc, idx) => (
                <tr key={idx} className="hover:bg-nexus-hover transition-colors">
                  <td className="py-2.5 px-3 font-semibold text-nexus-text">{sc.scenario_name}</td>
                  <td className="py-2.5 px-3 font-mono text-nexus-muted tabular-nums">{sc.net_downtime_days}d</td>
                  <td className="py-2.5 px-3 font-mono text-[var(--status-critical)] tabular-nums">
                    {formatCurrency(sc.delta_revenue_usd, true)}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-[var(--status-warning)] tabular-nums">
                    {formatCurrency(sc.delta_net_income_usd, true)}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-nexus-muted tabular-nums">
                    {formatCurrency(sc.delta_working_capital_usd, true)}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-nexus-text tabular-nums">
                    {formatNumber(sc.stressed.current_ratio)}x
                  </td>
                </tr>
              ))}
            </tbody>
          </ResponsiveTable>

          {(comparison.assumptions?.length > 0 || comparison.missing_data?.length > 0) && (
            <div className="mt-4 p-3 rounded-lg bg-nexus-elevated border border-nexus-border text-xs space-y-1 text-nexus-muted">
              <div className="font-semibold text-nexus-text">5. Assumptions &amp; Missing Inputs</div>
              {comparison.assumptions?.map((a, i) => (
                <div key={i}>• {a}</div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
};
