import React, { useEffect, useRef, useState } from 'react';
import { Play, Bot, CheckCircle2, Clock, AlertTriangle, RefreshCw, Sparkles, ShieldCheck, Square, Zap, ThumbsUp, ThumbsDown, X, History, Trash2, RotateCcw } from 'lucide-react';
import { API_BASE, api } from '../services/api';
import {
  EvidenceContextResponse,
  Investigation,
  InvestigationResults,
  LLMConfigSnapshot,
  LLMStreamDone,
  LLMStreamMeta,
  SseAgentEvent,
  StreamCitation,
  SynthesisRunSummary,
} from '../types';

const FEEDBACK_REASONS = [
  { id: 'accurate', label: 'Accurate' },
  { id: 'helpful', label: 'Helpful' },
  { id: 'missing_context', label: 'Missing context' },
  { id: 'bad_citation', label: 'Bad citation' },
  { id: 'hallucination', label: 'Hallucination' },
];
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
    label: 'Supplier Disruption Revenue Impact',
    question: 'What happens to our revenue, net income, and liquidity if our main semiconductor supplier halts deliveries for 45 days?',
    supplierId: 'SUP-001',
    days: 45,
  },
  {
    label: 'Margin Erosion Root Cause',
    question: 'Analyze gross and operating margin erosion risks from rising component costs and a 30-day logistics delay at SUP-001.',
    supplierId: 'SUP-001',
    days: 30,
  },
  {
    label: 'Single-Source Dependency Risk',
    question: 'Assess single-source dependency exposure and working capital impact if Dongguan Lithium Cell halts deliveries for 30 days.',
    supplierId: 'SUP-005',
    days: 30,
  },
];

interface TraceStageState {
  key: string;
  label: string;
  status: 'idle' | 'running' | 'completed' | 'error';
  elapsedMs: number | null;
}

const TRACE_STAGES = [
  { key: 'supervisor', label: 'Supervisor' },
  { key: 'financial', label: 'Financial Engine' },
  { key: 'supplier_graph', label: 'Supplier & Graph' },
  { key: 'ops_risk', label: 'Ops Risk' },
  { key: 'critic', label: 'Critic Check' },
  { key: 'final_report', label: 'Final Report' },
];

const INITIAL_TRACE_STAGES = (): TraceStageState[] =>
  TRACE_STAGES.map((s) => ({ ...s, status: 'idle', elapsedMs: null }));

interface InvestigationsPageProps {
  llmConfig?: LLMConfigSnapshot | null;
  initialRunId?: string | null;
  onInitialRunConsumed?: () => void;
  prefillEntity?: { id: string; name: string; nodeType: string } | null;
  onPrefillConsumed?: () => void;
  onInvestigationRun?: () => void;
}

