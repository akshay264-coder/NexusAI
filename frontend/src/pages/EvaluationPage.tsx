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
import { Play, FlaskConical, RefreshCw, Layers, Sliders } from 'lucide-react';
import { api } from '../services/api';
import {
  AblationComparisonItem,
  BenchmarkCase,
  BenchmarkDatasetMeta,
  CaseScoreBreakdown,
  ExperimentRecord,
  ScenarioBenchmarkItem,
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

const ALL_CONFIGS = [
  { id: 'CONFIG_A_DETERMINISTIC', label: 'A: Deterministic Baseline' },
  { id: 'CONFIG_B_SINGLE_AGENT_RAG', label: 'B: Single-Agent RAG' },
  { id: 'CONFIG_C_MULTI_AGENT_RAG', label: 'C: Multi-Agent RAG' },
  { id: 'CONFIG_D_GRAPH_MULTI_AGENT_RAG', label: 'D: Graph + Multi-Agent RAG' },
];

export const EvaluationPage: React.FC = () => {
  const [datasets, setDatasets] = useState<BenchmarkDatasetMeta[]>([]);
  const [cases, setCases] = useState<BenchmarkCase[]>([]);
  const [experiments, setExperiments] = useState<ExperimentRecord[]>([]);
  const [activeExp, setActiveExp] = useState<ExperimentRecord | null>(null);
  const [selectedCase, setSelectedCase] = useState<CaseScoreBreakdown | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioBenchmarkItem[]>([]);
  const [ablations, setAblations] = useState<AblationComparisonItem[]>([]);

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
      const [ds, cs, exps] = await Promise.all([
        api.fetchBenchmarkDatasets(),
        api.fetchBenchmarkCases(),
        api.fetchExperiments(),
      ]);
      setDatasets(ds);
      setCases(cs);
      setExperiments(exps);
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

  if (loading) return <LoadingState message="Loading evaluation benchmarks and experiment registry..." />;

  const dsMeta = datasets[0];
  const completedCount = experiments.filter((e) => e.status === 'COMPLETED').length;
  const failedCount = experiments.filter((e) => e.status === 'FAILED').length;

  const comparisonChartData = activeExp
    ? Object.values(activeExp.aggregate_metrics).map((m) => ({
        config: m.config_id.replace('CONFIG_', '').replace('_', ' '),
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

      {/* A. Evaluation Overview */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Benchmark Cases"
          value={String(dsMeta?.total_cases ?? cases.length)}
          detail={`Dataset ${dsMeta?.dataset_id || 'nexus_benchmark_v1'} v${dsMeta?.version || '1.0.0'}`}
          icon={<FlaskConical className="h-4 w-4 text-sky-400" />}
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
          icon={<Layers className="h-4 w-4 text-emerald-400" />}
        />
        <StatCard
          label="Latest Runtime"
          value={activeExp ? `${formatNumber(activeExp.runtime_ms, 0)} ms` : '—'}
          detail={activeExp ? activeExp.experiment_name : 'No run executed yet'}
          badge={activeExp?.status}
        />
      </div>

      {/* C. Benchmark Execution Controls */}
      <Card
        title="Run Controlled Architecture Benchmark"
        subtitle="Execute identical inputs across isolated configurations (A, B, C, D) and persist results"
      >
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            {ALL_CONFIGS.map((cfg) => (
              <label
                key={cfg.id}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-slate-200 cursor-pointer"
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
            <select
              value={selectedDomain}
              onChange={(e) => setSelectedDomain(e.target.value)}
              aria-label="Select benchmark domain"
              className="px-3 py-2 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-white"
            >
              <option value="ALL">All Domains ({cases.length} cases)</option>
              <option value="FINANCIAL">FINANCIAL</option>
              <option value="SUPPLIER">SUPPLIER</option>
              <option value="OPERATIONAL">OPERATIONAL</option>
              <option value="SCENARIOS">SCENARIOS</option>
              <option value="CROSS_DOMAIN">CROSS_DOMAIN</option>
              <option value="RELIABILITY">RELIABILITY</option>
            </select>

            <button
              type="button"
              onClick={handleRunEvaluation}
              disabled={runningEval || selectedConfigs.length === 0}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold inline-flex items-center gap-1.5"
            >
              <Play className="h-3.5 w-3.5" />
              {runningEval ? 'Running Benchmark...' : 'Run Benchmark Evaluation'}
            </button>

            <button
              type="button"
              onClick={handleRunScenarios}
              disabled={runningScen}
              className="px-3.5 py-2 rounded-lg bg-[#0B0F17] border border-[#1F2937] hover:border-slate-600 text-xs text-slate-200 inline-flex items-center gap-1.5"
            >
              <Sliders className="h-3.5 w-3.5 text-amber-400" />
              {runningScen ? 'Running 9 Scenarios...' : 'Run 9 Controlled Scenarios'}
            </button>

            <button
              type="button"
              onClick={handleRunAblations}
              disabled={runningAbl}
              className="px-3.5 py-2 rounded-lg bg-emerald-600/20 border border-emerald-500/40 hover:bg-emerald-600/30 text-xs text-emerald-300 font-medium inline-flex items-center gap-1.5"
            >
              <FlaskConical className="h-3.5 w-3.5" />
              {runningAbl ? 'Running Ablations...' : 'Run Ablation Studies'}
            </button>
          </div>
        </div>
      </Card>

      {/* B. Configuration Comparison */}
      {activeExp ? (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <Card title="Architecture Comparison (%)" subtitle={`Experiment: ${activeExp.experiment_name}`}>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparisonChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                  <XAxis dataKey="config" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} unit="%" domain={[0, 100]} />
                  <Tooltip contentStyle={{ backgroundColor: '#0B0F17', borderColor: '#1F2937', fontSize: 12 }} />
                  <Legend />
                  <Bar dataKey="NumericalAcc" name="Numerical Acc" fill="#38BDF8" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="PathRecall" name="Graph Path Recall" fill="#10B981" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="Citations" name="Citation Cov" fill="#F59E0B" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="Overall" name="Overall Score" fill="#A855F7" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card title="Measured Aggregate Metrics" subtitle="Unavailable external LLM token/cost figures remain N/A">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-[#1F2937]">
                  <tr>
                    <th className="py-2 pr-2 font-medium">Config</th>
                    <th className="py-2 pr-2 font-medium">Num Acc</th>
                    <th className="py-2 pr-2 font-medium">Path Rec</th>
                    <th className="py-2 pr-2 font-medium">Citations</th>
                    <th className="py-2 pr-2 font-medium">Contradict</th>
                    <th className="py-2 pr-2 font-medium">Latency</th>
                    <th className="py-2 font-medium">Overall</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1F2937]">
                  {Object.values(activeExp.aggregate_metrics).map((m) => (
                    <tr key={m.config_id}>
                      <td className="py-2 pr-2 font-mono text-white text-[11px]">{m.config_id}</td>
                      <td className="py-2 pr-2 font-mono text-sky-300">
                        {m.numerical_accuracy !== null && m.numerical_accuracy !== undefined
                          ? `${(m.numerical_accuracy * 100).toFixed(1)}%`
                          : 'N/A'}
                      </td>
                      <td className="py-2 pr-2 font-mono text-emerald-300">
                        {m.graph_path_recall !== null && m.graph_path_recall !== undefined
                          ? `${(m.graph_path_recall * 100).toFixed(1)}%`
                          : 'N/A'}
                      </td>
                      <td className="py-2 pr-2 font-mono text-amber-300">
                        {m.citation_coverage !== null && m.citation_coverage !== undefined
                          ? `${(m.citation_coverage * 100).toFixed(1)}%`
                          : 'N/A'}
                      </td>
                      <td className="py-2 pr-2 font-mono text-purple-300">
                        {m.contradiction_detection_rate !== null && m.contradiction_detection_rate !== undefined
                          ? `${(m.contradiction_detection_rate * 100).toFixed(1)}%`
                          : 'N/A'}
                      </td>
                      <td className="py-2 pr-2 font-mono text-slate-300">{m.avg_latency_ms.toFixed(1)}ms</td>
                      <td className="py-2 font-mono font-bold text-white">
                        {m.overall_score !== null && m.overall_score !== undefined
                          ? `${(m.overall_score * 100).toFixed(1)}%`
                          : 'N/A'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      ) : (
        <EmptyState
          title="No Benchmark Experiment Selected"
          description="Click 'Run Benchmark Evaluation' above to measure Config A, B, C, and D across the controlled dataset."
        />
      )}

      {/* E. Ablation Studies */}
      {ablations.length > 0 && (
        <Card title="Controlled Ablation Studies" subtitle="Measured component contributions with all other flags held constant">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1F2937]">
                <tr>
                  <th className="py-2 pr-3 font-medium">Ablation Comparison</th>
                  <th className="py-2 pr-3 font-medium">Δ Overall</th>
                  <th className="py-2 pr-3 font-medium">Δ Citations</th>
                  <th className="py-2 pr-3 font-medium">Δ Path Recall</th>
                  <th className="py-2 pr-3 font-medium">Δ Latency</th>
                  <th className="py-2 font-medium">Measured Conclusion</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937]">
                {ablations.map((ab) => (
                  <tr key={ab.ablation_id}>
                    <td className="py-2.5 pr-3 font-semibold text-white">{ab.name}</td>
                    <td className="py-2.5 pr-3 font-mono text-sky-300">
                      {ab.delta_overall_score !== null && ab.delta_overall_score !== undefined
                        ? `${ab.delta_overall_score >= 0 ? '+' : ''}${(ab.delta_overall_score * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-amber-300">
                      {ab.delta_citation_coverage !== null && ab.delta_citation_coverage !== undefined
                        ? `${ab.delta_citation_coverage >= 0 ? '+' : ''}${(ab.delta_citation_coverage * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-emerald-300">
                      {ab.delta_graph_path_recall !== null && ab.delta_graph_path_recall !== undefined
                        ? `${ab.delta_graph_path_recall >= 0 ? '+' : ''}${(ab.delta_graph_path_recall * 100).toFixed(1)}%`
                        : 'N/A'}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{ab.delta_latency_ms.toFixed(1)}ms</td>
                    <td className="py-2.5 text-slate-300">{ab.measured_conclusion}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* D. Controlled Scenario Benchmarks */}
      {scenarios.length > 0 && (
        <Card title="9 Controlled Scenario Stress Benchmarks" subtitle="Expected deterministic baseline vs. multi-config outputs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1F2937]">
                <tr>
                  <th className="py-2 pr-3 font-medium">Scenario</th>
                  <th className="py-2 pr-3 font-medium">Expected Downtime</th>
                  <th className="py-2 pr-3 font-medium">Expected Rev Loss</th>
                  <th className="py-2 pr-3 font-medium">Config A Score</th>
                  <th className="py-2 font-medium">Config D Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937]">
                {scenarios.map((sc) => (
                  <tr key={sc.scenario_key}>
                    <td className="py-2 pr-3 font-semibold text-white">{sc.scenario_name}</td>
                    <td className="py-2 pr-3 font-mono text-slate-300">
                      {sc.expected_outcomes.net_downtime_days}d
                    </td>
                    <td className="py-2 pr-3 font-mono text-rose-300">
                      {formatCurrency(sc.expected_outcomes.revenue_loss_usd, true)}
                    </td>
                    <td className="py-2 pr-3 font-mono text-sky-300">
                      {sc.config_results['CONFIG_A_DETERMINISTIC']?.numerical_accuracy ?? 'N/A'}
                    </td>
                    <td className="py-2 font-mono text-emerald-300">
                      {sc.config_results['CONFIG_D_GRAPH_MULTI_AGENT_RAG']?.numerical_accuracy ?? 'N/A'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* F & G. Experiment History + Case-Level Inspection */}
      {activeExp && activeExp.case_results.length > 0 && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          <Card className="xl:col-span-2" title="Case-Level Breakdown" subtitle="Click any case row to inspect ground truth, citations, and paths">
            <div className="overflow-x-auto max-h-96 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-[#1F2937] sticky top-0 bg-[#111827]">
                  <tr>
                    <th className="py-2 pr-2 font-medium">Case</th>
                    <th className="py-2 pr-2 font-medium">Domain</th>
                    <th className="py-2 pr-2 font-medium">Config</th>
                    <th className="py-2 pr-2 font-medium">Status</th>
                    <th className="py-2 font-medium">Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1F2937]">
                  {activeExp.case_results.map((cr, idx) => (
                    <tr
                      key={`${cr.case_id}-${cr.config_id}-${idx}`}
                      onClick={() => setSelectedCase(cr)}
                      className={`cursor-pointer ${
                        selectedCase === cr ? 'bg-blue-600/15' : 'hover:bg-[#0B0F17]/70'
                      }`}
                    >
                      <td className="py-2 pr-2 font-mono text-white">{cr.case_id}</td>
                      <td className="py-2 pr-2 text-slate-300">{cr.domain}</td>
                      <td className="py-2 pr-2 font-mono text-[11px] text-slate-400">{cr.config_id}</td>
                      <td className="py-2 pr-2">
                        <StatusBadge status={cr.status} />
                      </td>
                      <td className="py-2 font-mono text-sky-300">
                        {cr.overall_case_score !== null && cr.overall_case_score !== undefined
                          ? `${(cr.overall_case_score * 100).toFixed(0)}%`
                          : 'N/A'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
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
                    <div className="text-slate-400 font-medium">Question</div>
                    <p className="text-slate-200 mt-0.5">{matchedCaseSpec.question}</p>
                  </div>
                )}
                <div>
                  <div className="text-slate-400 font-medium">Ground Truth vs Predicted Numbers</div>
                  <pre className="p-2 rounded bg-[#0B0F17] border border-[#1F2937] text-[11px] text-slate-300 overflow-x-auto mt-1">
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
                    <div className="text-slate-400 font-medium">Predicted Risk Path</div>
                    <div className="font-mono text-[11px] text-emerald-300 mt-0.5">
                      {selectedCase.output.predicted_risk_paths.join(' → ')}
                    </div>
                  </div>
                )}
                {selectedCase.output.disclosed_missing_inputs.length > 0 && (
                  <div className="text-amber-300">
                    Missing Disclosed: {selectedCase.output.disclosed_missing_inputs.join(', ')}
                  </div>
                )}
                {selectedCase.output.error_message && (
                  <div className="text-rose-300">Error: {selectedCase.output.error_message}</div>
                )}
              </div>
            ) : (
              <EmptyState title="No Case Selected" description="Click any row to inspect case-level details." />
            )}
          </Card>
        </div>
      )}

      {/* Experiment History */}
      {experiments.length > 0 && (
        <Card
          title="Persistent Experiment History"
          subtitle="Click any historical experiment to inspect or repeat"
          action={
            <button
              type="button"
              onClick={loadInitial}
              className="text-xs text-sky-400 inline-flex items-center gap-1"
            >
              <RefreshCw className="h-3 w-3" /> Refresh
            </button>
          }
        >
          <div className="space-y-2">
            {experiments.slice(0, 8).map((exp) => (
              <div
                key={exp.experiment_id}
                className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937] flex flex-wrap items-center justify-between gap-2 text-xs"
              >
                <button
                  type="button"
                  onClick={() => handleSelectExperiment(exp.experiment_id)}
                  className="text-left hover:text-sky-400 font-semibold text-white"
                >
                  {exp.experiment_name} <span className="font-mono text-slate-500 text-[11px]">({exp.experiment_id.slice(0, 8)})</span>
                </button>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-slate-400">{exp.runtime_ms.toFixed(0)}ms</span>
                  <StatusBadge status={exp.status} />
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
