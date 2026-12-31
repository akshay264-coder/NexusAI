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
import { api, ApiError, getActiveCompanyId, getStoredAccessToken, setActiveCompanyId } from './services/api';
import { CompanyWorkspace, HealthStatus, LLMConfigSnapshot, LLMConfigUpdatePayload, LLMMode, NavTab } from './types';

// Route-level code splitting to keep initial entry bundle lean
const SummaryPage = lazy(() => import('./pages/SummaryPage').then((m) => ({ default: m.SummaryPage })));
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

const TAB_PATHS: Record<NavTab, string> = {
  summary: '/summary',
  overview: '/overview',
  investigations: '/investigations',
  financial: '/financial',
  suppliers: '/suppliers',
  operations: '/operations',
  graph: '/graph',
  scenarios: '/scenarios',
  reports: '/reports',
  'data-sources': '/data-sources',
  evaluation: '/evaluation',
  settings: '/settings',
};

const PATH_TO_TAB: Record<string, NavTab> = Object.entries(TAB_PATHS).reduce(
  (acc, [tab, path]) => {
    acc[path] = tab as NavTab;
    return acc;
  },
  { '/': 'summary' } as Record<string, NavTab>
);

function parseLocationRoute(): { tab: NavTab; entityId: string | null } {
  if (typeof window === 'undefined') {
    return { tab: 'summary', entityId: null };
  }
  const normalized = window.location.pathname.replace(/\/+$/, '') || '/';
  const tab = PATH_TO_TAB[normalized] || 'summary';
  const params = new URLSearchParams(window.location.search);
  const entityId = params.get('entity');
  return { tab, entityId };
}

export interface AppProps {
  initialView?: 'auto' | 'workspace' | 'landing';
}

