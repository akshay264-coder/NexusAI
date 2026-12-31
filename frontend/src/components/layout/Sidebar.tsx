import React, { useEffect } from 'react';
import {
  LayoutDashboard,
  FileBarChart2,
  Search,
  TrendingUp,
  Network,
  Cpu,
  Share2,
  Sliders,
  FileText,
  Database,
  FlaskConical,
  Settings,
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
  X,
  Sun,
  Moon,
  LogOut,
  LogIn,
} from 'lucide-react';
import { NavTab } from '../../types';
import { useTheme } from '../../context/ThemeContext';
import { AuthUser } from '../auth/AuthModal';

export interface NavItemConfig {
  id: NavTab;
  label: string;
  group: 'OVERVIEW' | 'INTELLIGENCE' | 'ANALYSIS' | 'MANAGEMENT';
  description: string;
  icon: React.ComponentType<{ className?: string; strokeWidth?: string | number }>;
}

export const NAV_GROUPS: Array<{
  key: NavItemConfig['group'];
  label: string;
  items: NavItemConfig[];
}> = [
  {
    key: 'OVERVIEW',
    label: 'OVERVIEW',
    items: [
      {
        id: 'summary',
        label: 'Summary',
        group: 'OVERVIEW',
        description: 'Plain-English brief: actual results vs. estimated supplier loss',
        icon: FileBarChart2,
      },
      {
        id: 'overview',
        label: 'Overview',
        group: 'OVERVIEW',
        description: 'Executive enterprise risk posture & cross-domain KPIs',
        icon: LayoutDashboard,
      },
    ],
  },
  {
    key: 'INTELLIGENCE',
    label: 'INTELLIGENCE',
    items: [
      {
        id: 'investigations',
        label: 'Investigations',
        group: 'INTELLIGENCE',
        description: 'LangGraph 7-agent collaborative risk analysis',
        icon: Search,
      },
      {
        id: 'financial',
        label: 'Financial Intelligence',
        group: 'INTELLIGENCE',
        description: 'Deterministic liquidity, efficiency, solvency & Z-Score',
        icon: TrendingUp,
      },
      {
        id: 'suppliers',
        label: 'Supplier Intelligence',
        group: 'INTELLIGENCE',
        description: 'HHI concentration, single-source & geographic exposure',
        icon: Network,
      },
      {
        id: 'operations',
        label: 'Operational Intelligence',
        group: 'INTELLIGENCE',
        description: 'Inventory buffers, safety stock & bottleneck timelines',
        icon: Cpu,
      },
    ],
  },
  {
    key: 'ANALYSIS',
    label: 'ANALYSIS',
    items: [
      {
        id: 'graph',
        label: 'Knowledge Graph',
        group: 'ANALYSIS',
        description: 'Multi-hop entity topology & provenance risk tracing',
        icon: Share2,
      },
      {
        id: 'scenarios',
        label: 'Scenario Lab',
        group: 'ANALYSIS',
        description: 'Baseline vs. stressed shock & mitigation modeling',
        icon: Sliders,
      },
      {
        id: 'evaluation',
        label: 'Evaluation & Benchmarks',
        group: 'ANALYSIS',
        description: 'Architecture comparison, scenario suite & ablations',
        icon: FlaskConical,
      },
    ],
  },
  {
    key: 'MANAGEMENT',
    label: 'MANAGEMENT',
    items: [
      {
        id: 'reports',
        label: 'Reports',
        group: 'MANAGEMENT',
        description: 'Verified executive summaries, assumptions & JSON exports',
        icon: FileText,
      },
      {
        id: 'data-sources',
        label: 'Data Sources',
        group: 'MANAGEMENT',
        description: 'Document ingestion, RAG search & external connectors',
        icon: Database,
      },
      {
        id: 'settings',
        label: 'Settings',
        group: 'MANAGEMENT',
        description: 'RBAC profile, runtime health & LLM provider diagnostics',
        icon: Settings,
      },
    ],
  },
];

export const NAV_ITEMS: NavItemConfig[] = NAV_GROUPS.flatMap((g) => g.items);

