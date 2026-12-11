import React, { useEffect, useRef, useState } from 'react';
import { Play, Bot, CheckCircle2, Clock, AlertTriangle, RefreshCw } from 'lucide-react';
import { API_BASE, api } from '../services/api';
import { Investigation, InvestigationResults, SseAgentEvent } from '../types';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
  formatCurrency,
} from '../components/common/UI';

const AGENT_PIPELINE = [
  { key: 'supervisor_agent', label: 'Supervisor' },
  { key: 'financial_agent', label: 'Financial Agent' },
  { key: 'supplier_agent', label: 'Supplier Agent' },
  { key: 'operational_agent', label: 'Operational Agent' },
  { key: 'scenario_agent', label: 'Scenario Agent' },
  { key: 'critic_agent', label: 'Critic Agent' },
  { key: 'report_agent', label: 'Report Agent' },
];

export const InvestigationsPage: React.FC = () => {
  const [question, setQuestion] = useState(
    'What happens to our financial position if our main semiconductor supplier stops deliveries for 30 days?'
  );
  const [supplierId, setSupplierId] = useState('SUP-001');
  const [durationDays, setDurationDays] = useState(30);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [events, setEvents] = useState<SseAgentEvent[]>([]);
  const [results, setResults] = useState<InvestigationResults | null>(null);
  const [running, setRunning] = useState(false);
  const [streamState, setStreamState] = useState<'idle' | 'streaming' | 'interrupted' | 'completed'>('idle');
  const [error, setError] = useState<string | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const esRef = useRef<EventSource | null>(null);

  const loadList = async () => {
    setLoadingList(true);
    try {
      const list = await api.fetchInvestigations();
      setInvestigations(list);
      if (list.length > 0 && !selectedId) {
        selectInvestigation(list[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load investigations.');
    } finally {
      setLoadingList(false);
    }
  };

  const selectInvestigation = async (id: string) => {
    setSelectedId(id);
    setError(null);
    try {
      const [res, agentLogs] = await Promise.all([
        api.fetchInvestigationResults(id),
        api.fetchInvestigationAgents(id),
      ]);
      setResults(res);
      const mappedEvents: SseAgentEvent[] = (agentLogs.tasks || []).map((t) => ({
        agent: String(t.agent_name || ''),
        action: String(t.action || ''),
        status: String(t.status || ''),
        output: t.output_summary ? String(t.output_summary) : null,
        confidence: typeof t.confidence_score === 'number' ? t.confidence_score : undefined,
        timestamp: t.start_time ? String(t.start_time) : undefined,
      }));
      setEvents(mappedEvents);
      setStreamState(res.status === 'COMPLETED' ? 'completed' : 'idle');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load investigation details.');
    }
  };

  useEffect(() => {
    loadList();
    return () => {
      esRef.current?.close();
    };
  }, []);

  const connectStream = (id: string) => {
    esRef.current?.close();
    if (typeof EventSource === 'undefined') {
      return;
    }
    setStreamState('streaming');
    const es = new EventSource(`${API_BASE}/investigations/${encodeURIComponent(id)}/stream`, {
      withCredentials: true,
    });
    esRef.current = es;

    es.onmessage = async (msg) => {
      try {
        const parsed: SseAgentEvent = JSON.parse(msg.data);
        if (parsed.event === 'FINISHED') {
          es.close();
          setStreamState('completed');
          setRunning(false);
          const finalRes = await api.fetchInvestigationResults(id);
          setResults(finalRes);
          loadList();
        } else if (parsed.agent) {
          setEvents((prev) => {
            const exists = prev.some(
              (e) => e.agent === parsed.agent && e.action === parsed.action && e.status === parsed.status
            );
            return exists ? prev : [...prev, parsed];
          });
        }
      } catch {
        // ignore malformed chunk
      }
    };

    es.onerror = async () => {
      es.close();
      setStreamState('interrupted');
      setRunning(false);
      // Fallback: fetch latest results directly
      try {
        const res = await api.fetchInvestigationResults(id);
        setResults(res);
        if (res.status === 'COMPLETED') {
          setStreamState('completed');
        }
      } catch {
        // leave interrupted state visible
      }
    };
  };

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setError(null);
    setRunning(true);
    setEvents([]);
    setResults(null);

    try {
      const created = await api.createInvestigation({
        title: question.slice(0, 80),
        description: question,
        target_entity: 'Apex Global Technologies',
        scenario_parameters: {
          scenario_name: `Investigation: ${supplierId} (${durationDays}d)`,
          affected_supplier_id: supplierId,
          disruption_duration_days: durationDays,
        },
      });
      setSelectedId(created.id);
      await api.runInvestigation(created.id, true);
      connectStream(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start investigation.');
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Launch Form */}
      <Card
        title="Launch Multi-Agent Risk Investigation"
        subtitle="Coordinate Supervisor, Financial, Supplier, Operational, Scenario, Critic, and Report agents."
      >
        <form onSubmit={handleLaunch} className="space-y-4">
          <div>
            <label htmlFor="inv-question" className="block text-xs font-medium text-slate-300 mb-1.5">
              Business Risk Question
            </label>
            <textarea
              id="inv-question"
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] p-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-sky-500"
              placeholder="Ask a cross-domain financial & supply chain question..."
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
            <div>
              <label htmlFor="inv-supplier" className="block text-xs font-medium text-slate-300 mb-1.5">
                Primary Supplier Scope
              </label>
              <select
                id="inv-supplier"
                value={supplierId}
                onChange={(e) => setSupplierId(e.target.value)}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              >
                <option value="SUP-001">SUP-001 — Pacific Silicon Foundry (Taiwan)</option>
                <option value="SUP-002">SUP-002 — Kyoto Precision Optics (Japan)</option>
                <option value="SUP-003">SUP-003 — Shenzhen High-Density PCB (China)</option>
                <option value="SUP-004">SUP-004 — Rheinland Advanced Polymers (Germany)</option>
                <option value="SUP-005">SUP-005 — Dongguan Lithium Cell (China)</option>
              </select>
            </div>

            <div>
              <label htmlFor="inv-duration" className="block text-xs font-medium text-slate-300 mb-1.5">
                Disruption Duration (Days)
              </label>
              <input
                id="inv-duration"
                type="number"
                min={1}
                max={365}
                value={durationDays}
                onChange={(e) => setDurationDays(Number(e.target.value) || 30)}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
              />
            </div>

            <button
              type="submit"
              disabled={running}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold inline-flex items-center justify-center gap-2 transition"
            >
              <Play className="h-3.5 w-3.5" />
              {running ? 'Running Multi-Agent Workflow...' : 'Start Investigation'}
            </button>
          </div>
        </form>
      </Card>

      {/* Main Split: History + Timeline/Findings */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Left: Saved Investigations */}
        <Card title="Investigations History" subtitle="Select any investigation to inspect findings">
          {loadingList ? (
            <LoadingState message="Loading investigations..." />
          ) : investigations.length === 0 ? (
            <EmptyState title="No Investigations" description="Start a new investigation above." />
          ) : (
            <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
              {investigations.map((inv) => (
                <button
                  key={inv.id}
                  type="button"
                  onClick={() => selectInvestigation(inv.id)}
                  className={`w-full text-left p-3 rounded-lg border transition ${
                    selectedId === inv.id
                      ? 'bg-blue-600/15 border-blue-500/40'
                      : 'bg-[#0B0F17] border-[#1F2937] hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-white truncate">{inv.title}</span>
                    <StatusBadge status={inv.status} />
                  </div>
                  <div className="text-[11px] text-slate-400 mt-1 flex justify-between">
                    <span>{inv.target_entity}</span>
                    <span className="font-mono">{new Date(inv.created_at).toLocaleDateString()}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </Card>

        {/* Right: Agent Timeline & Findings */}
        <div className="xl:col-span-2 space-y-6">
          <Card
            title="Agent Execution Timeline"
            subtitle={
              streamState === 'streaming'
                ? 'Receiving real-time SSE agent events...'
                : streamState === 'interrupted'
                ? 'Stream interrupted — displaying latest persisted state.'
                : 'Coordinated LangGraph execution sequence'
            }
            action={
              selectedId && (
                <button
                  type="button"
                  onClick={() => selectInvestigation(selectedId)}
                  className="text-xs text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
                >
                  <RefreshCw className="h-3 w-3" /> Refresh
                </button>
              )
            }
          >
            {streamState === 'interrupted' && (
              <div className="mb-3 p-2.5 rounded-lg bg-amber-950/30 border border-amber-500/30 text-xs text-amber-200 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                SSE connection closed early. Showing persisted findings; click Refresh to poll latest status.
              </div>
            )}

            <div className="space-y-2.5">
              {AGENT_PIPELINE.map((stage) => {
                const evt = [...events].reverse().find((e) => e.agent === stage.key);
                const isDone = evt?.status === 'COMPLETED';
                return (
                  <div
                    key={stage.key}
                    className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937] flex items-start justify-between gap-3"
                  >
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="mt-0.5">
                        {isDone ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                        ) : evt ? (
                          <Bot className="h-4 w-4 text-sky-400 animate-pulse" />
                        ) : (
                          <Clock className="h-4 w-4 text-slate-600" />
                        )}
                      </div>
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-white">{stage.label}</div>
                        <div className="text-[11px] text-slate-400">
                          {evt?.action || 'Waiting for supervisor delegation'}
                        </div>
                        {evt?.output && (
                          <p className="text-[11px] text-slate-300 mt-1 leading-relaxed">{evt.output}</p>
                        )}
                      </div>
                    </div>
                    <div className="shrink-0">
                      <StatusBadge status={evt?.status || 'PENDING'} />
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {results?.final_report && (
            <Card
              title="Verified Executive Summary & Recommendations"
              subtitle={`Report ${results.final_report.report_id} • Verification: ${results.final_report.verification_status}`}
            >
              <p className="text-xs text-slate-200 leading-relaxed mb-4">
                {results.final_report.executive_summary}
              </p>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4 text-xs">
                {results.final_report.recommendations.map((rec) => (
                  <div key={rec.id} className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937] space-y-1.5">
                    <div className="flex items-center justify-between">
                      <StatusBadge status={rec.priority} />
                      {rec.estimated_cost_usd !== undefined && (
                        <span className="font-mono text-slate-400">{formatCurrency(rec.estimated_cost_usd, true)}</span>
                      )}
                    </div>
                    <div className="font-semibold text-white">{rec.action_title}</div>
                    <p className="text-slate-400 text-[11px]">{rec.action_details}</p>
                  </div>
                ))}
              </div>

              <div className="text-xs font-medium text-slate-400 mb-2">
                Evidence Citations ({results.evidence_references?.length ?? 0})
              </div>
              <div className="space-y-1.5 max-h-48 overflow-y-auto">
                {(results.evidence_references || []).map((ev, idx) => (
                  <div key={`${ev.id}-${idx}`} className="p-2.5 rounded bg-[#0B0F17] border border-[#1F2937] text-[11px]">
                    <div className="flex items-center justify-between text-sky-400 font-mono">
                      <span>{ev.source_name}</span>
                      <span>Confidence: {Math.round(ev.confidence_score * 100)}%</span>
                    </div>
                    <p className="text-slate-300 mt-1">{ev.extracted_text}</p>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};
