import React, { useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { api } from '../services/api';
import { Investigation, InvestigationResults } from '../types';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/common/UI';

export const ReportsPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [selected, setSelected] = useState<InvestigationResults | null>(null);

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
  };

  if (loading) return <LoadingState message="Loading executive reports..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 max-w-7xl mx-auto">
      <Card title="Available Reports" subtitle="Completed multi-agent investigations">
        {investigations.length === 0 ? (
          <EmptyState title="No Reports Available" description="Run an investigation to generate an executive report." />
        ) : (
          <div className="space-y-2">
            {investigations.map((inv) => (
              <button
                key={inv.id}
                type="button"
                onClick={() => handleSelect(inv.id)}
                className={`w-full text-left p-3 rounded-lg border transition ${
                  selected?.investigation_id === inv.id
                    ? 'bg-blue-600/15 border-blue-500/40'
                    : 'bg-[#0B0F17] border-[#1F2937] hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-white truncate">{inv.title}</span>
                  <StatusBadge status={inv.status} />
                </div>
                <div className="text-[11px] text-slate-400 mt-1">{inv.target_entity}</div>
              </button>
            ))}
          </div>
        )}
      </Card>

      <div className="xl:col-span-2">
        {selected?.final_report ? (
          <Card
            title={`Executive Report: ${selected.final_report.report_id}`}
            subtitle={`Generated ${new Date(selected.final_report.generated_at).toLocaleString()} • Verification: ${selected.final_report.verification_status}`}
            action={
              <button
                type="button"
                onClick={handleExportJson}
                className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium inline-flex items-center gap-1.5"
              >
                <Download className="h-3.5 w-3.5" />
                Export JSON Report
              </button>
            }
          >
            <div className="space-y-5 text-xs">
              <div>
                <h4 className="font-semibold text-white mb-1 flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5 text-sky-400" />
                  Executive Summary
                </h4>
                <p className="text-slate-300 leading-relaxed">{selected.final_report.executive_summary}</p>
              </div>

              {selected.final_report.epistemic_breakdown && (
                <div className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937] space-y-2">
                  <div className="font-semibold text-white">Assumptions &amp; Limitations</div>
                  <div className="text-slate-400">
                    Assumptions: {selected.final_report.epistemic_breakdown.assumptions.join(' ') || 'Standard deterministic baseline'}
                  </div>
                  {selected.final_report.epistemic_breakdown.missing_inputs.length > 0 && (
                    <div className="text-amber-300">
                      Missing Inputs: {selected.final_report.epistemic_breakdown.missing_inputs.join(', ')}
                    </div>
                  )}
                </div>
              )}

              <div>
                <h4 className="font-semibold text-white mb-2">Prioritized Recommendations</h4>
                <div className="space-y-2">
                  {selected.final_report.recommendations.map((rec) => (
                    <div key={rec.id} className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937]">
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-semibold text-white">{rec.action_title}</span>
                        <StatusBadge status={rec.priority} />
                      </div>
                      <p className="text-slate-400">{rec.action_details}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </Card>
        ) : (
          <EmptyState
            title="Report Not Yet Synthesized"
            description="Select a completed investigation to view its full executive report."
          />
        )}
      </div>
    </div>
  );
};
