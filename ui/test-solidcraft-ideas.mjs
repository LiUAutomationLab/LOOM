import assert from 'node:assert/strict';
import { test } from 'node:test';
import { clampTimelinePosition, mergeHiddenOutputs, timelineHiddenKeys, timelineSteps } from './src/modelTimeline.js';
import { objectAtOffset, sourceSelectionRange, sourceSnippet } from './src/sourceSelection.js';
import { clearDraft, forgetRecent, listDrafts, MAX_RECENT, readDraft, readRecent, readThumbnail,
  rememberRecent, saveDraft, saveThumbnail } from './src/workspaceMemory.js';

const row = (id, producer, port) => ({ id, provenance: { producer_method_instance_id: producer, output_port: port } });
const wire = { points: [row('p1', 'a', 'pts'), row('p2', 'a', 'pts')], edges: [row('e1', 'b', 'line')], curves: [], meshes: [row('m1', 'c', 'solid')] };

function fakeStorage(seed = {}) {
  const map = new Map(Object.entries(seed));
  return { get length() { return map.size; }, key: i => [...map.keys()][i] ?? null,
    getItem: k => map.has(k) ? map.get(k) : null, setItem: (k, v) => { map.set(k, String(v)); }, removeItem: k => { map.delete(k); } };
}

test('timeline steps follow evaluation order, one per module output', () => {
  const steps = timelineSteps(wire);
  assert.deepEqual(steps.map(s => s.key), ['a:pts', 'b:line', 'c:solid']);
  assert.deepEqual(steps.map(s => s.index), [0, 1, 2]);
  assert.equal(steps[0].count, 2);
});

test('timeline cut-off hides later steps and shows everything at the end', () => {
  const steps = timelineSteps(wire);
  assert.deepEqual([...timelineHiddenKeys(steps, 1)], ['b:line', 'c:solid']);
  assert.deepEqual([...timelineHiddenKeys(steps, 0)].length, 3);
  assert.equal(timelineHiddenKeys(steps, 3).size, 0);
  assert.equal(timelineHiddenKeys(steps, null).size, 0);
});

test('timeline keeps manual hiding and clamps scrub positions', () => {
  const steps = timelineSteps(wire), manual = new Set(['a:pts']);
  assert.equal(mergeHiddenOutputs(manual, steps, 3), manual);
  assert.deepEqual([...mergeHiddenOutputs(manual, steps, 2)].sort(), ['a:pts', 'c:solid']);
  assert.equal(clampTimelinePosition(9, 3), 3);
  assert.equal(clampTimelinePosition(-2, 3), 0);
  assert.equal(clampTimelinePosition(NaN, 3), 3);
});

test('caret offset selects the tightest object span', () => {
  const text = 'MT X {\n  module A a;\n  module B b;\n}';
  const outer = { start: 0, end: text.length, line: 1 };
  const a = { start: text.indexOf('module A'), end: text.indexOf('module A') + 'module A a;'.length, line: 2 };
  const b = { start: text.indexOf('module B'), end: text.indexOf('module B') + 'module B b;'.length, line: 3 };
  const locations = { whole: outer, a, b };
  assert.equal(objectAtOffset(text, locations, text.indexOf('module A') + 3), 'a');
  assert.equal(objectAtOffset(text, locations, text.indexOf('module B') + 3), 'b');
  assert.equal(objectAtOffset(text, locations, 2), 'whole');
  assert.equal(objectAtOffset(text, {}, 2), null);
});

test('caret mapping round-trips with sourceSelectionRange across CRLF and astral characters', () => {
  const text = 'MT X {\r\n  // 𝔘 note\r\n  module A a;\r\n}';
  const start = Array.from(text).indexOf('m', Array.from(text).indexOf('A') - 8);
  const location = { start, end: start + 'module A a;'.length, line: 3 };
  const [from] = sourceSelectionRange(text, location);
  assert.equal(objectAtOffset(text, { a: location }, from + 2), 'a');
  assert.equal(objectAtOffset(text, { a: location }, 1), null);
});

