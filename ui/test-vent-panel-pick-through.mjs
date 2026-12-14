// Hands-on HS-15 (2026-12-08): the Vent panel is grouped as the flange panels are, and Alt + click picks through a wall to the floor behind it.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { groupsFor, groupedNames } from './src/panelGroups.js';
import { hitThrough } from './src/pickThrough.js';
import { explainError } from './src/kernelErrors.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const VENT = ['sheet', 'at', 'rows', 'columns', 'pitchU', 'pitchV', 'slotLength', 'slotWidth', 'shape', 'angle', 'outline', 'margin', 'fill']
  .map(name => ({ name, required: name === 'sheet' || name === 'at', default: name === 'sheet' || name === 'at' ? undefined : '1' }));

test('HS-15: Vent shows the sheet, the centre, the opening and the grid; spacing and area fold away', () => {
  const groups = groupsFor('Geometry.SheetMetal.Vent', VENT);
  assert.deepEqual(groups.map(group => group.id), ['vent-spacing', 'vent-area']);
  const folded = groupedNames(groups);
  assert.deepEqual(VENT.map(row => row.name).filter(name => !folded.has(name)), ['sheet', 'at', 'rows', 'columns', 'slotLength', 'slotWidth', 'shape']);
  assert.deepEqual(groupsFor('Geometry.Solids.RevolveProfile', [{ name: 'angle', default: '360 deg' }]).filter(group => group.id.startsWith('vent')), [], 'angle elsewhere is not folded');
});

test('HS-15: Alt + click passes the faces parallel to the first one hit', () => {
  const wallOut = { n: { x: 0, y: -1, z: 0 } }, wallIn = { n: { x: 0, y: 1, z: 0 } }, floor = { n: { x: 0, y: 0, z: 1 } };
  const normalOf = hit => hit.n;
  assert.equal(hitThrough([wallOut, wallIn, floor], normalOf), floor, 'through the near wall onto the floor');
  assert.equal(hitThrough([floor, { n: { x: 0, y: 0, z: -1 } }], normalOf), floor, 'nothing behind that turns: the first hit');
  assert.equal(hitThrough([], normalOf), null);
});

test('HS-15: the wiring and the words', () => {
  const view = read('./src/ThreeWireframe.jsx');
  assert.match(view, /const face = through \? hitThrough\(faceHits\.filter\(hit => hit\.face\), hit => sceneNormal\(hit, raycaster\.ray\)\) : faceHits\[0\];/);
  assert.match(view, /!through && screenGap\(edge\.point\)/, 'with Alt the face wins over a nearby edge');
  assert.match(read('./src/toolPromptsHints.js'), /Alt \+ click picks through it/);
  assert.match(explainError('A vent works on the base flange: put the point on the base sheet, not on a flange or away from it').fix, /Alt \+ click picks through the wall/);
});
