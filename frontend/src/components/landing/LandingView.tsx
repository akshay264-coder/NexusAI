import React from 'react';
import {
  ArrowRight,
  BarChart3,
  Bot,
  Calculator,
  FileText,
  FolderInput,
  Github,
  Layers,
  Loader2,
  Moon,
  Sun,
} from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';

interface LandingViewProps {
  serverState: 'checking' | 'ready' | 'waking';
  demoLoginEnabled: boolean | null;
  demoLaunching: boolean;
  demoError: string | null;
  onLaunchDemo: () => void;
  onOpenAuth: () => void;
  onRetryHealth: () => void;
}

const ARCHITECTURE_STEPS = [
  {
    step: '01',
    title: 'Ingest & Resolve',
    desc: 'CSVs, PDFs, Risk Memos -> SQL + Vector + Entity Graph',
    icon: FolderInput,
  },
  {
    step: '02',
    title: 'Deterministic Engines',
    desc: 'Financial exposure, supplier risk, days-of-supply, what-if math',
    icon: Calculator,
  },
  {
    step: '03',
    title: 'Multi-Agent + Critic',
    desc: 'Supervisor routes domain agents & verifies claims against citations',
    icon: Bot,
  },
  {
    step: '04',
    title: 'Executive Output',
    desc: 'Live SSE synthesis, interactive blast-radius graph & PDF export',
    icon: FileText,
  },
];

const PROOF_METRICS = [
  {
    value: '0.36 → 0.97',
    label: 'Overall Score',
    detail: 'Single-Agent RAG vs. Graph + Multi-Agent RAG on 33-case benchmark',
  },
  {
    value: '100%',
    label: 'Numerical Accuracy & Graph Recall',
    detail: 'Deterministic CI evaluation mode (1.0000 / 1.0000)',
  },
  {
    value: '38 Nodes · 59 Edges',
    label: 'Knowledge Graph',
    detail: 'Pre-seeded supply-chain topology ready on first boot',
  },
  {
    value: '103 Automated Tests',
    label: 'Continuous Verification',
    detail: '76 backend pytest + 27 frontend Vitest',
  },
];

