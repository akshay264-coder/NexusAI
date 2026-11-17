import React from 'react';
import {
  LayoutDashboard,
  Search,
  Bot,
  TrendingUp,
  Network,
  Sliders,
  Share2,
  FileCheck,
  FileText,
  Settings,
  ShieldCheck,
} from 'lucide-react';

interface SidebarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, setActiveTab }) => {
  const menuItems = [
    { id: 'overview', label: 'Overview Dashboard', icon: LayoutDashboard },
    { id: 'workspace', label: 'Investigation Workspace', icon: Search },
    { id: 'command-center', label: 'Agent Command Center', icon: Bot },
    { id: 'financial', label: 'Financial Intelligence', icon: TrendingUp },
    { id: 'supply-chain', label: 'Supply Chain Intelligence', icon: Network },
    { id: 'scenarios', label: 'Scenario Lab', icon: Sliders },
    { id: 'graph', label: 'Knowledge Graph Explorer', icon: Share2 },
    { id: 'evidence', label: 'Evidence Explorer', icon: FileCheck },
    { id: 'reports', label: 'Intelligence Reports', icon: FileText },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  return (
    <aside className="w-64 bg-[#0B0F17] border-r border-[#1F2937] flex flex-col h-screen fixed left-0 top-0 select-none z-30">
      {/* Brand Header */}
      <div className="h-16 flex items-center px-6 border-b border-[#1F2937] gap-3">
        <div className="h-9 w-9 rounded-lg bg-gradient-to-tr from-blue-600 to-sky-400 flex items-center justify-center shadow-lg shadow-blue-500/20">
          <ShieldCheck className="h-5 w-5 text-white" />
        </div>
        <div>
          <span className="font-bold text-lg tracking-tight bg-gradient-to-r from-white to-slate-400 bg-clip-text text-transparent">
            NexusAI
          </span>
          <span className="block text-[10px] text-sky-400 font-mono tracking-widest uppercase">
            Risk Intelligence
          </span>
        </div>
      </div>

      {/* Navigation List */}
      <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
        <div className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
          Navigation
        </div>
        {menuItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-all ${
                isActive
                  ? 'bg-blue-600/15 text-sky-400 border border-blue-500/30 shadow-sm shadow-blue-500/10'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-[#111827]'
              }`}
            >
              <Icon className={`h-4 w-4 ${isActive ? 'text-sky-400' : 'text-slate-400'}`} />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Footer Mode Indicator */}
      <div className="p-4 border-t border-[#1F2937] bg-[#0E1420]/50">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
            Demo Mode Active
          </span>
          <span className="text-[11px] font-mono text-slate-500">v1.0.0</span>
        </div>
      </div>
    </aside>
  );
};
