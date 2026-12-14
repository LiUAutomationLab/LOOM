// Design tools audit batch 7, follow-up (2026-12-09): Closed corner across features (SM-009) and the flat view beside the 3D (SM-012), the UI side.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { COMMAND_TABS } from './src/commandMap.js';
import { PROMPTS, LABELS } from './src/toolPromptsSheet.js';
import { pickOnlyFor } from './src/moduleCommands.js';
import { iconFor } from './src/moduleIcons.js';

const commands = id => COMMAND_TABS.find(item => item.id === id).panels.flatMap(panel => [...panel.commands, ...(panel.more || [])]);
const library = path => readFileSync(new URL(`../model_library/Standard Library/Geometry/${path}`, import.meta.url), 'utf8');

// Audit SM-009 (2026-12-08): a corner could be closed only between flanges of one Edge flange.
test('Closed corner is on the Sheet tab, its flanges are clicked as faces, and its rows have words', () => {
  const button = commands('sheetmetal').find(command => command.class === 'Geometry.SheetMetal.ClosedCorner');
  assert.ok(button, 'a Closed corner button');
  assert.match(button.tip, /butt|overlap/);
  assert.equal(pickOnlyFor('Geometry.SheetMetal.ClosedCorner', 'at'), 'face');
  for (const row of ['at', 'kind', 'gap', 'ratio']) assert.ok(PROMPTS.ClosedCorner[row], row);
  assert.equal(LABELS.ClosedCorner.at, 'Flanges, in pairs');
  assert.equal(iconFor('Geometry.SheetMetal.ClosedCorner'), 'SquareDashed');
  const mt = library('12SheetMetal/ClosedCorner.mt');
  assert.match(mt, /operation closedCorner;/);
  assert.match(mt, /domain \["butt", "overlap", "underlap"\] default "butt"/);
});

// Audit SM-012 (2026-12-08): the flat pattern beside the 3D with a bend list; a bend picked in either view is shown in both.
const PART = {
  id: 'm1', label: 'back', flat: false, box: [0, 0, 123.5, 83.5],
  outline: [{ kind: 'line', a: [0, 0], b: [100, 0] }, { kind: 'arc', centre: [0, 0], radius: 5, from: 0, to: 90 }, { kind: 'circle', centre: [50, 30], radius: 3 }],
  bends: [
    { number: 1, direction: 'up', angle: 90, radius: 2, length: 60, flange: 20, on: 'base', flat: [[101.7, 0], [101.7, 60]],
      folded: [[0.1021, 0, 0.0019], [0.1021, 0.06, 0.0019]], laid: [[0.1017, 0, 0.002], [0.1017, 0.06, 0.002]], reach: 0.008 },
    { number: 2, direction: 'down', angle: 45, radius: 2, length: 100, flange: 20, on: 'base', flat: [[0, 61.7], [100, 61.7]],
      folded: [[0, 0.0621, 0.0019], [0.1, 0.0621, 0.0019]], laid: [[0, 0.0617, 0.002], [0.1, 0.0617, 0.002]], reach: 0.008 },
  ],
};

test('Flat view is a Sheet > Flat button that P6Dialogs opens as its own panel', async () => {
  const button = commands('sheetmetal').find(command => command.action === 'sheet:flat-view');
  assert.ok(button, 'a Flat view button');
  const dialogs = readFileSync(new URL('./src/p6/P6Dialogs.jsx', import.meta.url), 'utf8');
  assert.match(dialogs, /'sheet:flat-view'\]\)/);
  assert.match(dialogs, /<SheetFlatPanel /);
  const panel = readFileSync(new URL('./src/SheetFlatPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /mt-measure-pick/, 'a click in the 3D view picks a bend');
  assert.match(panel, /mt-analysis-overlay/, 'the picked bend is drawn in the 3D view');
  const { flatViewUrl } = await import('./src/sheetFlatView.js');
  assert.match(flatViewUrl('User Library/P/Box.mt'), /kind=sheet-flat/);
});

test('the bend list has number, direction, angle, radius and length in the file units', async () => {
  const { bendRows } = await import('./src/sheetFlatView.js');
  const rows = bendRows(PART, { units: 'mm', decimals: 1 });
  assert.deepEqual(rows.map(row => [row.number, row.direction, row.angle, row.radius, row.length]), [[1, 'Up', '90°', '2 mm', '60 mm'], [2, 'Down', '45°', '2 mm', '100 mm']]);
  assert.equal(bendRows(PART, { units: 'in', decimals: 2 })[0].length, '2.36 in');
  assert.deepEqual(bendRows(null, {}), []);
});

test('a click on the part names the nearest bend within its reach, folded or laid flat', async () => {
  const { nearestBend } = await import('./src/sheetFlatView.js');
  assert.deepEqual(nearestBend([PART], 'm1', [0.103, 0.03, 0.003]), { part: 0, number: 1 });
  assert.deepEqual(nearestBend([PART], 'm1', [0.05, 0.063, 0.001]), { part: 0, number: 2 });
  assert.equal(nearestBend([PART], 'm1', [0.05, 0.03, 0.002]), null, 'the middle of the plate is no bend');
  assert.deepEqual(nearestBend([PART], 'm1', [0.1017, 0.01, 0.002], true), { part: 0, number: 1 });
  assert.deepEqual(nearestBend([PART], 'unknown', [0.103, 0.03, 0.003]), { part: 0, number: 1 }, 'a body the view does not know: any part');
  assert.equal(nearestBend([PART, { ...PART, id: 'm2' }], 'm2', [0.103, 0.03, 0.003]).part, 1);
});

test('the 3D view draws every bend line, the picked one in the pick colour and labelled', async () => {
  const { bendOverlay, BEND_COLOURS, PICKED_COLOUR } = await import('./src/sheetFlatView.js');
  const none = bendOverlay([PART], null);
  assert.deepEqual(none.lines.map(line => line.color), [BEND_COLOURS.up, BEND_COLOURS.down]);
  assert.equal(none.markers.length, 0);
  const one = bendOverlay([PART], { part: 0, number: 2 }, true);
  assert.equal(one.lines[1].color, PICKED_COLOUR);
  assert.deepEqual(one.lines[1].points, PART.bends[1].laid);
  assert.equal(one.markers[0].label, 'bend 2');
});

test('the drawing: a viewBox round the blank, y flipped, and SVG paths for lines, arcs and circles', async () => {
  const { viewBoxOf, outlinePath } = await import('./src/sheetFlatView.js');
  const [x, y, w, h] = viewBoxOf(PART).split(' ').map(Number);
  assert.ok(x < 0 && y < -83.5 && w > 123.5 && h > 83.5);
  assert.equal(outlinePath(PART.outline[0]), 'M0 0L100 0');
  assert.match(outlinePath(PART.outline[1]), /^M5 0A5 5 0 0 0 0 -5$/);
  assert.equal((outlinePath(PART.outline[2]).match(/A/g) || []).length, 2);
});