interface SidebarProps {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  collapsed: boolean;
  setCollapsed: (v: boolean) => void;
  mobileOpen: boolean;
  setMobileOpen: (v: boolean) => void;
  demoMode?: boolean;
  backendOnline: boolean;
  user?: AuthUser | null;
  onOpenAuth?: () => void;
  onLogout?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  setActiveTab,
  collapsed,
  setCollapsed,
  mobileOpen,
  setMobileOpen,
  demoMode = true,
  backendOnline,
  user = null,
  onOpenAuth,
  onLogout,
}) => {
  const { theme, toggleTheme } = useTheme();

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileOpen, setMobileOpen]);

  const handleSelect = (id: NavTab) => {
    setActiveTab(id);
    setMobileOpen(false);
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-30 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Primary navigation"
        className={`fixed left-0 top-0 h-screen bg-nexus-elevated border-r border-nexus-border flex flex-col z-40 transition-all duration-150 select-none ${
          collapsed ? 'w-16' : 'w-[240px]'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Brand Header */}
        <div className="h-14 flex items-center justify-between px-3.5 border-b border-nexus-border shrink-0">
          <div className="flex items-center gap-2 overflow-hidden">
            <div className="h-7 w-7 shrink-0 rounded-md bg-nexus-btnPrimary flex items-center justify-center">
              <ShieldCheck className="h-4 w-4 text-nexus-btnPrimaryText" strokeWidth={1.75} aria-hidden="true" />
            </div>
            {!collapsed && (
              <div className="min-w-0 leading-none">
                <span className="font-semibold text-[13px] tracking-tight text-nexus-text block truncate">
                  NexusAI
                </span>
                <span className="block text-[10px] text-nexus-muted mt-0.5 truncate">
                  Risk Intelligence
                </span>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="p-1 rounded-md text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated lg:hidden transition-colors duration-150"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" strokeWidth={1.75} />
          </button>
          <button
            type="button"
            onClick={() => setCollapsed(!collapsed)}
            className="hidden lg:inline-flex p-1 rounded-md text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated transition-colors duration-150"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" strokeWidth={1.75} />
            ) : (
              <ChevronLeft className="h-4 w-4" strokeWidth={1.75} />
            )}
          </button>
        </div>

        {/* Grouped Navigation List */}
        <nav className="flex-1 py-3 px-2 space-y-4 overflow-y-auto">
          {NAV_GROUPS.map((group) => (
            <div key={group.key} className="space-y-0.5">
              {!collapsed && (
                <div className="px-2.5 pb-1 text-[10px] font-medium tracking-wider text-nexus-muted uppercase">
                  {group.label}
                </div>
              )}
              {group.items.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleSelect(item.id)}
                    title={collapsed ? item.label : undefined}
                    aria-current={isActive ? 'page' : undefined}
                    className={`relative w-full flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] transition-colors duration-150 ${
                      isActive
                        ? 'bg-nexus-surface text-nexus-text font-medium'
                        : 'text-nexus-muted hover:text-nexus-text hover:bg-nexus-hover/70 font-normal'
                    }`}
                  >
                    {isActive && (
                      <span
                        aria-hidden="true"
                        className="absolute left-0 top-1.5 bottom-1.5 w-[2.5px] rounded-full bg-nexus-accent"
                      />
                    )}
                    <Icon
                      className={`h-4 w-4 shrink-0 ${isActive ? 'text-nexus-accent' : 'text-nexus-muted'}`}
                      strokeWidth={1.75}
                    />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>

        {/* Sidebar Utilities: Theme + Runtime Status + User Profile */}
        <div className="p-2.5 border-t border-nexus-border space-y-1.5 shrink-0">
          <button
            type="button"
            onClick={toggleTheme}
            title={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
            className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated transition-colors duration-150"
            aria-label={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}
          >
            <span className="flex items-center gap-2 truncate">
              {theme === 'light' ? (
                <Moon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
              ) : (
                <Sun className="h-4 w-4 shrink-0" strokeWidth={1.75} />
              )}
              {!collapsed && <span>{theme === 'light' ? 'Dark Mode' : 'Light Mode'}</span>}
            </span>
            {!collapsed && (
              <span className="text-[10px] font-mono text-nexus-muted uppercase">{theme}</span>
            )}
          </button>

          {!collapsed && (
            <div className="flex items-center justify-between px-2.5 py-1 text-[11px] text-nexus-muted">
              <span className="flex items-center gap-1.5 truncate">
                <span
                  className={`h-1.5 w-1.5 rounded-full shrink-0 ${
                    backendOnline
                      ? demoMode
                        ? 'bg-[var(--status-warning)]'
                        : 'bg-[var(--status-positive)]'
                      : 'bg-[var(--status-critical)]'
                  }`}
                />
                <span className="truncate">
                  {!backendOnline ? 'API Offline' : demoMode ? 'Demo Mode' : 'Live Mode'}
                </span>
              </span>
              <span className="font-mono text-[10px] tabular-nums">v1.0</span>
            </div>
          )}

          {!collapsed && (
            user && onLogout ? (
              <div className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-md bg-nexus-elevated border border-nexus-border text-[11px]">
                <div className="min-w-0">
                  <div className="font-medium text-nexus-text truncate">{user.full_name}</div>
                  <div className="text-[10px] font-mono text-nexus-muted">{user.role}</div>
                </div>
                <button
                  type="button"
                  onClick={onLogout}
                  title="Log out"
                  aria-label="Log out from sidebar"
                  className="p-1 rounded text-nexus-muted hover:text-nexus-text hover:bg-nexus-hover shrink-0 transition-colors duration-150"
                >
                  <LogOut className="h-3.5 w-3.5" strokeWidth={1.75} />
                </button>
              </div>
            ) : (
              onOpenAuth && (
                <button
                  type="button"
                  onClick={onOpenAuth}
                  className="w-full flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-md bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText text-xs font-medium transition-colors duration-150"
                >
                  <LogIn className="h-3.5 w-3.5" strokeWidth={1.75} />
                  <span>Sign In / Setup</span>
                </button>
              )
            )
          )}
        </div>
      </aside>
    </>
  );
};
