// Inspect analyses (P5): the panel's options and formatting, and how overlays turn kernel values into colours and scene geometry.
import assert from 'node:assert/strict';
import test from 'node:test';
import { ACTION_KINDS, addPick, analysisKindOf, analysisUrl, columnUnit, formatValue, readyToRun, requestOptions, targetPick } from './src/analysisPanelModel.js';
import { buildOverlay, fromScene, legendColor, legendStops, rampColor, toScene } from './src/analysisOverlays.js';
import { buildRibbon } from './src/commandMap.js';

test('every Analysis and Model check command of the panel opens an analysis the server knows', () => {
  const tabs = ['inspect', 'an_check', 'an_surface', 'model_check', 'manage'].map(id => buildRibbon([]).find(tab => tab.id === id));
  const actions = tabs.flatMap(tab => tab.panels).flatMap(panel => panel.commands.map(command => command.action));
  const retired = ['inspect:centre-of-mass', 'inspect:contact', 'inspect:proximity'];   // Review audit REV-006, REV-008: opened from another panel or an old shortcut, no button
  for (const action of Object.keys(ACTION_KINDS).filter(item => !retired.includes(item))) assert.ok(actions.includes(action), `${action} has a button`);
  assert.ok(actions.includes('inspect:history-play'));
  assert.equal(analysisKindOf('inspect:measure'), 'measure');
  assert.equal(analysisKindOf('inspect:centre-of-mass'), 'mass');
  assert.equal(analysisKindOf('inspect:properties'), null);   // the Inspect dialog keeps its own tabs
  assert.deepEqual(tabs.slice(0, 4).map(tab => tab.panels.map(panel => panel.label)), [['Measure', 'Display'], ['Parts', 'Manufacture', 'Tolerances', 'Shape'], ['Reflection', 'Curvature', 'Structure'], ['Check']]);   // Report went to Make (Bill of materials, Drawing): Audit X-003
});

test('options go to the server in SI units', () => {
  assert.deepEqual(requestOptions('section', { centre: false, origin: [10, 0, 5], normal: [0, 0, 1] }), { origin: [0.01, 0, 0.005], normal: [0, 0, 1] });
  assert.deepEqual(requestOptions('section', { centre: true, origin: [10, 0, 5], normal: [1, 0, 0] }), { normal: [1, 0, 0] });
  assert.deepEqual(requestOptions('thickness', { minimum_mm: 2 }), { minimum: 0.002 });
  assert.deepEqual(requestOptions('thickness', { minimum_mm: 0 }), {});
  assert.deepEqual(requestOptions('accessibility', { directions: ['+Z', '-X'] }), { directions: [[0, 0, 1], [-1, 0, 0]] });
  assert.deepEqual(requestOptions('compare', { against: 'bodies', a: 'x', b: 'y' }), { against: 'bodies', a: 'x', b: 'y' });
  assert.equal(readyToRun('compare', { against: 'bodies', a: 'x', b: 'x' }), false);
  assert.equal(readyToRun('measure', {}, []), false);
  const url = new URL(analysisUrl('User Library/A/B.mt', 'draft', { pull: [0, 0, 1] }), 'http://x');
  assert.equal(url.pathname, '/api/library/analysis');
  assert.deepEqual(JSON.parse(url.searchParams.get('options')), { pull: [0, 0, 1] });
});

// Audit PF-061 (2026-12-08): up to 16 picks; the 17th starts again. Mode and projection go to the server.
test('measure picks: a right-click target is the first pick, picks add up to 16, then start again', () => {
  assert.deepEqual(targetPick({ kind: 'face', id: 'm1', point: [1, 2, 3], direction: null }), { body: 'm1', point: [1, 2, 3], kind: 'face' });
  assert.deepEqual(targetPick({ kind: 'face', id: 'm1' }), { body: 'm1', point: null, kind: 'body' });
  assert.equal(targetPick(null), null);
  assert.deepEqual(addPick([1, 2], 3), [1, 2, 3]);
  assert.deepEqual(addPick(Array.from({ length: 16 }, (_, i) => i), 99), [99]);
  assert.deepEqual(requestOptions('measure', { pickKind: 'auto', mode: 'max', project: 'xy' }, [1]), { picks: [1], mode: 'max', project: 'xy' });
  assert.deepEqual(requestOptions('measure', { pickKind: 'auto', mode: 'min', project: '' }, [1]), { picks: [1] });
  assert.deepEqual(addPick([1], 2), [1, 2]);
});

