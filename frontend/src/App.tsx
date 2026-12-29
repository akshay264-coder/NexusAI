import React, { Suspense, lazy, useEffect, useState } from 'react';
import { CheckCircle2, X } from 'lucide-react';
import { Sidebar, NAV_ITEMS } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { CommandPalette } from './components/layout/CommandPalette';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { Button, OverviewSkeleton, PageSkeleton, ToastProvider } from './components/common/UI';
import { AuthModal, AuthUser } from './components/auth/AuthModal';
import { LandingView } from './components/landing/LandingView';
import { ThemeProvider } from './context/ThemeContext';
import { api, ApiError, getStoredAccessToken } from './services/api';
import { HealthStatus, LLMConfigSnapshot, LLMConfigUpdatePayload, LLMMode, NavTab } from './types';

// Route-level code splitting to keep initial entry bundle lean
const OverviewPage = lazy(() => import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage })));
const InvestigationsPage = lazy(() => import('./pages/InvestigationsPage').then((m) => ({ default: m.InvestigationsPage })));
const FinancialPage = lazy(() => import('./pages/FinancialPage').then((m) => ({ default: m.FinancialPage })));
const SuppliersPage = lazy(() => import('./pages/SuppliersPage').then((m) => ({ default: m.SuppliersPage })));
const OperationsPage = lazy(() => import('./pages/OperationsPage').then((m) => ({ default: m.OperationsPage })));
const KnowledgeGraphPage = lazy(() => import('./pages/KnowledgeGraphPage').then((m) => ({ default: m.KnowledgeGraphPage })));
const ScenarioLabPage = lazy(() => import('./pages/ScenarioLabPage').then((m) => ({ default: m.ScenarioLabPage })));
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const DataSourcesPage = lazy(() => import('./pages/DataSourcesPage').then((m) => ({ default: m.DataSourcesPage })));
const EvaluationPage = lazy(() => import('./pages/EvaluationPage').then((m) => ({ default: m.EvaluationPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));

const DEMO_GUIDE_KEY = 'nexusai_demo_guide_v1';

interface DemoGuideState {
  dismissed: boolean;
  steps: {
    investigate: boolean;
    graph: boolean;
    scenario: boolean;
  };
}

function loadDemoGuide(): DemoGuideState {
  try {
    const raw = localStorage.getItem(DEMO_GUIDE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        dismissed: Boolean(parsed?.dismissed),
        steps: {
          investigate: Boolean(parsed?.steps?.investigate),
          graph: Boolean(parsed?.steps?.graph),
          scenario: Boolean(parsed?.steps?.scenario),
        },
      };
    }
  } catch {
    // ignore storage errors
  }
  return { dismissed: false, steps: { investigate: false, graph: false, scenario: false } };
}

export interface AppProps {
  initialView?: 'auto' | 'workspace' | 'landing';
}

export const App: React.FC<AppProps> = ({ initialView = 'auto' }) => {
  const [activeTab, setActiveTab] = useState<NavTab>('overview');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [llmConfig, setLlmConfig] = useState<LLMConfigSnapshot | null>(null);
  const [llmSaving, setLlmSaving] = useState(false);
  const [backendOnline, setBackendOnline] = useState(true);
  const [serverState, setServerState] = useState<'checking' | 'ready' | 'waking'>('checking');
  const [user, setUser] = useState<AuthUser | null>(null);
  const [demoLoginEnabled, setDemoLoginEnabled] = useState<boolean | null>(null);
  const [demoLaunching, setDemoLaunching] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [workspaceUnlocked, setWorkspaceUnlocked] = useState(initialView === 'workspace');
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const [sessionVersion, setSessionVersion] = useState(0);
  const [graphRefreshVersion, setGraphRefreshVersion] = useState(0);
  const [pendingRunId, setPendingRunId] = useState<string | null>(null);
  const [pendingInvestigationEntity, setPendingInvestigationEntity] = useState<{
    id: string;
    name: string;
    nodeType: string;
  } | null>(null);
  const [demoGuide, setDemoGuide] = useState<DemoGuideState>(loadDemoGuide);
  const [reportContext, setReportContext] = useState<{
    snapshotAId?: string;
    snapshotBId?: string;
    title?: string;
  } | null>(null);

  const probeBackendRef = React.useRef<(() => void) | null>(null);

  useEffect(() => {
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let attempts = 0;

    const loadAuxiliary = () => {
      if (typeof api.fetchBootstrapStatus === 'function') {
        api
          .fetchBootstrapStatus()
          .then((res) => {
            if (!cancelled) {
              setDemoLoginEnabled(Boolean(res?.demo_login_enabled));
            }
          })
          .catch(() => {
            // leave null when unreachable
          });
      }

      if (typeof api.fetchLLMConfig === 'function') {
        api
          .fetchLLMConfig(true)
          .then((cfg) => {
            if (!cancelled) setLlmConfig(cfg);
          })
          .catch(() => {
            // leave null if offline
          });
      }

      if (getStoredAccessToken() && typeof api.fetchMe === 'function') {
        api
          .fetchMe()
          .then((u) => {
            if (!cancelled) {
              setUser(u as AuthUser);
              setAuthRequired(false);
            }
          })
          .catch(() => {
            if (!cancelled) setUser(null);
          });
      }
    };

    const probeHealth = () => {
      attempts += 1;
      let timedOut = false;
      const timeoutId = setTimeout(() => {
        timedOut = true;
        if (!cancelled) {
          setServerState('waking');
          setBackendOnline(false);
        }
      }, 6000);

      api
        .fetchHealth()
        .then((h) => {
          clearTimeout(timeoutId);
          if (cancelled) return;
          const wasWaking = timedOut || attempts > 1;
          setHealth(h);
          setBackendOnline(true);
          setServerState('ready');
          if (retryTimer) {
            clearTimeout(retryTimer);
            retryTimer = null;
          }
          loadAuxiliary();
          if (wasWaking) {
            setSessionVersion((v) => v + 1);
          }
        })
        .catch(() => {
          clearTimeout(timeoutId);
          if (cancelled) return;
          setBackendOnline(false);
          setServerState('waking');
          if (attempts < 20 && !retryTimer) {
            retryTimer = setTimeout(() => {
              retryTimer = null;
              probeHealth();
            }, 4000);
          }
        });
    };

    probeBackendRef.current = () => {
      if (retryTimer) {
        clearTimeout(retryTimer);
        retryTimer = null;
      }
      probeHealth();
    };

    probeHealth();

    const onAuthRequired = () => setAuthRequired(true);
    const onShortcut = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCmdOpen((prev) => !prev);
      }
    };
    window.addEventListener('nexus:auth-required', onAuthRequired);
    window.addEventListener('keydown', onShortcut);
    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
      window.removeEventListener('nexus:auth-required', onAuthRequired);
      window.removeEventListener('keydown', onShortcut);
    };
  }, []);

  const handleLogout = async () => {
    if (typeof api.logout === 'function') {
      await api.logout();
    }
    setUser(null);
    if (initialView === 'auto') {
      setWorkspaceUnlocked(false);
    }
    setSessionVersion((v) => v + 1);
  };

  const handleAuthenticated = (authUser: AuthUser) => {
    setUser(authUser);
    setAuthRequired(false);
    setDemoError(null);
    setWorkspaceUnlocked(true);
    setSessionVersion((v) => v + 1);
  };

  const handleLaunchDemo = async () => {
    if (serverState === 'waking') {
      setDemoError(
        'Demo server is still waking up (~30–60s on free tier). Retrying automatically...'
      );
      probeBackendRef.current?.();
      return;
    }
    if (serverState === 'ready' && demoLoginEnabled === false) {
      setAuthModalOpen(true);
      return;
    }
    if (typeof api.demoLogin !== 'function') {
      setAuthModalOpen(true);
      return;
    }
    setDemoLaunching(true);
    setDemoError(null);
    try {
      const res = await api.demoLogin();
      handleAuthenticated(res.user as unknown as AuthUser);
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setDemoLoginEnabled(false);
        setAuthModalOpen(true);
      } else {
        setServerState('waking');
        setDemoError(
          'Demo server is waking up (~30–60s on free tier). Retrying automatically...'
        );
        probeBackendRef.current?.();
      }
    } finally {
      setDemoLaunching(false);
    }
  };

  const handleRefreshLLMConfig = async () => {
    if (typeof api.fetchLLMConfig !== 'function') return;
    try {
      const cfg = await api.fetchLLMConfig(true);
      setLlmConfig(cfg);
    } catch {
      // keep existing snapshot
    }
  };

  const handleUpdateLLMConfig = async (payload: LLMConfigUpdatePayload) => {
    if (typeof api.updateLLMConfig !== 'function') return;
    setLlmSaving(true);
    try {
      const next = await api.updateLLMConfig(payload);
      setLlmConfig(next);
      const h = await api.fetchHealth().catch(() => null);
      if (h) setHealth(h);
    } finally {
      setLlmSaving(false);
    }
  };

  const canSwitchLLM = !user || user.role === 'ADMIN' || user.role === 'ANALYST';

  const markGuideStep = (step: keyof DemoGuideState['steps']) => {
    setDemoGuide((prev) => {
      if (prev.steps[step]) return prev;
      const next = { ...prev, steps: { ...prev.steps, [step]: true } };
      try {
        localStorage.setItem(DEMO_GUIDE_KEY, JSON.stringify(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const dismissGuide = () => {
    setDemoGuide((prev) => {
      const next = { ...prev, dismissed: true };
      try {
        localStorage.setItem(DEMO_GUIDE_KEY, JSON.stringify(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  useEffect(() => {
    if (activeTab === 'investigations') markGuideStep('investigate');
    else if (activeTab === 'graph') markGuideStep('graph');
    else if (activeTab === 'scenarios' || activeTab === 'reports') markGuideStep('scenario');
  }, [activeTab]);

  const handleQuickExport = async (format: 'pdf' | 'md' | 'csv') => {
    markGuideStep('scenario');
    try {
      const { blob, filename } = await api.exportReport({
        format,
        title: reportContext?.title || 'NexusAI Executive Risk Brief',
        snapshot_a_id: reportContext?.snapshotAId || null,
        snapshot_b_id: reportContext?.snapshotBId || null,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setActiveTab('reports');
    }
  };

  const activeNav = NAV_ITEMS.find((i) => i.id === activeTab);
  const activeTitle = activeNav?.label || 'NexusAI';

  const showLanding =
    initialView === 'landing' || (initialView === 'auto' && !user && !workspaceUnlocked);

  return (
    <ThemeProvider>
      <ToastProvider>
        {showLanding ? (
          <>
            <LandingView
              serverState={serverState}
              demoLoginEnabled={demoLoginEnabled}
              demoLaunching={demoLaunching}
              demoError={demoError}
              onLaunchDemo={handleLaunchDemo}
              onOpenAuth={() => setAuthModalOpen(true)}
              onRetryHealth={() => probeBackendRef.current?.()}
            />
            <AuthModal
              open={authModalOpen}
              onClose={() => setAuthModalOpen(false)}
              onAuthenticated={handleAuthenticated}
            />
          </>
        ) : (
        <div className="min-h-screen bg-nexus-canvas flex text-nexus-text transition-colors duration-150">
          <Sidebar
            activeTab={activeTab}
            setActiveTab={setActiveTab}
            collapsed={collapsed}
            setCollapsed={setCollapsed}
            mobileOpen={mobileOpen}
            setMobileOpen={setMobileOpen}
            demoMode={health?.demo_mode ?? true}
            backendOnline={backendOnline}
            user={user}
            onOpenAuth={() => setAuthModalOpen(true)}
            onLogout={handleLogout}
          />

          <div
            className={`flex-1 flex flex-col min-w-0 min-h-screen transition-all duration-150 ${
              collapsed ? 'lg:ml-16' : 'lg:ml-[240px]'
            }`}
          >
            <Header
              health={health}
              backendOnline={backendOnline}
              activeTabTitle={activeTitle}
              activeGroup={activeNav?.group}
              activeDescription={activeNav?.description}
              onOpenMobileMenu={() => setMobileOpen(true)}
              onOpenCommandPalette={() => setCmdOpen(true)}
              user={user}
              onOpenAuth={() => setAuthModalOpen(true)}
              onLogout={handleLogout}
              llmConfig={llmConfig}
              llmSaving={llmSaving}
              canSwitchLLM={Boolean(user && canSwitchLLM)}
              onSwitchLLMMode={(mode) => {
                if (!user) {
                  setAuthModalOpen(true);
                  return;
                }
                handleUpdateLLMConfig({ mode }).catch(() => {});
              }}
              onOpenSettings={() => setActiveTab('settings')}
            />

            <main className="flex-1 p-4 sm:p-6 overflow-y-auto">
              {!demoGuide.dismissed && (
                <div
                  aria-label="3-step demo guide"
                  className="mb-4 max-w-7xl mx-auto rounded-md bg-nexus-surface border border-nexus-border px-3.5 py-2 flex flex-wrap items-center justify-between gap-2"
                >
                  <div className="flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="font-mono uppercase tracking-wider text-nexus-muted mr-1">
                      Quick Tour
                    </span>
                    {[
                      {
                        key: 'investigate' as const,
                        tab: 'investigations' as NavTab,
                        label: '1. Run AI Investigation',
                      },
                      {
                        key: 'graph' as const,
                        tab: 'graph' as NavTab,
                        label: '2. Inspect Risk Graph',
                      },
                      {
                        key: 'scenario' as const,
                        tab: 'scenarios' as NavTab,
                        label: '3. Compare Scenarios & Export PDF',
                      },
                    ].map((s, idx) => {
                      const done = demoGuide.steps[s.key];
                      return (
                        <React.Fragment key={s.key}>
                          <button
                            type="button"
                            onClick={() => setActiveTab(s.tab)}
                            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded border transition-colors duration-150 ${
                              done
                                ? 'bg-[var(--status-positive-bg)] border-[var(--status-positive-border)] text-nexus-text'
                                : 'bg-nexus-elevated hover:bg-nexus-hover border-nexus-border text-nexus-muted hover:text-nexus-text'
                            }`}
                          >
                            {done && (
                              <CheckCircle2
                                className="h-3 w-3 text-[var(--status-positive)] shrink-0"
                                strokeWidth={2}
                              />
                            )}
                            <span>{s.label}</span>
                          </button>
                          {idx < 2 && (
                            <span className="text-nexus-muted hidden sm:inline" aria-hidden="true">
                              →
                            </span>
                          )}
                        </React.Fragment>
                      );
                    })}
                    {demoGuide.steps.investigate &&
                      demoGuide.steps.graph &&
                      demoGuide.steps.scenario && (
                        <span className="ml-1 font-mono text-[10px] text-[var(--status-positive)]">
                          Tour complete
                        </span>
                      )}
                  </div>
                  <button
                    type="button"
                    onClick={dismissGuide}
                    aria-label="Dismiss demo guide"
                    className="p-1 rounded text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated transition-colors duration-150"
                  >
                    <X className="h-3.5 w-3.5" strokeWidth={1.75} />
                  </button>
                </div>
              )}

              {serverState === 'waking' && (
                <div
                  role="status"
                  className="mb-4 max-w-7xl mx-auto rounded-md bg-nexus-elevated border border-nexus-border px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-2 text-xs text-nexus-text leading-relaxed">
                    <span
                      className="h-2 w-2 rounded-full bg-[var(--status-warning)] animate-pulse shrink-0"
                      aria-hidden="true"
                    />
                    <span>
                      <strong className="font-semibold">Waking up demo server</strong> — ~30–60s on free tier. Retrying automatically...
                    </span>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => probeBackendRef.current?.()}
                  >
                    Retry now
                  </Button>
                </div>
              )}

              {authRequired && !user && serverState !== 'waking' && (
                <div className="mb-5 max-w-7xl mx-auto rounded-md bg-[var(--status-warning-bg)] border border-[var(--status-warning-border)] px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3">
                  <div className="text-xs text-nexus-text leading-relaxed">
                    <strong className="font-semibold">Authentication Required:</strong> Sign in (or register the initial workspace administrator) to query protected NexusAI endpoints.
                  </div>
                  <Button size="sm" onClick={() => setAuthModalOpen(true)}>
                    Sign In / Setup
                  </Button>
                </div>
              )}

              <ErrorBoundary key={`${activeTab}-${sessionVersion}`}>
                <Suspense
                  fallback={
                    activeTab === 'overview' ? (
                      <OverviewSkeleton />
                    ) : (
                      <PageSkeleton message={`Loading ${activeTitle}...`} />
                    )
                  }
                >
                  {activeTab === 'overview' && <OverviewPage onNavigate={setActiveTab} />}
                  {activeTab === 'investigations' && (
                    <InvestigationsPage
                      llmConfig={llmConfig}
                      initialRunId={pendingRunId}
                      onInitialRunConsumed={() => setPendingRunId(null)}
                      prefillEntity={pendingInvestigationEntity}
                      onPrefillConsumed={() => setPendingInvestigationEntity(null)}
                      onInvestigationRun={() => markGuideStep('investigate')}
                    />
                  )}
                  {activeTab === 'financial' && <FinancialPage />}
                  {activeTab === 'suppliers' && <SuppliersPage />}
                  {activeTab === 'operations' && <OperationsPage />}
                  {activeTab === 'graph' && (
                    <KnowledgeGraphPage
                      refreshVersion={graphRefreshVersion}
                      onInspectGraph={() => markGuideStep('graph')}
                      onInvestigateEntity={(entity) => {
                        setPendingInvestigationEntity(entity);
                        markGuideStep('graph');
                        setActiveTab('investigations');
                      }}
                    />
                  )}
                  {activeTab === 'scenarios' && (
                    <ScenarioLabPage
                      onSendToReports={(ctx) => {
                        setReportContext(ctx);
                        setActiveTab('reports');
                      }}
                    />
                  )}
                  {activeTab === 'reports' && (
                    <ReportsPage
                      reportContext={reportContext}
                      llmConfig={llmConfig}
                    />
                  )}
                  {activeTab === 'data-sources' && (
                    <DataSourcesPage onDataSourcesChanged={() => setGraphRefreshVersion((v) => v + 1)} />
                  )}
                  {activeTab === 'evaluation' && <EvaluationPage />}
                  {activeTab === 'settings' && (
                    <SettingsPage
                      user={user}
                      llmConfig={llmConfig}
                      llmSaving={llmSaving}
                      onRefreshLLMConfig={handleRefreshLLMConfig}
                      onUpdateLLMConfig={handleUpdateLLMConfig}
                    />
                  )}
                </Suspense>
              </ErrorBoundary>
            </main>
          </div>

          <CommandPalette
            open={cmdOpen}
            onClose={() => setCmdOpen(false)}
            onNavigate={setActiveTab}
            onOpenAuth={() => setAuthModalOpen(true)}
            canSwitchLLM={Boolean(user && canSwitchLLM)}
            onSwitchLLMMode={(mode: LLMMode) => {
              if (!user) {
                setAuthModalOpen(true);
                return;
              }
              handleUpdateLLMConfig({ mode }).catch(() => {});
            }}
            onOpenRun={(runId) => {
              setPendingRunId(runId);
              setActiveTab('investigations');
            }}
            onExportLatest={handleQuickExport}
          />

          <AuthModal
            open={authModalOpen}
            onClose={() => setAuthModalOpen(false)}
            onAuthenticated={handleAuthenticated}
          />
        </div>
        )}
      </ToastProvider>
    </ThemeProvider>
  );
};
