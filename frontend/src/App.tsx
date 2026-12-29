import React, { Suspense, lazy, useEffect, useState } from 'react';
import { Sidebar, NAV_ITEMS } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { CommandPalette } from './components/layout/CommandPalette';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { Button, OverviewSkeleton, PageSkeleton, ToastProvider } from './components/common/UI';
import { AuthModal, AuthUser } from './components/auth/AuthModal';
import { ThemeProvider } from './context/ThemeContext';
import { api, getStoredAccessToken } from './services/api';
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

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>('overview');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [llmConfig, setLlmConfig] = useState<LLMConfigSnapshot | null>(null);
  const [llmSaving, setLlmSaving] = useState(false);
  const [backendOnline, setBackendOnline] = useState(true);
  const [serverState, setServerState] = useState<'checking' | 'ready' | 'waking'>('checking');
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const [sessionVersion, setSessionVersion] = useState(0);
  const [graphRefreshVersion, setGraphRefreshVersion] = useState(0);
  const [pendingRunId, setPendingRunId] = useState<string | null>(null);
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
    setSessionVersion((v) => v + 1);
  };

  const handleAuthenticated = (authUser: AuthUser) => {
    setUser(authUser);
    setAuthRequired(false);
    setSessionVersion((v) => v + 1);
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
    } catch {
      setActiveTab('reports');
    }
  };

  const activeNav = NAV_ITEMS.find((i) => i.id === activeTab);
  const activeTitle = activeNav?.label || 'NexusAI';

  return (
    <ThemeProvider>
      <ToastProvider>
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
                    />
                  )}
                  {activeTab === 'financial' && <FinancialPage />}
                  {activeTab === 'suppliers' && <SuppliersPage />}
                  {activeTab === 'operations' && <OperationsPage />}
                  {activeTab === 'graph' && <KnowledgeGraphPage refreshVersion={graphRefreshVersion} />}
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
      </ToastProvider>
    </ThemeProvider>
  );
};
