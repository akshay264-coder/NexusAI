import React, { Suspense, lazy, useEffect, useState } from 'react';
import { Sidebar, NAV_ITEMS } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { LoadingState } from './components/common/UI';
import { AuthModal, AuthUser } from './components/auth/AuthModal';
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
    window.addEventListener('nexus:auth-required', onAuthRequired);
    return () => window.removeEventListener('nexus:auth-required', onAuthRequired);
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

  const activeTitle = NAV_ITEMS.find((i) => i.id === activeTab)?.label || 'NexusAI';

  return (
    <div className="min-h-screen bg-[#0B0F17] flex text-slate-100">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        collapsed={collapsed}
        setCollapsed={setCollapsed}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
        demoMode={health?.demo_mode ?? true}
        backendOnline={backendOnline}
      />

      <div
        className={`flex-1 flex flex-col min-h-screen transition-all duration-200 ${
          collapsed ? 'lg:ml-20' : 'lg:ml-64'
        }`}
      >
        <Header
          health={health}
          backendOnline={backendOnline}
          activeTabTitle={activeTitle}
          onOpenMobileMenu={() => setMobileOpen(true)}
          user={user}
          onOpenAuth={() => setAuthModalOpen(true)}
          onLogout={handleLogout}
        />

        <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">
          {authRequired && !user && (
            <div className="mb-5 rounded-xl bg-amber-950/30 border border-amber-500/40 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-amber-100">
                <strong className="font-semibold text-white">Authentication Required:</strong> Sign in (or register the initial workspace administrator) to query protected NexusAI endpoints.
              </div>
              <button
                type="button"
                onClick={() => setAuthModalOpen(true)}
                className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium"
              >
                Sign In / Setup
              </button>
            </div>
          )}
          <ErrorBoundary key={`${activeTab}-${sessionVersion}`}>
            <Suspense fallback={<LoadingState message={`Loading ${activeTitle}...`} />}>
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
              {activeTab === 'settings' && <SettingsPage />}
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>

      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onAuthenticated={handleAuthenticated}
      />
    </div>
  );
};
