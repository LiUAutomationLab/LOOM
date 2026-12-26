import './testPortRules.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { autoGroups, collapseGroups, groupFrames, layeredLayout, searchNodes, stemOf } from './src/graphLayout.js';
import { quickAddOptions, stillNeeded, wireTarget } from './src/quickAdd.js';

const node = (id, kind = 'Module', extra = {}) => ({ id, kind, label: id, instance_symbol: id, ...extra });

test('nodes flow left to right by dependency and outputs come last', () => {
  const nodes = [node('in', 'LanguageInputs'), node('a'), node('b'), node('out', 'LanguageOutputs'), node('c')];
  const edges = [{ source: 'in', target: 'a' }, { source: 'a', target: 'b' }, { source: 'c', target: 'out' }];
  const p = layeredLayout(nodes, edges);
  assert.ok(p.in.x < p.a.x && p.a.x < p.b.x);
  assert.ok(p.out.x >= p.b.x, 'declared outputs sit in the last column');
});

test('a tall layer wraps into extra columns instead of one long strip', () => {
  const many = Array.from({ length: 40 }, (_, i) => node('n' + i));
  const nodes = [node('in', 'LanguageInputs'), ...many];
  const edges = many.map(n => ({ source: 'in', target: n.id }));
  const p = layeredLayout(nodes, edges, {}, { hubs: ['in'] });
  const xs = new Set(many.map(n => p[n.id].x));
  assert.ok(xs.size >= 3, 'wrapped into ' + xs.size + ' columns');
  const height = Math.max(...many.map(n => p[n.id].y)) + 150, width = Math.max(...many.map(n => p[n.id].x)) + 230;
  assert.ok(height / width < 3, 'not a strip: ' + width + ' x ' + height);
  for (const a of many) for (const b of many) {   // no two cards overlap
    if (a === b) continue;
    const pa = p[a.id], pb = p[b.id];
    assert.ok(pa.x + 230 <= pb.x || pb.x + 230 <= pa.x || pa.y + 150 <= pb.y || pb.y + 150 <= pa.y, a.id + ' overlaps ' + b.id);
  }
});

test('ordering follows the wires so they cross less', () => {
  const nodes = [node('s1'), node('s2'), node('t2'), node('t1')];
  const edges = [{ source: 's1', target: 't1' }, { source: 's2', target: 't2' }];
  const small = Object.fromEntries(nodes.map(n => [n.id, { width: 200, height: 60 }]));
  const p = layeredLayout(nodes, edges, small);
  assert.equal(Math.sign(p.s1.y - p.s2.y), Math.sign(p.t1.y - p.t2.y));
});

test('auto groups gather modules that share a first name word, and stay together in a column', () => {
  assert.equal(stemOf('rearWheel'), 'rear');
  assert.equal(stemOf('fork'), 'fork');
  assert.equal(stemOf('ab'), null);
  const nodes = [node('in', 'LanguageInputs'), node('rearWheel'), node('frontAxle'), node('rearAxle'), node('frontMate'), node('saddle'), node('x', 'Expression')];
  const groups = autoGroups(nodes);
  assert.deepEqual(groups.map(g => g.label).sort(), ['front', 'rear']);
  const edges = nodes.slice(1).map(n => ({ source: 'in', target: n.id }));
  const p = layeredLayout(nodes, edges, {}, { groups, hubs: ['in'] });
  const column = ['rearWheel', 'frontAxle', 'rearAxle', 'frontMate', 'saddle'].sort((a, b) => p[a].x - p[b].x || p[a].y - p[b].y);
  const rear = column.map((id, i) => id.startsWith('rear') ? i : -1).filter(i => i >= 0);
  assert.equal(rear[1] - rear[0], 1, 'rear members are adjacent: ' + column.join(', '));
  const frames = groupFrames(groups, p, {});
  assert.deepEqual([...new Set(frames.map(f => f.group))].sort(), ['group:front', 'group:rear']);
  for (const f of frames) for (const n of nodes) {   // a frame never covers a card of another group
    if (groups.find(g => g.id === f.group).members.includes(n.id)) continue;
    const q = p[n.id];
    assert.ok(q.x + 230 <= f.x || f.x + f.width <= q.x || q.y + 300 <= f.y || f.y + f.height <= q.y, f.id + ' covers ' + n.id);
  }
  assert.ok(frames.every(f => f.width > 230 && f.height > 150));
});

