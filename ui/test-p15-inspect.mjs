// Inspect options of P15 (SolidCraft rows SC143-SC158): picked faces and edges, the section on a face's plane with offset, flip, hatch and a
// second plane, mass per component, contact sets and skipped pairs, compare options; the interference and BOM queries. Defaults send what
// they sent before.
import assert from 'node:assert/strict';
import { DEFAULT_OPTIONS, PICK_KINDS, requestOptions, toggleExcluded, togglePick } from './src/analysisPanelModel.js';
import { bomQuery, interferenceQuery, toggledPair } from './src/inspectReport.js';

// defaults are unchanged
assert.deepEqual(requestOptions('section', DEFAULT_OPTIONS.section), { normal: [0, 0, 1] });
assert.deepEqual(requestOptions('mass', DEFAULT_OPTIONS.mass), {});
assert.deepEqual(requestOptions('contact', DEFAULT_OPTIONS.contact), { tolerance: 0.000001 });
assert.deepEqual(requestOptions('compare', { ...DEFAULT_OPTIONS.compare, a: 'b1', b: 'b2' }), { against: 'bodies', a: 'b1', b: 'b2' });
assert.deepEqual(requestOptions('isocurves', DEFAULT_OPTIONS.isocurves, []), { count: 6 });

// picked faces and edges
const pick = { body: 'b1', point: [0.01, 0, 0], snap: 0.001 };
assert.deepEqual(requestOptions('isocurves', DEFAULT_OPTIONS.isocurves, [pick]).picks, [{ body: 'b1', point: [0.01, 0, 0], kind: 'face' }]);
assert.equal(requestOptions('continuity', DEFAULT_OPTIONS.continuity, [pick]).picks[0].kind, 'edge');
assert.deepEqual(Object.keys(PICK_KINDS).sort(), ['comb', 'continuity', 'isocurves', 'min-radius', 'section']);
let picks = togglePick([], pick, 'comb');
picks = togglePick(picks, { body: 'b1', point: [0.05, 0, 0], snap: 0.001 }, 'comb');
assert.equal(picks.length, 2, 'a second click adds a comb');
assert.equal(togglePick(picks, { body: 'b1', point: [0.0102, 0, 0], snap: 0.001 }, 'comb').length, 1, 'clicking the same spot again drops it');
assert.equal(togglePick(picks, pick, 'section').length, 1, 'a section takes one face');

// the section
const face = requestOptions('section', { ...DEFAULT_OPTIONS.section, plane: 'XY', offset_mm: 5 }, [pick]);
assert.deepEqual(face, { offset: 0.005, face: { body: 'b1', point: [0.01, 0, 0] } }, 'a picked face sets the plane');
assert.deepEqual(requestOptions('section', { ...DEFAULT_OPTIONS.section, plane: 'YZ', flip: true, hatch_mm: 2 }), { plane: 'YZ', flip: true, hatch: 0.002 });
assert.deepEqual(requestOptions('section', { ...DEFAULT_OPTIONS.section, second: true, origin2: [10, 0, 0], normal2: [1, 0, 0] }).sections, [{ origin: [0.01, 0, 0], normal: [1, 0, 0] }]);

// mass, contact, compare
assert.deepEqual(requestOptions('mass', { ...DEFAULT_OPTIONS.mass, per: 'component' }), { per: 'component' });
const skip = toggleExcluded(DEFAULT_OPTIONS.contact, 'a', 'b');
assert.deepEqual(requestOptions('contact', skip).exclude, [['a', 'b']]);
assert.deepEqual(toggleExcluded(skip, 'b', 'a').exclude, [], 'skipping the pair again (either order) checks it again');
assert.deepEqual(requestOptions('contact', { ...DEFAULT_OPTIONS.contact, sets: true, setA: ['a'], setB: ['b', 'c'] }).sets, [['a'], ['b', 'c']]);
assert.equal(requestOptions('contact', { ...DEFAULT_OPTIONS.contact, sets: true, setA: ['a'], setB: [] }).sets, undefined, 'two sets or none');
const compare = requestOptions('compare', { ...DEFAULT_OPTIONS.compare, a: 'b1', b: 'b2', show: 'added', tolerance_mm3: 2, deviation: true, spacing_mm: 1, addedColor: '#0000ff' });
assert.deepEqual(compare, { against: 'bodies', a: 'b1', b: 'b2', show: 'added', tolerance: 2e-9, deviation: true, spacing: 0.001, addedColor: '#0000ff' });

// interference and the bill of materials
assert.deepEqual(interferenceQuery({ clearance: '0' }), { clearance: '0', sameGroup: 'ignore' });
assert.deepEqual(interferenceQuery({ clearance: 1, sameGroup: true, only: ['a', 'b'], exclude: [['a', 'b']], budget: '10' }),
  { clearance: '1', sameGroup: 'check', only: 'a,b', exclude: '[["a","b"]]', budget: '10' });
assert.deepEqual(toggledPair(toggledPair([], 'a', 'b'), 'b', 'a'), []);
assert.deepEqual(bomQuery({}), {});
assert.deepEqual(bomQuery({ levels: 'indented', groupby: 'material' }), { levels: 'indented', groupby: 'material' });
console.log('p15 inspect options ok');

// Audit AS-007 (2026-12-08): the clearance is typed in the document's unit and sent in metres.
import { readFileSync } from 'node:fs';
assert.deepEqual(interferenceQuery({ clearance: '0.5', unitScale: 0.001 }), { clearance: '0.0005', sameGroup: 'ignore' });
assert.deepEqual(interferenceQuery({ clearance: '2', unitScale: 0.0254 }), { clearance: '0.0508', sameGroup: 'ignore' });
{
  const dialog = readFileSync(new URL('./src/InspectDialog.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(dialog, /Clearance \(m\)/);
  assert.match(dialog, /unitScale: LENGTH_UNITS\[units\]/);
}
