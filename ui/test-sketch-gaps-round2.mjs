// Sketching gaps, second round (docs/audits/sketching-and-dimensioning-gaps-2026-12-13.xlsx): each test names its row.
import test from 'node:test';
import assert from 'node:assert/strict';
import { constraintClick, constraintFromSelection } from './src/sketch/sketchInput.js';
import { applicableRelations, contextItems } from './src/sketch/sketchMenus.js';
import { bodyUnder, brokenLink, heldToPart, linkable, pickForLost, pickOnPart, snapSpot, snappedPoints, solidBefore, withNewEdge, withPicked } from './src/sketch/sketchLinkTool.js';
import { frameOf } from './src/sketchProfiles.js';
import { linkItems, usedReferences, writeLinked } from './src/sketch/linkedEdges.js';
import { applyExtraRelation, extraRelations } from './src/sketch/sketchDimKinds.js';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { applySolved, edgesOf, evalAngle, evalCount, evalDimension, readSketch, removeSelected, setConstruction, writeItem, writeSketch } from './src/sketch/sketchModel.js';
import { linearOrbs, patternRule } from './src/sketch/sketchGaps.js';
import { editPattern, patternOf, putPattern, ruleAnswers } from './src/sketch/sketchPatternItem.js';
import { CLICK_TOOLS, constraintRows } from './src/sketch/sketchTools.js';
import { repairChoices } from './src/sketch/sketchRepair.js';
import { relationRows } from './src/sketch/sketchRelationList.js';
import { lastGoodShape } from './src/sketch/solveOnce.js';

const root = resolve(import.meta.dirname, '..');
const PYTHON = [resolve(root, '.venv/Scripts/python.exe'), resolve(root, '../cadagent/.venv/Scripts/python.exe'), resolve(root, '.venv/bin/python')].find(existsSync);
const solver = { skip: PYTHON ? false : 'no Python environment beside this checkout' };
// One sketch solved by the real solver, as the editor asks for it
function solve(row) {
  const program = 'import sys, json\nfrom mtstudio.kernel.sketch import editor_state\nr = json.load(sys.stdin)\nprint(json.dumps(editor_state(r["entities"], r["dimensions"], angles=r["angles"], counts=r["counts"])))';
  const out = spawnSync(PYTHON, ['-c', program], { input: JSON.stringify(row), env: { ...process.env, PYTHONPATH: root }, encoding: 'utf8', timeout: 120000, maxBuffer: 1 << 28 });
  assert.equal(out.status, 0, out.stderr);
  return JSON.parse(out.stdout.trim().split('\n').pop());
}

const line = { name: 'l', t: 'line', a: 'p', b: 'q' }, circle = { name: 'k', t: 'circle', c: 'm' }, ellipse = { name: 'e', t: 'ellipse', c: 'n' }, other = { name: 'f', t: 'ellipse', c: 'w' };
const spline = { name: 's', t: 'spline', points: ['a', 'b', 'c'] }, twin = { name: 't', t: 'spline', points: ['g', 'h', 'i'] };

