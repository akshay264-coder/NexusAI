import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Download, FileText, Search, ArrowUpDown, ShieldCheck, Square, Printer } from 'lucide-react';
import { api } from '../services/api';
import {
  Investigation,
  InvestigationResults,
  LLMConfigSnapshot,
  SnapshotCompareResponse,
} from '../types';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  LoadingState,
  ResponsiveTable,
  StatusBadge,
  formatCurrency,
  useToast,
} from '../components/common/UI';

interface ReportsPageProps {
  reportContext?: {
    snapshotAId?: string;
    snapshotBId?: string;
    title?: string;
  } | null;
  llmConfig?: LLMConfigSnapshot | null;
  onExportCompleted?: () => void;
}

function fmtMetric(val: number | null, unit: string): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—';
  if (unit === 'USD') return formatCurrency(val, true);
  if (unit === '%') return `${val.toFixed(1)}%`;
  if (unit === 'x') return `${val.toFixed(2)}x`;
  if (unit === 'days') return `${val.toFixed(1)}d`;
  return val.toFixed(2);
}

export const ReportsPage: React.FC<ReportsPageProps> = ({
  reportContext = null,
  llmConfig = null,
  onExportCompleted,
}) => {
  const { pushToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [selected, setSelected] = useState<InvestigationResults | null>(null);
  const [search, setSearch] = useState('');
  const [sortDesc, setSortDesc] = useState(true);

  // Module 3: Preloaded Snapshot Comparison + Narrative Streaming + Export
  const [comparison, setComparison] = useState<SnapshotCompareResponse | null>(null);
  const [briefTitle, setBriefTitle] = useState(reportContext?.title || 'NexusAI Executive Risk Brief');
  const [briefText, setBriefText] = useState('');
  const [briefStatus, setBriefStatus] = useState<'idle' | 'streaming' | 'stopped' | 'done' | 'error'>('idle');
  const [briefRunId, setBriefRunId] = useState<string | null>(null);
  const [exporting, setExporting] = useState<'pdf' | 'md' | 'csv' | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.fetchInvestigations();
      setInvestigations(list);
      const completed = list.find((i) => i.status === 'COMPLETED') || list[0];
      if (completed) {
        const res = await api.fetchInvestigationResults(completed.id);
        setSelected(res);
      }
      if (reportContext?.snapshotAId && reportContext?.snapshotBId && typeof api.compareScenarioSnapshots === 'function') {
        const cmp = await api.compareScenarioSnapshots(reportContext.snapshotAId, reportContext.snapshotBId);
        setComparison(cmp);
        setBriefTitle(reportContext.title || `${cmp.snapshot_a.name} vs ${cmp.snapshot_b.name}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load intelligence reports.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    return () => {
      abortRef.current?.abort();
    };
  }, [reportContext?.snapshotAId, reportContext?.snapshotBId]);

  const filtered = useMemo(() => {
    return investigations
      .filter(
        (i) =>
          i.title.toLowerCase().includes(search.toLowerCase()) ||
          i.target_entity.toLowerCase().includes(search.toLowerCase())
      )
      .sort((a, b) => {
        const ta = new Date(a.created_at).getTime();
        const tb = new Date(b.created_at).getTime();
        return sortDesc ? tb - ta : ta - tb;
      });
  }, [investigations, search, sortDesc]);

  const handleSelect = async (id: string) => {
    try {
      const res = await api.fetchInvestigationResults(id);
      setSelected(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load report.');
    }
  };

  const handleStreamBrief = async () => {
    if (briefStatus === 'streaming') return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setBriefText('');
    setBriefRunId(null);
    setBriefStatus('streaming');

    const promptLines = comparison
      ? `Write a concise executive risk brief comparing "${comparison.snapshot_a.name}" vs "${comparison.snapshot_b.name}". Key deltas: ` +
        comparison.rows
          .map((r) => `${r.label}: ${fmtMetric(r.value_a, r.unit)} -> ${fmtMetric(r.value_b, r.unit)}`)
          .join('; ')
      : `Write a concise executive risk intelligence brief titled "${briefTitle}".`;

    try {
      await api.streamLLM(
        { prompt: promptLines, include_enterprise_context: true },
        {
          onMeta: (m) => {
            if (m.run_id) setBriefRunId(m.run_id);
          },
          onToken: (tok) => setBriefText((prev) => prev + tok),
          onError: () => setBriefStatus('error'),
          onDone: (d) => {
            if (d.run_id) setBriefRunId(d.run_id);
            setBriefStatus(d.error ? 'error' : 'done');
          },
        },
        controller.signal
      );
      if (!controller.signal.aborted) {
        setBriefStatus((prev) => (prev === 'streaming' ? 'done' : prev));
      }
    } catch {
      setBriefStatus(controller.signal.aborted ? 'stopped' : 'error');
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
    }
  };

  const handleStopBrief = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setBriefStatus('stopped');
  };

  const handleExport = async (format: 'pdf' | 'md' | 'csv') => {
    setExporting(format);
    setError(null);
    try {
      const { blob, filename } = await api.exportReport({
        format,
        title: briefTitle || 'NexusAI Executive Risk Brief',
        snapshot_a_id: comparison?.snapshot_a.id || reportContext?.snapshotAId || null,
        snapshot_b_id: comparison?.snapshot_b.id || reportContext?.snapshotBId || null,
        narrative_text: briefText || selected?.final_report?.executive_summary || '',
        run_id: briefRunId,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      onExportCompleted?.();
      pushToast(`Exported ${filename}`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to export ${format.toUpperCase()} report.`);
    } finally {
      setExporting(null);
    }
  };

  const handleExportJson = () => {
    if (!selected?.final_report) return;
    const blob = new Blob([JSON.stringify(selected.final_report, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${selected.final_report.report_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
    onExportCompleted?.();
    pushToast(`Exported ${selected.final_report.report_id}.json`, 'success');
  };

  if (loading) return <LoadingState message="Loading executive reports..." />;
  if (error && !selected && !comparison) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-5 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Module 3: Executive Brief Builder, Streaming & PDF/MD/CSV Export */}
      <Card
        title="Executive Risk Brief & Export"
        subtitle={`Stream a narrative brief (${llmConfig ? llmConfig.mode : 'demo'} mode) and export as PDF, Markdown, or formula-safe CSV`}
        action={
          <div className="flex flex-wrap items-center gap-1.5 print-hide">
            <Button variant="secondary" size="sm" loading={exporting === 'pdf'} onClick={() => handleExport('pdf')}>
              <Download className="h-3.5 w-3.5" strokeWidth={1.75} /> Export PDF
            </Button>
            <Button variant="secondary" size="sm" loading={exporting === 'md'} onClick={() => handleExport('md')}>
              <Download className="h-3.5 w-3.5" strokeWidth={1.75} /> Export Markdown
            </Button>
            <Button variant="secondary" size="sm" loading={exporting === 'csv'} onClick={() => handleExport('csv')}>
              <Download className="h-3.5 w-3.5" strokeWidth={1.75} /> Export CSV
            </Button>
            <Button variant="ghost" size="sm" onClick={() => window.print()}>
              <Printer className="h-3.5 w-3.5" strokeWidth={1.75} /> Print
            </Button>
          </div>
        }
      >
        <div className="space-y-4 text-xs">
          <div className="flex flex-wrap items-center gap-2 print-hide">
            <Input
              value={briefTitle}
              onChange={(e) => setBriefTitle(e.target.value)}
              aria-label="Report title"
              className="flex-1 min-w-[220px]"
              placeholder="Report title..."
            />
            {briefStatus === 'streaming' ? (
              <Button variant="danger" size="sm" onClick={handleStopBrief}>
                <Square className="h-3 w-3 fill-current" /> Stop
              </Button>
            ) : (
              <Button size="sm" onClick={handleStreamBrief}>
                <FileText className="h-3.5 w-3.5" strokeWidth={1.75} /> Stream Narrative Brief
              </Button>
            )}
          </div>

          {comparison && (
            <div className="space-y-2">
              <div className="font-medium text-nexus-text">
                Preloaded Snapshot Comparison: {comparison.snapshot_a.name} vs. {comparison.snapshot_b.name}
              </div>
              <ResponsiveTable caption="Preloaded snapshot comparison">
                <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                  <tr>
                    <th className="py-2 px-3 font-medium">Metric</th>
                    <th className="py-2 px-3 font-medium text-right">{comparison.snapshot_a.name}</th>
                    <th className="py-2 px-3 font-medium text-right">{comparison.snapshot_b.name}</th>
                    <th className="py-2 px-3 font-medium text-right">Abs Delta</th>
                    <th className="py-2 px-3 font-medium text-right">Pct Delta</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border">
                  {comparison.rows.map((r) => (
                    <tr key={r.key}>
                      <td className="py-2 px-3 font-medium text-nexus-text">{r.label}</td>
                      <td className="py-2 px-3 font-mono tabular-nums text-right text-nexus-muted">
                        {fmtMetric(r.value_a, r.unit)}
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums text-right text-nexus-text">
                        {fmtMetric(r.value_b, r.unit)}
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums text-right text-nexus-text">
                        {fmtMetric(r.abs_delta, r.unit)}
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums text-right text-nexus-muted">
                        {fmtMetric(r.pct_delta, '%')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </ResponsiveTable>
            </div>
          )}

          {(briefText || briefStatus === 'streaming') && (
            <div className="rounded-md border border-nexus-border bg-nexus-elevated/50 p-4 text-[13px] text-nexus-text whitespace-pre-wrap leading-relaxed">
              {briefText}
              {briefStatus === 'streaming' && (
                <span aria-hidden="true" className="inline-block w-[2px] h-3.5 ml-0.5 align-middle bg-nexus-text animate-pulse" />
              )}
            </div>
          )}
        </div>
      </Card>

      {/* Existing Investigation Reports Library */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <Card
          className="print-hide"
          title="Intelligence Report Library"
          subtitle="Verified investigation reports & structured JSON exports"
          action={
            <Button variant="secondary" size="sm" onClick={() => setSortDesc((s) => !s)}>
              <ArrowUpDown className="h-3 w-3" strokeWidth={1.75} />
              {sortDesc ? 'Newest' : 'Oldest'}
            </Button>
          }
        >
          <div className="mb-3 relative">
            <Search className="h-3.5 w-3.5 text-nexus-muted absolute left-2.5 top-2.5" strokeWidth={1.75} aria-hidden="true" />
            <Input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter reports..."
              aria-label="Filter intelligence reports"
              className="pl-8 py-1.5"
            />
          </div>

          {filtered.length === 0 ? (
            <EmptyState title="No Matching Reports" description="Run an investigation to generate an executive report." />
          ) : (
            <div className="divide-y divide-nexus-border -mx-5 -my-2 max-h-[540px] overflow-y-auto">
              {filtered.map((inv) => {
                const isSelected = selected?.investigation_id === inv.id;
                return (
                  <button
                    key={inv.id}
                    type="button"
                    onClick={() => handleSelect(inv.id)}
                    className={`w-full text-left px-4 py-3 transition-colors duration-150 ${
                      isSelected ? 'bg-nexus-elevated' : 'hover:bg-nexus-elevated/60'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className={`text-xs truncate ${isSelected ? 'font-semibold text-nexus-text' : 'font-medium text-nexus-text'}`}>
                        {inv.title}
                      </span>
                      <StatusBadge status={inv.status} hideIcon />
                    </div>
                    <div className="text-[11px] text-nexus-muted mt-1 flex justify-between gap-2">
                      <span className="truncate">{inv.target_entity}</span>
                      <span className="font-mono tabular-nums">{new Date(inv.created_at).toLocaleDateString()}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        <div className="xl:col-span-2 min-w-0">
          {selected?.final_report ? (
            <Card
              title={`Executive Report: ${selected.final_report.report_id}`}
              subtitle={`Generated ${new Date(selected.final_report.generated_at).toLocaleString()} · Verification: ${selected.final_report.verification_status}`}
              action={
                <Button size="sm" variant="secondary" className="print-hide" onClick={handleExportJson}>
                  <Download className="h-3.5 w-3.5" strokeWidth={1.75} />
                  Export JSON Report
                </Button>
              }
            >
              <div className="space-y-5 text-xs">
                <div>
                  <h4 className="font-medium text-nexus-text mb-1.5 flex items-center gap-1.5">
                    <FileText className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} />
                    Executive Summary
                  </h4>
                  <p className="text-nexus-text leading-relaxed">{selected.final_report.executive_summary}</p>
                </div>

                {selected.final_report.epistemic_breakdown && (
                  <div className="pt-4 border-t border-nexus-border space-y-1.5">
                    <div className="font-medium text-nexus-text">Assumptions &amp; Missing Inputs</div>
                    <div className="text-nexus-muted leading-relaxed">
                      Assumptions:{' '}
                      {selected.final_report.epistemic_breakdown.assumptions.join(' ') || 'Standard deterministic baseline'}
                    </div>
                    {selected.final_report.epistemic_breakdown.missing_inputs.length > 0 && (
                      <div className="text-[var(--status-warning)]">
                        Missing Inputs: {selected.final_report.epistemic_breakdown.missing_inputs.join(', ')}
                      </div>
                    )}
                  </div>
                )}

                <div className="pt-4 border-t border-nexus-border">
                  <h4 className="font-medium text-nexus-text mb-2 flex items-center gap-1.5">
                    <ShieldCheck className="h-3.5 w-3.5 text-[var(--status-positive)]" strokeWidth={1.75} />
                    Prioritized Recommendations ({selected.final_report.recommendations.length})
                  </h4>
                  <div className="divide-y divide-nexus-border">
                    {selected.final_report.recommendations.map((rec) => (
                      <div key={rec.id} className="py-3">
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="font-medium text-nexus-text">{rec.action_title}</span>
                          <div className="flex items-center gap-2 shrink-0">
                            {rec.estimated_cost_usd !== undefined && (
                              <span className="font-mono text-nexus-muted tabular-nums">
                                {formatCurrency(rec.estimated_cost_usd, true)}
                              </span>
                            )}
                            <StatusBadge status={rec.priority} hideIcon />
                          </div>
                        </div>
                        <p className="text-nexus-muted leading-relaxed">{rec.action_details}</p>
                      </div>
                    ))}
                  </div>
                </div>

                {selected.evidence_references?.length > 0 && (
                  <div className="pt-4 border-t border-nexus-border">
                    <h4 className="font-medium text-nexus-text mb-2">
                      Verified Evidence References ({selected.evidence_references.length})
                    </h4>
                    <div className="divide-y divide-nexus-border max-h-48 overflow-y-auto">
                      {selected.evidence_references.map((ev, i) => (
                        <div key={`${ev.id}-${i}`} className="py-2.5">
                          <div className="flex justify-between font-mono text-[11px] text-nexus-muted">
                            <span className="text-nexus-text">{ev.source_name}</span>
                            <span className="tabular-nums">{Math.round(ev.confidence_score * 100)}%</span>
                          </div>
                          <p className="text-nexus-muted mt-1">{ev.extracted_text}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </Card>
          ) : (
            <EmptyState
              title="Report Not Yet Synthesized"
              description="Select a completed investigation to inspect its executive summary and structured JSON export."
            />
          )}
        </div>
      </div>
    </div>
  );
};
