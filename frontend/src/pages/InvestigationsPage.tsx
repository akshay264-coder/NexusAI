import React, { useEffect, useRef, useState } from 'react';
import { Play, Bot, CheckCircle2, Clock, AlertTriangle, RefreshCw, Sparkles, ShieldCheck, Square, Zap } from 'lucide-react';
import { API_BASE, api } from '../services/api';
import { Investigation, InvestigationResults, LLMConfigSnapshot, LLMStreamDone, LLMStreamMeta, SseAgentEvent } from '../types';
import {
  AlertBanner,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  LoadingState,
  Select,
  StatusBadge,
  Tabs,
  formatCurrency,
  useToast,
} from '../components/common/UI';

const AGENT_PIPELINE = [
  { key: 'supervisor_agent', label: 'Supervisor Orchestrator', desc: 'Decomposes objective & delegates tasks' },
  { key: 'financial_agent', label: 'Financial Intelligence Agent', desc: 'Liquidity, Z-Score & dollar exposure math' },
  { key: 'supplier_agent', label: 'Supplier Intelligence Agent', desc: 'HHI concentration & single-source audit' },
  { key: 'operational_agent', label: 'Operational Intelligence Agent', desc: 'Days of supply & bottleneck horizons' },
  { key: 'scenario_agent', label: 'Scenario Simulation Agent', desc: 'Baseline vs. disrupted stress testing' },
  { key: 'critic_agent', label: 'Critic & Verification Agent', desc: 'Citation check & contradiction detection' },
  { key: 'report_agent', label: 'Intelligence Report Agent', desc: 'Verified executive synthesis & actions' },
];

const SUGGESTED_QUESTIONS = [
  {
    label: '45-Day Taiwan Foundry Shutdown',
    question: 'What happens to our financial position if our main semiconductor supplier stops deliveries for 45 days?',
    supplierId: 'SUP-001',
    days: 45,
  },
  {
    label: 'Single-Source Battery Exposure',
    question: 'Assess operational downtime and working capital exposure if Dongguan Lithium Cell halts deliveries for 30 days.',
    supplierId: 'SUP-005',
    days: 30,
  },
  {
    label: 'Optics Lead-Time Shock',
    question: 'Evaluate revenue and safety stock impact if Kyoto Precision Optics experiences a 25-day port delay.',
    supplierId: 'SUP-002',
    days: 25,
  },
];

interface InvestigationsPageProps {
  llmConfig?: LLMConfigSnapshot | null;
}

