// How the ribbon is laid out (2026-12-13): the same groups in the same order on every Design and Review tab, a steady number of icons in a
// group, and groups that fold into one button when the window is too narrow.
import assert from 'node:assert/strict';
import test from 'node:test';
import { COMMAND_TABS, WORKSPACES } from './src/commandMap.js';
import { FOLD_ICONS, GROUP_CAPTIONS, GROUP_ICONS, GROUP_ORDER, MAIN_ICONS, TIDY_WORKSPACES, fitGroups, groupWidth, menuSections, usableCommands, withPinned } from './src/ribbonLayout.js';
import { RIBBON_COLUMNS, groupCommands, visibleItems } from './src/ribbonMenu.js';

const items = n => groupCommands(Array.from({ length: n }, (_, i) => ({ label: `c${i}` })));
const tidyIds = new Set(WORKSPACES.filter(space => TIDY_WORKSPACES.includes(space.id)).flatMap(space => space.tabs));
const tidy = COMMAND_TABS.filter(tab => tidyIds.has(tab.id) && !tab.id.startsWith('ag_'));

test('a panel is cut to its number of buttons, and the one in use stays in sight', () => {
  assert.deepEqual(visibleItems(items(4)), { shown: items(4), hidden: 0 });
  const wide = visibleItems(items(12));
  assert.equal(wide.shown.length, RIBBON_COLUMNS);
  assert.equal(wide.hidden, 7);
  assert.deepEqual(wide.shown.map(item => item.main.label), ['c0', 'c1', 'c2', 'c3', 'c4']);   // the panel's own order decides
  const fit = visibleItems(items(9), { keep: command => command.label === 'c7' });
  assert.deepEqual(fit.shown.map(item => item.main.label), ['c0', 'c1', 'c2', 'c3', 'c7']);
  assert.equal(visibleItems(items(9), { keep: command => command.label === 'c1' }).shown.at(-1).main.label, 'c4');
});

test('every Design and Review tab takes its groups from one list, in that order', () => {
  assert.ok(tidy.length >= 17);
  for (const tab of tidy) {
    const all = tab.panels.map(panel => GROUP_ORDER.indexOf(panel.label)), places = tab.panels[0].columns ? all.slice(1) : all;   // the main group may stand first
    assert.ok(all.every(place => place >= 0), `${tab.id}: ${tab.panels.map(panel => panel.label)} has a group that is not in GROUP_ORDER`);
    assert.deepEqual(places, [...places].sort((a, b) => a - b), `${tab.id}: ${tab.panels.map(panel => panel.label)} is out of order`);
  }
});

test('a group shows a steady number of icons: the main one up to 6, the others up to 4, none a lone button', () => {
  for (const tab of tidy) {
    const main = tab.panels.filter(panel => panel.columns);
    assert.ok(main.length <= 1 && main.every(panel => panel.columns === MAIN_ICONS), `${tab.id}: one main group`);
    for (const panel of tab.panels.filter(panel => !panel.end)) {
      const count = groupCommands(usableCommands(panel.commands, tab.id === 'sketch' && panel.commands.some(command => command.sketching))).length;
      assert.ok(count >= 2, `${tab.id}/${panel.label} has ${count} button`);
    }
  }
});

test('the Solid tab has the usual tools in front, and the plane and measure tools beside them', () => {
  const solid = COMMAND_TABS.find(tab => tab.id === 'model'), make = solid.panels.find(panel => panel.label === 'Make');
  assert.deepEqual(visibleItems(groupCommands(make.commands), { columns: make.columns }).shown.map(item => item.main.group), ['Extrude', 'Cut', 'Revolve', 'Hole', 'Sweep', 'Loft']);
  const reference = solid.panels.find(panel => panel.label === 'Reference').commands;
  assert.deepEqual(groupCommands(reference).map(item => item.group), ['Plane', 'Axis', 'Construct point']);
  assert.ok(reference.every(command => command.shared && !command.key), 'the Reference tab stays their home');
});

test('the Sketch tab: nothing grey before a sketch, the drawing tools while drawing, Finish at the end', () => {
  const sketch = COMMAND_TABS.find(tab => tab.id === 'sketch');
  const groups = sketching => sketch.panels.filter(panel => usableCommands(panel.commands, sketching).length).map(panel => panel.label);
  assert.deepEqual(groups(false), ['Start', 'Bring in', 'Reference']);
  assert.deepEqual(groups(true), ['Bring in', 'Draw', 'Relations', 'Change', 'Check', 'Finish'].sort((a, b) => GROUP_ORDER.indexOf(a) - GROUP_ORDER.indexOf(b)));
  assert.deepEqual(sketch.panels.filter(panel => panel.end).map(panel => panel.label), ['Finish']);
});