test('SK-058: tangent is offered for ellipses and splines, not for two lines', () => {
  for (const edge of [ellipse, spline, circle]) {
    assert.deepEqual(constraintFromSelection('tangent', [], [line, edge]), { t: 'tangent', refs: ['l', edge.name] });
    assert.deepEqual(constraintClick('tangent', constraintClick('tangent', null, { edge }).draft, { edge: line }), { apply: { t: 'tangent', refs: [edge.name, 'l'] } });
  }
  assert.equal(constraintFromSelection('tangent', [], [line, { ...line, name: 'l2' }]), null);
  assert.equal(constraintFromSelection('tangent', [], [spline, spline]), null);
});
test('SK-060: Flow (G3) writes its rule, and the rule is listed', () => {
  const model = readSketch(['point a 0 0', 'point b 1 0', 'point c 2 1', 'line l a b', 'spline s b c']);
  const made = CLICK_TOOLS.flow.make(model, [{ edge: 'l' }, { edge: 's' }]);
  assert.ok(writeSketch(made).includes('flow l s'));
  assert.ok(constraintRows(made, writeItem).some(row => row.text === 'flow l s'));
});
test('SK-061 to SK-064: on an ellipse, its middle, its size, square to it, along it', () => {
  assert.deepEqual(constraintFromSelection('coincident', ['x'], [ellipse]), { online: ['x', 'e'] });
  assert.deepEqual(constraintFromSelection('coincident', ['x'], [spline]), { online: ['x', 's'] });
  assert.equal(constraintFromSelection('coincident', ['b'], [spline]), null, 'a point the spline already runs through');
  assert.deepEqual(constraintFromSelection('midpoint', ['x'], [spline]), { midpoint: ['x', 's'] });
  assert.equal(constraintFromSelection('midpoint', ['c'], [spline]), null);
  assert.equal(constraintFromSelection('midpoint', ['x'], [circle]), null, 'a circle has no middle');
  assert.deepEqual(constraintFromSelection('equal', [], [ellipse, other]), { t: 'equal', refs: ['e', 'f'] });
  assert.equal(constraintFromSelection('equal', [], [ellipse, circle]), null);
  assert.deepEqual(constraintFromSelection('perpendicular', [], [line, circle]), { t: 'perpendicular', refs: ['l', 'k'] });
  assert.equal(constraintFromSelection('perpendicular', [], [circle, ellipse]), null);
  assert.deepEqual(constraintFromSelection('parallel', [], [line, ellipse]), { t: 'parallel', refs: ['l', 'e.major'] });
  assert.deepEqual(applicableRelations([], [line, ellipse]), ['parallel', 'perpendicular', 'tangent']);
});
test('SK-042: two splines and a line offer Symmetric', () => {
  const axis = { name: 'ax', t: 'axis', a: 'm', b: 'n' }, model = readSketch(['point a 0 0']);
  assert.ok(extraRelations([], [spline, twin, axis]).includes('symmetric'));
  assert.ok(writeSketch(applyExtraRelation(model, 'symmetric', [], [spline, axis, twin])).includes('symmetric s t ax'));
  assert.ok(!extraRelations([], [spline, { ...twin, points: ['g', 'h'] }, axis]).includes('symmetric'), 'not with another number of points');
});
test('SK-071: the other side of a tangent is offered, and its word is not taken for a shape', () => {
  const rows = ['point c 0mm 0mm', 'circle k c 50mm', 'point p 75mm 0mm', 'circle q p 26mm', 'tangent k q'], model = readSketch(rows);
  const [choice] = repairChoices(model, null, [], { writeItem, offers: [{ text: 'tangent k q', instead: 'tangent k q inside' }] });
  assert.equal(choice.label, 'Let them touch inside each other');
  assert.ok(writeSketch(choice.model).includes('tangent k q inside'));
  const [row] = relationRows(choice.model, constraintRows(choice.model, writeItem), { solved: true });
  assert.deepEqual([row.status, row.entities], ['ok', ['k', 'q']]);
});
test('SK-093: a drag that cannot be met keeps the last shape, until anything else changes', () => {
  const shape = lastGoodShape(), rows = ['point a 0mm 0mm', 'point b 10mm 0mm', 'line l a b'], good = readSketch(rows);
  assert.equal(shape.keep(good), null);
  shape.put(good);
  const dragged = readSketch(['point a 0mm 0mm', 'point b 0mm 0mm', 'line l a b']);
  assert.equal(shape.keep(dragged), good);
  assert.equal(shape.keep(readSketch([...rows, 'horizontal l'])), null);
  assert.equal(shape.keep(readSketch(['point a 0mm 0mm fixed', 'point b 10mm 0mm', 'line l a b'])), null);
});

