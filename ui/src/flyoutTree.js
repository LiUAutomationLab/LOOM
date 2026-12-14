// The flyout feature tree (Round 3 PF-030, 2026-12-09). SolidWorks keeps a small FeatureManager tree in the corner of the graphics area while a
// PropertyManager covers the tree, so a feature can still be picked from the list. Here the feature panel opens beside the Browser, but it
// covers it when the Browser floats, the window is narrow or the panel was dragged over it, and a closed Browser (or a closed Features
// section) shows no feature rows at all. Then the 3D view gets the flyout: the features listed small at the right of the panel, a click on
// one picks it into the field the panel is on, as a click on its Browser row does.

/** Overlap of two screen rectangles ({ left, top, right, bottom }) in square pixels. */
export const overlapArea = (a, b) => (!a || !b ? 0 : Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)));

/** Whether the view needs the flyout: a feature panel is open and the Browser's feature rows cannot be clicked (none on screen, or the panel
 *  lies over a fifth or more of the Browser). */
export function flyoutNeeded({ panelOpen, panel, browser, rowsShown }) {
  if (!panelOpen || !panel) return false;
  if (!browser || !rowsShown) return true;
  const browserArea = Math.max(1, (browser.right - browser.left) * (browser.bottom - browser.top));
  return overlapArea(panel, browser) / browserArea >= 0.2;
}

/** The rows of the flyout: the features in file order, the suppressed ones left out (they make nothing to pick). */
export const flyoutRows = (modules = []) => modules.filter(module => module?.name && !module.suppressed).map(module => ({ name: module.name, kind: String(module.class || '').split('.').pop() }));

/** Where the flyout goes inside the view: just right of the panel, or at the view's left edge when the panel leaves no room. */
export function flyoutPlace(panel, view, width = 190) {
  if (!panel || !view) return { left: 10, top: 10 };
  const right = panel.right - view.left + 8;
  return { left: right + width <= view.right - view.left - 8 ? right : 10, top: Math.max(10, panel.top - view.top) };
}
