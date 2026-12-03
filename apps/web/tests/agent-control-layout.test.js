import test from 'node:test';
import assert from 'node:assert/strict';
import {
  computePanelPresentations,
  toggleExpandedPanel,
  PANEL_SPECS,
} from '../src/components/agent-control/panelLayout.ts';

test('toggleExpandedPanel toggles cleanly between none and any of the 3 panels', () => {
  assert.equal(toggleExpandedPanel('none', 'left'), 'left');
  assert.equal(toggleExpandedPanel('left', 'left'), 'none');
  assert.equal(toggleExpandedPanel('left', 'middle'), 'middle');
  assert.equal(toggleExpandedPanel('middle', 'middle'), 'none');
  assert.equal(toggleExpandedPanel('none', 'right'), 'right');
  assert.equal(toggleExpandedPanel('right', 'right'), 'none');
});

test('computePanelPresentations keeps all 3 panels accessible in split mode', () => {
  const split = computePanelPresentations({
    expandedPanel: 'none',
    leftPanelOpen: true,
    rightPanelOpen: true,
    mobileTab: 'network',
  });

  assert.equal(split.left.visibleOnDesktop, true);
  assert.equal(split.middle.visibleOnDesktop, true);
  assert.equal(split.right.visibleOnDesktop, true);
  assert.equal(split.left.isExpanded, false);
  assert.equal(split.middle.isExpanded, false);
  assert.equal(split.right.isExpanded, false);
  assert.equal(split.middle.visibleOnMobile, true);
  assert.equal(split.left.visibleOnMobile, false);
  assert.equal(split.right.visibleOnMobile, false);
  assert.match(split.middle.containerClassName, /min-w-0/);
});

test('computePanelPresentations isolates each expanded panel across all modes', () => {
  for (const active of ['left', 'middle', 'right']) {
    const mode = computePanelPresentations({
      expandedPanel: active,
      leftPanelOpen: true,
      rightPanelOpen: true,
      mobileTab: 'network',
    });

    for (const panel of ['left', 'middle', 'right']) {
      const shouldBeActive = panel === active;
      assert.equal(mode[panel].isExpanded, shouldBeActive, `${active} -> ${panel}.isExpanded`);
      assert.equal(mode[panel].visibleOnDesktop, shouldBeActive, `${active} -> ${panel}.visibleOnDesktop`);
      assert.equal(mode[panel].visibleOnMobile, shouldBeActive, `${active} -> ${panel}.visibleOnMobile`);
      if (shouldBeActive) {
        assert.match(mode[panel].containerClassName, /flex-1/);
        assert.match(mode[panel].containerClassName, /w-full/);
      } else {
        assert.equal(mode[panel].containerClassName, 'hidden');
      }
    }
  }
});

test('computePanelPresentations respects desktop panel collapse state in split mode', () => {
  const collapsed = computePanelPresentations({
    expandedPanel: 'none',
    leftPanelOpen: false,
    rightPanelOpen: false,
    mobileTab: 'events',
  });

  assert.equal(collapsed.left.visibleOnDesktop, false);
  assert.equal(collapsed.right.visibleOnDesktop, false);
  assert.equal(collapsed.middle.visibleOnDesktop, true);
  assert.equal(collapsed.left.visibleOnMobile, true);
  assert.equal(collapsed.middle.visibleOnMobile, false);
  assert.ok(PANEL_SPECS.left.expandLabel.length > 0);
  assert.ok(PANEL_SPECS.middle.expandLabel.length > 0);
  assert.ok(PANEL_SPECS.right.expandLabel.length > 0);
});
