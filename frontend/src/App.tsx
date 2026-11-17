import React, { useState, useEffect } from 'react';
import { Sidebar } from './components/Sidebar';
import { Header } from './components/Header';
import { fetchHealth } from './services/api';
import { HealthStatus } from './types';
import {
  ShieldAlert,
  DollarSign,
  Cpu,
  Layers,
  ArrowRight,
  Sparkles,
} from 'lucide-react';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    fetchHealth().then(setHealth);
  }, []);

  const tabTitles: Record<string, string> = {
    overview: 'Overview Dashboard',
    workspace: 'Investigation Workspace',
    'command-center': 'Agent Command Center',
    financial: 'Financial Intelligence',
    'supply-chain': 'Supply Chain Intelligence',
    scenarios: 'Scenario Simulation Lab',
    graph: 'Knowledge Graph Explorer',
    evidence: 'Evidence Explorer',
    reports: 'Intelligence Reports',
    settings: 'Settings & Model Configuration',
  };

  return (
    <div className="min-h-screen bg-[#0B0F17] flex text-slate-100">
      {/* Fixed Sidebar */}
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />

      {/* Main Content Area */}
      <div className="flex-1 ml-64 flex flex-col min-h-screen">
        <Header health={health} activeTabTitle={tabTitles[activeTab] || 'NexusAI'} />

        <main className="flex-1 p-8 overflow-y-auto">
          {activeTab === 'overview' && (
            <div className="space-y-6 max-w-7xl mx-auto">
              {/* Enterprise Hero Banner */}
              <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-blue-950/40 via-slate-900 to-slate-900 p-8 border border-blue-900/30">
                <div className="max-w-2xl space-y-3">
                  <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/30 text-xs text-sky-400 font-mono">
                    <Sparkles className="h-3.5 w-3.5" />
                    Autonomous Multi-Agent Intelligence Active
                  </div>
                  <h2 className="text-2xl font-bold tracking-tight text-white">
                    NexusAI Risk Command
                  </h2>
                  <p className="text-sm text-slate-300 leading-relaxed">
                    Connecting Tier-1 through Tier-N supply chain disruptions directly with corporate liquidity, debt covenants, and financial risk through coordinated LangGraph agents.
                  </p>
                  <div className="pt-2 flex items-center gap-4">
                    <button
                      onClick={() => setActiveTab('workspace')}
                      className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium flex items-center gap-2 transition shadow-lg shadow-blue-600/25"
                    >
                      Start New Investigation
                      <ArrowRight className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => setActiveTab('scenarios')}
                      className="px-4 py-2 bg-[#111827] hover:bg-[#162032] text-slate-300 border border-[#1F2937] rounded-lg text-sm font-medium transition"
                    >
                      Launch Scenario Lab
                    </button>
                  </div>
                </div>
              </div>

              {/* High-Level Metric Cards */}
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="p-5 rounded-xl bg-[#111827] border border-[#1F2937] hover:border-slate-700 transition">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 uppercase tracking-wider">Enterprise Risk Index</span>
                    <ShieldAlert className="h-4 w-4 text-amber-400" />
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="text-2xl font-bold text-amber-400">68.5</span>
                    <span className="text-xs text-amber-400/80 font-medium">HIGH RISK</span>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">Concentration at Pacific Silicon Foundry</p>
                </div>

                <div className="p-5 rounded-xl bg-[#111827] border border-[#1F2937] hover:border-slate-700 transition">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 uppercase tracking-wider">Revenue at Exposure</span>
                    <DollarSign className="h-4 w-4 text-rose-400" />
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="text-2xl font-bold text-white">$18.75M</span>
                    <span className="text-xs text-rose-400 font-medium">+15.2%</span>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">15-day projected production stall</p>
                </div>

                <div className="p-5 rounded-xl bg-[#111827] border border-[#1F2937] hover:border-slate-700 transition">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 uppercase tracking-wider">Operational Buffer</span>
                    <Cpu className="h-4 w-4 text-sky-400" />
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="text-2xl font-bold text-white">30 Days</span>
                    <span className="text-xs text-slate-400 font-medium">22.5k units</span>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">Edge AI Microcontroller 5nm</p>
                </div>

                <div className="p-5 rounded-xl bg-[#111827] border border-[#1F2937] hover:border-slate-700 transition">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-slate-400 uppercase tracking-wider">Active Agents</span>
                    <Layers className="h-4 w-4 text-emerald-400" />
                  </div>
                  <div className="mt-3 flex items-baseline gap-2">
                    <span className="text-2xl font-bold text-emerald-400">7 Ready</span>
                    <span className="text-xs text-emerald-400/80 font-medium">LangGraph Synced</span>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">Grounded deterministic math</p>
                </div>
              </div>

              {/* Cross-Domain Propagation Teaser */}
              <div className="p-6 rounded-xl bg-[#111827] border border-[#1F2937] space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-white">Signature Cross-Domain Risk Propagation Chain</h3>
                  <span className="text-xs text-sky-400 font-mono bg-sky-950/50 px-2.5 py-1 rounded border border-sky-800/40">
                    Active Knowledge Graph Path
                  </span>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-7 gap-2 items-center text-center">
                  <div className="p-3 bg-red-950/40 border border-red-800/50 rounded-lg">
                    <div className="text-[10px] text-red-400 font-mono uppercase">Disruption</div>
                    <div className="text-xs font-semibold text-white mt-1">Pacific Silicon</div>
                  </div>
                  <div className="text-slate-500 font-bold hidden md:block">&rarr;</div>

                  <div className="p-3 bg-amber-950/40 border border-amber-800/50 rounded-lg">
                    <div className="text-[10px] text-amber-400 font-mono uppercase">Shortage</div>
                    <div className="text-xs font-semibold text-white mt-1">MCU 5nm</div>
                  </div>
                  <div className="text-slate-500 font-bold hidden md:block">&rarr;</div>

                  <div className="p-3 bg-yellow-950/40 border border-yellow-800/50 rounded-lg">
                    <div className="text-[10px] text-yellow-400 font-mono uppercase">Depletion</div>
                    <div className="text-xs font-semibold text-white mt-1">30 Days Stock</div>
                  </div>
                  <div className="text-slate-500 font-bold hidden md:block">&rarr;</div>

                  <div className="p-3 bg-blue-950/40 border border-blue-800/50 rounded-lg">
                    <div className="text-[10px] text-blue-400 font-mono uppercase">Stall</div>
                    <div className="text-xs font-semibold text-white mt-1">15-Day Gap</div>
                  </div>
                  <div className="text-slate-500 font-bold hidden md:block">&rarr;</div>

                  <div className="p-3 bg-purple-950/40 border border-purple-800/50 rounded-lg">
                    <div className="text-[10px] text-purple-400 font-mono uppercase">Revenue</div>
                    <div className="text-xs font-semibold text-white mt-1">$18.75M Loss</div>
                  </div>
                  <div className="text-slate-500 font-bold hidden md:block">&rarr;</div>

                  <div className="p-3 bg-rose-950/40 border border-rose-800/50 rounded-lg">
                    <div className="text-[10px] text-rose-400 font-mono uppercase">Liquidity</div>
                    <div className="text-xs font-semibold text-white mt-1">Covenant Breach</div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab !== 'overview' && (
            <div className="p-12 text-center rounded-xl bg-[#111827] border border-[#1F2937] max-w-4xl mx-auto space-y-4">
              <div className="inline-flex p-4 rounded-full bg-blue-600/10 text-sky-400 border border-blue-500/20">
                <Layers className="h-8 w-8" />
              </div>
              <h3 className="text-xl font-bold text-white">{tabTitles[activeTab]}</h3>
              <p className="text-sm text-slate-400 max-w-md mx-auto">
                Phase 1 foundation complete. This module connects with the backend intelligence engines implemented in Phase 2 through Phase 6.
              </p>
              <button
                onClick={() => setActiveTab('overview')}
                className="mt-4 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition"
              >
                Back to Overview
              </button>
            </div>
          )}
        </main>
      </div>
    </div>
  );
};
