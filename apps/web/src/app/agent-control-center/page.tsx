'use client';

import React, { useState } from 'react';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { AgentControlHeader } from '../../components/agent-control/AgentControlHeader';
import { AgentCategoryFilterPills } from '../../components/agent-control/AgentCategoryFilterPills';
import { AgentNetworkGraph } from '../../components/agent-control/AgentNetworkGraph';
import { AgentEventStream } from '../../components/agent-control/AgentEventStream';
import { AgentInspector } from '../../components/agent-control/AgentInspector';
import { AgentCommandBar } from '../../components/agent-control/AgentCommandBar';
import { AgentInventoryView } from '../../components/agent-control/AgentInventoryView';
import { AgentLiveBridge } from '../../components/agent-control/AgentLiveBridge';
import { AgentControlPanelLayout } from '../../components/agent-control/AgentPanelFrame';
import { useAgentControlStore } from '../../components/agent-control/useAgentControlStore';
import { Network, Table, PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen } from 'lucide-react';

export default function AgentControlCenterPage() {
  const [viewMode, setViewMode] = useState<'graph' | 'inventory'>('graph');
  const [mobileTab, setMobileTab] = useState<'network' | 'events' | 'inspector'>('network');
  const [leftPanelOpen, setLeftPanelOpen] = useState(true);
  const [rightPanelOpen, setRightPanelOpen] = useState(true);
  const { setExpandedPanel } = useAgentControlStore();

  return (
    <DashboardLayout>
      <AgentLiveBridge />
      <div className="flex flex-col min-w-0 max-w-full min-h-[680px] xl:h-[calc(100vh-5.5rem)] xl:max-h-[960px] bg-[#05070B] text-slate-100 overflow-hidden border border-white/[0.08] rounded-2xl m-2 sm:m-3 shadow-2xl">
        {/* 1. Master Control Header with VORTEX Telemetry Bar */}
        <AgentControlHeader />

        {/* 2. Category Architecture & Quick Workflow Filter Pills */}
        <div className="flex flex-wrap items-center justify-between border-b border-white/[0.06] bg-[#06080E] px-3 sm:px-4 py-1.5 gap-2 shrink-0">
          <div className="flex-1 min-w-0 w-full sm:w-auto">
            <AgentCategoryFilterPills />
          </div>

          {/* View Toggles & Panel Controls */}
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {/* Panel Collapse Toggles (Desktop >= xl) */}
            <div className="hidden xl:flex items-center gap-1 p-1 rounded-lg border border-white/[0.08] bg-[#0A0D16] text-[11px] font-mono text-slate-400">
              <button
                type="button"
                onClick={() => {
                  setExpandedPanel('none');
                  setLeftPanelOpen((prev) => !prev);
                }}
                className={`p-1.5 rounded hover:text-white transition ${
                  leftPanelOpen ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-500'
                }`}
                title={leftPanelOpen ? 'Collapse Monitoring Panel' : 'Expand Monitoring Panel'}
              >
                {leftPanelOpen ? <PanelLeftClose className="h-3.5 w-3.5" /> : <PanelLeftOpen className="h-3.5 w-3.5" />}
              </button>
              <button
                type="button"
                onClick={() => {
                  setExpandedPanel('none');
                  setRightPanelOpen((prev) => !prev);
                }}
                className={`p-1.5 rounded hover:text-white transition ${
                  rightPanelOpen ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-500'
                }`}
                title={rightPanelOpen ? 'Collapse Inspector' : 'Expand Inspector'}
              >
                {rightPanelOpen ? <PanelRightClose className="h-3.5 w-3.5" /> : <PanelRightOpen className="h-3.5 w-3.5" />}
              </button>
            </div>

            {/* Graph vs Inventory View Switcher */}
            <div className="flex items-center p-1 rounded-lg border border-white/[0.08] bg-[#0A0D16] text-[11px] font-mono">
              <button
                type="button"
                onClick={() => setViewMode('graph')}
                className={`flex items-center gap-1.5 px-2.5 py-1 rounded transition ${
                  viewMode === 'graph'
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-semibold'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                <Network className="h-3.5 w-3.5" />
                <span>Graph</span>
              </button>
              <button
                type="button"
                onClick={() => setViewMode('inventory')}
                className={`flex items-center gap-1.5 px-2.5 py-1 rounded transition ${
                  viewMode === 'inventory'
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-semibold'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                <Table className="h-3.5 w-3.5" />
                <span>Inventory</span>
              </button>
            </div>
          </div>
        </div>

        {/* Compact / Tablet / Mobile Tab Switcher (Visible < 1280px) */}
        <div className="flex xl:hidden border-b border-white/[0.08] bg-[#090C16] text-xs font-mono shrink-0">
          <button
            type="button"
            onClick={() => {
              setExpandedPanel('none');
              setMobileTab('network');
            }}
            className={`flex-1 py-2 text-center font-semibold border-b-2 transition ${
              mobileTab === 'network'
                ? 'border-cyan-400 text-cyan-300 bg-white/[0.03]'
                : 'border-transparent text-slate-400'
            }`}
          >
            Network Graph
          </button>
          <button
            type="button"
            onClick={() => {
              setExpandedPanel('none');
              setMobileTab('events');
            }}
            className={`flex-1 py-2 text-center font-semibold border-b-2 transition ${
              mobileTab === 'events'
                ? 'border-cyan-400 text-cyan-300 bg-white/[0.03]'
                : 'border-transparent text-slate-400'
            }`}
          >
            Monitoring
          </button>
          <button
            type="button"
            onClick={() => {
              setExpandedPanel('none');
              setMobileTab('inspector');
            }}
            className={`flex-1 py-2 text-center font-semibold border-b-2 transition ${
              mobileTab === 'inspector'
                ? 'border-cyan-400 text-cyan-300 bg-white/[0.03]'
                : 'border-transparent text-slate-400'
            }`}
          >
            Inspector
          </button>
        </div>

        {/* 3. Main 3-Panel Studio Space (All 3 Panels Support Independent Full-Width Expansion) */}
        <AgentControlPanelLayout
          leftPanelOpen={leftPanelOpen}
          rightPanelOpen={rightPanelOpen}
          mobileTab={mobileTab}
          leftSlot={<AgentEventStream />}
          middleSlot={
            <>
              <div className={viewMode === 'inventory' ? 'flex-1 overflow-y-auto min-h-0 min-w-0' : 'hidden'}>
                <AgentInventoryView onClose={() => setViewMode('graph')} />
              </div>
              <div className={viewMode === 'graph' ? 'flex-1 flex flex-col min-h-0 min-w-0' : 'hidden'}>
                <AgentNetworkGraph className="flex-1 w-full h-full" />
              </div>
            </>
          }
          rightSlot={<AgentInspector />}
        />

        {/* 4. Bottom Grounded Query & Command Bar */}
        <div className="shrink-0">
          <AgentCommandBar />
        </div>
      </div>
    </DashboardLayout>
  );
}
