import assert from 'node:assert/strict';
import test from 'node:test';
import { brief, formatVolume, moduleBuildStatus } from './src/mtBuildStatus.js';

// ShellTrayDemo.mt's modules (origin -> block -> rounded -> tray -> drilled), as the module commands list them.
const PATH = 'User Library/CadTools/ShellTrayDemo.mt';
const modules = [
  { name: 'origin', class: 'Geometry.Points.PointXYZ', bindings: { x: '0 m' } },
  { name: 'block', class: 'Geometry.Solids.Box', bindings: { corner: 'origin.point' } },
  { name: 'rounded', class: 'Geometry.Operations.FilletEdges', bindings: { solid: 'block.solid', radius: '5 m' } },
  { name: 'tray', class: 'Geometry.Operations.ShellSolid', bindings: { solid: 'rounded.solid' } },
  { name: 'drilled', class: 'Geometry.Operations.HoleSolid', bindings: { solid: 'tray.solid' } },
];
const source = Array.from({ length: 20 }, () => '').concat([
  '    module Geometry.Points.PointXYZ origin; origin.x = 0 m;',
  '    module Geometry.Solids.Box block; block.corner = origin.point;',
  '    module Geometry.Operations.FilletEdges rounded; rounded.solid = block.solid; rounded.radius = 5 m;',
  '    module Geometry.Operations.ShellSolid tray; tray.solid = rounded.solid;',
  '    module Geometry.Operations.HoleSolid drilled; drilled.solid = tray.solid;',
]).join('\n');

test('a model that built: every module is built, and the one that made the output says what it made', () => {
  const evaluation = { warnings: [], wireframe: { meshes: [{ geometry_id: 'make_output.drilled.cut.solid', closed: true, volume: 7.057845106093616e-05 }] } };
  const status = moduleBuildStatus({ modules, evaluation, sourcePath: PATH, source });
  assert.deepEqual([...status.values()].map(row => row.state), ['built', 'built', 'built', 'built', 'built']);
  assert.equal(status.get('drilled').text, '→ 1 solid · 70.6 cm³');
  assert.equal(status.get('block').text, '');   // consumed by the next module: built, nothing of its own to show
});

test('a failed build (the real reply for a 5 m fillet): failed, then what it left unbuilt', () => {
  const message = 'Fillet failed: One of the 4 edges cannot be filleted at any size there (the faces meeting it may already be a smooth, tangent blend). Draw the blend into the sketch instead.';
  const evaluation = { module_states: { origin: 'built', block: 'built', rounded: 'failed' }, evaluation_error: `${PATH}:23: ${message}`,
    warnings: [`Unresolved inputs: ${PATH}:23: ${message}`], wireframe: { meshes: [] } };
  const status = moduleBuildStatus({ modules, evaluation, sourcePath: PATH, source });
  assert.equal(status.get('origin').state, 'built');
  assert.equal(status.get('block').state, 'built');
  assert.equal(status.get('rounded').state, 'failed');
  assert.ok(status.get('rounded').text.startsWith('Fillet failed: One of the 4 edges'));   // not "failed: Fillet failed"
  assert.ok(status.get('rounded').text.length <= 80);
  assert.equal(status.get('rounded').title, `rounded failed: ${message}`);
  assert.equal(status.get('tray').state, 'blocked');
  assert.equal(status.get('tray').text, 'not built: it depends on rounded, which failed');
  assert.equal(status.get('drilled').state, 'blocked');
  const other = moduleBuildStatus({ modules, evaluation: { ...evaluation, warnings: [`Unresolved inputs: ${PATH}:23: radius must be positive`] }, sourcePath: PATH, source });
  assert.equal(other.get('rounded').text, 'failed: radius must be positive');
});

test('a check that stops the build before any module: nothing is claimed as built', () => {
  const evaluation = { module_states: {}, warnings: [`Unresolved inputs: ${PATH}:12: check failed: 2 * wall < width`], wireframe: { meshes: [] } };
  const status = moduleBuildStatus({ modules, evaluation, sourcePath: PATH, source });
  assert.ok([...status.values()].every(row => row.state === 'blocked'));
  assert.equal(status.get('origin').text, 'not built: the model stopped at line 12');
});

test('a build that went on past its failures: each failed module is failed, and the evaluator says what each unbuilt one waits on', () => {
  // the real reply's shape: two independent failures (block and rounded, say), both reported; tray and drilled not run
  const evaluation = { module_states: { origin: 'built', block: 'failed', rounded: 'failed' }, module_blocked_by: { tray: 'rounded', drilled: 'rounded' },
    evaluation_error: `${PATH}:22: box size must be positive`,
    warnings: [`Build error in block (Box) at ${PATH}:22: box size must be positive`,
      `Sketch error in rounded (Sketch) at ${PATH}:23: Sketch statement 3 ("midpoint b a"): write midpoint P L, where L is a line`,
      'Not built because rounded failed: tray, drilled'], wireframe: { meshes: [] } };
  const status = moduleBuildStatus({ modules, evaluation, sourcePath: PATH, source });
  assert.equal(status.get('origin').state, 'built');
  assert.equal(status.get('block').state, 'failed');
  assert.equal(status.get('block').title, 'block failed: box size must be positive');   // the label stays out of the module's own text
  assert.equal(status.get('rounded').state, 'failed');
  assert.ok(status.get('rounded').title.includes('Sketch statement 3'));
  assert.equal(status.get('tray').text, 'not built: it depends on rounded, which failed');
  assert.equal(status.get('drilled').text, 'not built: it depends on rounded, which failed');
  // without module states a new label still marks the build as stopped (nothing is claimed as built)
  const plain = moduleBuildStatus({ modules, evaluation: { warnings: [`Build stopped at ${PATH}:12: MT compute check failed: condition`], wireframe: { meshes: [] } }, sourcePath: PATH, source });
  assert.ok([...plain.values()].every(row => row.state !== 'built'));
});

test('no evaluation, or a suppressed module', () => {
  assert.equal(moduleBuildStatus({ modules, evaluation: null }).size, 0);
  const status = moduleBuildStatus({ modules: [...modules.slice(0, 4), { ...modules[4], suppressed: true }], evaluation: { warnings: [], wireframe: { meshes: [] } }, sourcePath: PATH, source });
  assert.equal(status.get('drilled').state, 'suppressed');
});

test('volumes and messages read well', () => {
  assert.equal(formatVolume(7.057845106093616e-05), '70.6 cm³');
  assert.equal(formatVolume(0.0042), '4.2 L');
  assert.equal(formatVolume(2.5), '2.5 m³');
  assert.equal(formatVolume(0), '');
  assert.equal(brief('Short one. Second sentence.'), 'Short one.');
  assert.equal(brief('x'.repeat(100)).length, 80);
});
