import React, { Suspense, lazy, useEffect, useState } from 'react';
import { Sidebar, NAV_ITEMS } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { CommandPalette } from './components/layout/CommandPalette';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { Button, OverviewSkeleton, PageSkeleton, ToastProvider } from './components/common/UI';
import { AuthModal, AuthUser } from './components/auth/AuthModal';
import { ThemeProvider } from './context/ThemeContext';
import { api, getStoredAccessToken } from './services/api';
import { HealthStatus, NavTab } from './types';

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
  const [backendOnline, setBackendOnline] = useState(true);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const [sessionVersion, setSessionVersion] = useState(0);

  useEffect(() => {
    api
      .fetchHealth()
      .then((h) => {
        setHealth(h);
        setBackendOnline(true);
      })
      .catch(() => {
        setBackendOnline(false);
      });

    if (getStoredAccessToken() && typeof api.fetchMe === 'function') {
      api
        .fetchMe()
        .then((u) => {
          setUser(u as AuthUser);
          setAuthRequired(false);
        })
        .catch(() => setUser(null));
    }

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
            className={`flex-1 flex flex-col min-w-0 min-h-screen transition-all duration-200 ${
              collapsed ? 'lg:ml-20' : 'lg:ml-64'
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
            />

            <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">
              {authRequired && !user && (
                <div className="mb-5 max-w-7xl mx-auto rounded-xl bg-[var(--status-warning-bg)] border border-[var(--status-warning-border)] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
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
                  {activeTab === 'investigations' && <InvestigationsPage />}
                  {activeTab === 'financial' && <FinancialPage />}
                  {activeTab === 'suppliers' && <SuppliersPage />}
                  {activeTab === 'operations' && <OperationsPage />}
                  {activeTab === 'graph' && <KnowledgeGraphPage />}
                  {activeTab === 'scenarios' && <ScenarioLabPage />}
                  {activeTab === 'reports' && <ReportsPage />}
                  {activeTab === 'data-sources' && <DataSourcesPage />}
                  {activeTab === 'evaluation' && <EvaluationPage />}
                  {activeTab === 'settings' && <SettingsPage user={user} />}
                </Suspense>
              </ErrorBoundary>
            </main>
          </div>

          <CommandPalette
            open={cmdOpen}
            onClose={() => setCmdOpen(false)}
            onNavigate={setActiveTab}
            onOpenAuth={() => setAuthModalOpen(true)}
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