test('source snippet shows the declaration with context', () => {
  const text = 'one\ntwo\nthree\nfour';
  assert.deepEqual(sourceSnippet(text, { line: 3 }), { first: 2, active: 3, lines: ['two', 'three', 'four'] });
  assert.deepEqual(sourceSnippet(text, { line: 1 }, 0), { first: 1, active: 1, lines: ['one'] });
  assert.equal(sourceSnippet(text, null), null);
});

test('recent files are most-recent-first, de-duplicated and capped', () => {
  const storage = fakeStorage();
  for (let i = 0; i < MAX_RECENT + 3; i++) rememberRecent(`P/f${i}.mt`, storage, i);
  rememberRecent('P/f5.mt', storage, 100);
  const rows = readRecent(storage);
  assert.equal(rows.length, MAX_RECENT);
  assert.equal(rows[0].path, 'P/f5.mt');
  assert.equal(rows.filter(r => r.path === 'P/f5.mt').length, 1);
  assert.equal(forgetRecent('P/f5.mt', storage).some(r => r.path === 'P/f5.mt'), false);
});

test('drafts are only kept when they differ from the saved file, and can be recovered', () => {
  const storage = fakeStorage();
  assert.equal(saveDraft('P/a.mt', 'edited', 'saved', storage, 5), true);
  assert.deepEqual(readDraft('P/a.mt', storage), { path: 'P/a.mt', source: 'edited', savedAt: 5 });
  assert.deepEqual(listDrafts(storage), [{ path: 'P/a.mt', savedAt: 5, characters: 6 }]);
  assert.equal(saveDraft('P/a.mt', 'saved', 'saved', storage), false);
  assert.equal(readDraft('P/a.mt', storage), null);
  saveDraft('P/b.mt', 'x', 'y', storage); clearDraft('P/b.mt', storage);
  assert.deepEqual(listDrafts(storage), []);
});

test('thumbnails accept only small image data URLs', () => {
  const storage = fakeStorage();
  const good = 'data:image/png;base64,' + 'A'.repeat(5000);
  assert.equal(saveThumbnail('P/a.mt', good, storage), true);
  assert.equal(readThumbnail('P/a.mt', storage), good);
  assert.equal(saveThumbnail('P/blank.mt', 'data:image/jpeg;base64,' + 'A'.repeat(1500), storage), false);
  assert.equal(saveThumbnail('P/a.mt', 'javascript:alert(1)', storage), false);
  assert.equal(saveThumbnail('P/a.mt', 'data:image/png;base64,' + 'A'.repeat(300_000), storage), false);
  assert.equal(readThumbnail('P/none.mt', storage), null);
});

test('storage failures never throw', () => {
  const broken = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }, removeItem() { throw new Error('blocked'); } };
  assert.deepEqual(readRecent(broken), []);
  assert.equal(saveDraft('P/a.mt', 'x', 'y', broken), false);
  assert.deepEqual(listDrafts(broken), []);
  assert.equal(readThumbnail('P/a.mt', broken), null);
});

import { locationForObject, objectForLocationKey, sourceKeysForRow, sourceLinkIndex } from './src/sourceLinks.js';

const FILE = 'User Library/B2SimpleTruss/B2SimpleTruss.mt';
const chainRow = (id, calls) => ({ id, provenance: { mt_call_chain: calls.map(([source_path, instance_path, output_port]) => ({ source_path, instance_path, output_port })) } });
const beam = chainRow('beam0', [['Standard Library/Polyline.mt', 'make_output.truss.bottomBeam', 'curve'], ['User Library/B2SimpleTruss/Parts/Made/Truss.mt', 'make_output.truss', 'beams'], [FILE, 'make_output', 'beams']]);
const joint = chainRow('joint0', [['Standard Library/Sphere.mt', 'make_output.truss.jointSpheres.each_center[0].sphere', 'solid'], ['User Library/B2SimpleTruss/Parts/Made/Truss.mt', 'make_output.truss', 'joints'], [FILE, 'make_output', 'joints']]);
const base = chainRow('base0', [['Standard Library/PointXYZ.mt', 'make_output.baseline.start', 'point'], [FILE, 'make_output', 'baseline']]);