export const LandingView: React.FC<LandingViewProps> = ({
  serverState,
  demoLoginEnabled,
  demoLaunching,
  demoError,
  onLaunchDemo,
  onOpenAuth,
  onRetryHealth,
}) => {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-nexus-canvas text-nexus-text flex flex-col transition-colors duration-150">
      {/* Top Navbar */}
      <header className="sticky top-0 z-20 h-[56px] bg-nexus-surface border-b border-nexus-border">
        <div className="max-w-6xl mx-auto h-full px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6 min-w-0">
            <a href="#top" className="flex items-center gap-2 shrink-0 group">
              <span className="h-6 w-6 rounded-md bg-nexus-btnPrimary text-nexus-btnPrimaryText inline-flex items-center justify-center">
                <Layers className="h-3.5 w-3.5" strokeWidth={2} />
              </span>
              <span className="text-sm font-semibold tracking-tight text-nexus-text">
                NexusAI
              </span>
            </a>

            <nav className="hidden sm:flex items-center gap-5 text-[13px] text-nexus-muted">
              <a
                href="#how-it-works"
                className="hover:text-nexus-text transition-colors duration-150"
              >
                How it works
              </a>
              <a
                href="#benchmarks"
                className="hover:text-nexus-text transition-colors duration-150"
              >
                Benchmarks
              </a>
            </nav>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <a
              href="https://github.com/akshay264-coder/NexusAI"
              target="_blank"
              rel="noreferrer"
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated transition-colors duration-150"
              aria-label="View NexusAI on GitHub"
            >
              <Github className="h-3.5 w-3.5" strokeWidth={1.75} />
              <span>GitHub</span>
            </a>

            <button
              type="button"
              onClick={toggleTheme}
              className="p-1.5 rounded-md text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated border border-transparent hover:border-nexus-border transition-colors duration-150"
              aria-label={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
              title={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
            >
              {theme === 'light' ? (
                <Moon className="h-4 w-4" strokeWidth={1.75} />
              ) : (
                <Sun className="h-4 w-4" strokeWidth={1.75} />
              )}
            </button>

            <button
              type="button"
              onClick={onOpenAuth}
              className="px-3 py-1.5 rounded-md bg-nexus-surface hover:bg-nexus-elevated border border-nexus-border text-xs font-medium text-nexus-text transition-colors duration-150"
            >
              Sign in
            </button>
          </div>
        </div>
      </header>

      {/* Cold-Start Wake-Up Banner */}
      {serverState === 'waking' && (
        <div className="border-b border-nexus-border bg-nexus-elevated">
          <div
            role="status"
            className="max-w-6xl mx-auto px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3"
          >
            <div className="flex items-center gap-2 text-xs text-nexus-text">
              <span
                className="h-2 w-2 rounded-full bg-[var(--status-warning)] animate-pulse shrink-0"
                aria-hidden="true"
              />
              <span>
                <strong className="font-semibold">Waking up demo server</strong> — ~30–60s on free tier. Retrying automatically...
              </span>
            </div>
            <button
              type="button"
              onClick={onRetryHealth}
              className="px-2.5 py-1 rounded-md bg-nexus-surface hover:bg-nexus-hover border border-nexus-border text-xs font-medium text-nexus-text transition-colors duration-150"
            >
              Retry now
            </button>
          </div>
        </div>
      )}

      <main id="top" className="flex-1">
        {/* Hero Section */}
        <section className="border-b border-nexus-border bg-nexus-surface">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-14 sm:py-20">
            <div className="max-w-3xl space-y-6">
              <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded border border-nexus-border bg-nexus-elevated text-[11px] font-medium text-nexus-muted tracking-wide">
                <span
                  className="h-1.5 w-1.5 rounded-full bg-[var(--status-positive)] shrink-0"
                  aria-hidden="true"
                />
                <span>Multi-Agent Decision Intelligence · RAG + Knowledge Graph</span>
              </div>

              <h1 className="text-3xl sm:text-5xl font-semibold tracking-tight text-nexus-text leading-[1.1]">
                Enterprise Risk &amp; Financial Analytics — With Zero LLM Math Guesswork.
              </h1>

              <p className="text-sm sm:text-base text-nexus-muted leading-relaxed max-w-2xl">
                NexusAI pairs deterministic financial and supply-chain engines with an entity-resolved Knowledge Graph and critic-verified multi-agent RAG — turning raw CSVs and risk memos into cited executive reports.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={onLaunchDemo}
                  disabled={demoLaunching}
                  className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-md bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText text-xs sm:text-[13px] font-medium transition-colors duration-150 disabled:opacity-60"
                >
                  {demoLaunching ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={2} />
                      <span>Launching workspace...</span>
                    </>
                  ) : (
                    <>
                      <span>
                        {demoLoginEnabled === false
                          ? 'Sign in to Workspace'
                          : 'Launch Live Workspace (Instant Demo)'}
                      </span>
                      <ArrowRight className="h-3.5 w-3.5" strokeWidth={2} />
                    </>
                  )}
                </button>

                <button
                  type="button"
                  onClick={onOpenAuth}
                  className="inline-flex items-center justify-center px-4 py-2.5 rounded-md bg-nexus-surface hover:bg-nexus-elevated border border-nexus-border text-xs sm:text-[13px] font-medium text-nexus-text transition-colors duration-150"
                >
                  Sign in with Account
                </button>
              </div>

              {demoError && (
                <div
                  role="alert"
                  className="max-w-xl rounded-md bg-[var(--status-warning-bg)] border border-[var(--status-warning-border)] px-3.5 py-2 text-xs text-nexus-text leading-relaxed"
                >
                  {demoError}
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Section 2: How NexusAI Works */}
        <section id="how-it-works" className="border-b border-nexus-border">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12 sm:py-14 space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-2">
              <div>
                <p className="text-[11px] font-mono uppercase tracking-wider text-nexus-muted">
                  Architecture
                </p>
                <h2 className="text-lg sm:text-xl font-semibold tracking-tight text-nexus-text mt-1">
                  How NexusAI Works
                </h2>
              </div>
              <p className="text-xs text-nexus-muted max-w-md">
                Deterministic Python calculations handle every ratio and dollar delta; agents synthesize, verify, and explain with traceable sources.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-stretch">
              {ARCHITECTURE_STEPS.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <div key={item.step} className="relative flex items-stretch">
                    <div className="w-full rounded-lg bg-nexus-surface border border-nexus-border p-4 flex flex-col gap-3">
                      <div className="flex items-center justify-between">
                        <span className="h-7 w-7 rounded-md bg-nexus-elevated border border-nexus-border inline-flex items-center justify-center text-nexus-text">
                          <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
                        </span>
                        <span className="font-mono text-[11px] text-nexus-muted tabular-nums">
                          {item.step}
                        </span>
                      </div>
                      <div className="space-y-1">
                        <h3 className="text-[13px] font-semibold text-nexus-text tracking-tight">
                          {item.title}
                        </h3>
                        <p className="text-xs text-nexus-muted leading-relaxed">
                          {item.desc}
                        </p>
                      </div>
                    </div>

                    {idx < ARCHITECTURE_STEPS.length - 1 && (
                      <div
                        className="hidden md:flex items-center justify-center -mx-2.5 z-10 pointer-events-none"
                        aria-hidden="true"
                      >
                        <span className="h-5 w-5 rounded-full bg-nexus-canvas border border-nexus-border inline-flex items-center justify-center text-nexus-muted">
                          <ArrowRight className="h-3 w-3" strokeWidth={1.75} />
                        </span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* Section 3: Verified Results Proof Strip */}
        <section id="benchmarks" className="bg-nexus-surface">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12 sm:py-14 space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-2">
              <div>
                <p className="text-[11px] font-mono uppercase tracking-wider text-nexus-muted inline-flex items-center gap-1.5">
                  <BarChart3 className="h-3 w-3" strokeWidth={1.75} />
                  Verified Proof
                </p>
                <h2 className="text-lg sm:text-xl font-semibold tracking-tight text-nexus-text mt-1">
                  Measured Evaluation &amp; Test Baseline
                </h2>
              </div>
              <a
                href="https://github.com/akshay264-coder/NexusAI/blob/main/docs/BENCHMARK_RESULTS.md"
                target="_blank"
                rel="noreferrer"
                className="text-xs font-medium text-nexus-muted hover:text-nexus-text transition-colors duration-150 inline-flex items-center gap-1"
              >
                <span>View full benchmark report</span>
                <ArrowRight className="h-3 w-3" strokeWidth={1.75} />
              </a>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-nexus-border rounded-lg overflow-hidden divide-y sm:divide-y-0 sm:divide-x divide-nexus-border bg-nexus-canvas">
              {PROOF_METRICS.map((m) => (
                <div key={m.label} className="p-5 flex flex-col gap-1.5 bg-nexus-surface">
                  <div className="text-xl sm:text-2xl font-semibold tracking-tight text-nexus-text tabular-nums">
                    {m.value}
                  </div>
                  <div className="text-xs font-medium text-nexus-text">
                    {m.label}
                  </div>
                  <p className="text-[11px] text-nexus-muted leading-relaxed">
                    {m.detail}
                  </p>
                </div>
              ))}
            </div>

            <p className="text-[11px] text-nexus-muted leading-relaxed">
              Metrics above come from the 33-case synthetic evaluation suite (<span className="font-mono">nexus_benchmark_v1</span>) executed in deterministic CI mode; live hosted LLM token usage and USD API cost are reported as <span className="font-mono">N/A</span> when running offline.
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-nexus-border bg-nexus-canvas">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-nexus-muted">
          <span>NexusAI · Open-Source Multi-Agent Financial &amp; Supply Chain Risk Intelligence</span>
          <span>Synthetic demonstration fixtures disclosed · MIT License</span>
        </div>
      </footer>
    </div>
  );
};