export const InvestigationsPage: React.FC<InvestigationsPageProps> = ({
  llmConfig,
  initialRunId = null,
  onInitialRunConsumed,
  prefillEntity = null,
  onPrefillConsumed,
  onInvestigationRun,
}) => {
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
  const [synthCitations, setSynthCitations] = useState<StreamCitation[]>([]);
  const [synthRunId, setSynthRunId] = useState<string | null>(null);
  const [traceStages, setTraceStages] = useState<TraceStageState[]>(INITIAL_TRACE_STAGES);
  const [traceSource, setTraceSource] = useState<'none' | 'client' | 'seeded'>('none');
  const stageStartRef = useRef<number>(0);
  const tokenCountRef = useRef<number>(0);
  const abortRef = useRef<AbortController | null>(null);

  // Citation drawer state
  const [activeCitation, setActiveCitation] = useState<StreamCitation | null>(null);
  const [citationContext, setCitationContext] = useState<EvidenceContextResponse | null>(null);
  const [citationLoading, setCitationLoading] = useState(false);

  // Feedback state
  const [feedbackRating, setFeedbackRating] = useState<'up' | 'down' | null>(null);
  const [feedbackReason, setFeedbackReason] = useState<string>('');
  const [feedbackComment, setFeedbackComment] = useState('');
  const [feedbackSaved, setFeedbackSaved] = useState(false);
  const [feedbackSubmitting, setFeedbackSubmitting] = useState(false);

  // Module 4: Collapsible Saved Runs History drawer
  const [runsDrawerOpen, setRunsDrawerOpen] = useState(false);
  const [savedRuns, setSavedRuns] = useState<SynthesisRunSummary[]>([]);
  const [runsQuery, setRunsQuery] = useState('');
  const [runsLoading, setRunsLoading] = useState(false);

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
      if (res.status === 'COMPLETED') {
        setTraceSource((prev) => (prev === 'client' ? prev : 'seeded'));
        setTraceStages((prev) =>
          prev.some((s) => s.status === 'running')
            ? prev
            : TRACE_STAGES.map((s) => ({ ...s, status: 'completed', elapsedMs: null }))
        );
      }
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

  useEffect(() => {
    if (!activeCitation && !runsDrawerOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (activeCitation) setActiveCitation(null);
        else if (runsDrawerOpen) setRunsDrawerOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeCitation, runsDrawerOpen]);

  const loadSavedRuns = async (q?: string) => {
    if (typeof api.fetchSynthesisRuns !== 'function') return;
    setRunsLoading(true);
    try {
      const list = await api.fetchSynthesisRuns(q, 30);
      setSavedRuns(list);
    } catch {
      setSavedRuns([]);
    } finally {
      setRunsLoading(false);
    }
  };

  const handleReloadRun = async (runId: string) => {
    if (typeof api.fetchSynthesisRun !== 'function') return;
    try {
      const run = await api.fetchSynthesisRun(runId);
      setQuestion(run.prompt);
      setSynthOutput(run.output_text || '');
      setSynthCitations(run.citations_json || []);
      setSynthRunId(run.id);
      setSynthMeta({
        mode: (run.llm_mode as 'demo' | 'ollama' | 'cloud') || 'demo',
        provider: run.provider,
        model: run.model,
        is_demo_mode: run.llm_mode === 'demo',
        run_id: run.id,
        citations: run.citations_json || [],
      });
      setSynthDone({
        done: true,
        run_id: run.id,
        provider: run.provider,
        model: run.model,
        is_demo_mode: run.llm_mode === 'demo',
        latency_ms: run.latency_ms ?? undefined,
        tokens_used: run.token_count ?? null,
        error: run.status === 'error',
      });
      setSynthStatus(run.status === 'stopped' ? 'stopped' : run.status === 'error' ? 'error' : 'done');
      setSynthError(null);
      if (run.my_feedback) {
        setFeedbackRating(run.my_feedback.rating);
        setFeedbackReason(run.my_feedback.reason_tag || '');
        setFeedbackComment(run.my_feedback.comment || '');
        setFeedbackSaved(true);
      } else {
        setFeedbackRating(null);
        setFeedbackReason('');
        setFeedbackComment('');
        setFeedbackSaved(false);
      }
      setRunsDrawerOpen(false);
      pushToast(`Reloaded run "${run.title}".`, 'info');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to reload saved run.', 'error');
    }
  };

  const handleDeleteSavedRun = async (runId: string) => {
    try {
      await api.deleteSynthesisRun(runId);
      setSavedRuns((prev) => prev.filter((r) => r.id !== runId));
      if (synthRunId === runId) {
        setSynthRunId(null);
      }
      pushToast('Deleted saved synthesis run.', 'info');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to delete saved run.', 'error');
    }
  };

  useEffect(() => {
    if (initialRunId) {
      handleReloadRun(initialRunId).finally(() => onInitialRunConsumed?.());
    }
  }, [initialRunId]);

  useEffect(() => {
    if (prefillEntity) {
      const entityQuestion = `Assess downstream operational, supply-chain, and financial risk exposure originating from ${prefillEntity.name} (${prefillEntity.id}, ${prefillEntity.nodeType}).`;
      setQuestion(entityQuestion);
      if (prefillEntity.id.startsWith('SUP-')) {
        setSupplierId(prefillEntity.id);
      }
      onPrefillConsumed?.();
    }
  }, [prefillEntity]);

  const advanceTraceTo = (activeIdx: number, nowMs: number) => {
    const elapsed = Math.max(1, Math.round(nowMs - stageStartRef.current));
    setTraceStages((prev) =>
      prev.map((s, idx) => {
        if (idx < activeIdx) {
          return {
            ...s,
            status: 'completed',
            elapsedMs: s.elapsedMs ?? elapsed,
          };
        }
        if (idx === activeIdx) {
          return { ...s, status: s.status === 'completed' ? 'completed' : 'running' };
        }
        return s.status === 'completed' ? s : { ...s, status: 'idle' };
      })
    );
    stageStartRef.current = nowMs;
  };

  const completeAllTraceStages = (nowMs: number) => {
    const elapsed = Math.max(1, Math.round(nowMs - stageStartRef.current));
    setTraceStages((prev) =>
      prev.map((s) => ({
        ...s,
        status: 'completed',
        elapsedMs: s.elapsedMs ?? elapsed,
      }))
    );
  };

  const handleStartSynthesis = async (
    overridePrompt?: string,
    overrideSupplierId?: string,
    overrideDays?: number
  ) => {
    const activePrompt = (overridePrompt ?? question).trim();
    const activeSupplier = overrideSupplierId ?? supplierId;
    const activeDays = overrideDays ?? durationDays;
    if (!activePrompt || synthStatus === 'streaming') return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setSynthOutput('');
    setSynthMeta(null);
    setSynthDone(null);
    setSynthError(null);
    setSynthCitations([]);
    setSynthRunId(null);
    setFeedbackRating(null);
    setFeedbackReason('');
    setFeedbackComment('');
    setFeedbackSaved(false);
    setSynthStatus('streaming');
    setTraceSource('client');
    tokenCountRef.current = 0;
    stageStartRef.current = performance.now();
    setTraceStages(
      TRACE_STAGES.map((s, idx) => ({
        ...s,
        status: idx === 0 ? 'running' : 'idle',
        elapsedMs: null,
      }))
    );

    let receivedError = false;
    try {
      await api.streamLLM(
        {
          prompt: activePrompt,
          include_enterprise_context: true,
          context: {
            supplier_id: activeSupplier,
            disruption_duration_days: activeDays,
          },
        },
        {
          onMeta: (meta) => {
            setSynthMeta(meta);
            if (meta.run_id) setSynthRunId(meta.run_id);
            if (Array.isArray(meta.citations) && meta.citations.length > 0) {
              setSynthCitations(meta.citations);
            }
            advanceTraceTo(1, performance.now());
          },
          onCitations: (citations) => {
            setSynthCitations(citations);
            advanceTraceTo(2, performance.now());
          },
          onToken: (token) => {
            setSynthOutput((prev) => prev + token);
            tokenCountRef.current += 1;
            const n = tokenCountRef.current;
            if (n === 1) advanceTraceTo(2, performance.now());
            else if (n === 12) advanceTraceTo(3, performance.now());
            else if (n === 30) advanceTraceTo(4, performance.now());
            else if (n === 55) advanceTraceTo(5, performance.now());
          },
          onError: (msg) => {
            receivedError = true;
            setSynthError(msg);
            setSynthStatus('error');
            setTraceStages((prev) =>
              prev.map((s) => (s.status === 'running' ? { ...s, status: 'error' } : s))
            );
          },
          onDone: (done) => {
            setSynthDone(done);
            if (done.run_id) setSynthRunId(done.run_id);
            if (!receivedError && !done.error && !controller.signal.aborted) {
              setSynthStatus('done');
              completeAllTraceStages(performance.now());
              onInvestigationRun?.();
            } else if (done.error) {
              setSynthStatus('error');
              setTraceStages((prev) =>
                prev.map((s) => (s.status === 'running' ? { ...s, status: 'error' } : s))
              );
            }
          },
        },
        controller.signal
      );

      if (!controller.signal.aborted && !receivedError) {
        setSynthStatus((prev) => (prev === 'streaming' ? 'done' : prev));
        completeAllTraceStages(performance.now());
        onInvestigationRun?.();
      }
    } catch (err) {
      if (controller.signal.aborted || (err instanceof DOMException && err.name === 'AbortError')) {
        setSynthStatus('stopped');
        setTraceStages((prev) =>
          prev.map((s) => (s.status === 'running' ? { ...s, status: 'idle' } : s))
        );
      } else {
        setSynthError(err instanceof Error ? err.message : 'Streaming request failed.');
        setSynthStatus('error');
        setTraceStages((prev) =>
          prev.map((s) => (s.status === 'running' ? { ...s, status: 'error' } : s))
        );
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

  const handleOpenCitation = async (cit: StreamCitation) => {
    setActiveCitation(cit);
    setCitationContext(null);
    setCitationLoading(true);
    try {
      const ctx = await api.fetchEvidenceContext(cit.evidence_id);
      setCitationContext(ctx);
    } catch {
      setCitationContext({
        evidence_id: cit.evidence_id,
        source_id: cit.source_id,
        source_name: cit.source_name,
        source_type: 'CITATION',
        page_or_row: cit.page_or_row,
        excerpt: cit.excerpt,
        full_text: cit.excerpt,
        surrounding_records: [{ page_or_row: cit.page_or_row, text: cit.excerpt, is_target: true }],
      });
    } finally {
      setCitationLoading(false);
    }
  };

  const handleSubmitFeedback = async (rating: 'up' | 'down', reasonOverride?: string) => {
    if (!synthRunId) return;
    setFeedbackRating(rating);
    setFeedbackSubmitting(true);
    try {
      await api.submitSynthesisFeedback({
        run_id: synthRunId,
        rating,
        reason_tag: reasonOverride ?? (feedbackReason || null),
        comment: feedbackComment.trim() || null,
      });
      setFeedbackSaved(true);
      pushToast('Feedback recorded for evaluation summary.', 'success');
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to save feedback.', 'error');
    } finally {
      setFeedbackSubmitting(false);
    }
  };

  const renderTextWithCitations = (text: string) => {
    if (!text) return null;
    const parts = text.split(/(\[\d+\])/g);
    return parts.map((part, i) => {
      const m = /^\[(\d+)\]$/.exec(part);
      if (m) {
        const idx = Number(m[1]);
        const cit = synthCitations.find((c) => c.index === idx);
        if (cit) {
          return (
            <button
              key={`cit-${idx}-${i}`}
              type="button"
              onClick={() => handleOpenCitation(cit)}
              title={`${cit.source_name} (${cit.page_or_row})`}
              className="inline-flex items-center px-1 py-0 mx-0.5 rounded bg-nexus-surface hover:bg-nexus-hover border border-nexus-borderStrong text-[10px] font-mono text-nexus-text align-baseline transition-colors duration-150"
            >
              [{idx}]
            </button>
          );
        }
      }
      return <React.Fragment key={`txt-${i}`}>{part}</React.Fragment>;
    });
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
    <div className="space-y-5 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Launch Form */}
      <Card
        title="Launch Multi-Agent Risk Investigation"
        subtitle="Coordinate Supervisor, Financial, Supplier, Operational, Scenario, Critic verification, and Report synthesis."
      >
        <form onSubmit={handleLaunch} className="space-y-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label htmlFor="inv-question" className="text-xs font-medium text-nexus-text">
                Business Risk Question
              </label>
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] text-nexus-muted">Presets:</span>
                {SUGGESTED_QUESTIONS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => {
                      setQuestion(preset.question);
                      setSupplierId(preset.supplierId);
                      setDurationDays(preset.days);
                      handleStartSynthesis(preset.question, preset.supplierId, preset.days);
                    }}
                    className="px-2 py-0.5 rounded bg-nexus-elevated hover:bg-nexus-hover border border-nexus-border text-[11px] text-nexus-muted hover:text-nexus-text transition-colors duration-150"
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
              className="w-full rounded-md bg-nexus-surface border border-nexus-border p-3 text-xs sm:text-[13px] text-nexus-text placeholder:text-nexus-muted focus:outline-none focus:border-nexus-borderStrong focus-visible:ring-2 focus-visible:ring-[var(--ring-focus)] transition-colors duration-150"
              placeholder="Ask a cross-domain financial & supply chain risk question..."
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
            <div>
              <label htmlFor="inv-supplier" className="block text-[11px] font-medium text-nexus-muted mb-1">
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
              <label htmlFor="inv-duration" className="block text-[11px] font-medium text-nexus-muted mb-1">
                Disruption Duration (Days)
              </label>
              <Input
                id="inv-duration"
                type="number"
                min={1}
                max={365}
                value={durationDays}
                onChange={(e) => setDurationDays(Number(e.target.value) || 30)}
                className="tabular-nums"
              />
            </div>

            <Button type="submit" loading={running} className="w-full">
              {!running && <Play className="h-3.5 w-3.5" strokeWidth={1.75} />}
              {running ? 'Running Multi-Agent Workflow...' : 'Start Investigation'}
            </Button>
          </div>
        </form>
      </Card>

      {/* Live Token-by-Token AI Risk Synthesis Reader */}
      <Card
        title="Live AI Risk Synthesis"
        subtitle="Token-by-token streaming grounded in enterprise financial & supply-chain context"
        action={
          <div className="flex items-center gap-2">
            {(synthMeta || llmConfig) && (
              <span className="inline-flex items-center gap-1.5 px-2 py-1 rounded text-[11px] font-mono bg-nexus-elevated border border-nexus-border text-nexus-muted">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    synthStatus === 'streaming'
                      ? 'bg-[var(--status-positive)] animate-pulse'
                      : synthStatus === 'error'
                      ? 'bg-[var(--status-critical)]'
                      : 'bg-nexus-muted'
                  }`}
                  aria-hidden="true"
                />
                {synthMeta
                  ? `${synthMeta.mode} · ${synthMeta.model}`
                  : `${llmConfig!.mode} · ${llmConfig!.effective_model}`}
              </span>
            )}
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setRunsDrawerOpen(true);
                loadSavedRuns(runsQuery);
              }}
            >
              <History className="h-3.5 w-3.5" strokeWidth={1.75} /> Saved Runs
            </Button>
            {synthStatus === 'streaming' ? (
              <Button variant="danger" size="sm" onClick={handleStopSynthesis}>
                <Square className="h-3 w-3 fill-current" /> Stop
              </Button>
            ) : (
              <Button size="sm" onClick={() => handleStartSynthesis()} disabled={!question.trim()}>
                <Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} /> Stream Risk Synthesis
              </Button>
            )}
          </div>
        }
      >
        <div className="space-y-3">
          {/* Live Multi-Agent Execution Trace */}
          <div
            aria-label="Multi-agent execution trace"
            className="rounded-md border border-nexus-border bg-nexus-elevated/40 px-3 py-2.5 space-y-2"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] font-mono uppercase tracking-wider text-nexus-muted">
              <span>Multi-Agent Execution Trace</span>
              <span>
                {traceSource === 'client'
                  ? 'Client-measured stream stage timing'
                  : traceSource === 'seeded'
                  ? 'Completed investigation state'
                  : 'Ready to execute'}
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
              {traceStages.map((stage, idx) => (
                <div
                  key={stage.key}
                  className={`rounded-md border px-2.5 py-2 flex flex-col gap-1 transition-colors duration-150 ${
                    stage.status === 'running'
                      ? 'bg-nexus-surface border-[var(--status-warning)] text-nexus-text'
                      : stage.status === 'completed'
                      ? 'bg-nexus-surface border-[var(--status-positive-border)] text-nexus-text'
                      : stage.status === 'error'
                      ? 'bg-[var(--status-critical-bg)] border-[var(--status-critical-border)] text-nexus-text'
                      : 'bg-nexus-surface/60 border-nexus-border text-nexus-muted'
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="font-mono text-[10px] text-nexus-muted tabular-nums">
                      {idx + 1}
                    </span>
                    {stage.status === 'completed' ? (
                      <CheckCircle2
                        className="h-3.5 w-3.5 text-[var(--status-positive)] shrink-0"
                        strokeWidth={2}
                        aria-label="Completed"
                      />
                    ) : stage.status === 'running' ? (
                      <span
                        className="h-2 w-2 rounded-full bg-[var(--status-warning)] animate-pulse shrink-0"
                        aria-label="Running"
                      />
                    ) : stage.status === 'error' ? (
                      <AlertTriangle
                        className="h-3.5 w-3.5 text-[var(--status-critical)] shrink-0"
                        strokeWidth={2}
                        aria-label="Error"
                      />
                    ) : (
                      <Clock className="h-3 w-3 text-nexus-muted shrink-0" strokeWidth={1.75} aria-label="Idle" />
                    )}
                  </div>
                  <div className="text-[11px] font-medium leading-tight truncate">
                    {stage.label}
                  </div>
                  <div className="font-mono text-[10px] text-nexus-muted tabular-nums">
                    {stage.status === 'completed'
                      ? stage.elapsedMs !== null
                        ? `${stage.elapsedMs} ms`
                        : 'Done'
                      : stage.status === 'running'
                      ? 'Running...'
                      : stage.status === 'error'
                      ? 'Error'
                      : 'Idle'}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {synthMeta?.fallback_used && (
            <AlertBanner tone="warning">
              Fallback active: {synthMeta.fallback_reason || 'Configured live provider was unavailable; switched to demo synthesis.'}
            </AlertBanner>
          )}
          {synthError && <ErrorBanner message={synthError} />}

          {synthStatus === 'idle' && !synthOutput ? (
            <div className="rounded-md border border-dashed border-nexus-border px-4 py-5 text-xs text-nexus-muted flex items-center gap-2.5">
              <Zap className="h-4 w-4 shrink-0 text-nexus-muted" strokeWidth={1.75} aria-hidden="true" />
              <span>
                Run <span className="font-medium text-nexus-text">Stream Risk Synthesis</span> to generate a real-time brief for the question above using the active runtime mode (
                <span className="font-mono text-nexus-text">{llmConfig ? llmConfig.mode : 'demo'}</span>).
              </span>
            </div>
          ) : (
            <div className="rounded-md border border-nexus-border overflow-hidden">
              <div
                aria-live="polite"
                aria-label="Live AI risk synthesis output"
                className="bg-nexus-elevated/60 p-4 text-[13px] text-nexus-text whitespace-pre-wrap leading-relaxed min-h-[84px] max-h-80 overflow-y-auto"
              >
                {renderTextWithCitations(synthOutput)}
                {synthStatus === 'streaming' && (
                  <span
                    aria-hidden="true"
                    className="inline-block w-[2px] h-3.5 ml-0.5 align-middle bg-nexus-text animate-pulse"
                  />
                )}
              </div>
              {synthCitations.length > 0 && (
                <div className="px-4 py-2 bg-nexus-surface border-t border-nexus-border flex flex-wrap items-center gap-1.5 text-[11px]">
                  <span className="text-nexus-muted mr-1">Sources:</span>
                  {synthCitations.map((cit) => (
                    <button
                      key={cit.evidence_id}
                      type="button"
                      onClick={() => handleOpenCitation(cit)}
                      className="px-1.5 py-0.5 rounded bg-nexus-elevated hover:bg-nexus-hover border border-nexus-border text-[10px] font-mono text-nexus-text transition-colors duration-150"
                    >
                      [{cit.index}] {cit.source_name} ({cit.page_or_row})
                    </button>
                  ))}
                </div>
              )}
              <div className="px-4 py-2 bg-nexus-surface border-t border-nexus-border flex flex-wrap items-center justify-between gap-2 text-[11px] text-nexus-muted">
                <span className="inline-flex items-center gap-1.5">
                  {synthStatus === 'streaming' && 'Streaming tokens...'}
                  {synthStatus === 'stopped' && 'Stopped by user — partial response preserved.'}
                  {synthStatus === 'done' && (
                    synthMeta?.is_demo_mode
                      ? 'Completed (Demo simulated stream)'
                      : 'Completed (Live provider stream)'
                  )}
                  {synthStatus === 'error' && 'Stream terminated with an error.'}
                </span>
                <div className="flex flex-wrap items-center gap-3">
                  {synthDone && !synthDone.error && (
                    <span className="font-mono tabular-nums">
                      {typeof synthDone.latency_ms === 'number' ? `${Math.round(synthDone.latency_ms)} ms` : ''}
                      {typeof synthDone.tokens_used === 'number' ? ` · ${synthDone.tokens_used} tokens` : ''}
                    </span>
                  )}
                  {synthRunId && (synthStatus === 'done' || synthStatus === 'stopped') && (
                    <div className="inline-flex items-center gap-1">
                      <button
                        type="button"
                        disabled={feedbackSubmitting}
                        onClick={() => handleSubmitFeedback('up')}
                        aria-label="Rate synthesis helpful"
                        className={`p-1 rounded border transition-colors duration-150 ${
                          feedbackRating === 'up'
                            ? 'bg-[var(--status-positive-bg)] border-[var(--status-positive-border)] text-[var(--status-positive)]'
                            : 'border-nexus-border hover:bg-nexus-elevated text-nexus-muted hover:text-nexus-text'
                        }`}
                      >
                        <ThumbsUp className="h-3 w-3" strokeWidth={1.75} />
                      </button>
                      <button
                        type="button"
                        disabled={feedbackSubmitting}
                        onClick={() => handleSubmitFeedback('down')}
                        aria-label="Rate synthesis needs improvement"
                        className={`p-1 rounded border transition-colors duration-150 ${
                          feedbackRating === 'down'
                            ? 'bg-[var(--status-critical-bg)] border-[var(--status-critical-border)] text-[var(--status-critical)]'
                            : 'border-nexus-border hover:bg-nexus-elevated text-nexus-muted hover:text-nexus-text'
                        }`}
                      >
                        <ThumbsDown className="h-3 w-3" strokeWidth={1.75} />
                      </button>
                    </div>
                  )}
                </div>
              </div>
              {synthRunId && feedbackRating && (
                <div className="px-4 py-2.5 bg-nexus-elevated/40 border-t border-nexus-border flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="text-nexus-muted">
                    {feedbackSaved ? 'Feedback saved — optional detail:' : 'Optional reason:'}
                  </span>
                  <div className="flex flex-wrap gap-1">
                    {FEEDBACK_REASONS.map((r) => (
                      <button
                        key={r.id}
                        type="button"
                        onClick={() => {
                          setFeedbackReason(r.id);
                          handleSubmitFeedback(feedbackRating, r.id);
                        }}
                        className={`px-2 py-0.5 rounded border transition-colors duration-150 ${
                          feedbackReason === r.id
                            ? 'bg-nexus-surface border-nexus-borderStrong text-nexus-text font-medium'
                            : 'border-nexus-border text-nexus-muted hover:text-nexus-text'
                        }`}
                      >
                        {r.label}
                      </button>
                    ))}
                  </div>
                  <Input
                    value={feedbackComment}
                    onChange={(e) => setFeedbackComment(e.target.value)}
                    placeholder="Short note (optional)..."
                    className="py-1 text-xs max-w-xs"
                  />
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={feedbackSubmitting}
                    onClick={() => handleSubmitFeedback(feedbackRating)}
                  >
                    Save
                  </Button>
                </div>
              )}
            </div>
          )}
        </div>
      </Card>

      {/* Main Split: History + Timeline/Findings */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <Card title="Investigations History" subtitle="Select any run to inspect findings & provenance">
          {loadingList ? (
            <LoadingState message="Loading investigations..." />
          ) : investigations.length === 0 ? (
            <EmptyState title="No Investigations" description="Launch an investigation above to begin." />
          ) : (
            <div className="divide-y divide-nexus-border -mx-5 -my-5 max-h-[540px] overflow-y-auto">
              {investigations.map((inv) => {
                const isSelected = selectedId === inv.id;
                return (
                  <button
                    key={inv.id}
                    type="button"
                    onClick={() => selectInvestigation(inv.id)}
                    className={`w-full text-left px-4 py-3 transition-colors duration-150 ${
                      isSelected
                        ? 'bg-nexus-elevated'
                        : 'bg-nexus-surface hover:bg-nexus-elevated/60'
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
                      <span className="font-mono tabular-nums shrink-0">
                        {new Date(inv.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        <div className="xl:col-span-2 space-y-5 min-w-0">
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
                  <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} /> Refresh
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

            <div className="divide-y divide-nexus-border -mx-5 -my-5">
              {AGENT_PIPELINE.map((stage, idx) => {
                const evt = [...events].reverse().find((e) => e.agent === stage.key);
                const isDone = evt?.status === 'COMPLETED';
                return (
                  <div
                    key={stage.key}
                    className="px-5 py-3 flex items-start justify-between gap-3 hover:bg-nexus-elevated/40 transition-colors duration-150"
                  >
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="mt-0.5 shrink-0">
                        {isDone ? (
                          <CheckCircle2 className="h-4 w-4 text-[var(--status-positive)]" strokeWidth={1.75} />
                        ) : evt ? (
                          <Bot className="h-4 w-4 text-nexus-accent animate-pulse" strokeWidth={1.75} />
                        ) : (
                          <Clock className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />
                        )}
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono tabular-nums text-nexus-muted">0{idx + 1}</span>
                          <span className="text-xs font-medium text-nexus-text">{stage.label}</span>
                        </div>
                        <div className="text-[11px] text-nexus-muted mt-0.5">
                          {evt?.action || stage.desc}
                        </div>
                        {evt?.output && (
                          <p className="text-[11px] text-nexus-text mt-1.5 leading-relaxed bg-nexus-elevated px-2.5 py-2 rounded border border-nexus-border">
                            {evt.output}
                          </p>
                        )}
                      </div>
                    </div>
                    <div className="shrink-0">
                      <StatusBadge status={evt?.status || 'PENDING'} hideIcon />
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {results?.final_report && (
            <Card
              title="Verified Investigation Brief"
              subtitle={`Report ${results.final_report.report_id} · Critic Status: ${results.final_report.verification_status}`}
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
                  <p className="text-xs sm:text-[13px] text-nexus-text leading-relaxed">
                    {results.final_report.executive_summary}
                  </p>

                  <div className="pt-4 border-t border-nexus-border">
                    <h4 className="text-xs font-semibold text-nexus-text mb-2.5 flex items-center gap-1.5">
                      <ShieldCheck className="h-3.5 w-3.5 text-[var(--status-positive)]" strokeWidth={1.75} />
                      Recommended Mitigations
                    </h4>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                      {results.final_report.recommendations.map((rec) => (
                        <div key={rec.id} className="p-3 rounded-md bg-nexus-elevated border border-nexus-border space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <StatusBadge status={rec.priority} hideIcon />
                            {rec.estimated_cost_usd !== undefined && (
                              <span className="font-mono text-nexus-muted tabular-nums">
                                {formatCurrency(rec.estimated_cost_usd, true)}
                              </span>
                            )}
                          </div>
                          <div className="font-medium text-nexus-text">{rec.action_title}</div>
                          <p className="text-nexus-muted text-[11px] leading-relaxed">{rec.action_details}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {resultTab === 'evidence' && (
                <div className="divide-y divide-nexus-border -my-2 max-h-80 overflow-y-auto">
                  {(results.evidence_references || []).map((ev, idx) => (
                    <div key={`${ev.id}-${idx}`} className="py-3 text-xs">
                      <div className="flex items-center justify-between gap-2 font-mono text-[11px] text-nexus-muted">
                        <span className="truncate text-nexus-text">{ev.source_name}</span>
                        <span className="tabular-nums shrink-0">Confidence: {Math.round(ev.confidence_score * 100)}%</span>
                      </div>
                      <p className="text-nexus-muted mt-1 leading-relaxed">{ev.extracted_text}</p>
                    </div>
                  ))}
                </div>
              )}

              {resultTab === 'assumptions' && (
                <div className="space-y-2 text-xs">
                  <div className="font-medium text-nexus-text">Disclosed Modeling Assumptions &amp; Missing Inputs</div>
                  <p className="text-nexus-muted leading-relaxed">
                    {results.final_report.epistemic_breakdown?.assumptions?.join(' ') ||
                      'Standard deterministic baseline from synthetic corporate records.'}
                  </p>
                  {(results.final_report.epistemic_breakdown?.missing_inputs?.length ?? 0) > 0 && (
                    <div className="text-[var(--status-warning)] flex items-center gap-1.5 pt-1">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
                      Missing Inputs: {results.final_report.epistemic_breakdown?.missing_inputs.join(', ')}
                    </div>
                  )}
                </div>
              )}
            </Card>
          )}
        </div>
      </div>

      {/* Evidence Citation Drawer (Split-Pane Slide-Over) */}
      {activeCitation && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label={`Evidence citation ${activeCitation.index}`}
          className="fixed inset-0 z-50 flex justify-end bg-zinc-950/15"
          onClick={() => setActiveCitation(null)}
        >
          <div
            className="w-full max-w-lg bg-nexus-surface border-l border-nexus-border h-full flex flex-col"
            style={{ boxShadow: 'var(--shadow-popover)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-4 border-b border-nexus-border flex items-start justify-between gap-3">
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-nexus-text truncate">
                    Citation [{activeCitation.index}] — {activeCitation.source_name}
                  </span>
                  <span className="px-1.5 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] uppercase text-nexus-muted">
                    {citationContext?.source_type || 'CORPUS'}
                  </span>
                </div>
                <div className="text-[11px] font-mono text-nexus-muted tabular-nums">
                  {activeCitation.page_or_row} &middot; Relevance {Math.round(activeCitation.relevance * 100)}%
                </div>
              </div>
              <button
                type="button"
                onClick={() => setActiveCitation(null)}
                aria-label="Close citation drawer"
                className="p-1.5 rounded-md hover:bg-nexus-elevated text-nexus-muted hover:text-nexus-text transition-colors duration-150 shrink-0"
              >
                <X className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-3 text-xs">
              {citationLoading ? (
                <LoadingState message="Loading surrounding source context..." />
              ) : (
                <>
                  <div className="text-[11px] text-nexus-muted font-mono tabular-nums break-all">
                    Evidence ID: {activeCitation.evidence_id}
                  </div>
                  <div className="space-y-2.5">
                    {(citationContext?.surrounding_records || []).map((row, idx) => (
                      <div
                        key={`${row.page_or_row}-${idx}`}
                        className={`p-3.5 rounded-lg border leading-relaxed ${
                          row.is_target
                            ? 'bg-nexus-elevated border-nexus-borderStrong text-nexus-text'
                            : 'bg-nexus-surface border-nexus-border text-nexus-muted'
                        }`}
                      >
                        <div className="font-mono text-[10px] mb-1.5 flex items-center justify-between gap-2">
                          <span>{row.page_or_row}</span>
                          {row.is_target && (
                            <span className="px-1.5 py-0.5 rounded bg-[var(--status-positive-bg)] border border-[var(--status-positive-border)] text-[var(--status-positive)] font-medium">
                              Cited Passage
                            </span>
                          )}
                        </div>
                        <p className="whitespace-pre-wrap">{row.text}</p>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
      {/* Saved Runs History Drawer */}
      {runsDrawerOpen && (
        <div
          role="dialog"
          aria-label="Saved synthesis runs history"
          className="fixed inset-0 z-50 flex justify-end bg-black/40"
          onClick={() => setRunsDrawerOpen(false)}
        >
          <div
            className="w-full max-w-lg bg-nexus-surface border-l border-nexus-border h-full flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-3.5 border-b border-nexus-border flex items-center justify-between gap-2">
              <div className="text-[13px] font-semibold text-nexus-text inline-flex items-center gap-2">
                <History className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />
                Saved Synthesis Runs
              </div>
              <button
                type="button"
                onClick={() => setRunsDrawerOpen(false)}
                aria-label="Close saved runs drawer"
                className="p-1 rounded hover:bg-nexus-elevated text-nexus-muted hover:text-nexus-text"
              >
                <X className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>
            <div className="p-3 border-b border-nexus-border flex gap-2">
              <Input
                type="search"
                value={runsQuery}
                onChange={(e) => {
                  const val = e.target.value;
                  setRunsQuery(val);
                  loadSavedRuns(val);
                }}
                placeholder="Search saved runs..."
                aria-label="Search saved synthesis runs"
              />
            </div>
            <div className="flex-1 overflow-y-auto divide-y divide-nexus-border p-3 text-xs">
              {runsLoading ? (
                <LoadingState message="Loading saved runs..." />
              ) : savedRuns.length === 0 ? (
                <EmptyState title="No Saved Runs" description="Stream a synthesis above to persist runs here." />
              ) : (
                savedRuns.map((run) => {
                  const dotTone =
                    run.status === 'completed'
                      ? 'bg-[var(--status-positive)]'
                      : run.status === 'error'
                      ? 'bg-[var(--status-critical)]'
                      : 'bg-[var(--status-warning)]';
                  return (
                    <div key={run.id} className="py-3 space-y-1.5">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="font-medium text-nexus-text truncate flex items-center gap-1.5">
                            <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${dotTone}`} aria-hidden="true" />
                            <span className="truncate">{run.title}</span>
                          </div>
                          <div className="font-mono text-[10px] text-nexus-muted mt-0.5 tabular-nums">
                            {run.llm_mode} · {run.model} · {run.status}
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <Button variant="secondary" size="sm" onClick={() => handleReloadRun(run.id)}>
                            <RotateCcw className="h-3 w-3" strokeWidth={1.75} /> Reload
                          </Button>
                          <button
                            type="button"
                            onClick={() => handleDeleteSavedRun(run.id)}
                            aria-label={`Delete run ${run.title}`}
                            className="p-1.5 rounded hover:bg-nexus-elevated text-[var(--status-critical)]"
                          >
                            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