test('a collapsed group takes its members wires and drops the ones inside it', () => {
  const groups = [{ id: 'group:rear', members: ['rearWheel', 'rearMate'] }];
  const edges = [
    { source: 'in', source_port: 'r', target: 'rearWheel', target_port: 'radius' },
    { source: 'in', source_port: 'r', target: 'rearMate', target_port: 'radius' },
    { source: 'rearWheel', source_port: 'parts', target: 'rearMate', target_port: 'parts' },
    { source: 'rearMate', source_port: 'mated', target: 'out', target_port: 'rearWheel' }];
  const result = collapseGroups(edges, groups, new Set(['group:rear']));
  assert.deepEqual(result.map(e => e.source + '>' + e.target), ['in>group:rear', 'group:rear>out']);
  assert.equal(collapseGroups(edges, groups, new Set()), edges);
});

test('search finds nodes by name, class and symbol', () => {
  const nodes = [node('frontWheel', 'Module', { class_name: 'Bicycle.Parts.Made.Wheel' }), node('rearMate', 'Module', { class_name: 'Geometry.Assembly.MateSolids' })];
  assert.deepEqual(searchNodes(nodes, 'wheel').map(n => n.id), ['frontWheel']);
  assert.deepEqual(searchNodes(nodes, 'mate solids').map(n => n.id), ['rearMate']);
  assert.deepEqual(searchNodes(nodes, ''), []);
});

test('quick add offers only methods with an input the dragged type fits, ready ones first', () => {
  const method = (qualified_class, inputs, parameters = []) => ({ qualified_class, selectable: true, summary: '',
    method_signature: { geometry_inputs: [], value_inputs: inputs }, parameters });
  const methods = [
    method('Geometry.Points.PointXYZ', [{ name: 'x', type: 'Length', source: 'configuration.x' }], [{ name: 'x', default: '0 m' }]),
    method('Collections.Lists.Count', [{ name: 'items', type: 'List<Point>' }, { name: 'other', type: 'Curve' }]),
    method('Geometry.Points.Move', [{ name: 'point', type: 'Point' }, { name: 'dx', type: 'Length', source: 'configuration.dx' }], [{ name: 'dx', default: '0 m' }]),
  ];
  assert.equal(wireTarget(methods[2], 'Port').name, 'point', 'a Port goes where a Point goes (server subtype rule)');
  assert.deepEqual(stillNeeded(methods[1], 'items'), ['other']);
  assert.deepEqual(quickAddOptions(methods, { fromType: 'Point' }).map(r => r.className), ['Geometry.Points.Move']);
  assert.deepEqual(quickAddOptions(methods, { query: 'point' }).map(r => r.className), ['Geometry.Points.PointXYZ', 'Geometry.Points.Move']);
  const located = [{ ...methods[0], qualified_class: 'Bicycle.Bicycle', source_path: 'User Library/Bicycle/Bicycle.mt' },
    { ...methods[0], qualified_class: 'Geometry.Points.PointXYZ', source_path: 'Standard Library/Geometry/PointXYZ.mt' },
    { ...methods[0], qualified_class: 'Truss.library.Node', source_path: 'User Library/Truss/library/Node.mt' },
    { ...methods[0], qualified_class: 'Truss.Truss', source_path: 'User Library/Truss/Truss.mt' }];
  assert.deepEqual(quickAddOptions(located, { sourcePath: 'User Library/Truss/Truss.mt' }).map(r => r.className),
    ['Geometry.Points.PointXYZ', 'Truss.library.Node', 'Bicycle.Bicycle'], 'standard library, then this project, never the file itself');
});

test('a long chain wraps into bands below each other instead of one very wide row', () => {
  const chain = Array.from({ length: 30 }, (_, i) => node('append' + i, 'Append'));
  const nodes = [node('in', 'LanguageInputs'), ...chain];
  const edges = chain.map((n, i) => ({ source: i ? chain[i - 1].id : 'in', target: n.id }));
  const p = layeredLayout(nodes, edges, {}, { compact: true });
  const W = Math.max(...nodes.map(n => p[n.id].x)) + 215, H = Math.max(...nodes.map(n => p[n.id].y)) + 150;
  assert.ok(W / H < 3, `not one long row: ${W} x ${H}`);
  assert.ok(new Set(nodes.map(n => p[n.id].band)).size >= 2, 'wrapped into bands');
  for (let i = 1; i < chain.length; i += 1) {   // reading order is kept: left to right within a band, bands top to bottom
    const a = p[chain[i - 1].id], b = p[chain[i].id];
    assert.ok(b.band > a.band || b.band === a.band && b.x > a.x, `${chain[i].id} follows ${chain[i - 1].id}`);
  }
  const short = [node('a'), node('b'), node('c')];
  const q = layeredLayout(short, [{ source: 'a', target: 'b' }, { source: 'b', target: 'c' }]);
  assert.deepEqual(new Set(short.map(n => q[n.id].band)), new Set([0]), 'a layout that is not too wide stays one band');
});
