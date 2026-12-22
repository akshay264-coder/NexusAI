import React, { useEffect, useMemo, useState } from 'react';
import { Download, FileText, Search, ArrowUpDown, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import { Investigation, InvestigationResults } from '../types';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  LoadingState,
  StatusBadge,
  formatCurrency,
  useToast,
} from '../components/common/UI';

export const ReportsPage: React.FC = () => {
  const { pushToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [selected, setSelected] = useState<InvestigationResults | null>(null);
  const [search, setSearch] = useState('');
  const [sortDesc, setSortDesc] = useState(true);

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
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load intelligence reports.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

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

  const handleExportJson = () => {
    if (!selected?.final_report) return;
    const blob = new Blob([JSON.stringify(selected.final_report, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${selected.final_report.report_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
    pushToast(`Exported ${selected.final_report.report_id}.json`, 'success');
  };

  if (loading) return <LoadingState message="Loading executive reports..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 max-w-7xl mx-auto">
      <Card
        title="Intelligence Report Library"
        subtitle="Verified investigation reports & structured JSON exports"
        action={
          <Button variant="secondary" size="sm" onClick={() => setSortDesc((s) => !s)}>
            <ArrowUpDown className="h-3 w-3" />
            {sortDesc ? 'Newest' : 'Oldest'}
          </Button>
        }
      >
        <div className="mb-3 relative">
          <Search className="h-3.5 w-3.5 text-nexus-muted absolute left-2.5 top-2.5" aria-hidden="true" />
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
            subtitle={`Generated ${new Date(selected.final_report.generated_at).toLocaleString()} • Verification: ${selected.final_report.verification_status}`}
            action={
              <Button size="sm" onClick={handleExportJson}>
                <Download className="h-3.5 w-3.5" />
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
                <p className="text-nexus-text leading-relaxed">
                  {selected.final_report.executive_summary}
                </p>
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
  );
};
