'use client';

import React, { useEffect } from 'react';
import { Columns3 } from 'lucide-react';
import {
  computePanelPresentations,
  PANEL_SPECS,
  type AgentPanelId,
  type MobileAgentTab,
  type PanelPresentation,
} from './panelLayout';
import { PanelExpandToggle } from './PanelExpandToggle';
import { useAgentControlStore } from './useAgentControlStore';

interface AgentPanelFrameProps {
  panelId: AgentPanelId;
  presentation: PanelPresentation;
  onToggleExpand: (panelId: AgentPanelId) => void;
  dotColorClass?: string;
  children: React.ReactNode;
}

export function AgentPanelFrame({
  panelId,
  presentation,
  onToggleExpand,
  dotColorClass = 'bg-cyan-400',
  children,
}: AgentPanelFrameProps) {
  const spec = PANEL_SPECS[panelId];

  return (
    <section
      aria-label={spec.shortTitle}
      data-panel-id={panelId}
      data-expanded={presentation.isExpanded ? 'true' : 'false'}
      className={presentation.containerClassName}
    >
      <div className="flex items-center justify-between gap-2 border-b border-white/[0.06] bg-[#080B14] px-2.5 py-1.5 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <span className={`h-2 w-2 rounded-full shrink-0 ${dotColorClass}`} />
          <span className="text-[10px] font-mono font-semibold uppercase tracking-wider text-slate-300 truncate">
            {spec.shortTitle}
          </span>
          {presentation.isExpanded && (
            <span className="hidden sm:inline-flex items-center rounded bg-cyan-500/15 border border-cyan-500/30 px-1.5 py-0.5 text-[9px] font-mono text-cyan-300 shrink-0">
              FULL VIEW
            </span>
          )}
        </div>

        <PanelExpandToggle
          panelId={panelId}
          isExpanded={presentation.isExpanded}
          onToggle={onToggleExpand}
          className="hidden xl:inline-flex shrink-0"
        />
      </div>

      <div className="flex-1 flex flex-col min-h-0 min-w-0 overflow-hidden">
        {children}
      </div>
    </section>
  );
}

interface AgentControlPanelLayoutProps {
  leftPanelOpen: boolean;
  rightPanelOpen: boolean;
  mobileTab: MobileAgentTab;
  leftSlot: React.ReactNode;
  middleSlot: React.ReactNode;
  rightSlot: React.ReactNode;
}

export function AgentControlPanelLayout({
  leftPanelOpen,
  rightPanelOpen,
  mobileTab,
  leftSlot,
  middleSlot,
  rightSlot,
}: AgentControlPanelLayoutProps) {
  const { expandedPanel, toggleExpandPanel, setExpandedPanel } = useAgentControlStore();

  useEffect(() => {
    if (expandedPanel === 'none') return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setExpandedPanel('none');
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [expandedPanel, setExpandedPanel]);

  const presentations = computePanelPresentations({
    expandedPanel,
    leftPanelOpen,
    rightPanelOpen,
    mobileTab,
  });

  return (
    <div className="flex-1 flex flex-col overflow-hidden relative min-h-[380px] min-w-0">
      {expandedPanel !== 'none' && (
        <div
          data-testid="expanded-mode-banner"
          className="hidden xl:flex items-center justify-between gap-2 border-b border-cyan-500/30 bg-cyan-950/20 px-3 py-1.5 text-[11px] font-mono shrink-0"
        >
          <div className="flex items-center gap-2 text-cyan-200 min-w-0">
            <span className="h-2 w-2 rounded-full bg-cyan-400 animate-pulse shrink-0" />
            <span className="truncate">
              Focused Panel: <strong>{PANEL_SPECS[expandedPanel].shortTitle}</strong>
            </span>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {(['left', 'middle', 'right'] as const).map((pid) => (
              <button
                key={pid}
                type="button"
                onClick={() => setExpandedPanel(pid)}
                data-testid={`focus-switch-${pid}`}
                className={`px-2 py-0.5 rounded border text-[10px] transition ${
                  expandedPanel === pid
                    ? 'border-cyan-400/60 bg-cyan-500/20 text-white'
                    : 'border-white/10 bg-white/[0.03] text-slate-400 hover:text-white'
                }`}
              >
                {pid === 'left' ? 'Left' : pid === 'middle' ? 'Graph' : 'Inspector'}
              </button>
            ))}

            <button
              type="button"
              onClick={() => setExpandedPanel('none')}
              data-testid="restore-three-panel-btn"
              className="inline-flex items-center gap-1 rounded border border-cyan-400/50 bg-cyan-500/15 px-2.5 py-0.5 text-[10px] font-semibold text-cyan-200 hover:bg-cyan-500/25 transition"
            >
              <Columns3 className="h-3 w-3" />
              <span>Restore 3-Panel</span>
            </button>
          </div>
        </div>
      )}

      <div className="flex-1 flex overflow-hidden relative min-h-0 min-w-0">
        <AgentPanelFrame
          panelId="left"
          presentation={presentations.left}
          onToggleExpand={toggleExpandPanel}
          dotColorClass="bg-emerald-400"
        >
          {leftSlot}
        </AgentPanelFrame>

        <AgentPanelFrame
          panelId="middle"
          presentation={presentations.middle}
          onToggleExpand={toggleExpandPanel}
          dotColorClass="bg-cyan-400"
        >
          {middleSlot}
        </AgentPanelFrame>

        <AgentPanelFrame
          panelId="right"
          presentation={presentations.right}
          onToggleExpand={toggleExpandPanel}
          dotColorClass="bg-violet-400"
        >
          {rightSlot}
        </AgentPanelFrame>
      </div>
    </div>
  );
}