test('what does not fit is folded, from the last group back, and the widths always fit', () => {
  const groups = [{ count: 16, limit: 6 }, { count: 15 }, { count: 3 }, { count: 3 }, { count: 3 }, { count: 6 }];
  const cell = 74, width = shown => shown.reduce((sum, icons) => sum + groupWidth(icons || 1, cell), 0);
  assert.deepEqual(fitGroups(groups, 0), [6, GROUP_ICONS, 3, 3, 3, GROUP_ICONS], 'no width known yet: the usual numbers');
  assert.deepEqual(fitGroups(groups, 4000), [6, GROUP_ICONS, 3, 3, 3, GROUP_ICONS]);
  for (let room = 560; room < 2200; room += 37) {
    const shown = fitGroups(groups, room, { cell });
    assert.ok(width(shown) <= room, `${room}: ${shown}`);
    const folded = shown.map(icons => icons === 0), first = folded.indexOf(true);
    assert.ok(first < 0 || folded.slice(first).every(Boolean), `${room}: folds from the end: ${shown}`);
    assert.ok(shown[0] >= 1);
  }
  assert.deepEqual(fitGroups([{ count: 1 }, { count: 1 }], 50), [1, 1], 'a group of one button has nothing to fold');
});

test('Insert brings files in and changes meshes in a group of their own; the parameters button has one name everywhere', () => {
  const insert = COMMAND_TABS.find(tab => tab.id === 'insert');
  assert.deepEqual(insert.panels.map(panel => panel.label), ['Bring in', 'Change', 'Output']);
  assert.ok(insert.panels[1].commands.every(command => /\.Mesh[A-Z]/.test(command.class)));
  const opens = COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands)).filter(command => command.action === 'parameters');
  assert.ok(opens.length >= 5 && opens.every(command => command.label === 'Parameters' && command.icon === 'FunctionSquare'));   // 5 since the copies in Flight and Forming went (2026-12-24)
});

test('Strength and Thermal are tabs of Analysis and hold only what needs a load or heat; parameters and sweep are in Review', () => {
  const actions = id => COMMAND_TABS.find(tab => tab.id === id).panels.flatMap(panel => panel.commands).map(command => command.action).filter(Boolean);
  assert.deepEqual(actions('sim_statics'), ['solid:check', 'large:check', 'buckling:check', 'frame:check', 'fatigue:check']);
  assert.deepEqual(actions('an_thermal'), ['thermal:check', 'heat-over-time:check', 'thermal-stress:check']);
  assert.deepEqual(WORKSPACES.find(space => space.id === 'analysis').tabs, ['inspect', 'an_check', 'an_surface', 'sim_statics', 'an_thermal']);
  assert.ok(actions('inspect').includes('inspect:properties'));
  assert.ok(actions('manage').includes('parameters') && actions('whatif').includes('parameters:sweep'));
});

test('a pinned command is on the bar, whatever the group already shows', () => {
  const row = withPinned(groupCommands([...Array.from({ length: 9 }, (_, i) => ({ label: `c${i}` })), { label: 'Mine', pinned: true }]), 6);
  assert.equal(row.limit, 7);
  assert.equal(visibleItems(row.items, { columns: row.limit }).shown.at(-1).main.label, 'Mine');
});

test('a group menu has its headings after the plain commands', () => {
  const rows = menuSections([{ label: 'a' }, { label: 'b', section: 'Motion' }, { label: 'c' }, { label: 'd', section: 'Motion' }]);
  assert.deepEqual(rows.map(row => [row.name, row.commands.map(command => command.label)]), [['', ['a', 'c']], ['Motion', ['b', 'd']]]);
});

test('every caption belongs to a group of kinds, and every fold icon to a group name', () => {
  const groups = new Set(COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands.map(command => command.group))));
  for (const name of Object.keys(GROUP_CAPTIONS)) assert.ok(groups.has(name), name);
  for (const name of Object.keys(FOLD_ICONS)) assert.ok(GROUP_ORDER.includes(name), name);
});

test('a sweep dialog asks for the path (or a path solid) first: one of the two is needed although each is optional', async () => {
  const { missingRequired } = await import('./src/moduleCommands.js');
  const describe = { parameters: [{ name: 'profile', required: true, default: null }, { name: 'path', required: false, default: null }, { name: 'pathSolid', required: false, default: null }, { name: 'twist', required: false, default: '0 deg' }] };
  assert.deepEqual(missingRequired(describe, { profile: 'a.profile' }), ['path']);
  assert.deepEqual(missingRequired(describe, { profile: 'a.profile', path: 'b.path' }), []);
  assert.deepEqual(missingRequired(describe, { profile: 'a.profile', pathSolid: 'c.solid' }), []);
  assert.deepEqual(missingRequired({ parameters: [{ name: 'path', required: false, default: null }] }, {}), [], 'a class without the pair is untouched');
});
