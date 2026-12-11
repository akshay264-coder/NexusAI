import React from 'react';
import {
  LayoutDashboard,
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
} from 'lucide-react';
import { NavTab } from '../../types';

export const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'investigations', label: 'Investigations', icon: Search },
  { id: 'financial', label: 'Financial Intelligence', icon: TrendingUp },
  { id: 'suppliers', label: 'Supplier Intelligence', icon: Network },
  { id: 'operations', label: 'Operational Intelligence', icon: Cpu },
  { id: 'graph', label: 'Knowledge Graph', icon: Share2 },
  { id: 'scenarios', label: 'Scenario Lab', icon: Sliders },
  { id: 'reports', label: 'Reports', icon: FileText },
  { id: 'data-sources', label: 'Data Sources', icon: Database },
  { id: 'evaluation', label: 'Evaluation & Benchmarks', icon: FlaskConical },
  { id: 'settings', label: 'Settings', icon: Settings },
];

interface SidebarProps {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  collapsed: boolean;
  setCollapsed: (v: boolean) => void;
  mobileOpen: boolean;
  setMobileOpen: (v: boolean) => void;
  demoMode?: boolean;
  backendOnline: boolean;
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
}) => {
  const handleSelect = (id: NavTab) => {
    setActiveTab(id);
    setMobileOpen(false);
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Primary navigation"
        className={`fixed left-0 top-0 h-screen bg-[#0B0F17] border-r border-[#1F2937] flex flex-col z-40 transition-all duration-200 select-none ${
          collapsed ? 'w-20' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Brand Header */}
        <div className="h-16 flex items-center justify-between px-4 border-b border-[#1F2937]">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="h-9 w-9 shrink-0 rounded-lg bg-blue-600 flex items-center justify-center">
              <ShieldCheck className="h-5 w-5 text-white" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <span className="font-bold text-base tracking-tight text-white block truncate">NexusAI</span>
                <span className="block text-[10px] text-sky-400 font-mono tracking-widest uppercase truncate">
                  Risk Intelligence
                </span>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setCollapsed(!collapsed)}
            className="hidden lg:inline-flex p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-[#111827]"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        {/* Navigation List */}
        <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
          {!collapsed && (
            <div className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
              Workspaces
            </div>
          )}
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleSelect(item.id)}
                title={collapsed ? item.label : undefined}
                aria-current={isActive ? 'page' : undefined}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? 'bg-blue-600/15 text-sky-400 border border-blue-500/30'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-[#111827] border border-transparent'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${isActive ? 'text-sky-400' : 'text-slate-400'}`} />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>

        {/* Footer Mode Indicator */}
        <div className="p-3 border-t border-[#1F2937] bg-[#0E1420]/60">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span className="flex items-center gap-2 truncate">
              <span
                className={`h-2 w-2 rounded-full shrink-0 ${
                  backendOnline ? (demoMode ? 'bg-amber-400' : 'bg-emerald-400') : 'bg-rose-400'
                }`}
              />
              {!collapsed && (
                <span className="truncate">
                  {!backendOnline ? 'Backend Offline' : demoMode ? 'Demo / Archival Mode' : 'Live Mode'}
                </span>
              )}
            </span>
            {!collapsed && <span className="text-[11px] font-mono text-slate-500">v1.0.0</span>}
          </div>
        </div>
      </aside>
    </>
  );
};
