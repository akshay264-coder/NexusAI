import React from 'react';
import {
  ArrowRight,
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
    title: 'Ingest and resolve',
    desc: 'Upload CSVs, PDFs, or risk memos. Records index into SQL, hybrid vector search, and an entity graph.',
  },
  {
    step: '02',
    title: 'Run deterministic math',
    desc: 'Python engines compute liquidity ratios, supplier HHI, days of supply, and what-if exposure with no LLM arithmetic.',
  },
  {
    step: '03',
    title: 'Verify with a critic',
    desc: 'Domain agents route findings through a critic that checks claims, contradictions, and source coverage.',
  },
  {
    step: '04',
    title: 'Brief leadership',
    desc: 'Stream cited summaries, trace two-hop blast radius, compare scenarios, and export clean PDF briefs.',
  },
];

const PROOF_METRICS = [
  {
    value: '0.36 to 0.97',
    label: 'Overall benchmark score',
    detail: 'Single-agent RAG vs. graph-enhanced multi-agent RAG across 33 cases',
  },
  {
    value: '100%',
    label: 'Numerical accuracy and graph recall',
    detail: 'Deterministic evaluation mode (1.0000 and 1.0000)',
  },
  {
    value: '38 nodes, 59 edges',
    label: 'Supply-chain knowledge graph',
    detail: 'Seeded enterprise topology ready on first boot',
  },
  {
    value: '105 automated tests',
    label: 'Verified baseline',
    detail: '76 backend pytest and 29 frontend Vitest tests',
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
      <header className="sticky top-0 z-20 h-14 bg-nexus-surface border-b border-nexus-border">
        <div className="max-w-6xl mx-auto h-full px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-7 min-w-0">
            <a href="#top" className="flex items-center gap-2 shrink-0">
              <span className="h-6 w-6 rounded-md bg-nexus-btnPrimary text-nexus-btnPrimaryText inline-flex items-center justify-center">
                <Layers className="h-3.5 w-3.5" strokeWidth={2} />
              </span>
              <span className="text-sm font-semibold tracking-tight text-nexus-text">
                NexusAI
              </span>
            </a>

            <nav className="hidden sm:flex items-center gap-6 text-[13px] text-nexus-muted">
              <a href="#how-it-works" className="hover:text-nexus-text transition-colors duration-150">
                How it works
              </a>
              <a href="#benchmarks" className="hover:text-nexus-text transition-colors duration-150">
                Benchmarks
              </a>
            </nav>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <a
              href="https://github.com/akshay264-coder/NexusAI"
              target="_blank"
              rel="noreferrer"
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs text-nexus-muted hover:text-nexus-text transition-colors duration-150"
              aria-label="View NexusAI on GitHub"
            >
              <Github className="h-3.5 w-3.5" strokeWidth={1.75} />
              <span>GitHub</span>
            </a>

            <button
              type="button"
              onClick={toggleTheme}
              className="p-1.5 rounded-md text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated transition-colors duration-150"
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
              className="px-3 py-1.5 rounded-md text-xs font-medium text-nexus-text hover:bg-nexus-elevated border border-nexus-border transition-colors duration-150"
            >
              Sign in
            </button>
          </div>
        </div>
      </header>

      {/* Cold-Start Wake-Up Strip */}
      {serverState === 'waking' && (
        <div className="border-b border-nexus-border bg-nexus-elevated">
          <div
            role="status"
            className="max-w-6xl mx-auto px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs"
          >
            <div className="flex items-center gap-2 text-nexus-text">
              <span
                className="h-2 w-2 rounded-full bg-[var(--status-warning)] animate-pulse shrink-0"
                aria-hidden="true"
              />
              <span>
                <strong className="font-semibold">Waking up demo server</strong> (about 30 to 60s on free tier). Retrying automatically.
              </span>
            </div>
            <button
              type="button"
              onClick={onRetryHealth}
              className="text-xs font-medium text-nexus-accent hover:underline"
            >
              Retry now
            </button>
          </div>
        </div>
      )}

      <main id="top" className="flex-1">
        {/* Balanced 2-Column Hero */}
        <section className="bg-nexus-surface border-b border-nexus-border">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-14 sm:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
            <div className="lg:col-span-6 space-y-6">
              <h1 className="text-3xl sm:text-[44px] font-semibold tracking-tight text-nexus-text leading-[1.12]">
                Supply-chain risk analysis that checks its own math.
              </h1>

              <p className="text-[15px] text-nexus-muted leading-relaxed max-w-xl">
                Connect supplier disruptions directly to working capital and revenue exposure. Deterministic Python engines handle the numbers while cited agents write the brief.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={onLaunchDemo}
                  disabled={demoLaunching}
                  className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-md bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText text-[13px] font-medium transition-colors duration-150 disabled:opacity-60"
                >
                  {demoLaunching ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={2} />
                      <span>Opening demo...</span>
                    </>
                  ) : (
                    <>
                      <span>
                        {demoLoginEnabled === false ? 'Sign in to workspace' : 'Open live demo'}
                      </span>
                      <ArrowRight className="h-3.5 w-3.5" strokeWidth={2} />
                    </>
                  )}
                </button>

                <button
                  type="button"
                  onClick={onOpenAuth}
                  className="inline-flex items-center justify-center px-4 py-2.5 rounded-md text-[13px] font-medium text-nexus-text hover:bg-nexus-elevated border border-nexus-border transition-colors duration-150"
                >
                  Sign in
                </button>
              </div>

              {demoError && (
                <div
                  role="alert"
                  className="max-w-lg border-l-2 border-[var(--status-warning)] pl-3 py-1 text-xs text-nexus-text leading-relaxed"
                >
                  {demoError}
                </div>
              )}
            </div>

            {/* Flat Realistic SUP-001 Live Product Preview */}
            <div className="lg:col-span-6">
              <div
                aria-label="Live preview of SUP-001 semiconductor disruption scenario"
                className="rounded-xl bg-nexus-canvas border border-nexus-border overflow-hidden"
              >
                <div className="px-5 py-3.5 bg-nexus-surface border-b border-nexus-border flex items-center justify-between gap-3">
                  <div className="min-w-0 flex items-center gap-2.5">
                    <span className="font-mono text-xs font-semibold text-nexus-text tabular-nums">
                      SUP-001
                    </span>
                    <span className="text-sm font-medium text-nexus-text truncate">
                      Pacific Silicon Foundry
                    </span>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-[var(--status-critical-bg)] text-[var(--status-critical)] border border-[var(--status-critical-border)] text-[10px] font-semibold uppercase tracking-wide shrink-0">
                    Critical
                  </span>
                </div>

                <div className="p-5 space-y-5">
                  {/* Buffer Comparison Bar */}
                  <div className="space-y-2.5">
                    <div className="flex items-baseline justify-between gap-2 text-xs">
                      <span className="font-medium text-nexus-text">Inventory cover vs. outage</span>
                      <span className="font-mono font-semibold text-[var(--status-critical)] tabular-nums">
                        14d shortfall
                      </span>
                    </div>

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between text-[11px] text-nexus-muted">
                        <span>Current inventory cover</span>
                        <span className="font-mono text-nexus-text tabular-nums">16 days</span>
                      </div>
                      <div className="h-2 rounded-full bg-nexus-surface border border-nexus-border overflow-hidden">
                        <div
                          className="h-full bg-[var(--status-warning)] rounded-full"
                          style={{ width: '53.3%' }}
                        />
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between text-[11px] text-nexus-muted">
                        <span>Simulated supplier outage</span>
                        <span className="font-mono text-nexus-text tabular-nums">30 days</span>
                      </div>
                      <div className="h-2 rounded-full bg-nexus-surface border border-nexus-border overflow-hidden">
                        <div
                          className="h-full bg-[var(--status-critical)] rounded-full"
                          style={{ width: '100%' }}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Compact Dependency Chain */}
                  <div className="pt-4 border-t border-nexus-border space-y-2">
                    <div className="text-[11px] font-medium text-nexus-muted">
                      Two-hop downstream path
                    </div>
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-mono px-2 py-1 rounded bg-nexus-surface border border-nexus-borderStrong text-nexus-text tabular-nums">
                        SUP-001
                      </span>
                      <ArrowRight className="h-3.5 w-3.5 text-nexus-muted shrink-0" strokeWidth={1.75} aria-hidden="true" />
                      <span className="font-mono px-2 py-1 rounded bg-nexus-surface border border-nexus-border text-nexus-text tabular-nums">
                        PART-MCU-88
                      </span>
                      <ArrowRight className="h-3.5 w-3.5 text-nexus-muted shrink-0" strokeWidth={1.75} aria-hidden="true" />
                      <span className="font-mono px-2 py-1 rounded bg-nexus-surface border border-nexus-border text-nexus-text tabular-nums">
                        INV-PART-MCU-88
                      </span>
                    </div>
                  </div>

                  {/* Cited Memo Snippet */}
                  <div className="pt-4 border-t border-nexus-border space-y-1.5">
                    <div className="flex items-center justify-between text-[11px] text-nexus-muted">
                      <span className="font-mono text-nexus-text">supplier_risk_memo.txt</span>
                      <span className="font-mono tabular-nums">Relevance 96%</span>
                    </div>
                    <p className="text-xs text-nexus-muted leading-relaxed">
                      <span className="inline-flex items-center px-1 mr-1 rounded bg-nexus-surface border border-nexus-border font-mono text-[10px] font-semibold text-nexus-accent">
                        [1]
                      </span>
                      Single-source 5nm wafer supply carries a 45-day reorder lead time. Any foundry halt beyond existing buffer stalls assembly directly.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Open, Border-Minimal How It Works */}
        <section id="how-it-works" className="border-b border-nexus-border">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-14 space-y-8">
            <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-2">
              <h2 className="text-xl font-semibold tracking-tight text-nexus-text">
                How it works
              </h2>
              <p className="text-xs text-nexus-muted max-w-md">
                Deterministic formulas calculate every ratio and dollar delta. Agents explain and verify with source citations.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8">
              {ARCHITECTURE_STEPS.map((item) => (
                <div key={item.step} className="pt-4 border-t border-nexus-borderStrong/80 space-y-2">
                  <span className="font-mono text-[11px] text-nexus-accent tabular-nums">
                    {item.step}
                  </span>
                  <h3 className="text-sm font-semibold text-nexus-text tracking-tight">
                    {item.title}
                  </h3>
                  <p className="text-xs text-nexus-muted leading-relaxed">
                    {item.desc}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Open Verified Benchmark Strip */}
        <section id="benchmarks" className="bg-nexus-surface">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 py-14 space-y-8">
            <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-2">
              <h2 className="text-xl font-semibold tracking-tight text-nexus-text">
                Verified benchmark baseline
              </h2>
              <a
                href="https://github.com/akshay264-coder/NexusAI/blob/main/docs/BENCHMARK_RESULTS.md"
                target="_blank"
                rel="noreferrer"
                className="text-xs font-medium text-nexus-accent hover:underline inline-flex items-center gap-1"
              >
                <span>Read full benchmark report</span>
                <ArrowRight className="h-3 w-3" strokeWidth={1.75} />
              </a>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8">
              {PROOF_METRICS.map((m) => (
                <div key={m.label} className="pt-4 border-t border-nexus-border space-y-1.5">
                  <div className="text-2xl font-semibold tracking-tight text-nexus-text tabular-nums">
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
              Measured on the 33-case synthetic evaluation suite (<span className="font-mono">nexus_benchmark_v1</span>) in deterministic CI mode. Live hosted LLM token counts and USD costs remain <span className="font-mono">N/A</span> offline.
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-nexus-border bg-nexus-canvas">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-nexus-muted">
          <span>NexusAI open-source financial and supply-chain risk intelligence</span>
          <span>Synthetic demo data disclosed. MIT License.</span>
        </div>
      </footer>
    </div>
  );
};