export const App: React.FC<AppProps> = ({ initialView = 'auto' }) => {
  const initialRoute = parseLocationRoute();
  const [activeTab, setActiveTabState] = useState<NavTab>(initialRoute.tab);
  const [graphFocusEntityId, setGraphFocusEntityId] = useState<string | null>(initialRoute.entityId);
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
  const [companies, setCompanies] = useState<CompanyWorkspace[]>([]);
  const [activeCompany, setActiveCompany] = useState<CompanyWorkspace | null>(null);
  const [cloudConsentModalOpen, setCloudConsentModalOpen] = useState(false);
  const [pendingCloudMode, setPendingCloudMode] = useState(false);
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

  const setActiveTab = (
    tab: NavTab,
    options?: { replace?: boolean; entityId?: string | null }
  ) => {
    setActiveTabState(tab);
    const nextEntity =
      options && 'entityId' in options ? options.entityId ?? null : tab === 'graph' ? graphFocusEntityId : null;
    if (tab === 'graph') {
      setGraphFocusEntityId(nextEntity);
    } else if (options && 'entityId' in options) {
      setGraphFocusEntityId(null);
    }

    if (typeof window !== 'undefined') {
      const basePath = TAB_PATHS[tab];
      const nextUrl =
        tab === 'graph' && nextEntity
          ? `${basePath}?entity=${encodeURIComponent(nextEntity)}`
          : basePath;
      const currentUrl = `${window.location.pathname}${window.location.search}`;
      if (currentUrl !== nextUrl) {
        if (options?.replace) {
          window.history.replaceState({ tab, entityId: nextEntity }, '', nextUrl);
        } else {
          window.history.pushState({ tab, entityId: nextEntity }, '', nextUrl);
        }
      }
    }
  };

  useEffect(() => {
    const onPopState = () => {
      const parsed = parseLocationRoute();
      setActiveTabState(parsed.tab);
      setGraphFocusEntityId(parsed.entityId);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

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

  const loadCompanies = async () => {
    if (typeof api.fetchCompanies !== 'function') return;
    try {
      const list = await api.fetchCompanies();
      setCompanies(list);
      const savedId = getActiveCompanyId();
      const chosen = list.find((c) => c.id === savedId) || list[0] || null;
      setActiveCompany(chosen);
      if (chosen) setActiveCompanyId(chosen.id);
    } catch {
      // keep existing state when unauthenticated
    }
  };

  useEffect(() => {
    if (user) {
      loadCompanies();
    } else {
      setCompanies([]);
      setActiveCompany(null);
      setActiveCompanyId(null);
    }
  }, [user]);

  const handleSelectCompany = (companyId: string) => {
    const found = companies.find((c) => c.id === companyId) || null;
    setActiveCompany(found);
    setActiveCompanyId(companyId);
    setPendingInvestigationEntity(null);
    setReportContext(null);
    setSessionVersion((v) => v + 1);
    setGraphRefreshVersion((v) => v + 1);
  };

  const handleCreateCompany = async (name: string, currency: string) => {
    const created = await api.createCompany({ name, default_currency: currency });
    setCompanies((prev) => [...prev, created]);
    setActiveCompany(created);
    setActiveCompanyId(created.id);
    setSessionVersion((v) => v + 1);
    setGraphRefreshVersion((v) => v + 1);
    setActiveTab('data-sources');
  };

  const handleApproveCloudConsent = async () => {
    if (!activeCompany || typeof api.setCompanyCloudConsent !== 'function') return;
    try {
      const updated = await api.setCompanyCloudConsent(activeCompany.id, true);
      setActiveCompany(updated);
      setCompanies((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setCloudConsentModalOpen(false);
      if (pendingCloudMode) {
        setPendingCloudMode(false);
        await handleUpdateLLMConfig({ mode: 'cloud' });
      }
    } catch {
      setCloudConsentModalOpen(false);
    }
  };

  const handleUpdateLLMConfig = async (payload: LLMConfigUpdatePayload) => {
    if (payload.mode === 'cloud' && activeCompany && !activeCompany.is_demo && !activeCompany.cloud_ai_consent) {
      setPendingCloudMode(true);
      setCloudConsentModalOpen(true);
      return;
    }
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

  const handleQuickExport = async (format: 'pdf' | 'md' | 'csv') => {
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
      markGuideStep('scenario');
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
              companies={companies}
              activeCompany={activeCompany}
              onSelectCompany={handleSelectCompany}
              onCreateCompany={handleCreateCompany}
            />

            <main className="flex-1 overflow-y-auto">
              {!demoGuide.dismissed && (
                <div
                  aria-label="3-step demo guide"
                  className="bg-nexus-surface border-b border-nexus-border px-4 sm:px-6 py-2"
                >
                  <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
                      <span className="text-[11px] font-medium text-nexus-muted">
                        Quick tour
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
                      ].map((s) => {
                        const done = demoGuide.steps[s.key];
                        return (
                          <button
                            key={s.key}
                            type="button"
                            onClick={() => setActiveTab(s.tab)}
                            className={`inline-flex items-center gap-1.5 transition-colors duration-150 ${
                              done
                                ? 'text-nexus-text font-medium'
                                : 'text-nexus-muted hover:text-nexus-accent'
                            }`}
                          >
                            {done && (
                              <CheckCircle2
                                className="h-3.5 w-3.5 text-[var(--status-positive)] shrink-0"
                                strokeWidth={2}
                              />
                            )}
                            <span>{s.label}</span>
                          </button>
                        );
                      })}
                      {demoGuide.steps.investigate &&
                        demoGuide.steps.graph &&
                        demoGuide.steps.scenario && (
                          <span className="text-[11px] font-medium text-[var(--status-positive)]">
                            Complete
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
                </div>
              )}

              <div className="p-4 sm:p-6">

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
                  {activeTab === 'summary' && (
                    <SummaryPage onNavigate={(tab) => setActiveTab(tab)} />
                  )}
                  {activeTab === 'overview' && (
                    <OverviewPage
                      onNavigate={(tab, options) => setActiveTab(tab, options)}
                    />
                  )}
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
                      focusEntityId={graphFocusEntityId}
                      onFocusEntityConsumed={() => {}}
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
                      onScenarioCompleted={() => markGuideStep('scenario')}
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
                      onExportCompleted={() => markGuideStep('scenario')}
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
              </div>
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

          {cloudConsentModalOpen && activeCompany && (
            <div
              role="dialog"
              aria-modal="true"
              aria-label="Approve cloud AI data sharing"
              className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
              onClick={() => {
                setCloudConsentModalOpen(false);
                setPendingCloudMode(false);
              }}
            >
              <div
                className="w-full max-w-md rounded-xl bg-nexus-surface border border-nexus-border p-5 space-y-4"
                style={{ boxShadow: 'var(--shadow-popover)' }}
                onClick={(e) => e.stopPropagation()}
              >
                <div className="space-y-1.5">
                  <h2 className="text-sm font-semibold text-nexus-text">
                    Send {activeCompany.name} data to cloud AI?
                  </h2>
                  <p className="text-xs text-nexus-muted leading-relaxed">
                    NexusAI keeps company files local by default (Demo deterministic engine or local Ollama). Switching to a cloud AI provider sends retrieved excerpts and calculated metrics outside this machine.
                  </p>
                </div>
                <div className="flex items-center justify-end gap-2 pt-2 border-t border-nexus-border">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      setCloudConsentModalOpen(false);
                      setPendingCloudMode(false);
                    }}
                  >
                    Keep data local
                  </Button>
                  <Button size="sm" onClick={handleApproveCloudConsent}>
                    Approve cloud AI
                  </Button>
                </div>
              </div>
            </div>
          )}
        </div>
        )}
      </ToastProvider>
    </ThemeProvider>
  );
};
