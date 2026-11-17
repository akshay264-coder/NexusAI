import React from 'react';
import { Bell, Activity, Database, CheckCircle2 } from 'lucide-react';
import { HealthStatus } from '../types';

interface HeaderProps {
  health: HealthStatus | null;
  activeTabTitle: string;
}

export const Header: React.FC<HeaderProps> = ({ health, activeTabTitle }) => {
  return (
    <header className="h-16 bg-[#0B0F17]/90 backdrop-blur-md border-b border-[#1F2937] flex items-center justify-between px-8 sticky top-0 z-20">
      <div>
        <h1 className="text-lg font-semibold text-white tracking-tight">{activeTabTitle}</h1>
        <p className="text-xs text-slate-400">
          Apex Global Technologies &bull; Cross-Domain Risk Intelligence
        </p>
      </div>

      <div className="flex items-center gap-4">
        {/* System Health Badge */}
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#111827] border border-[#1F2937] text-xs">
          <Database className="h-3.5 w-3.5 text-sky-400" />
          <span className="text-slate-300">Engine:</span>
          <span className="text-emerald-400 flex items-center gap-1 font-medium">
            <CheckCircle2 className="h-3 w-3" />
            {health?.status === 'ok' ? 'Online' : 'Demo Mode'}
          </span>
        </div>

        {/* Live Risk Status */}
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-xs text-amber-400">
          <Activity className="h-3.5 w-3.5" />
          <span>Active Risk: Tier-1 Silicon Alert</span>
        </div>

        {/* Notifications */}
        <button className="p-2 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-[#111827] relative transition">
          <Bell className="h-4 w-4" />
          <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-blue-500" />
        </button>
      </div>
    </header>
  );
};