test('values are shown in the display units', () => {
  assert.equal(formatValue(0.0125, 'm', 'mm', 2), '12.50 mm');
  assert.equal(formatValue(90, 'deg'), '90°');
  assert.equal(formatValue([0.001, 0.002, 0], 'point', 'mm', 1), '1.0, 2.0, 0.0 mm');
  assert.equal(formatValue(null, 'm'), '–');
  assert.equal(formatValue(true, ''), 'yes');
  assert.equal(columnUnit('contact_area_m2'), 'm2');
  assert.equal(columnUnit('gap_m'), 'm');
});

test('legends: ranges ramp, bands pick the first band that holds the value, classes index', () => {
  assert.deepEqual(legendColor({ type: 'range', min: 0, max: 1 }, 0), rampColor(0));
  assert.deepEqual(legendColor({ type: 'range', min: 0, max: 1, reverse: true }, 0), rampColor(1));
  const bands = { type: 'bands', bands: [{ upto: -1, color: '#0000ff' }, { upto: 1, color: '#ff0000' }, { upto: null, color: '#00ff00' }] };
  assert.deepEqual(legendColor(bands, -5), [0, 0, 1]);
  assert.deepEqual(legendColor(bands, 0), [1, 0, 0]);
  assert.deepEqual(legendColor(bands, 30), [0, 1, 0]);
  assert.deepEqual(legendColor({ type: 'classes', classes: [{ color: '#000000' }, { color: '#ffffff' }] }, 1), [1, 1, 1]);
  assert.deepEqual(legendColor(bands, null), [0.6, 0.62, 0.65]);
  assert.equal(legendStops({ type: 'range', min: 0, max: 10 }).length, 5);
});

test('an overlay mesh is placed in the scene axes with one colour per node', () => {
  assert.deepEqual(toScene([1, 2, 3]), [1, 3, -2]);
  assert.deepEqual(fromScene({ x: 1, y: 3, z: -2 }), [1, 2, 3]);
  const overlay = {
    meshes: [{ body: 'b', positions: [0, 0, 0, 1, 0, 0, 0, 1, 0], normals: [0, 0, 1, 0, 0, 1, 0, 0, 1], indices: [0, 1, 2], values: [0, 1, 2] }],
    legend: { type: 'classes', classes: [{ color: '#ff0000' }, { color: '#00ff00' }, { color: '#0000ff' }] },
    lines: [{ points: [[0, 0, 0], [0, 0, 1]], color: '#000000' }], markers: [{ at: [0, 0, 1], color: '#ff0000' }],
  };
  const group = buildOverlay(overlay);
  const [mesh, line, dot] = group.children;
  assert.deepEqual([...mesh.geometry.getAttribute('position').array.slice(6, 9)], [0, 0, -1]);   // model (0, 1, 0) is scene (0, 0, -1)
  assert.deepEqual([...mesh.geometry.getAttribute('normal').array.slice(0, 3)].map(v => v + 0), [0, 1, 0].map(v => v));
  assert.deepEqual([...mesh.geometry.getAttribute('color').array.slice(3, 6)], [0, 1, 0]);
  assert.equal(mesh.material.polygonOffsetFactor < 0, true);   // drawn in front of the part (whose offset is +1)
  assert.equal(line.isLine, true);
  assert.equal(dot.isPoints, true);
  const zebra = buildOverlay({ meshes: [{ ...overlay.meshes[0], values: undefined }], shader: 'zebra', stripes: 10 });
  assert.equal(zebra.children[0].material.uniforms.stripes.value, 10);
});
