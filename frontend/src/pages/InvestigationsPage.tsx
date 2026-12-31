import React, { useEffect, useRef, useState } from 'react';
import { Play, Bot, CheckCircle2, Clock, AlertTriangle, RefreshCw, FileText, ShieldCheck, Square, ThumbsUp, ThumbsDown, X, History, Trash2, RotateCcw, ChevronDown, Check } from 'lucide-react';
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

const DEFAULT_SUPPLIER_OPTIONS: Array<{ id: string; name: string; country: string; tier: string }> = [
  { id: 'SUP-001', name: 'Pacific Silicon Foundry', country: 'Taiwan', tier: 'CRITICAL' },
  { id: 'SUP-002', name: 'Kyoto Precision Optics', country: 'Japan', tier: 'HIGH' },
  { id: 'SUP-003', name: 'Shenzhen High-Density PCB Ltd', country: 'China', tier: 'MEDIUM' },
  { id: 'SUP-004', name: 'Rheinland Advanced Polymers', country: 'Germany', tier: 'HIGH' },
  { id: 'SUP-005', name: 'Dongguan Lithium Cell Co', country: 'China', tier: 'CRITICAL' },
  { id: 'SUP-006', name: 'Nordic Clean Packaging', country: 'Sweden', tier: 'LOW' },
];

