'use client';

import React from 'react';
import { Maximize2, Minimize2 } from 'lucide-react';
import { PANEL_SPECS, type AgentPanelId } from './panelLayout';

interface PanelExpandToggleProps {
  panelId: AgentPanelId;
  isExpanded: boolean;
  onToggle: (panelId: AgentPanelId) => void;
  className?: string;
}

export function PanelExpandToggle({
  panelId,
  isExpanded,
  onToggle,
  className = '',
}: PanelExpandToggleProps) {
  const spec = PANEL_SPECS[panelId];
  const label = isExpanded ? spec.restoreLabel : spec.expandLabel;

  return (
    <button
      type="button"
      onClick={() => onToggle(panelId)}
      aria-label={label}
      aria-pressed={isExpanded}
      data-testid={`panel-expand-toggle-${panelId}`}
      title={isExpanded ? 'Restore balanced 3-panel view (Esc)' : 'Expand panel to full workspace width'}
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[10px] font-mono font-semibold transition focus:outline-none focus:ring-1 focus:ring-cyan-400/60 ${
        isExpanded
          ? 'border-cyan-500/60 bg-cyan-950/70 text-cyan-200 hover:bg-cyan-900/70 shadow-[0_0_12px_rgba(34,211,238,0.2)]'
          : 'border-white/[0.1] bg-[#0B0F1A]/90 text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 hover:bg-white/[0.06]'
      } ${className}`}
    >
      {isExpanded ? <Minimize2 className="h-3 w-3 shrink-0" /> : <Maximize2 className="h-3 w-3 shrink-0" />}
      <span>{isExpanded ? 'Restore' : 'Expand'}</span>
    </button>
  );
}
