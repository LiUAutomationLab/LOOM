// How a ribbon tab is laid out (2026-12-13, the user's pick of the "Tidy" proposal): every tab of a modelling workspace has the same groups in
// the same order, every icon has the same width, and a group shows a steady number of icons: the tab's main group up to 6, every other group up
// to 4. The rest of a group is in its own menu (its name) or under a button's arrow. A window too narrow for all of it folds groups into one
// button each, from the last one on, so nothing is cut off at the edge. Pure functions, tested without a browser.

// The names a group can have, in the order they stand on a tab (a tab's main group may stand first: Bring in on Insert). A tab uses the ones it needs; a new group takes a name from here.
export const GROUP_ORDER = ['Start', 'Ports', 'Draw', 'Views', 'Measure', 'Heat', 'Parameters', 'Make', 'Features', 'Fasteners', 'Fittings', 'Welds', 'Branch', 'Curves', 'Profiles', 'Fit', 'Sheet', 'Frame', 'Parts', 'Manufacture',
  'Relations', 'Change', 'Strength', 'Move', 'Plan', 'Program', 'Floor', 'Sensors', 'Camera', 'Twin', 'Train', 'Arrange', 'Flat', 'Mould', 'Bring in', 'Materials', 'Tolerances', 'Shape', 'Reflection', 'Curvature', 'Structure', 'Reference', 'Check', 'Check and output', 'Surface', 'Sign off', 'Style', 'Display', 'Light', 'Navigate', 'Select', 'Output', 'Rules', 'Links', 'Design', 'History', 'Set up', 'Finish'];
// The workspaces laid out this way; the others keep what they have until they are filled.
export const TIDY_WORKSPACES = ['design', 'analysis', 'review', 'robotics'];
export const MAIN_ICONS = 6, GROUP_ICONS = 4, FEW_ICONS = 3;

// The icon of a folded group (a name in Ribbon.jsx ICONS); a group not listed shows its first command's icon.
export const FOLD_ICONS = { Change: 'Settings2', Arrange: 'Move', Reference: 'Layers2', Check: 'ClipboardCheck', 'Check and output': 'ClipboardCheck', Strength: 'ShieldCheck', Output: 'Download', 'Set up': 'SlidersHorizontal', Parameters: 'SlidersHorizontal', Relations: 'Ruler', Light: 'Lightbulb' };

// The name on a button whose arrow holds kinds of one thing: the thing, not the kind used last ("Plane", not "Offset plane"; its title says which).
export const GROUP_CAPTIONS = { 'Monitor arm': 'Arm', Plane: 'Plane', Axis: 'Axis', 'Construct point': 'Point', 'Construct curve': 'Curve', Pattern: 'Pattern', Section: 'Section', Coupling: 'Coupling', Corner: 'Corner', Import: 'Import',
  'Prepare for export': 'Prepare', Relation: 'Relation', Automatic: 'Automatic', 'Project geometry': 'Project', 'Sketch pattern': 'Pattern', 'Construction lines': 'Construction', 'Special curves': 'Special', Links: 'Links' };

// What a tab shows before a sketch is open (no drawing tools, which would only be grey) and while drawing (no command that starts something
// else; audit SK-033). `starts` is a drawing command that can also begin a sketch: insert a DXF, an SVG or a picture.
export const usable = (command, sketching) => (sketching ? !command.idle : !command.sketching || Boolean(command.starts));
export const usableCommands = (commands, sketching) => commands.filter(command => usable(command, sketching));

// `shared: { geometry: ['Axis'], inspect: ['Measure'] }` on a panel: the buttons of another tab (by group or label) shown here too, so Solid has
// its Plane and Measure without a second copy of the line. The tab they come from stays their home: search, help and shortcuts name that one.
export function applyShared(tabs) {
  for (const tab of tabs) for (const panel of tab.panels) {
    if (!panel.shared || panel.commands.some(command => command.shared)) continue;
    const copies = Object.entries(panel.shared).flatMap(([from, names]) => {
      const there = (tabs.find(item => item.id === from)?.panels || []).flatMap(item => item.commands).filter(command => !command.shared);
      return names.flatMap(name => there.filter(command => command.group === name || (!command.group && command.label === name)));
    });
    panel.commands.push(...copies.map(({ key, ...command }) => ({ ...command, shared: true, ...(tab.id === 'sketch' ? { idle: true } : {}) })));
  }
  return tabs;
}

// The groups to show, given how many buttons each has (`count`) and the width there is. Returns for each group the number of buttons to show,
// or 0 for a group folded into one button. `limit` is the group's own most. Steps: fewer icons in the side groups from the last back, fold
// from the last back, fewer icons in the main group, and the second group folds last.
export const groupWidth = (icons, cell, gap = 2, edge = 13) => icons * cell + Math.max(0, icons - 1) * gap + edge;
export function fitGroups(groups, width, { cell = 74, gap = 2, edge = 13 } = {}) {
  const shown = groups.map(group => Math.min(group.count, group.limit ?? GROUP_ICONS));
  const total = () => shown.reduce((sum, icons) => sum + groupWidth(icons || 1, cell, gap, edge), 0);
  const fits = () => !(width > 0) || total() <= width;
  for (let i = shown.length - 1; i > 0 && !fits(); i -= 1) if (shown[i] > FEW_ICONS) shown[i] = FEW_ICONS;
  for (let i = shown.length - 1; i > 1 && !fits(); i -= 1) if (shown[i] > 1) shown[i] = 0;
  while (shown[0] > GROUP_ICONS && !fits()) shown[0] -= 1;
  if (shown[1] > 1 && !fits()) shown[1] = 0;
  while (shown[0] > 1 && !fits()) shown[0] -= 1;
  for (let i = 0; i < shown.length; i += 1) {   // what folding freed goes back to the groups that gave an icon, the first one first
    const most = Math.min(groups[i].count, groups[i].limit ?? GROUP_ICONS);
    while (shown[i] && shown[i] < most) { shown[i] += 1; if (!fits()) { shown[i] -= 1; break; } }
  }
  return shown;
}

// What the user pinned is always on the bar: it stands after the group's usual buttons, and the group is that much wider.
export function withPinned(items, limit) {
  const pinned = items.filter(item => item.main.pinned);
  if (!pinned.length) return { items, limit };
  const rest = items.filter(item => !item.main.pinned);
  return { items: [...rest.slice(0, limit), ...pinned, ...rest.slice(limit)], limit: Math.min(limit, rest.length) + pinned.length };
}

// The rows of a group's menu under their headings: a command with a `section` ("Corners") stands under it, after the ones without.
export function menuSections(commands) {
  const out = [];
  for (const command of commands) {
    const name = command.section || '', found = out.find(item => item.name === name);
    if (found) found.commands.push(command); else out.push({ name, commands: [command] });
  }
  return out.sort((a, b) => Number(Boolean(a.name)) - Number(Boolean(b.name)));
}