function riskDotColor(tier: string): string {
  const norm = tier.toUpperCase();
  if (norm === 'CRITICAL' || norm === 'HIGH') return 'bg-[var(--status-critical)]';
  if (norm === 'MEDIUM' || norm === 'MODERATE') return 'bg-[var(--status-warning)]';
  return 'bg-[var(--status-positive)]';
}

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
  const [supplierOptions, setSupplierOptions] = useState(DEFAULT_SUPPLIER_OPTIONS);
  const [supplierMenuOpen, setSupplierMenuOpen] = useState(false);
  const supplierMenuRef = useRef<HTMLDivElement | null>(null);
  const [durationInput, setDurationInput] = useState('30');
  const [durationError, setDurationError] = useState<string | null>(null);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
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
  const outputSectionRef = useRef<HTMLDivElement | null>(null);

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

  // Collapsible agent timeline (collapsed by default so verdict & actions come first)
  const [timelineOpen, setTimelineOpen] = useState(false);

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
    if (typeof api.fetchSupplierRisk === 'function') {
      api
        .fetchSupplierRisk()
        .then((rep) => {
          if (rep?.supplier_rankings?.length) {
            setSupplierOptions(
              rep.supplier_rankings.map((s) => ({
                id: s.supplier_id,
                name: s.name,
                country: s.country,
                tier: s.criticality_tier || 'MEDIUM',
              }))
            );
          }
        })
        .catch(() => {
          // keep complete 6-supplier default fallback
        });
    }
    return () => {
      esRef.current?.close();
      abortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (!supplierMenuOpen) return;
    const onOutside = (e: MouseEvent) => {
      if (supplierMenuRef.current && !supplierMenuRef.current.contains(e.target as Node)) {
        setSupplierMenuOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSupplierMenuOpen(false);
    };
    window.addEventListener('mousedown', onOutside);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('mousedown', onOutside);
      window.removeEventListener('keydown', onKey);
    };
  }, [supplierMenuOpen]);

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

  const scrollToOutput = () => {
    const el = outputSectionRef.current;
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const syncDatesToDuration = (nextStart: string, nextEnd: string) => {
    if (!nextStart || !nextEnd) return;
    const msPerDay = 86_400_000;
    const startMs = Date.parse(`${nextStart}T00:00:00Z`);
    const endMs = Date.parse(`${nextEnd}T00:00:00Z`);
    if (Number.isNaN(startMs) || Number.isNaN(endMs)) return;
    if (endMs < startMs) {
      setDurationError('End date must be on or after start date.');
      return;
    }
    const diffDays = Math.max(1, Math.min(365, Math.round((endMs - startMs) / msPerDay) + 1));
    setDurationInput(String(diffDays));
    setDurationError(null);
  };

  const validateAndCommitDuration = (): number | null => {
    const trimmed = durationInput.trim();
    if (!trimmed) {
      setDurationError('Enter a disruption duration between 1 and 365 days.');
      return null;
    }
    const parsed = Number(trimmed);
    if (!Number.isInteger(parsed) || parsed < 1 || parsed > 365) {
      setDurationError('Duration must be a whole number between 1 and 365 days.');
      return null;
    }
    setDurationError(null);
    return parsed;
  };

  const handleStartSynthesis = async (
    overridePrompt?: string,
    overrideSupplierId?: string,
    overrideDays?: number
  ) => {
    const activePrompt = (overridePrompt ?? question).trim();
    const activeSupplier = overrideSupplierId ?? supplierId;
    const activeDays = overrideDays ?? validateAndCommitDuration();
    if (!activePrompt || activeDays === null || synthStatus === 'streaming') return;
    scrollToOutput();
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
          onInvestigationRun?.();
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
    const validDays = validateAndCommitDuration();
    if (validDays === null) return;
    setError(null);
    setRunning(true);
    setEvents([]);
    setResults(null);
    scrollToOutput();

    try {
      const created = await api.createInvestigation({
        title: question.slice(0, 80),
        description: question,
        target_entity: 'Apex Global Technologies',
        scenario_parameters: {
          scenario_name: `Investigation: ${supplierId} (${validDays}d)`,
          affected_supplier_id: supplierId,
          disruption_duration_days: validDays,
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

  const completedTraceStages = traceStages.filter((s) => s.status === 'completed').length;
  const anyTraceRunning = traceStages.some((s) => s.status === 'running') || running;
  const timelineSummary = anyTraceRunning
    ? 'Running pipeline...'
    : completedTraceStages > 0
    ? `${completedTraceStages} of ${TRACE_STAGES.length} stages done`
    : completedStages > 0
    ? `${completedStages} of ${AGENT_PIPELINE.length} agents done`
    : 'Ready';

  const activeSupplierOption =
    supplierOptions.find((s) => s.id === supplierId) || supplierOptions[0];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Split-Pane Operations Workstation: Controls Rail + Live Output Canvas */}
      <div className="grid grid-cols-1 lg:grid-cols-12 rounded-xl border border-nexus-border bg-nexus-surface overflow-hidden">
        {/* Left Recessed Rail (Controls) */}
        <form
          onSubmit={handleLaunch}
          className="lg:col-span-4 bg-nexus-elevated/80 border-b lg:border-b-0 lg:border-r border-nexus-border p-5 space-y-4 flex flex-col justify-between"
        >
          <div className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="inv-question" className="block text-xs font-semibold text-nexus-text">
                Business risk question
              </label>
              <textarea
                id="inv-question"
                rows={4}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                className="w-full rounded-md bg-nexus-surface border border-nexus-border p-3 text-[13px] text-nexus-text placeholder:text-nexus-muted focus:outline-none focus:border-nexus-accent focus-visible:ring-2 focus-visible:ring-[var(--ring-focus)]/30 transition-colors duration-150 resize-none leading-relaxed"
                placeholder="Ask a financial and supply-chain risk question..."
              />
              <div className="flex flex-wrap gap-1.5 pt-0.5">
                {SUGGESTED_QUESTIONS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => {
                      setQuestion(preset.question);
                      setSupplierId(preset.supplierId);
                      setDurationInput(String(preset.days));
                      setDurationError(null);
                      setStartDate('');
                      setEndDate('');
                      handleStartSynthesis(preset.question, preset.supplierId, preset.days);
                    }}
                    className="px-2 py-1 rounded text-[11px] text-nexus-muted hover:text-nexus-accent bg-nexus-surface/70 hover:bg-nexus-surface border border-nexus-border transition-colors duration-150"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Custom Accessible Supplier Dropdown */}
            <div ref={supplierMenuRef} className="relative">
              <label
                id="inv-supplier-label"
                htmlFor="inv-supplier"
                className="block text-[11px] font-medium text-nexus-muted mb-1"
              >
                Primary supplier ({supplierOptions.length})
              </label>
              <button
                id="inv-supplier"
                type="button"
                aria-haspopup="listbox"
                aria-expanded={supplierMenuOpen}
                aria-labelledby="inv-supplier-label inv-supplier"
                onClick={() => setSupplierMenuOpen((o) => !o)}
                className="w-full rounded-md bg-nexus-surface border border-nexus-border hover:border-nexus-borderStrong px-3 py-2 text-left text-xs flex items-center justify-between gap-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring-focus)]/30 transition-colors duration-150"
              >
                <div className="min-w-0 flex items-center gap-2">
                  <span
                    className={`h-2 w-2 rounded-full shrink-0 ${riskDotColor(activeSupplierOption?.tier || 'MEDIUM')}`}
                    aria-hidden="true"
                  />
                  <span className="font-mono text-[11px] font-medium text-nexus-text shrink-0 tabular-nums">
                    {activeSupplierOption?.id}
                  </span>
                  <span className="truncate text-nexus-text">{activeSupplierOption?.name}</span>
                </div>
                <ChevronDown
                  className={`h-3.5 w-3.5 text-nexus-muted shrink-0 transition-transform duration-150 ${
                    supplierMenuOpen ? 'rotate-180' : ''
                  }`}
                  strokeWidth={1.75}
                />
              </button>

              {supplierMenuOpen && (
                <ul
                  role="listbox"
                  aria-labelledby="inv-supplier-label"
                  style={{ boxShadow: 'var(--shadow-popover)' }}
                  className="absolute left-0 right-0 mt-1 rounded-lg bg-nexus-surface border border-nexus-border py-1 max-h-60 overflow-y-auto z-30"
                >
                  {supplierOptions.map((s) => {
                    const selected = s.id === supplierId;
                    return (
                      <li key={s.id} role="option" aria-selected={selected}>
                        <button
                          type="button"
                          onClick={() => {
                            setSupplierId(s.id);
                            setSupplierMenuOpen(false);
                          }}
                          className={`w-full px-3 py-2 text-left text-xs flex items-center justify-between gap-2 transition-colors duration-150 ${
                            selected
                              ? 'bg-[var(--accent-soft)] text-nexus-text'
                              : 'hover:bg-nexus-elevated text-nexus-text'
                          }`}
                        >
                          <div className="min-w-0 flex items-center gap-2">
                            <span
                              className={`h-2 w-2 rounded-full shrink-0 ${riskDotColor(s.tier)}`}
                              aria-hidden="true"
                            />
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5">
                                <span className="font-mono text-[11px] font-medium tabular-nums">
                                  {s.id}
                                </span>
                                <span className="truncate font-medium">{s.name}</span>
                              </div>
                              <div className="text-[10px] text-nexus-muted">{s.country}</div>
                            </div>
                          </div>
                          {selected && (
                            <Check className="h-3.5 w-3.5 text-nexus-accent shrink-0" strokeWidth={2} />
                          )}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            {/* Optional Date Range */}
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label htmlFor="inv-start-date" className="block text-[11px] font-medium text-nexus-muted mb-1">
                  Start date
                </label>
                <Input
                  id="inv-start-date"
                  type="date"
                  value={startDate}
                  onChange={(e) => {
                    const next = e.target.value;
                    setStartDate(next);
                    syncDatesToDuration(next, endDate);
                  }}
                  className="tabular-nums text-xs"
                />
              </div>

              <div>
                <label htmlFor="inv-end-date" className="block text-[11px] font-medium text-nexus-muted mb-1">
                  End date
                </label>
                <Input
                  id="inv-end-date"
                  type="date"
                  value={endDate}
                  min={startDate || undefined}
                  onChange={(e) => {
                    const next = e.target.value;
                    setEndDate(next);
                    syncDatesToDuration(startDate, next);
                  }}
                  className="tabular-nums text-xs"
                />
              </div>
            </div>

            {/* Disruption Duration */}
            <div>
              <label htmlFor="inv-duration" className="block text-[11px] font-medium text-nexus-muted mb-1">
                Disruption duration (days)
              </label>
              <Input
                id="inv-duration"
                type="number"
                min={1}
                max={365}
                value={durationInput}
                onChange={(e) => {
                  setDurationInput(e.target.value);
                  setDurationError(null);
                }}
                onBlur={validateAndCommitDuration}
                aria-invalid={Boolean(durationError)}
                className="tabular-nums"
              />
              {durationError && (
                <p role="alert" className="text-[11px] text-[var(--status-critical)] mt-1">
                  {durationError}
                </p>
              )}
            </div>
          </div>

          {/* Primary + Quiet Secondary Actions */}
          <div className="pt-4 border-t border-nexus-border space-y-2.5">
            <Button type="submit" loading={running} className="w-full">
              {!running && <Play className="h-3.5 w-3.5" strokeWidth={1.75} />}
              {running ? 'Running workflow...' : 'Run investigation'}
            </Button>

            <div className="flex items-center justify-between gap-2">
              {synthStatus === 'streaming' ? (
                <Button variant="danger" size="sm" onClick={handleStopSynthesis}>
                  <Square className="h-3 w-3 fill-current" /> Stop stream
                </Button>
              ) : (
                <button
                  type="button"
                  disabled={!question.trim()}
                  onClick={() => handleStartSynthesis()}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium text-nexus-accent hover:bg-nexus-surface border border-transparent hover:border-nexus-border transition-colors duration-150 disabled:opacity-50"
                >
                  <FileText className="h-3.5 w-3.5" strokeWidth={1.75} />
                  <span>Stream summary</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setRunsDrawerOpen(true);
                  loadSavedRuns(runsQuery);
                }}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs text-nexus-muted hover:text-nexus-text hover:bg-nexus-surface transition-colors duration-150"
              >
                <History className="h-3.5 w-3.5" strokeWidth={1.75} />
                <span>Saved runs</span>
              </button>
            </div>

            <p className="text-[11px] text-nexus-muted leading-relaxed">
              Run investigation executes all agents and saves a record below. Stream summary writes a live cited brief immediately on the right.
            </p>
          </div>
        </form>

        {/* Right Canvas (Verdict & Recommended Actions First, Collapsible Agent Timeline) */}
        <div ref={outputSectionRef} className="lg:col-span-8 flex flex-col scroll-mt-16 min-w-0">
          {/* Output Header */}
          <div className="px-5 py-3.5 border-b border-nexus-border flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <h2 className="text-sm font-semibold text-nexus-text tracking-tight">
                Verdict &amp; recommended actions
              </h2>
              <p className="text-[11px] text-nexus-muted mt-0.5">
                {synthMeta
                  ? `${synthMeta.mode} mode (${synthMeta.model})`
                  : llmConfig
                  ? `${llmConfig.mode} mode (${llmConfig.effective_model})`
                  : 'Grounded in seeded financial and supply-chain data'}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {(synthStatus === 'streaming' || running) && (
                <StatusBadge status={running ? 'RUNNING' : 'STREAMING'} />
              )}
              {synthStatus === 'done' && !running && (
                <StatusBadge status="COMPLETED" />
              )}
              {synthStatus === 'idle' && !running && results?.final_report && (
                <StatusBadge status={results.final_report.verification_status} hideIcon />
              )}
            </div>
          </div>

          {/* Primary Output Body: Verdict + Recommended Actions FIRST */}
          <div className="p-5 flex-1 space-y-4">
            {synthMeta?.fallback_used && (
              <AlertBanner tone="warning">
                Fallback active: {synthMeta.fallback_reason || 'Configured live provider was unavailable; switched to demo synthesis.'}
              </AlertBanner>
            )}
            {synthError && <ErrorBanner message={synthError} />}

            {synthStatus === 'idle' && !synthOutput ? (
              results?.final_report ? (
                <div className="space-y-4">
                  <div>
                    <div className="text-[11px] font-medium uppercase tracking-wider text-nexus-muted mb-1.5">
                      Verdict
                    </div>
                    <p className="text-[13px] text-nexus-text leading-relaxed">
                      {results.final_report.executive_summary}
                    </p>
                  </div>
                  {results.final_report.recommendations.length > 0 && (
                    <div className="pt-4 border-t border-nexus-border space-y-2.5">
                      <div className="text-[11px] font-medium uppercase tracking-wider text-nexus-muted flex items-center gap-1.5">
                        <ShieldCheck className="h-3.5 w-3.5 text-[var(--status-positive)]" strokeWidth={1.75} />
                        Recommended actions ({results.final_report.recommendations.length})
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5 text-xs">
                        {results.final_report.recommendations.map((rec) => (
                          <div
                            key={rec.id}
                            className="p-3 rounded-lg bg-nexus-elevated/70 border border-nexus-border space-y-1.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <StatusBadge status={rec.priority} hideIcon />
                              {rec.estimated_cost_usd !== undefined && (
                                <span className="font-mono text-[11px] text-nexus-muted tabular-nums">
                                  {formatCurrency(rec.estimated_cost_usd, true)}
                                </span>
                              )}
                            </div>
                            <div className="font-medium text-nexus-text leading-snug">{rec.action_title}</div>
                            <p className="text-nexus-muted text-[11px] leading-relaxed">{rec.action_details}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  {results.evidence_references && results.evidence_references.length > 0 && (
                    <div className="pt-3 border-t border-nexus-border space-y-1.5 text-xs">
                      <div className="text-[11px] font-medium text-nexus-muted">Key sources</div>
                      <div className="flex flex-wrap gap-1.5">
                        {results.evidence_references.slice(0, 4).map((ev, i) => (
                          <span
                            key={`${ev.id}-${i}`}
                            className="px-2 py-0.5 rounded bg-nexus-elevated font-mono text-[10px] text-nexus-text"
                          >
                            {ev.source_name}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="py-12 text-center space-y-2">
                  <p className="text-xs font-medium text-nexus-text">No active risk verdict yet</p>
                  <p className="text-xs text-nexus-muted max-w-sm mx-auto leading-relaxed">
                    Pick a preset on the left or click Stream summary to generate a cited verdict and actions here.
                  </p>
                </div>
              )
            ) : (
              <div className="space-y-3">
                <div>
                  <div className="text-[11px] font-medium uppercase tracking-wider text-nexus-muted mb-1.5">
                    Verdict
                  </div>
                  <div
                    aria-live="polite"
                    aria-label="Live AI risk synthesis output"
                    className="text-[13px] text-nexus-text whitespace-pre-wrap leading-relaxed min-h-[120px] max-h-[380px] overflow-y-auto pr-1"
                  >
                    {renderTextWithCitations(synthOutput)}
                    {synthStatus === 'streaming' && (
                      <span
                        aria-hidden="true"
                        className="inline-block w-[2px] h-3.5 ml-0.5 align-middle bg-nexus-accent animate-pulse"
                      />
                    )}
                  </div>
                </div>
                {results?.final_report && results.final_report.recommendations.length > 0 && (
                  <div className="pt-3 border-t border-nexus-border space-y-2">
                    <div className="text-[11px] font-medium uppercase tracking-wider text-nexus-muted flex items-center gap-1.5">
                      <ShieldCheck className="h-3.5 w-3.5 text-[var(--status-positive)]" strokeWidth={1.75} />
                      Recommended actions ({results.final_report.recommendations.length})
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5 text-xs">
                      {results.final_report.recommendations.map((rec) => (
                        <div
                          key={rec.id}
                          className="p-3 rounded-lg bg-nexus-elevated/70 border border-nexus-border space-y-1.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <StatusBadge status={rec.priority} hideIcon />
                            {rec.estimated_cost_usd !== undefined && (
                              <span className="font-mono text-[11px] text-nexus-muted tabular-nums">
                                {formatCurrency(rec.estimated_cost_usd, true)}
                              </span>
                            )}
                          </div>
                          <div className="font-medium text-nexus-text leading-snug">{rec.action_title}</div>
                          <p className="text-nexus-muted text-[11px] leading-relaxed">{rec.action_details}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                {synthCitations.length > 0 && (
                  <div className="pt-3 border-t border-nexus-border flex flex-wrap items-center gap-1.5 text-[11px]">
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
                <div className="px-4 py-2 -mx-5 bg-nexus-surface border-t border-nexus-border flex flex-wrap items-center justify-between gap-2 text-[11px] text-nexus-muted">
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
                  <div className="px-4 py-2.5 -mx-5 bg-nexus-elevated/40 border-t border-nexus-border flex flex-wrap items-center gap-2 text-[11px]">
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

          {/* Collapsible Agent Timeline (Collapsed by Default) */}
          <div className="border-t border-nexus-border bg-nexus-canvas/50">
            <button
              type="button"
              aria-expanded={timelineOpen}
              aria-controls="inv-agent-timeline-panel"
              onClick={() => setTimelineOpen((o) => !o)}
              className="w-full px-5 py-3 flex items-center justify-between gap-2 text-left hover:bg-nexus-elevated/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--ring-focus)]/40 transition-colors duration-150"
            >
              <div className="flex items-center gap-2 min-w-0">
                <Bot className="h-3.5 w-3.5 text-nexus-muted shrink-0" strokeWidth={1.75} />
                <span className="text-xs font-medium text-nexus-text">Agent timeline</span>
                <span className="text-[11px] font-mono text-nexus-muted tabular-nums truncate">
                  {timelineSummary}
                </span>
              </div>
              <ChevronDown
                className={`h-4 w-4 text-nexus-muted shrink-0 transition-transform duration-150 ${
                  timelineOpen ? 'rotate-180' : ''
                }`}
                strokeWidth={1.75}
              />
            </button>

            {timelineOpen && (
              <div id="inv-agent-timeline-panel" className="border-t border-nexus-border">
                {/* Slim Horizontal 6-Stage Execution Trace */}
                <div
                  aria-label="Multi-agent execution trace"
                  className="px-5 py-3 border-b border-nexus-border"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2 text-[10px] font-mono uppercase tracking-wider text-nexus-muted">
                    <span>Execution trace</span>
                    <span>
                      {traceSource === 'client'
                        ? 'Client-measured stream stage timing'
                        : traceSource === 'seeded'
                        ? 'Completed investigation state'
                        : 'Ready'}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-x-3 gap-y-2">
                    {traceStages.map((stage, idx) => (
                      <div key={stage.key} className="min-w-0 space-y-1">
                        <div className="flex items-center gap-1.5 text-[11px]">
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
                            <span className="font-mono text-[10px] text-nexus-muted tabular-nums shrink-0" aria-label="Idle">
                              {idx + 1}.
                            </span>
                          )}
                          <span
                            className={`truncate ${
                              stage.status === 'idle' ? 'text-nexus-muted' : 'text-nexus-text font-medium'
                            }`}
                          >
                            {stage.label}
                          </span>
                        </div>
                        <div className="h-0.5 rounded-full bg-nexus-border overflow-hidden">
                          <div
                            className={`h-full transition-all duration-200 ${
                              stage.status === 'completed'
                                ? 'w-full bg-[var(--status-positive)]'
                                : stage.status === 'running'
                                ? 'w-2/3 bg-[var(--status-warning)]'
                                : stage.status === 'error'
                                ? 'w-full bg-[var(--status-critical)]'
                                : 'w-0'
                            }`}
                          />
                        </div>
                        <div className="font-mono text-[10px] text-nexus-muted tabular-nums">
                          {stage.status === 'completed'
                            ? stage.elapsedMs !== null
                              ? `${stage.elapsedMs} ms`
                              : 'Done'
                            : stage.status === 'running'
                            ? 'Running'
                            : stage.status === 'error'
                            ? 'Error'
                            : 'Idle'}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Detailed 7-Agent Execution Log */}
                <div className="divide-y divide-nexus-border bg-nexus-surface">
                  <div className="px-5 py-2.5 flex items-center justify-between gap-2 text-[11px] text-nexus-muted">
                    <span>
                      {streamState === 'streaming'
                        ? `Streaming real-time LangGraph progress (${completedStages}/${AGENT_PIPELINE.length} completed)...`
                        : streamState === 'interrupted'
                        ? 'SSE stream closed early; showing latest persisted state.'
                        : `${completedStages} of ${AGENT_PIPELINE.length} specialist stages completed`}
                    </span>
                    {selectedId && (
                      <Button variant="ghost" size="sm" onClick={() => selectInvestigation(selectedId)}>
                        <RefreshCw className="h-3 w-3" strokeWidth={1.75} /> Refresh
                      </Button>
                    )}
                  </div>
                  {streamState === 'interrupted' && (
                    <div className="px-5 py-2.5">
                      <AlertBanner tone="warning">
                        SSE stream closed early. Displaying persisted database findings; click Refresh to poll status.
                      </AlertBanner>
                    </div>
                  )}
                  {AGENT_PIPELINE.map((stage, idx) => {
                    const evt = [...events].reverse().find((e) => e.agent === stage.key);
                    const isDone = evt?.status === 'COMPLETED';
                    return (
                      <div
                        key={stage.key}
                        className="px-5 py-2.5 flex items-start justify-between gap-3 hover:bg-nexus-elevated/40 transition-colors duration-150"
                      >
                        <div className="flex items-start gap-2.5 min-w-0">
                          <div className="mt-0.5 shrink-0">
                            {isDone ? (
                              <CheckCircle2 className="h-3.5 w-3.5 text-[var(--status-positive)]" strokeWidth={1.75} />
                            ) : evt ? (
                              <Bot className="h-3.5 w-3.5 text-nexus-accent animate-pulse" strokeWidth={1.75} />
                            ) : (
                              <Clock className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} />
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
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Main Split: History + Verified Brief Evidence/Assumptions */}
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
          {results?.final_report ? (
            <Card
              title="Supporting evidence &amp; assumptions"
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
          ) : (
            <Card title="Supporting evidence &amp; assumptions" subtitle="Select a completed investigation to review citations and assumptions">
              <EmptyState
                title="No completed investigation selected"
                description="Run an investigation or stream a summary above to review verdict evidence and assumptions."
              />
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
