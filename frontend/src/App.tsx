import React, { useEffect, useState } from 'react';
import { Sidebar, NAV_ITEMS } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { api } from './services/api';
import { HealthStatus, NavTab } from './types';
import { OverviewPage } from './pages/OverviewPage';
import { InvestigationsPage } from './pages/InvestigationsPage';
import { FinancialPage } from './pages/FinancialPage';
import { SuppliersPage } from './pages/SuppliersPage';
import { OperationsPage } from './pages/OperationsPage';
import { KnowledgeGraphPage } from './pages/KnowledgeGraphPage';
import { ScenarioLabPage } from './pages/ScenarioLabPage';
import { ReportsPage } from './pages/ReportsPage';
import { DataSourcesPage } from './pages/DataSourcesPage';
import { EvaluationPage } from './pages/EvaluationPage';
import { SettingsPage } from './pages/SettingsPage';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>('overview');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [backendOnline, setBackendOnline] = useState(true);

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
  }, []);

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
        />

        <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">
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
        </main>
      </div>
    </div>
  );
};
