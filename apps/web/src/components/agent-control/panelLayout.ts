export type AgentPanelId = 'left' | 'middle' | 'right';
export type ExpandedPanelMode = 'none' | AgentPanelId;
export type MobileAgentTab = 'network' | 'events' | 'inspector';

export interface PanelLayoutInput {
  expandedPanel: ExpandedPanelMode;
  leftPanelOpen: boolean;
  rightPanelOpen: boolean;
  mobileTab: MobileAgentTab;
}

export interface PanelPresentation {
  isExpanded: boolean;
  visibleOnDesktop: boolean;
  visibleOnMobile: boolean;
  containerClassName: string;
}

export interface PanelSpec {
  id: AgentPanelId;
  shortTitle: string;
  expandLabel: string;
  restoreLabel: string;
}

export const PANEL_SPECS: Record<AgentPanelId, PanelSpec> = {
  left: {
    id: 'left',
    shortTitle: 'Event Stream & Workflows',
    expandLabel: 'Expand Events, Telemetry & Workflows panel',
    restoreLabel: 'Restore 3-panel view from Events panel',
  },
  middle: {
    id: 'middle',
    shortTitle: 'Network Graph & Inventory',
    expandLabel: 'Expand Network Graph & Inventory panel',
    restoreLabel: 'Restore 3-panel view from Network panel',
  },
  right: {
    id: 'right',
    shortTitle: 'Inspector & Integrations',
    expandLabel: 'Expand Agent Inspector & Integrations panel',
    restoreLabel: 'Restore 3-panel view from Inspector panel',
  },
};

export const MOBILE_TAB_FOR_PANEL: Record<AgentPanelId, MobileAgentTab> = {
  left: 'events',
  middle: 'network',
  right: 'inspector',
};

export function toggleExpandedPanel(
  current: ExpandedPanelMode,
  target: AgentPanelId
): ExpandedPanelMode {
  return current === target ? 'none' : target;
}

export function computePanelPresentations(
  input: PanelLayoutInput
): Record<AgentPanelId, PanelPresentation> {
  const { expandedPanel, leftPanelOpen, rightPanelOpen, mobileTab } = input;
  const baseShell = 'transition-all duration-300 z-10 h-full overflow-hidden min-h-0 min-w-0 flex-col';

  if (expandedPanel !== 'none') {
    const buildExpanded = (id: AgentPanelId): PanelPresentation => {
      const active = expandedPanel === id;
      return {
        isExpanded: active,
        visibleOnDesktop: active,
        visibleOnMobile: active,
        containerClassName: active ? `${baseShell} flex flex-1 w-full` : 'hidden',
      };
    };

    return {
      left: buildExpanded('left'),
      middle: buildExpanded('middle'),
      right: buildExpanded('right'),
    };
  }

  const mobileEvents = mobileTab === 'events';
  const mobileNetwork = mobileTab === 'network';
  const mobileInspector = mobileTab === 'inspector';

  const leftDesktopClass = leftPanelOpen ? 'xl:flex xl:w-72 2xl:w-80' : 'xl:hidden';
  const rightDesktopClass = rightPanelOpen ? 'xl:flex xl:w-72 2xl:w-80' : 'xl:hidden';

  return {
    left: {
      isExpanded: false,
      visibleOnDesktop: leftPanelOpen,
      visibleOnMobile: mobileEvents,
      containerClassName: `${baseShell} shrink-0 ${
        mobileEvents ? 'flex w-full' : 'hidden'
      } ${leftDesktopClass}`,
    },
    middle: {
      isExpanded: false,
      visibleOnDesktop: true,
      visibleOnMobile: mobileNetwork,
      containerClassName: `${baseShell} flex-1 relative ${
        mobileNetwork ? 'flex w-full' : 'hidden'
      } xl:flex`,
    },
    right: {
      isExpanded: false,
      visibleOnDesktop: rightPanelOpen,
      visibleOnMobile: mobileInspector,
      containerClassName: `${baseShell} shrink-0 ${
        mobileInspector ? 'flex w-full' : 'hidden'
      } ${rightDesktopClass}`,
    },
  };
}
