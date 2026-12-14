// Audit SK-067 (2026-12-08): the Sketch tab listed 120-odd drawing commands one by one, each kind of a shape (3-point rectangle, 2-tangent
// circle, overall slot ...) as a button of its own, so the rare ones pushed the common ones into the panel's overflow. SolidWorks gathers the
// kinds of a shape under one button with a flyout. The kinds of one job now share a `group` (one split button, the last used on top, the
// others under its arrow: ribbonMenu.groupCommands), as the Plane, Insert file and Canvas buttons already did. The commands themselves are
// unchanged, so their keys, search and pins still find each one. Kept here (one call in commandMap.js) so the map's lines stay as they are.

// group -> the command labels it gathers, the usual one first (in the Draw and Modify panels of the Sketch tab). The names differ from the
// other tabs' groups (the last used kind is remembered by group name).
export const SKETCH_FLYOUTS = {
  Line: ['Line', 'Midpoint line'],
  Arc: ['Arc', 'Centre point arc', 'Tangent arc'],
  Circle: ['Circle', '3-point circle', '2-point circle', '2-tangent circle', '3-tangent circle'],
  Rectangle: ['Rectangle', 'Centre rectangle', '3-point rectangle', 'Rounded rectangle', 'Chamfered rectangle'],
  Polygon: ['Polygon', 'Circumscribed polygon', 'Edge polygon'],
  Slot: ['Slot', 'Centre point slot', 'Overall slot', 'Centre point arc slot', '3-point arc slot'],
  Spline: ['Spline', 'Control point spline', 'Control point spline (degree 5)'],
  Ellipse: ['Ellipse', 'Elliptical arc'],
  'Construction lines': ['Centre line', 'Construction line', 'Infinite line', 'Ray'],
  'Special curves': ['Conic', 'Equation curve', 'Aerofoil', 'Divide curve', 'Text'],
  'Sketch pattern': ['Linear pattern', 'Circular pattern', 'Path pattern'],
  Transform: ['Move', 'Copy', 'Rotate', 'Scale', 'Stretch', 'Align'],
  'Sketch mirror': ['Mirror', 'Dynamic mirror'],
  'Spline tools': ['Spline handle', 'Handle pull', 'Reset handles', 'Reverse spline', 'Curvature comb', 'Add spline point', 'Remove spline point', 'Kink spline', 'Spline weight', 'Elevate degree'],
};

// Gives the sketch tab's commands their flyout group (a command that already has a group keeps it). Changes `tabs` in place and returns it.
export function applySketchFlyouts(tabs) {
  const groupOf = new Map(Object.entries(SKETCH_FLYOUTS).flatMap(([group, labels]) => labels.map(label => [label, group])));
  const sketch = tabs.find(tab => tab.id === 'sketch');
  for (const panel of sketch?.panels || []) {
    for (const command of panel.commands) {
      if (!command.group && command.sketching && groupOf.has(command.label)) command.group = groupOf.get(command.label);
    }
  }
  return tabs;
}
