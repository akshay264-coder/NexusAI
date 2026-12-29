import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { Play, FlaskConical, RefreshCw, Layers, Sliders, RotateCw } from 'lucide-react';
import { api } from '../services/api';
import {
  AblationComparisonItem,
  BenchmarkCase,
  BenchmarkDatasetMeta,
  CaseScoreBreakdown,
  EvaluationSummary,
  ExperimentRecord,
  ScenarioBenchmarkItem,
} from '../types';
import {
  AlertBanner,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  EvaluationSkeleton,
  ResponsiveTable,
  Select,
  StatCard,
  StatusBadge,
  formatCurrency,
  formatNumber,
  useToast,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

const ALL_CONFIGS = [
  { id: 'CONFIG_A_DETERMINISTIC', label: 'A: Deterministic Baseline' },
  { id: 'CONFIG_B_SINGLE_AGENT_RAG', label: 'B: Single-Agent RAG' },
  { id: 'CONFIG_C_MULTI_AGENT_RAG', label: 'C: Multi-Agent RAG' },
  { id: 'CONFIG_D_GRAPH_MULTI_AGENT_RAG', label: 'D: Graph + Multi-Agent RAG' },
];

export const EvaluationPage: React.FC = () => {
  const { chartTheme } = useTheme();
  const { pushToast } = useToast();
  const [datasets, setDatasets] = useState<BenchmarkDatasetMeta[]>([]);
  const [cases, setCases] = useState<BenchmarkCase[]>([]);
  const [experiments, setExperiments] = useState<ExperimentRecord[]>([]);
  const [activeExp, setActiveExp] = useState<ExperimentRecord | null>(null);
  const [selectedCase, setSelectedCase] = useState<CaseScoreBreakdown | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioBenchmarkItem[]>([]);
  const [ablations, setAblations] = useState<AblationComparisonItem[]>([]);
  const [summary, setSummary] = useState<EvaluationSummary | null>(null);

  const [selectedConfigs, setSelectedConfigs] = useState<string[]>(ALL_CONFIGS.map((c) => c.id));
  const [selectedDomain, setSelectedDomain] = useState<string>('ALL');
  const [loading, setLoading] = useState(true);
  const [runningEval, setRunningEval] = useState(false);
  const [runningScen, setRunningScen] = useState(false);
  const [runningAbl, setRunningAbl] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadInitial = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ds, cs, exps, sum] = await Promise.all([
        api.fetchBenchmarkDatasets(),
        api.fetchBenchmarkCases(),
        api.fetchExperiments(),
        typeof api.fetchEvaluationSummary === 'function' ? api.fetchEvaluationSummary().catch(() => null) : Promise.resolve(null),
      ]);
      setDatasets(ds);
      setCases(cs);
      setExperiments(exps);
      setSummary(sum);
      if (exps.length > 0) {
        const detail = await api.fetchExperimentDetails(exps[0].experiment_id);
        setActiveExp(detail);
        if (detail.case_results.length > 0) {
          setSelectedCase(detail.case_results[0]);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load evaluation workspace.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInitial();
  }, []);

  const handleToggleConfig = (id: string) => {
    setSelectedConfigs((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleRunEvaluation = async () => {
    if (selectedConfigs.length === 0) return;
    setRunningEval(true);
    setError(null);
    try {
      const rec = await api.runEvaluationExperiment({
        configs: selectedConfigs,
        domains: selectedDomain === 'ALL' ? undefined : [selectedDomain],
        experiment_name: `Benchmark (${selectedDomain})`,
        top_k: 3,
      });
      setActiveExp(rec);
      if (rec.case_results.length > 0) {
        setSelectedCase(rec.case_results[0]);
      }
      const exps = await api.fetchExperiments();
      setExperiments(exps);
      pushToast(`Benchmark experiment "${rec.experiment_name}" completed.`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation run failed.');
    } finally {
      setRunningEval(false);
    }
  };

  const handleRunScenarios = async () => {
    setRunningScen(true);
    setError(null);
    try {
      const res = await api.runScenarioBenchmarks();
      setScenarios(res);
      pushToast(`Executed ${res.length} controlled scenario benchmarks.`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scenario benchmark run failed.');
    } finally {
      setRunningScen(false);
    }
  };

  const handleRunAblations = async () => {
    setRunningAbl(true);
    setError(null);
    try {
      const res = await api.runAblations();
      setAblations(res);
      pushToast(`Executed ${res.length} controlled ablation studies.`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ablation study failed.');
    } finally {
      setRunningAbl(false);
    }
  };

  const handleSelectExperiment = async (expId: string) => {
    try {
      const detail = await api.fetchExperimentDetails(expId);
      setActiveExp(detail);
      setSelectedCase(detail.case_results[0] || null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load experiment details.');
    }
  };

  const handleRepeatExperiment = async (expId: string) => {
    setRunningEval(true);
    setError(null);
    try {
      const repeated = await api.repeatExperiment(expId);
      setActiveExp(repeated);
      const exps = await api.fetchExperiments();
      setExperiments(exps);
      pushToast(`Repeated experiment "${repeated.experiment_name}".`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Repeat experiment failed.');
    } finally {
      setRunningEval(false);
    }
  };

  if (loading) return <EvaluationSkeleton />;

  const dsMeta = datasets[0];
  const completedCount = experiments.filter((e) => e.status === 'COMPLETED').length;
  const failedCount = experiments.filter((e) => e.status === 'FAILED').length;

  const SHORT_CONFIG_LABELS: Record<string, string> = {
    CONFIG_A_DETERMINISTIC: 'Config A (Det.)',
    CONFIG_B_SINGLE_AGENT_RAG: 'Config B (Single)',
    CONFIG_C_MULTI_AGENT_RAG: 'Config C (Multi)',
    CONFIG_D_GRAPH_MULTI_AGENT_RAG: 'Config D (Graph)',
  };

  const comparisonChartData = activeExp
    ? Object.values(activeExp.aggregate_metrics).map((m) => ({
        config: SHORT_CONFIG_LABELS[m.config_id] || m.config_id,
        NumericalAcc: Math.round((m.numerical_accuracy ?? 0) * 100),
        PathRecall: Math.round((m.graph_path_recall ?? 0) * 100),
        Citations: Math.round((m.citation_coverage ?? 0) * 100),
        Overall: Math.round((m.overall_score ?? 0) * 100),
      }))
    : [];

  const matchedCaseSpec = selectedCase ? cases.find((c) => c.case_id === selectedCase.case_id) : null;

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} onRetry={loadInitial} />}

      <AlertBanner tone="warning" title="Execution Scope (Demo vs. Live Provider):">
        Benchmark datasets use synthetic enterprise fixtures. When running in Demo Mode (
        <code>{activeExp?.provider || 'demo'}</code>), external token counts and API costs remain{' '}
        <strong>Unavailable / N/A</strong> rather than fabricated.
      </AlertBanner>

      {/* Evaluation KPI Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Benchmark Cases"
          value={String(dsMeta?.total_cases ?? cases.length)}
          detail={`Dataset ${dsMeta?.dataset_id || 'nexus_benchmark_v1'} v${dsMeta?.version || '1.0.0'}`}
          icon={<FlaskConical className="h-4 w-4 text-nexus-accent" />}
        />
        <StatCard
          label="Completed Experiments"
          value={String(completedCount)}
          detail={`${failedCount} failed run(s) preserved`}
          badge={completedCount > 0 ? 'COMPLETED' : 'PENDING'}
        />
        <StatCard
          label="Configurations"
          value="4"
          detail="Deterministic, Single-RAG, Multi-RAG, Graph-Multi"
          icon={<Layers className="h-4 w-4 text-[var(--status-positive)]" />}
        />
        <StatCard
          label="Latest Runtime"
          value={activeExp ? `${formatNumber(activeExp.runtime_ms, 0)} ms` : '—'}
          detail={activeExp ? `${activeExp.experiment_name} (${activeExp.provider})` : 'No run executed yet'}
          badge={activeExp?.status}
        />
      </div>

      {/* Live Synthesis Quality & Feedback Summary */}
      {summary && (
        <Card
          title="Live Synthesis Quality & Feedback"
          subtitle="Aggregated directly from persisted synthesis_runs and synthesis_feedback"
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="p-3 rounded-md bg-nexus-elevated/60 border border-nexus-border">
                <div className="text-[11px] text-nexus-muted">Synthesis Runs</div>
                <div className="text-lg font-semibold tabular-nums text-nexus-text mt-0.5">{summary.total_runs}</div>
              </div>
              <div className="p-3 rounded-md bg-nexus-elevated/60 border border-nexus-border">
                <div className="text-[11px] text-nexus-muted">Feedback Ratings</div>
                <div className="text-lg font-semibold tabular-nums text-nexus-text mt-0.5">{summary.feedback_count}</div>
              </div>
              <div className="p-3 rounded-md bg-nexus-elevated/60 border border-nexus-border">
                <div className="text-[11px] text-nexus-muted">Approval Rate</div>
                <div className="text-lg font-semibold tabular-nums text-nexus-text mt-0.5">
                  {summary.approval_rate_pct !== null && summary.approval_rate_pct !== undefined
                    ? `${summary.approval_rate_pct.toFixed(1)}%`
                    : '—'}
                </div>
              </div>
              <div className="p-3 rounded-md bg-nexus-elevated/60 border border-nexus-border">
                <div className="text-[11px] text-nexus-muted">Up / Down</div>
                <div className="text-lg font-semibold tabular-nums text-nexus-text mt-0.5">
                  {summary.up_count} / {summary.down_count}
                </div>
              </div>
            </div>

            {Object.keys(summary.reason_tag_counts).length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-nexus-muted mr-1">Reason Tags:</span>
                {Object.entries(summary.reason_tag_counts).map(([tag, count]) => (
                  <span
                    key={tag}
                    className="px-2 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] text-nexus-text tabular-nums"
                  >
                    {tag}: {count}
                  </span>
                ))}
              </div>
            )}

            {summary.model_breakdown.length > 0 && (
              <ResponsiveTable caption="Synthesis quality breakdown by mode and model">
                <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                  <tr>
                    <th className="py-2 px-3 font-medium">Mode</th>
                    <th className="py-2 px-3 font-medium">Provider / Model</th>
                    <th className="py-2 px-3 font-medium">Runs</th>
                    <th className="py-2 px-3 font-medium">Up</th>
                    <th className="py-2 px-3 font-medium">Down</th>
                    <th className="py-2 px-3 font-medium">Approval</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border">
                  {summary.model_breakdown.map((row) => (
                    <tr key={`${row.llm_mode}-${row.provider}-${row.model}`}>
                      <td className="py-2 px-3 font-mono text-nexus-muted">{row.llm_mode}</td>
                      <td className="py-2 px-3 font-mono text-nexus-text">{row.provider} / {row.model}</td>
                      <td className="py-2 px-3 font-mono tabular-nums">{row.run_count}</td>
                      <td className="py-2 px-3 font-mono tabular-nums text-[var(--status-positive)]">{row.up_count}</td>
                      <td className="py-2 px-3 font-mono tabular-nums text-[var(--status-critical)]">{row.down_count}</td>
                      <td className="py-2 px-3 font-mono tabular-nums">
                        {row.approval_rate_pct !== null && row.approval_rate_pct !== undefined
                          ? `${row.approval_rate_pct.toFixed(1)}%`
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </ResponsiveTable>
            )}

            {summary.latest_feedback.length > 0 && (
              <div className="divide-y divide-nexus-border border-t border-nexus-border">
                {summary.latest_feedback.slice(0, 6).map((fb) => (
                  <div key={fb.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <span className="font-medium text-nexus-text">{fb.run_title}</span>
                      {fb.reason_tag && (
                        <span className="ml-2 px-1.5 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] text-nexus-muted">
                          {fb.reason_tag}
                        </span>
                      )}
                      {fb.comment && <p className="text-[11px] text-nexus-muted mt-0.5">{fb.comment}</p>}
                    </div>
                    <StatusBadge status={fb.rating === 'up' ? 'PASSED' : 'FAILED'} hideIcon />
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>
      )}

      {/* Benchmark Launcher */}
      <Card
        title="Run Controlled Architecture Benchmark"
        subtitle="Execute identical inputs across isolated configurations (A, B, C, D) and persist results"
      >
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {ALL_CONFIGS.map((cfg) => (
              <label
                key={cfg.id}
                className="inline-flex items-center gap-2 px-2.5 py-1.5 rounded-md bg-nexus-elevated/70 border border-nexus-border hover:border-nexus-borderStrong text-xs text-nexus-text cursor-pointer transition-colors duration-150"
              >
                <input
                  type="checkbox"
                  checked={selectedConfigs.includes(cfg.id)}
                  onChange={() => handleToggleConfig(cfg.id)}
                />
                {cfg.label}
              </label>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Select
              value={selectedDomain}
              onChange={(e) => setSelectedDomain(e.target.value)}
              aria-label="Select benchmark domain"
              className="w-56"
            >
              <option value="ALL">All Domains ({cases.length} cases)</option>
              <option value="FINANCIAL">FINANCIAL</option>
              <option value="SUPPLIER">SUPPLIER</option>
              <option value="OPERATIONAL">OPERATIONAL</option>
              <option value="SCENARIOS">SCENARIOS</option>
              <option value="CROSS_DOMAIN">CROSS_DOMAIN</option>
              <option value="RELIABILITY">RELIABILITY</option>
            </Select>

            <Button
              loading={runningEval}
              disabled={selectedConfigs.length === 0}
              onClick={handleRunEvaluation}
            >
              {!runningEval && <Play className="h-3.5 w-3.5" />}
              {runningEval ? 'Running Benchmark...' : 'Run Benchmark Evaluation'}
            </Button>

            <Button variant="secondary" loading={runningScen} onClick={handleRunScenarios}>
              {!runningScen && <Sliders className="h-3.5 w-3.5 text-[var(--status-warning)]" />}
              {runningScen ? 'Running 9 Scenarios...' : 'Run 9 Controlled Scenarios'}
            </Button>

            <Button variant="secondary" loading={runningAbl} onClick={handleRunAblations}>
              {!runningAbl && <FlaskConical className="h-3.5 w-3.5 text-[var(--status-positive)]" />}
              {runningAbl ? 'Running Ablations...' : 'Run Ablation Studies'}
            </Button>
          </div>
        </div>
      </Card>

      {/* Configuration Comparison */}
      {activeExp ? (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <Card title="Architecture Comparison (%)" subtitle={`Experiment: ${activeExp.experiment_name}`}>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparisonChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.gridStroke} vertical={false} />
                  <XAxis dataKey="config" interval={0} tick={{ fill: chartTheme.axisTick, fontSize: 10 }} />
                  <YAxis tick={{ fill: chartTheme.axisTick, fontSize: 11 }} unit="%" domain={[0, 100]} />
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
                  <Legend wrapperStyle={{ paddingTop: 8, fontSize: 11 }} />
                  <Bar dataKey="NumericalAcc" name="Numerical Acc" fill={chartTheme.primary} radius={[3, 3, 0, 0]} />
                  <Bar dataKey="PathRecall" name="Graph Path Recall" fill={chartTheme.positive} radius={[3, 3, 0, 0]} />
                  <Bar dataKey="Citations" name="Citation Cov" fill={chartTheme.warning} radius={[3, 3, 0, 0]} />
                  <Bar dataKey="Overall" name="Overall Score" fill={chartTheme.purple} radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card title="Measured Aggregate Metrics" subtitle="Unavailable external LLM token/cost figures remain N/A">
            <ResponsiveTable caption="Measured Aggregate Benchmark Metrics">
              <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                <tr>
                  <th className="py-2 px-2.5 font-semibold">Config</th>
                  <th className="py-2 px-2.5 font-semibold">Num Acc</th>
                  <th className="py-2 px-2.5 font-semibold">Path Rec</th>
                  <th className="py-2 px-2.5 font-semibold">Citations</th>
                  <th className="py-2 px-2.5 font-semibold">Contradict</th>
                  <th className="py-2 px-2.5 font-semibold">Latency</th>
                  <th className="py-2 px-2.5 font-semibold">Overall</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-nexus-border">
                {Object.values(activeExp.aggregate_metrics).map((m) => (
                  <tr key={m.config_id} className="hover:bg-nexus-hover transition-colors">
                    <td className="py-2 px-2.5 font-mono text-nexus-text text-[11px]">{m.config_id}</td>
                    <td className="py-2 px-2.5 font-mono text-nexus-accent tabular-nums">
                      {m.numerical_accuracy !== null && m.numerical_accuracy !== undefined
                        ? `${(m.numerical_accuracy * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[var(--status-positive)] tabular-nums">
                      {m.graph_path_recall !== null && m.graph_path_recall !== undefined
                        ? `${(m.graph_path_recall * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-[var(--status-warning)] tabular-nums">
                      {m.citation_coverage !== null && m.citation_coverage !== undefined
                        ? `${(m.citation_coverage * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-nexus-text tabular-nums">
                      {m.contradiction_detection_rate !== null && m.contradiction_detection_rate !== undefined
                        ? `${(m.contradiction_detection_rate * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="py-2 px-2.5 font-mono text-nexus-muted tabular-nums">
                      {m.avg_latency_ms.toFixed(1)}ms
                    </td>
                    <td className="py-2 px-2.5 font-mono font-bold text-nexus-text tabular-nums">
                      {m.overall_score !== null && m.overall_score !== undefined
                        ? `${(m.overall_score * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </ResponsiveTable>
          </Card>
        </div>
      ) : (
        <EmptyState
          title="No Benchmark Experiment Selected"
          description="Click 'Run Benchmark Evaluation' above to measure Config A, B, C, and D across the controlled dataset."
        />
      )}

      {/* Ablation Studies */}
      {ablations.length > 0 && (
        <Card title="Controlled Ablation Studies" subtitle="Measured component contributions with all other flags held constant">
          <ResponsiveTable caption="Controlled Ablation Studies">
            <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
              <tr>
                <th className="py-2.5 px-3 font-semibold">Ablation Comparison</th>
                <th className="py-2.5 px-3 font-semibold">Δ Overall</th>
                <th className="py-2.5 px-3 font-semibold">Δ Citations</th>
                <th className="py-2.5 px-3 font-semibold">Δ Path Recall</th>
                <th className="py-2.5 px-3 font-semibold">Δ Latency</th>
                <th className="py-2.5 px-3 font-semibold">Measured Conclusion</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexus-border">
              {ablations.map((ab) => (
                <tr key={ab.ablation_id} className="hover:bg-nexus-hover transition-colors">
                  <td className="py-2.5 px-3 font-semibold text-nexus-text">{ab.name}</td>
                  <td className="py-2.5 px-3 font-mono text-nexus-accent tabular-nums">
                    {ab.delta_overall_score !== null && ab.delta_overall_score !== undefined
                      ? `${ab.delta_overall_score >= 0 ? '+' : ''}${(ab.delta_overall_score * 100).toFixed(1)}%`
                      : 'N/A'}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-[var(--status-warning)] tabular-nums">
                    {ab.delta_citation_coverage !== null && ab.delta_citation_coverage !== undefined
                      ? `${ab.delta_citation_coverage >= 0 ? '+' : ''}${(ab.delta_citation_coverage * 100).toFixed(1)}%`
                      : 'N/A'}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-[var(--status-positive)] tabular-nums">
                    {ab.delta_graph_path_recall !== null && ab.delta_graph_path_recall !== undefined
                      ? `${ab.delta_graph_path_recall >= 0 ? '+' : ''}${(ab.delta_graph_path_recall * 100).toFixed(1)}%`
                      : 'N/A'}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-nexus-muted tabular-nums">
                    {ab.delta_latency_ms.toFixed(1)}ms
                  </td>
                  <td className="py-2.5 px-3 text-nexus-muted">{ab.measured_conclusion}</td>
                </tr>
              ))}
            </tbody>
          </ResponsiveTable>
        </Card>
      )}

      {/* Controlled Scenario Benchmarks */}
      {scenarios.length > 0 && (
        <Card title="9 Controlled Scenario Stress Benchmarks" subtitle="Expected deterministic baseline vs. multi-config outputs">
          <ResponsiveTable caption="9 Controlled Scenario Stress Benchmarks">
            <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
              <tr>
                <th className="py-2.5 px-3 font-semibold">Scenario</th>
                <th className="py-2.5 px-3 font-semibold">Expected Downtime</th>
                <th className="py-2.5 px-3 font-semibold">Expected Rev Loss</th>
                <th className="py-2.5 px-3 font-semibold">Config A Score</th>
                <th className="py-2.5 px-3 font-semibold">Config D Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexus-border">
              {scenarios.map((sc) => (
                <tr key={sc.scenario_key} className="hover:bg-nexus-hover transition-colors">
                  <td className="py-2 px-3 font-semibold text-nexus-text">{sc.scenario_name}</td>
                  <td className="py-2 px-3 font-mono text-nexus-muted tabular-nums">
                    {sc.expected_outcomes.net_downtime_days}d
                  </td>
                  <td className="py-2 px-3 font-mono text-[var(--status-critical)] tabular-nums">
                    {formatCurrency(sc.expected_outcomes.revenue_loss_usd, true)}
                  </td>
                  <td className="py-2 px-3 font-mono text-nexus-accent tabular-nums">
                    {sc.config_results['CONFIG_A_DETERMINISTIC']?.numerical_accuracy ?? 'N/A'}
                  </td>
                  <td className="py-2 px-3 font-mono text-[var(--status-positive)] tabular-nums">
                    {sc.config_results['CONFIG_D_GRAPH_MULTI_AGENT_RAG']?.numerical_accuracy ?? 'N/A'}
                  </td>
                </tr>
              ))}
            </tbody>
          </ResponsiveTable>
        </Card>
      )}

      {/* Case-Level Breakdown */}
      {activeExp && activeExp.case_results.length > 0 && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <Card className="xl:col-span-2" title="Case-Level Breakdown" subtitle="Click any case row to inspect ground truth, citations, and paths">
            <div className="max-h-96 overflow-y-auto">
              <ResponsiveTable caption="Case-Level Benchmark Results">
                <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border sticky top-0">
                  <tr>
                    <th className="py-2 px-2.5 font-semibold">Case</th>
                    <th className="py-2 px-2.5 font-semibold">Domain</th>
                    <th className="py-2 px-2.5 font-semibold">Config</th>
                    <th className="py-2 px-2.5 font-semibold">Status</th>
                    <th className="py-2 px-2.5 font-semibold">Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border">
                  {activeExp.case_results.map((cr, idx) => (
                    <tr
                      key={`${cr.case_id}-${cr.config_id}-${idx}`}
                      onClick={() => setSelectedCase(cr)}
                      className={`cursor-pointer transition-colors duration-150 ${
                        selectedCase === cr ? 'bg-nexus-elevated' : 'hover:bg-nexus-elevated/60'
                      }`}
                    >
                      <td className="py-2 px-2.5 font-mono text-nexus-text">{cr.case_id}</td>
                      <td className="py-2 px-2.5 text-nexus-muted">{cr.domain}</td>
                      <td className="py-2 px-2.5 font-mono text-[11px] text-nexus-muted">{cr.config_id}</td>
                      <td className="py-2 px-2.5">
                        <StatusBadge status={cr.status} hideIcon />
                      </td>
                      <td className="py-2 px-2.5 font-mono font-medium text-nexus-text tabular-nums">
                        {cr.overall_case_score !== null && cr.overall_case_score !== undefined
                          ? `${(cr.overall_case_score * 100).toFixed(0)}%`
                          : 'N/A'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </ResponsiveTable>
            </div>
          </Card>

          <Card
            title={selectedCase ? `Inspect: ${selectedCase.case_id}` : 'Case Inspector'}
            subtitle={selectedCase ? `${selectedCase.config_id} • ${selectedCase.domain}` : 'Select a case'}
          >
            {selectedCase ? (
              <div className="space-y-3 text-xs">
                {matchedCaseSpec && (
                  <div>
                    <div className="text-nexus-muted font-semibold">Question</div>
                    <p className="text-nexus-text mt-0.5 leading-relaxed">{matchedCaseSpec.question}</p>
                  </div>
                )}
                <div>
                  <div className="text-nexus-muted font-semibold">Ground Truth vs Predicted Numbers</div>
                  <pre className="p-2.5 rounded-lg bg-nexus-elevated border border-nexus-border text-[11px] font-mono text-nexus-text overflow-x-auto mt-1">
                    {JSON.stringify(
                      {
                        expected: matchedCaseSpec?.expected_numbers || {},
                        predicted: selectedCase.output.predicted_numbers,
                      },
                      null,
                      2
                    )}
                  </pre>
                </div>
                {selectedCase.output.predicted_risk_paths.length > 0 && (
                  <div>
                    <div className="text-nexus-muted font-semibold">Predicted Risk Path</div>
                    <div className="font-mono text-[11px] text-[var(--status-positive)] mt-0.5 break-all">
                      {selectedCase.output.predicted_risk_paths.join(' → ')}
                    </div>
                  </div>
                )}
                {selectedCase.output.disclosed_missing_inputs.length > 0 && (
                  <div className="text-[var(--status-warning)]">
                    Missing Disclosed: {selectedCase.output.disclosed_missing_inputs.join(', ')}
                  </div>
                )}
                {selectedCase.output.error_message && (
                  <div className="text-[var(--status-critical)]">Error: {selectedCase.output.error_message}</div>
                )}
              </div>
            ) : (
              <EmptyState title="No Case Selected" description="Click any row to inspect case-level details." />
            )}
          </Card>
        </div>
      )}

      {/* Persistent Experiment History */}
      {experiments.length > 0 && (
        <Card
          title="Persistent Experiment History"
          subtitle="Select a historical experiment to inspect or repeat"
          action={
            <Button variant="ghost" size="sm" onClick={loadInitial}>
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </Button>
          }
        >
          <div className="divide-y divide-nexus-border -mx-5 -my-2">
            {experiments.slice(0, 8).map((exp) => (
              <div
                key={exp.experiment_id}
                className="px-5 py-3 flex flex-wrap items-center justify-between gap-2 text-xs hover:bg-nexus-elevated/40 transition-colors duration-150"
              >
                <button
                  type="button"
                  onClick={() => handleSelectExperiment(exp.experiment_id)}
                  className="text-left hover:underline font-medium text-nexus-text"
                >
                  {exp.experiment_name}{' '}
                  <span className="font-mono text-nexus-muted text-[11px]">({exp.experiment_id.slice(0, 8)})</span>
                </button>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-nexus-muted tabular-nums">{exp.runtime_ms.toFixed(0)}ms</span>
                  <StatusBadge status={exp.status} hideIcon />
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleRepeatExperiment(exp.experiment_id)}
                    title="Repeat experiment"
                  >
                    <RotateCw className="h-3 w-3" strokeWidth={1.75} /> Repeat
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