test('a generated row maps to its module call and its public output', () => {
  assert.deepEqual(sourceKeysForRow(beam, FILE), ['body:algorithm.truss', 'body:@outputs/port/beams']);
  assert.deepEqual(sourceKeysForRow(base, FILE), ['body:algorithm.baseline', 'body:@outputs/port/baseline']);
  assert.deepEqual(sourceKeysForRow(beam, 'Other.mt'), []);
  assert.deepEqual(sourceKeysForRow({ id: 'x' }, FILE), []);
});

test('3D object resolves to a source span, and a source key resolves back to an object', () => {
  const links = sourceLinkIndex({ points: [base], curves: [beam], meshes: [joint] }, FILE);
  const locations = { 'body:algorithm.truss': { line: 25 }, 'body:@outputs/port/joints': { line: 40 }, 'geometry_length': { line: 18 } };
  assert.deepEqual(locationForObject('beam0', locations, links), { line: 25 });
  assert.deepEqual(locationForObject('joint0', locations, links), { line: 25 });
  assert.deepEqual(locationForObject('base0', locations, links), null);
  assert.deepEqual(locationForObject('geometry_length', locations, links), { line: 18 });
  assert.equal(locationForObject(null, locations, links), null);
  assert.equal(objectForLocationKey('body:algorithm.truss', links), 'beam0');
  assert.equal(objectForLocationKey('body:algorithm.truss/port/height', links), 'beam0');
  assert.equal(objectForLocationKey('body:@outputs/port/joints', links), 'joint0');
  assert.equal(objectForLocationKey('body:algorithm.nothing', links), null);
});

test('a body made by one module and passed through another (a material) links to both statements', () => {
  const TABLE = 'User Library/Table/SimpleTable.mt';
  const top = chainRow('tabletop', [['Standard Library/Geometry/06Solids/ExtrudeClosedProfile.mt', 'make_output.top.plate', 'solid'],
    ['Standard Library/Geometry/06Solids/PlanarQuadPlate.mt', 'make_output.top', 'solid'],
    ['Standard Library/Geometry/07Operations/AssignMaterial.mt', 'make_output.topWood', 'solid'], [TABLE, 'make_output', 'top']]);
  // nearest the output first, so 3D -> code still lands on the last statement that touched it
  assert.deepEqual(sourceKeysForRow(top, TABLE), ['body:algorithm.topWood', 'body:algorithm.top', 'body:@outputs/port/top']);
  const links = sourceLinkIndex({ meshes: [top] }, TABLE);
  assert.equal(objectForLocationKey('body:algorithm.top', links), 'tabletop');      // the caret on `module ... top;` selects it
  assert.equal(objectForLocationKey('body:algorithm.topWood', links), 'tabletop');
});

test('a click on one body of a step with several takes that body, not the first one (Side core, Split, Shut-offs; 2026-12-14)', async () => {
  const { outputOfRow } = await import('./src/sourceLinks.js'), { referenceFor } = await import('./src/featureGuide.js');
  const slider = chainRow('s', [['Standard Library/SideCore.mt', 'make_output.slide', 'slider'], [FILE, 'make_output', 'slider']]);
  assert.equal(outputOfRow(slider, FILE), 'slide.slider');
  assert.equal(outputOfRow(beam, FILE), 'truss.beams');
  assert.equal(outputOfRow(chainRow('e', [['Standard Library/Box.mt', 'make_output.many.each_at[2]', 'solid'], [FILE, 'make_output', 'many']]), FILE), null);
  assert.equal(outputOfRow({ id: 'x' }, FILE), null);
  assert.equal(sourceLinkIndex({ meshes: [slider] }, FILE).outputById.get('s'), 'slide.slider');
  const rows = [{ text: 'slide.half', type: 'Solid' }, { text: 'slide.slider', type: 'Solid' }, { text: 'slide.stroke', type: 'Length' }];
  assert.equal(referenceFor('slide', 'Solid', rows, 'slide.slider'), 'slide.slider');
  assert.equal(referenceFor('slide', 'List<Solid>', rows, 'slide.slider'), 'slide.slider');
  assert.equal(referenceFor('slide', 'Solid', rows), 'slide.half');
  assert.equal(referenceFor('slide', 'Length', rows, 'slide.slider'), 'slide.stroke');
});