// ---- SK-044 / SK-045: a pattern is one statement, opened again with Edit pattern
const solvedBy = (model, parameters = []) => applySolved(model, ...(answer => [answer.points, answer.radii, answer.ellipses, answer])(solve({ entities: writeSketch(model), dimensions: (model.dims || []).map(text => evalDimension(text, parameters)),
  angles: (model.angles || []).map(text => evalAngle(text, parameters)), counts: (model.counts || []).map(text => evalCount(text, parameters)) })));
const patternText = model => writeSketch(model).find(row => row.startsWith('pattern '));
const HOLE = ['point c 10mm 0mm', 'circle h c 3mm'], N = [{ name: 'n', type: 'Integer', default: '8' }, { name: 'pitch', type: 'Length', default: '12 mm' }];
test('SK-044: the Pattern box writes one statement, and its copies are edges of the sketch', solver, () => {
  const rule = patternRule(readSketch(HOLE), ['h'], '4, 10, 0, 3, 0, 10');
  const { model } = putPattern(readSketch(HOLE), { kind: 'linear', names: ['h'] }, ruleAnswers(rule), ['1,0', '3,2']);
  assert.equal(patternText(model), 'pattern pt1 linear 10mm 0mm 4 by 0mm 10mm 3 h skip 1 11');
  const solved = solvedBy(model), copies = edgesOf(solved).filter(edge => edge.made === 'pt1');
  assert.equal(copies.length, 9);
  assert.deepEqual(copies.map(edge => edge.name).includes('pt1.11.h'), false);
  assert.equal(patternOf(solved, 'pt1.5.h'), 'pt1');
  assert.equal(patternOf(solved, 'h'), 'pt1');
  // the places the box showed as orbs are the places of the copies
  const places = linearOrbs(readSketch(HOLE), ['h'], rule, ['1,0', '3,2']).filter(orb => !orb.skipped).map(orb => orb.at.map(x => Math.round(x * 1e6)).join());
  assert.deepEqual(copies.map(edge => { const p = solved.derived[edge.c]; return [p.u, p.v].map(x => Math.round(x * 1e6)).join(); }).sort(), places.sort());
});
test('SK-044: 6 holes become 8, and a skipped one comes back', solver, () => {
  const made = solvedBy(putPattern(readSketch(HOLE), { kind: 'circular', names: ['h'], centre: 'O' }, { count: '6', angle: '360' }, ['2']).model);
  assert.equal(patternText(made), 'pattern pt1 circular O 6 h skip 2');
  const box = editPattern(made, 'pt1');
  assert.deepEqual([box.ask.map(field => field.value), box.skip], [['6', '360'], ['2']]);
  assert.equal(box.orbs({ count: '8', angle: '360' }, []).length, 7);
  const eight = box.finish(made, { count: '8', angle: '360', skip: [] });
  assert.equal(patternText(eight), 'pattern pt1 circular O 8 h');
  assert.equal(edgesOf(solvedBy(eight)).filter(edge => edge.t === 'circle').length, 8);
  assert.match(box.finish(made, { count: '1.5', angle: '360', skip: [] }).error, /number of copies/);
  assert.match(box.finish(made, { count: '6', angle: 'x', skip: [] }).error, /not an angle/);
});
test('SK-044: deleting a copy skips it; deleting what is copied takes the pattern', solver, () => {
  const made = solvedBy(putPattern(readSketch([...HOLE, 'point d 10mm 5mm', 'circle g d 1mm']), { kind: 'linear', names: ['h', 'g'] }, { count: 4, du: 10, dv: 0 }).model);
  assert.equal(patternText(removeSelected(made, new Set(['e:pt1.2.h', 'e:pt1.2.g']))), 'pattern pt1 linear 10mm 0mm 4 h g skip 2');
  assert.equal(patternText(removeSelected(made, new Set(['e:g']))), 'pattern pt1 linear 10mm 0mm 4 h');
  assert.equal(patternText(removeSelected(made, new Set(['e:h', 'e:g']))), undefined);
});
test('SK-045: a count and a step that follow parameters', solver, () => {
  const rule = patternRule(readSketch(HOLE), ['h'], 'n, pitch, 0', N);
  assert.deepEqual([rule.count, rule.du], [8, 0.012]);
  const { model } = putPattern(readSketch(HOLE), { kind: 'linear', names: ['h'] }, ruleAnswers(rule), [], N);
  assert.equal(patternText(model), 'pattern pt1 linear #0 0mm %0 h');
  assert.deepEqual([model.dims, model.counts], [['inputs.pitch'], ['inputs.n']]);
  const solved = solvedBy(model, N);
  assert.equal(edgesOf(solved).filter(edge => edge.made === 'pt1').length, 7);
  assert.ok(Math.abs(solved.derived['pt1.7.c'].u - 0.094) < 1e-9);
  const box = editPattern(solved, 'pt1', N);
  assert.equal(box.ask[0].value, 'inputs.n');
  const plain = box.finish(solved, { ...Object.fromEntries(box.ask.map(field => [field.key, field.value])), du: '15', skip: [] });
  assert.equal(patternText(plain), 'pattern pt1 linear 15mm 0mm %0 h');
  assert.deepEqual(plain.dims, [], 'the size nothing uses any more goes');
  // a side of one copy deleted writes the pattern out, with the count in a list too
  const two = solvedBy(putPattern(readSketch(['rectangle r O 4mm 4mm']), { kind: 'linear', names: ['r'] }, { count: 'n', du: 10, dv: 0 }, [], N).model, N);
  assert.ok(edgesOf(removeSelected(two, new Set(['e:pt1.1.r.s1']))).length === edgesOf(two).length - 1);
});

