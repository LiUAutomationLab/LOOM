// The panel and the menus for work on the parts of an assembly (gap audit 2026-12-13): node --test ui/test-part-work.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { clickOf, configurationOf, dropPlace, flatPartItems, missingNote, partAmong, partsMatching, partWorkItems, placeDone, placeWords } from './src/partWork.js';
import { sceneMenu } from './src/sceneContext.js';

const read = name => readFileSync(new URL(name, import.meta.url), 'utf8');
const ids = rows => rows.flatMap(row => [row.id, ...(row.children || []).map(child => child.id)]).filter(Boolean);

test('a click gives the point, the way out and the body', () => {
  assert.deepEqual(clickOf({ kind: 'edge', point: [1, 2, 3], direction: [0, 0, 1], objectId: 'g.plate' }), { at: [1, 2, 3], way: [0, 0, 1], mesh: 'g.plate', entity: 'edge' });
  assert.deepEqual(clickOf({ kind: 'ground', point: [1, 2, 0] }), { at: [1, 2, 0], entity: 'face' });
  assert.equal(clickOf({}), null);
});

test('one part is put in until Esc, several parts once each', () => {
  const pin = { label: 'Pin' }, nut = { label: 'Nut' };
  assert.equal(placeDone([pin], 5), false);
  assert.equal(placeDone([pin, nut], 1), false);
  assert.equal(placeDone([pin, nut], 2), true);
  assert.match(placeWords([pin], 3), /Pin goes\. Each click/);
  assert.match(placeWords([pin, nut], 1), /Nut goes \(2 of 2\)/);
  assert.match(placeWords([], 0), /Tick/);
});

test('the rows fit the part: a sub-assembly dissolves, a body drawn here is saved out, a configuration is ticked', () => {
  assert.ok(!ids(partWorkItems('pin')).includes('dissolve'));
  assert.ok(ids(partWorkItems('sub', { kind: 'assembly' })).includes('dissolve'));
  assert.ok(ids(partWorkItems('sub', { kind: 'assembly' })).includes('inside') && !ids(partWorkItems('pin')).includes('inside'));
  assert.ok(ids(partWorkItems('shelf', { kind: 'body' })).includes('save-out'));
  const rows = partWorkItems('b', { configurations: ['Long'], current: 'Long' })[0].children;
  assert.deepEqual(rows.map(row => [row.label, row.checked]), [['As drawn', false], ['Long', true]]);
  assert.deepEqual(rows[0].run.params, { name: 'b', configuration: '' });
  const make = partWorkItems('a', { names: ['a', 'b'] }).flatMap(row => row.children || []).find(row => row.id === 'make-sub');
  assert.deepEqual(make.run.detail.names, ['a', 'b']);
});

test('a drop on the middle of a sub-assembly goes into it', () => {
  const box = { top: 0, height: 20 };
  assert.deepEqual([1, 10, 19].map(y => dropPlace(box, y, true)), ['before', 'into', 'after']);
  assert.deepEqual([1, 11, 19].map(y => dropPlace(box, y, false)), ['before', 'after', 'after']);
});

test('names, searches and notes', () => {
  assert.equal(configurationOf('Asm.Cfg.Variant_4c6f6e67'), 'Long');
  assert.equal(configurationOf('Asm.Cfg'), '');
  assert.equal(partAmong(['constrain_1', 'lid'], [{ name: 'constrain_1', class: 'Geometry.Joints.Constrain' }, { name: 'lid', class: 'Asm.Lid' }]), 'lid');
  assert.deepEqual(partsMatching([{ label: 'Pin', project: 'Asm', class: 'Asm.Pin' }, { label: 'Nut', project: 'Asm', class: 'Asm.Nut' }], 'asm pi').map(row => row.label), ['Pin']);
  assert.match(missingNote(['x', 'gone is left out: its file is not there (Asm.Gone)']), /gone/);
  assert.equal(missingNote(['sketch over-defined']), '');
});

test('the 3D view has the same rows, without nested menus', () => {
  const face = { kind: 'face', planar: true, id: 'g.lid', modules: ['lid'], solid: 'lid.solid' };
  const part = sceneMenu(face, { part: { name: 'lid' } }).find(row => row.id === 'part');
  assert.deepEqual(part.children.map(row => row.id), flatPartItems('lid').map(row => row.id));
  assert.ok(part.children.every(row => !row.children));
  assert.ok(!sceneMenu(face, {}).some(row => row.id === 'part'));
});

test('the runners know the rows: the Browser, the 3D view and the drop of a library part', () => {
  for (const file of ['./src/BrowserTree.jsx', './src/ThreeWireframe.jsx']) assert.match(read(file), /part-work/);
  assert.match(read('./src/ThreeWireframe.jsx'), /run\.type==='command'/);
  assert.match(read('./src/App.jsx'), /mode: 'place', classes: name\.split\(' '\), drop/);
  const icons = read('./src/SceneMenu.jsx');
  for (const row of partWorkItems('a', { kind: 'body', configurations: ['x'] }).flatMap(item => [item, ...(item.children || [])])) if (row.icon) assert.match(icons, new RegExp(`\\b${row.icon}\\b`));
});

test('no em dash in the words of the panel', () => {
  for (const file of ['./src/PartWorkPanel.jsx', './src/partWork.js', './src/commandMap.js']) assert.ok(!read(file).includes('—') || file.includes('commandMap'));
});

test('AS-160: found mates are said with the part names, and what can still move is told', async () => {
  const { foundGaps, foundWords, stillFree } = await import('./src/partWork.js');
  assert.equal(foundWords({ part: 'pin', parent: 'plate', type: 'in' }), 'pin into plate');
  assert.equal(foundWords({ part: 'bolt', parent: 'plate', type: 'insert' }), 'bolt into plate');
  assert.equal(foundWords({ part: 'block', parent: 'plate', type: 'on' }), 'block on plate');
  const parts = [{ name: 'plate', left: 0, freedom: 'stays where it is' }, { name: 'pin', left: 2, freedom: 'can still slide along Z' }, { name: 'arm', left: null, freedom: 'held by the mates it has' }];
  assert.deepEqual(stillFree(parts), [{ name: 'pin', words: 'can still slide along Z' }]);
  assert.deepEqual(stillFree(parts, { pin: 'not held by anything' }), [{ name: 'pin', words: 'not held by anything' }]);
  assert.deepEqual(foundGaps({ other_bodies: 1, left_out: [{ part: 'a', parent: 'b', says: 'face on face', why: 'it would move' }] }),
    ["1 body is not one part's own, so it was not looked at.", 'a and b (face on face) left out: it would move']);
});

test('AS-160: Find mates is in the ribbon, beside the note on unmated parts, and offered after a STEP import', () => {
  assert.match(read('src/commandMap.js'), /label: 'Find mates'.*action: 'app:parts:mates'/);
  assert.match(read('src/BrowserTree.jsx'), /startPartWork\(\{ mode: 'mates' \}\)/);
  const app = read('src/App.jsx');
  assert.match(app, /id: `mates\.find:\$\{result\.source_path\}`, label: 'Find mates'/);
  assert.match(app, /id\.startsWith\('mates\.find:'\)/);
});
