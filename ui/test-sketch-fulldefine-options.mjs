// Audit SK-039 (2026-12-08): Fully define with SolidWorks' options: relations first, a baseline / chain / ordinate scheme, horizontal and
// vertical datums and the side the values go; the proposal list follows the options.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { addedRelationLines, fullDefineFields, fullDefineOptions, fullyDefine, placeOutside } from './src/sketch/sketchFullDefine.js';
import { ORIGIN, readSketch } from './src/sketch/sketchModel.js';

// A stand-in solver: each point but the origin has a dx and a dy freedom. A dx (dy) dimension or a relation ties two points' across (up)
// together; a tie between points already tied is redundant. What is not tied to the origin is free. `suggest` is what it offers as AutoConstrain.
function fakeSolver(suggest = []) {
  return async model => {
    const points = model.items.filter(item => item.t === 'point' && item.name !== ORIGIN).map(item => item.name), redundant = [];
    const group = { dx: new Map(), dy: new Map() }, root = (kind, name) => { let at = name; while (group[kind].has(at)) at = group[kind].get(at); return at; };
    const tie = (kind, a, b, text) => { const ra = root(kind, a), rb = root(kind, b); if (ra === rb) redundant.push(text); else group[kind].set(ra === ORIGIN ? rb : ra, ra === ORIGIN ? ra : rb); };
    for (const item of model.items) {
      if (item.t === 'dim' && !item.driven) tie(item.kind, item.a, item.b, `dim ${item.kind} ${item.a} ${item.b}`);
      if (item.t === 'horizontal') { const line = model.items.find(row => row.name === item.refs[0]); tie('dy', line.a, line.b, `horizontal ${line.name}`); }
    }
    const free = (kind, name) => root(kind, name) !== ORIGIN;
    const roots = kind => new Set(points.filter(name => free(kind, name)).map(name => root(kind, name))).size;
    const offered = suggest.filter(text => !model.items.some(item => item.t === text.split(' ')[0] && item.refs?.[0] === text.split(' ')[1]));
    return { solved: true, dof: roots('dx') + roots('dy'), loose_points: points.filter(name => free('dx', name) || free('dy', name)), loose_edges: [], redundant, failed: [], points: {}, radii: {}, suggest: offered };
  };
}
const steps = ['point a 0.01 0.02', 'point b 0.04 0.02', 'point c 0.07 0.05', 'line l1 a b', 'line l2 b c'];
const dims = model => model.items.filter(item => item.t === 'dim').map(item => `${item.kind} ${item.a} ${item.b}`);

test('relations first: the one the drawing nearly keeps is added before the dimensions, and saves one', async () => {
  const without = await fullyDefine(readSketch(steps), fakeSolver(['horizontal l1']));
  const withRelations = await fullyDefine(readSketch(steps), fakeSolver(['horizontal l1']), { relations: true });
  assert.equal(withRelations.relations, 1);
  assert.equal(withRelations.dof, 0);
  assert.equal(withRelations.added, without.added - 1);
  assert.deepEqual(addedRelationLines(readSketch(steps), withRelations.model), ['Horizontal: l1']);
});

test('baseline from a chosen datum, and a chain from point to point', async () => {
  const baseline = await fullyDefine(readSketch(steps), fakeSolver(), { datumH: 'a', datumV: 'a' });
  assert.deepEqual(dims(baseline.model), ['dx O a', 'dy O a', 'dx a b', 'dy a b', 'dx a c', 'dy a c'], 'a itself from the origin, the rest from a');
  const chain = await fullyDefine(readSketch(steps), fakeSolver(), { scheme: 'chain' });
  assert.deepEqual(dims(chain.model), ['dx O a', 'dy O a', 'dx a b', 'dy a b', 'dx b c', 'dy b c']);
  assert.equal(chain.dof, 0);
});

test('the values go above or below; ordinate draws them as ordinates', async () => {
  const base = readSketch(steps), out = await fullyDefine(base, fakeSolver());
  const above = placeOutside(base, out.model, 0.0005), below = placeOutside(base, out.model, 0.0005, { side: 'below', ordinate: true });
  const at = (model, kind) => model.items.filter(item => item.t === 'dim' && item.kind === kind).map(item => item.at);
  assert.ok(at(above, 'dx').every(spot => spot[1] > 0) && at(below, 'dx').every(spot => spot[1] < 0), 'rows above, rows below');
  assert.ok(below.items.filter(item => item.t === 'dim').every(item => item.ordinate === true));
  assert.ok(above.items.filter(item => item.t === 'dim').every(item => !item.ordinate));
});

test('the box: options with their defaults, and the editor re-proposes when they change', () => {
  assert.deepEqual(fullDefineOptions({}), { relations: true, scheme: 'baseline', datumH: 'O', datumV: 'O', side: 'above', slanted: false });
  assert.equal(fullDefineOptions({ scheme: 'nonsense' }).scheme, 'baseline');
  const fields = fullDefineFields({ scheme: 'chain', datumH: 'gone' }, ['a', 'b']);
  assert.deepEqual(fields.map(field => field.key), ['relations', 'scheme', 'datumH', 'datumV', 'slanted', 'side']);
  assert.equal(fields[1].value, 'chain');
  assert.equal(fields[2].value, 'O', 'a datum no longer in the sketch falls back to the origin');
  assert.deepEqual(fields[2].options.map(([id]) => id), ['O', 'a', 'b']);
  const editor = readFileSync(new URL('./src/sketch/SketchEditor.jsx', import.meta.url), 'utf8');
  assert.match(editor, /setAsk\(\{ fullDefine: true, title: out\.title, lines: out\.lines, okLabel: 'Accept', fields,/);
  assert.match(editor, /setPalette\(\{ fullDefine: fullDefineOptions\(values\) \}\)/);
  assert.match(editor, /setAsk\(old => old\?\.fullDefine \? \{ \.\.\.old, title: next\.title, lines: next\.lines \} : old\)/);
});