// ---- the part's edges in the sketch, linked (SK-073, SK-074, SK-079, SK-082, SK-083)
const TOP = { origin: [0, 0, 0.01], normal: [0, 0, 1] };
const boxMesh = (w, port = 'body') => ({ id: port, output_port: port, vertices: [[0, 0, 0], [w, 0, 0], [w, 0.06, 0], [0, 0.06, 0], [0, 0, 0.01], [w, 0, 0.01], [w, 0.06, 0.01], [0, 0.06, 0.01]],
  triangles: [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]] });
const SOURCE = `output Solid body source steps.cut1.solid;
  ex1.profile = base.profile; cut1.target = ex1.solid; cut1.profile = pocket.profile; pocket.plane = face1.plane; face1.solid = ex1.solid;`;
const toScreen = ([u, v]) => [u * 1000, -v * 1000];
test('SK-073: the body clicked is asked for as it was before the sketch', () => {
  const ctx = { meshes: [boxMesh(0.1)], plane: TOP, source: SOURCE, sketch: 'pocket', model: readSketch(['point a 0 0'], []), session: {}, profile: true };
  const asked = pickOnPart(ctx, { x: 100, y: -30, world: [0.1, 0.03] }, toScreen, 1000, { loop: true });
  assert.equal(asked.body, 'ex1.solid');      // cut1 is made from pocket: its edges cannot go into it
  assert.equal(asked.statement, 'face ref1 0 profile');
  assert.deepEqual(asked.near, { at: [0.1, 0.03], reach: 0.008, take: 'loop' });
  assert.equal(pickOnPart({ ...ctx, sketch: undefined }, { x: 100, y: -30, world: [0.1, 0.03] }, toScreen, 1000).body, 'cut1.solid');
  assert.match(pickOnPart(ctx, { x: 50, y: -30, world: [0.05, 0.03] }, toScreen, 1000).error, /no edge/);
  assert.equal(solidBefore('e.profile = s.profile;', 'e.solid', 's'), null);
});
const LINK = 'include ref1 0 only e6 was box:0,0:100,60 e6:line:p2:p3:100,0:100,30:100,60';
const answer = (rows, statement = LINK, lost = []) => linkItems(statement, { entities: rows, statement, lost });
const ROWS = ['point ref1.p2 0.1 0 fixed', 'point ref1.p3 0.1 0.06 fixed', 'line ref1.e6 ref1.p2 ref1.p3'];
test('SK-073: a picked edge is written as its one statement, and not brought in twice', () => {
  const model = readSketch(['point a 0 0'], []), made = withPicked(model, { references: ['ex1.solid'] }, answer(ROWS, LINK.replace(' only', ' profile only')), 'ex1.solid');
  assert.deepEqual(writeLinked(made.model.items), ['point a 0mm 0mm', LINK.replace(' only', ' profile only')]);
  assert.ok(withPicked(made.model, { references: ['ex1.solid'] }, answer(ROWS.map(row => row.replaceAll('ref1', 'ref2'))), 'ex1.solid').known);
});
test('a linked edge keeps Construction as it was switched', () => {      // it came back as it was after the sketch was saved
  const link = 'face ref1 0', items = linkItems(link, { statement: link, entities: ['point ref1.p1 0 0 fixed', 'point ref1.p2 0.1 0 fixed', 'point ref1.p3 0.1 0.1 fixed', 'line ref1.e1 ref1.p1 ref1.p2', 'line ref1.e2 ref1.p2 ref1.p3', 'construction ref1.e1 ref1.e2'] });
  let model = { ...readSketch([], []), items };
  assert.deepEqual(writeLinked(model.items), ['face ref1 0']);
  model = setConstruction(model, 'ref1.e1', false);
  assert.deepEqual(writeLinked(model.items), ['face ref1 0 profile', 'construction ref1.e2']);
  model = setConstruction(model, 'ref1.e2', false);
  assert.deepEqual(writeLinked(model.items), ['face ref1 0 profile']);
  assert.deepEqual(writeLinked(setConstruction(model, 'ref1.e2', true).items), ['face ref1 0 profile', 'construction ref1.e2']);
});
test('SK-079: a lost edge is marked, has Pick the new edge, and the new one takes its place', () => {
  const model = { ...readSketch(['point a 0 0', 'point b 0.05 0'], []), references: ['ex1.solid'] };
  model.items = [model.items[0], ...answer([...ROWS, 'construction ref1.e6'], LINK, ['ref1.e6']), model.items[1]];
  assert.equal(model.items.find(item => item.name === 'ref1.e6').lost, true);
  const menu = row => contextItems({ target: { kind: 'edge', name: 'ref1.e6', t: 'line' }, ...row }).map(item => item.id);
  assert.ok(menu({ linked: true, lost: true }).includes('pick-new-edge') && menu({ linked: true, lost: true }).includes('break-link'));
  assert.ok(!menu({}).includes('break-link'));
  const asked = pickForLost(model, 'ref1.e6', { world: [0.14, 0.03] }, 1000);
  assert.deepEqual(asked, { statement: LINK, near: { at: [0.14, 0.03], reach: 0.008, for: 'e6' } });
  const next = withNewEdge(model, LINK, answer(ROWS.map(row => row.replaceAll(' 0.1 ', ' 0.14 ')), LINK));
  assert.deepEqual(next.items.map(item => item.name), ['a', 'ref1.p2', 'ref1.p3', 'ref1.e6', 'b']);
  assert.equal(next.items[1].u, 0.14);
});
test('SK-083: Break link writes fixed lines and lets the part go', () => {
  const model = { ...readSketch(['point a 0 0'], []) };
  model.items = [...model.items, ...answer([...ROWS, 'construction ref1.e6'])];
  const made = brokenLink(model, 'ref1.e6');
  assert.equal(made.many, 1);
  assert.deepEqual(writeLinked(made.model.items), ['point a 0mm 0mm', 'point ref1.p2 100mm 0mm fixed', 'point ref1.p3 100mm 60mm fixed', 'line ref1.e6 ref1.p2 ref1.p3', 'construction ref1.e6']);
  assert.deepEqual(usedReferences(writeLinked(made.model.items), ['ex1.solid']).references, []);
  assert.deepEqual(usedReferences(['face r 1', 'point a 0 0'], ['x.solid', 'y.solid']), { entities: ['face r 0', 'point a 0 0'], references: ['y.solid'] });
});
test('SK-080: a line of another sketch is linked by the name it has there; a path and an axis are offered for what they are', () => {
  const other = Object.assign([[0, 0], [0.05, 0]], { from: 'layout' }), ctx = { meshes: [], plane: TOP, source: 'a.plane = layout.plane;', sketch: 'sk', model: readSketch([], []), session: { sketches: ['x.plane'] }, otherLines: [other], profile: true };
  const asked = pickOnPart(ctx, { x: 25, y: 0, world: [0.025, 0] }, toScreen, 1000);
  assert.deepEqual([asked.statement, asked.lists, asked.reference], ['sketch ref1 1 profile', { sketches: ['x.plane', 'layout.plane'] }, 'layout.plane']);
  assert.match(pickOnPart({ ...ctx, source: 'layout.plane = up.plane; up.solid = e.solid; e.profile = sk.profile;' }, { x: 25, y: 0, world: [0.025, 0] }, toScreen, 1000).error, /made from this one/);
  const text = 'module Geometry.Sketches.Sketch path1; module Geometry.Curves.Polyline run; module Geometry.Points.PointXYZ p; module Geometry.Sketches.Sketch later; later.curves = [me.path];';
  assert.deepEqual(linkable(text, 'pierce', 'me'), ['path1.path', 'run.curve']);
  assert.deepEqual(linkable(text, 'spot', 'me'), ['p.point']);
  const used = usedReferences(['sketch s 1', 'face r 0'], ['a.solid'], { sketches: ['x.plane', 'y.plane'], curves: ['c.curve'] });
  assert.deepEqual(used, { entities: ['sketch s 0', 'face r 0'], references: ['a.solid'], sketches: ['y.plane'], curves: [] });
});
test('SK-082: a point drawn on the part is held to the linked corner, edge or middle of an edge', () => {
  const model = readSketch(['point a 0.1 0.03', 'point b 0 0 fixed'], []), at = { onBody: { at: [0.1, 0.03], kind: 'edge' } };
  assert.deepEqual(snapSpot(at), { at: [0.1, 0.03], kind: 'edge' });
  assert.equal(snapSpot({ ...at, noAuto: true }), null);
  assert.deepEqual(snappedPoints(model, [snapSpot(at)]).map(row => row.point), ['a']);
  assert.deepEqual(snappedPoints(model, [{ at: [0, 0] }]), []);      // a fixed point needs no hold
  const made = withPicked(model, { references: ['ex1.solid'] }, answer(ROWS), 'ex1.solid');
  assert.deepEqual(heldToPart(made.model, 'a', made.names[0]).items.at(-1), { t: 'midpoint', a: 'a', b: 'ref1.e6' });
  assert.equal(heldToPart(made.model, 'gone', made.names[0]), null);
});

test('two bodies with an edge at one place: the one nearest to the eye is linked, whatever their order (SK-082)', () => {
  const box = (id, low, high) => ({ id, vertices: [[0, 0, low], [0.1, 0, low], [0.1, 0.06, low], [0, 0.06, low], [0, 0, high], [0.1, 0, high], [0.1, 0.06, high], [0, 0.06, high]],
    triangles: [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]] });
  const low = box('low', 0, 0.005), high = box('high', 0.02, 0.025), up = { origin: [0, 0, 0], normal: [0, 0, 1] }, screen = ([u, v]) => [u * 1000, -v * 1000];
  for (const meshes of [[low, high], [high, low]]) {
    assert.equal(bodyUnder(meshes, up, 100, -30, screen).id, 'high');
    const under = { ...up, normal: [0, 0, -1] }, { u, v } = frameOf(under), at = screen([0.1 * u[0] + 0.03 * u[1], 0.1 * v[0] + 0.03 * v[1]]);      // the same corner, seen from below
    assert.equal(bodyUnder(meshes, under, ...at, screen).id, 'low');
  }
  assert.equal(bodyUnder([low, high], up, 50, -30, screen), null);
});