export const InvestigationsPage: React.FC<InvestigationsPageProps> = ({ llmConfig }) => {
  const { pushToast } = useToast();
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
  const [resultTab, setResultTab] = useState<'summary' | 'evidence' | 'assumptions'>('summary');
  const [error, setError] = useState<string | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const esRef = useRef<EventSource | null>(null);

  // Live token-by-token SSE synthesis state
  const [synthOutput, setSynthOutput] = useState('');
  const [synthStatus, setSynthStatus] = useState<'idle' | 'streaming' | 'stopped' | 'done' | 'error'>('idle');
  const [synthMeta, setSynthMeta] = useState<LLMStreamMeta | null>(null);
  const [synthDone, setSynthDone] = useState<LLMStreamDone | null>(null);
  const [synthError, setSynthError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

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
      abortRef.current?.abort();
    };
  }, []);

  const handleStartSynthesis = async () => {
    if (!question.trim() || synthStatus === 'streaming') return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setSynthOutput('');
    setSynthMeta(null);
    setSynthDone(null);
    setSynthError(null);
    setSynthStatus('streaming');

    let receivedError = false;
    try {
      await api.streamLLM(
        {
          prompt: question,
          include_enterprise_context: true,
          context: {
            supplier_id: supplierId,
            disruption_duration_days: durationDays,
          },
        },
        {
          onMeta: (meta) => setSynthMeta(meta),
          onToken: (token) => setSynthOutput((prev) => prev + token),
          onError: (msg) => {
            receivedError = true;
            setSynthError(msg);
            setSynthStatus('error');
          },
          onDone: (done) => {
            setSynthDone(done);
            if (!receivedError && !done.error && !controller.signal.aborted) {
              setSynthStatus('done');
            } else if (done.error) {
              setSynthStatus('error');
            }
          },
        },
        controller.signal
      );

      if (!controller.signal.aborted && !receivedError) {
        setSynthStatus((prev) => (prev === 'streaming' ? 'done' : prev));
      }
    } catch (err) {
      if (controller.signal.aborted || (err instanceof DOMException && err.name === 'AbortError')) {
        setSynthStatus('stopped');
      } else {
        setSynthError(err instanceof Error ? err.message : 'Streaming request failed.');
        setSynthStatus('error');
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
    }
  };

  const handleStopSynthesis = () => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setSynthStatus('stopped');
  };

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
          pushToast('Multi-agent investigation completed and verified.', 'success');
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
        // ignore malformed SSE packet
      }
    };

    es.onerror = async () => {
      es.close();
      setStreamState('interrupted');
      setRunning(false);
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

  const completedStages = AGENT_PIPELINE.filter(
    (st) => [...events].reverse().find((e) => e.agent === st.key)?.status === 'COMPLETED'
  ).length;

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Launch Form */}
      <Card
        title="Launch Multi-Agent Risk Investigation"
        subtitle="Coordinate Supervisor, Financial, Supplier, Operational, Scenario, Critic verification, and Report synthesis."
      >
        <form onSubmit={handleLaunch} className="space-y-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label htmlFor="inv-question" className="text-xs font-semibold text-nexus-text">
                Business Risk Question
              </label>
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] text-nexus-muted inline-flex items-center gap-1">
                  <Sparkles className="h-3 w-3 text-nexus-accent" /> Suggested:
                </span>
                {SUGGESTED_QUESTIONS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => {
                      setQuestion(preset.question);
                      setSupplierId(preset.supplierId);
                      setDurationDays(preset.days);
                    }}
                    className="px-2.5 py-1 rounded-md bg-nexus-elevated hover:bg-nexus-hover border border-nexus-border text-[11px] text-nexus-text transition-colors"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
            <textarea
              id="inv-question"
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              className="w-full rounded-lg bg-nexus-elevated border border-nexus-border p-3 text-xs sm:text-sm text-nexus-text placeholder:text-nexus-muted focus:outline-none focus:border-nexus-accent transition-colors"
              placeholder="Ask a cross-domain financial & supply chain risk question..."
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
            <div>
              <label htmlFor="inv-supplier" className="block text-xs font-medium text-nexus-muted mb-1.5">
                Primary Supplier Scope
              </label>
              <Select
                id="inv-supplier"
                value={supplierId}
                onChange={(e) => setSupplierId(e.target.value)}
              >
                <option value="SUP-001">SUP-001 — Pacific Silicon Foundry (Taiwan)</option>
                <option value="SUP-002">SUP-002 — Kyoto Precision Optics (Japan)</option>
                <option value="SUP-003">SUP-003 — Shenzhen High-Density PCB (China)</option>
                <option value="SUP-004">SUP-004 — Rheinland Advanced Polymers (Germany)</option>
                <option value="SUP-005">SUP-005 — Dongguan Lithium Cell (China)</option>
              </Select>
            </div>

            <div>
              <label htmlFor="inv-duration" className="block text-xs font-medium text-nexus-muted mb-1.5">
                Disruption Duration (Days)
              </label>
              <Input
                id="inv-duration"
                type="number"
                min={1}
                max={365}
                value={durationDays}
                onChange={(e) => setDurationDays(Number(e.target.value) || 30)}
              />
            </div>

            <Button type="submit" loading={running} className="w-full py-2.5">
              {!running && <Play className="h-3.5 w-3.5" />}
              {running ? 'Running Multi-Agent Workflow...' : 'Start Investigation'}
            </Button>
          </div>
        </form>
      </Card>

      {/* Live Token-by-Token AI Risk Synthesis */}
      <Card
        title="Live AI Risk Synthesis"
        subtitle="Token-by-token streaming grounded in enterprise financial & supply-chain context"
        action={
          <div className="flex items-center gap-2">
            {(synthMeta || llmConfig) && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-mono bg-nexus-elevated border border-nexus-border text-nexus-muted">
                <Zap className="h-3 w-3 text-nexus-accent" />
                {synthMeta
                  ? `${synthMeta.mode.toUpperCase()} • ${synthMeta.model}`
                  : `${llmConfig!.mode.toUpperCase()} • ${llmConfig!.effective_model}`}
              </span>
            )}
            {synthStatus === 'streaming' ? (
              <Button variant="danger" size="sm" onClick={handleStopSynthesis}>
                <Square className="h-3 w-3 fill-current" /> Stop
              </Button>
            ) : (
              <Button size="sm" onClick={handleStartSynthesis} disabled={!question.trim()}>
                <Sparkles className="h-3.5 w-3.5" /> Stream Risk Synthesis
              </Button>
            )}
          </div>
        }
      >
        <div className="space-y-3">
          {synthMeta?.fallback_used && (
            <AlertBanner tone="warning">
              Fallback active: {synthMeta.fallback_reason || 'Configured live provider was unavailable; switched to demo synthesis.'}
            </AlertBanner>
          )}
          {synthError && <ErrorBanner message={synthError} />}

          {synthStatus === 'idle' && !synthOutput ? (
            <p className="text-xs text-nexus-muted">
              Click <span className="font-semibold text-nexus-text">Stream Risk Synthesis</span> to generate a real-time brief for the question above using the active runtime mode ({llmConfig ? llmConfig.mode.toUpperCase() : 'DEMO'}).
            </p>
          ) : (
            <div className="space-y-2">
              <div
                aria-live="polite"
                aria-label="Live AI risk synthesis output"
                className="rounded-lg bg-nexus-elevated border border-nexus-border p-3.5 text-xs sm:text-[13px] text-nexus-text whitespace-pre-wrap leading-relaxed min-h-[76px] max-h-80 overflow-y-auto font-sans"
              >
                {synthOutput}
                {synthStatus === 'streaming' && (
                  <span
                    aria-hidden="true"
                    className="inline-block w-1.5 h-3.5 ml-0.5 align-middle bg-nexus-accent animate-pulse"
                  />
                )}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-nexus-muted">
                <span>
                  {synthStatus === 'streaming' && 'Streaming tokens...'}
                  {synthStatus === 'stopped' && 'Stopped by user — partial response preserved.'}
                  {synthStatus === 'done' && (
                    synthMeta?.is_demo_mode
                      ? 'Completed (Demo simulated stream)'
                      : 'Completed (Live provider stream)'
                  )}
                  {synthStatus === 'error' && 'Stream terminated with an error.'}
                </span>
                {synthDone && !synthDone.error && (
                  <span className="font-mono tabular-nums">
                    {typeof synthDone.latency_ms === 'number' ? `${Math.round(synthDone.latency_ms)} ms` : ''}
                    {typeof synthDone.tokens_used === 'number' ? ` • ${synthDone.tokens_used} tokens` : ''}
                  </span>
                )}
              </div>
            </div>
          )}
        </div>
      </Card>

      {/* Main Split: History + Timeline/Findings */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card title="Investigations History" subtitle="Select any run to inspect findings & provenance">
          {loadingList ? (
            <LoadingState message="Loading investigations..." />
          ) : investigations.length === 0 ? (
            <EmptyState title="No Investigations" description="Launch an investigation above to begin." />
          ) : (
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {investigations.map((inv) => (
                <button
                  key={inv.id}
                  type="button"
                  onClick={() => selectInvestigation(inv.id)}
                  className={`w-full text-left p-3 rounded-lg border transition-colors ${
                    selectedId === inv.id
                      ? 'bg-[var(--accent-soft)] border-[var(--accent-soft-border)]'
                      : 'bg-nexus-elevated border-nexus-border hover:bg-nexus-hover'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-nexus-text truncate">{inv.title}</span>
                    <StatusBadge status={inv.status} />
                  </div>
                  <div className="text-[11px] text-nexus-muted mt-1 flex justify-between gap-2">
                    <span className="truncate">{inv.target_entity}</span>
                    <span className="font-mono tabular-nums shrink-0">
                      {new Date(inv.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </Card>

        <div className="xl:col-span-2 space-y-6 min-w-0">
          <Card
            title="Agent Execution Timeline"
            subtitle={
              streamState === 'streaming'
                ? `Streaming real-time LangGraph progress (${completedStages}/${AGENT_PIPELINE.length} completed)...`
                : streamState === 'interrupted'
                ? 'SSE stream closed early — showing latest persisted state.'
                : `${completedStages} of ${AGENT_PIPELINE.length} specialist stages completed`
            }
            action={
              selectedId && (
                <Button variant="ghost" size="sm" onClick={() => selectInvestigation(selectedId)}>
                  <RefreshCw className="h-3.5 w-3.5" /> Refresh
                </Button>
              )
            }
          >
            {streamState === 'interrupted' && (
              <div className="mb-3">
                <AlertBanner tone="warning">
                  SSE stream closed early. Displaying persisted database findings; click Refresh to poll status.
                </AlertBanner>
              </div>
            )}

            <div className="space-y-2.5">
              {AGENT_PIPELINE.map((stage, idx) => {
                const evt = [...events].reverse().find((e) => e.agent === stage.key);
                const isDone = evt?.status === 'COMPLETED';
                return (
                  <div
                    key={stage.key}
                    className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border flex items-start justify-between gap-3"
                  >
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="mt-0.5 shrink-0">
                        {isDone ? (
                          <CheckCircle2 className="h-4 w-4 text-[var(--status-positive)]" />
                        ) : evt ? (
                          <Bot className="h-4 w-4 text-nexus-accent animate-pulse" />
                        ) : (
                          <Clock className="h-4 w-4 text-nexus-muted" />
                        )}
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono text-nexus-muted">0{idx + 1}</span>
                          <span className="text-xs font-semibold text-nexus-text">{stage.label}</span>
                        </div>
                        <div className="text-[11px] text-nexus-muted mt-0.5">
                          {evt?.action || stage.desc}
                        </div>
                        {evt?.output && (
                          <p className="text-[11px] text-nexus-text mt-1.5 leading-relaxed bg-nexus-surface p-2 rounded border border-nexus-border">
                            {evt.output}
                          </p>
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
              title="Verified Investigation Brief"
              subtitle={`Report ${results.final_report.report_id} • Critic Status: ${results.final_report.verification_status}`}
              action={
                <Tabs
                  activeId={resultTab}
                  onChange={(id) => setResultTab(id as typeof resultTab)}
                  items={[
                    { id: 'summary', label: 'Summary & Actions', count: results.final_report.recommendations.length },
                    { id: 'evidence', label: 'Evidence Citations', count: results.evidence_references?.length ?? 0 },
                    { id: 'assumptions', label: 'Assumptions' },
                  ]}
                />
              }
            >
              {resultTab === 'summary' && (
                <div className="space-y-4">
                  <div className="p-3.5 rounded-lg bg-nexus-elevated border border-nexus-border text-xs sm:text-[13px] text-nexus-text leading-relaxed">
                    {results.final_report.executive_summary}
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold text-nexus-text mb-2.5 flex items-center gap-1.5">
                      <ShieldCheck className="h-3.5 w-3.5 text-[var(--status-positive)]" />
                      Recommended Mitigations
                    </h4>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                      {results.final_report.recommendations.map((rec) => (
                        <div key={rec.id} className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <StatusBadge status={rec.priority} />
                            {rec.estimated_cost_usd !== undefined && (
                              <span className="font-mono text-nexus-muted tabular-nums">
                                {formatCurrency(rec.estimated_cost_usd, true)}
                              </span>
                            )}
                          </div>
                          <div className="font-semibold text-nexus-text">{rec.action_title}</div>
                          <p className="text-nexus-muted text-[11px] leading-relaxed">{rec.action_details}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {resultTab === 'evidence' && (
                <div className="space-y-2 max-h-80 overflow-y-auto">
                  {(results.evidence_references || []).map((ev, idx) => (
                    <div key={`${ev.id}-${idx}`} className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border text-xs">
                      <div className="flex items-center justify-between gap-2 text-nexus-accent font-mono text-[11px]">
                        <span className="truncate">{ev.source_name}</span>
                        <span className="tabular-nums shrink-0">Confidence: {Math.round(ev.confidence_score * 100)}%</span>
                      </div>
                      <p className="text-nexus-text mt-1 leading-relaxed">{ev.extracted_text}</p>
                    </div>
                  ))}
                </div>
              )}

              {resultTab === 'assumptions' && (
                <div className="p-4 rounded-lg bg-nexus-elevated border border-nexus-border space-y-2 text-xs">
                  <div className="font-semibold text-nexus-text">Disclosed Modeling Assumptions &amp; Missing Inputs</div>
                  <p className="text-nexus-muted leading-relaxed">
                    {results.final_report.epistemic_breakdown?.assumptions?.join(' ') ||
                      'Standard deterministic baseline from synthetic corporate records.'}
                  </p>
                  {(results.final_report.epistemic_breakdown?.missing_inputs?.length ?? 0) > 0 && (
                    <div className="text-[var(--status-warning)] flex items-center gap-1.5 pt-1">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                      Missing Inputs: {results.final_report.epistemic_breakdown?.missing_inputs.join(', ')}
                    </div>
                  )}
                </div>
              )}
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};
