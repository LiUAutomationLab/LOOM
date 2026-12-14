import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { indexSource } from './src/mtSymbols.js';
import { efficiencyDiagnostics, formatMs, moduleCosts, removalChanges, repeatedCalls, statementAt, unusedDeclarations } from './src/mtEfficiency.js';
import { moduleBuildStatus } from './src/mtBuildStatus.js';

const SOURCE = [
  'MT Demo {',
  '  methodSignature {',
  '    value Length width source configuration.width;',
  '    output Boolean wide source algorithm.wide;',
  '    output Solid solid source algorithm.box.solid;',
  '  }',
  '  configuration {',
  '    parameter Length width domain [0.1 m, 2 m] default 0.5 m;',
  '    parameter Length spare domain [0.1 m, 2 m] default 0.5 m;',
  '  }',
  '  algorithm {',
  '    let Boolean wide = inputs.width > 1 m;',
  '    let Length half = inputs.width / 2;',
  '    module Geometry.Solids.Box box; box.sizeX = inputs.width; box.sizeY = 1 m;',
  '    module Geometry.Solids.Box spareBox;',
  '    spareBox.sizeX = 2 m;',
  '    spareBox.sizeY = 1 m;',
  '    module Geometry.Solids.Box twin; twin.sizeX = inputs.width; twin.sizeY = 1 m;',
  '    module Geometry.Operations.TrimByPlane above; above.keep = "above";',
  '    module Geometry.Operations.TrimByPlane below; below.keep = "below";',
  '    module Geometry.Points.PointXYZ p1; p1.x = 0 m;',
  '    module Geometry.Points.PointXYZ p2; p2.x = 0 m;',
  '  }',
  '}',
].join('\n');
const index = indexSource(SOURCE);
const unused = () => unusedDeclarations(index).map(item => `${item.kind} ${item.symbol.name}`);

test('code nothing reads: lets, modules (setting their inputs is not reading them) and parameters; never values or outputs', () => {
  assert.deepEqual(unused().sort(), ['instance above', 'instance below', 'instance p1', 'instance p2', 'instance spareBox', 'instance twin', 'let half', 'parameter spare']);
  // `wide` is read by `output ... source algorithm.wide;`, `box` by the output, `width` by the value
});

test('a declaration file has no unused parameters: they are facts about the part, not inputs to a computation', () => {
  const declaration = 'MT Engine {\n  configuration {\n    parameter Length diameter default 2.8 m;\n  }\n  engineering {\n  }\n}';
  assert.deepEqual(unusedDeclarations(indexSource(declaration)), []);
});

test('removing an unused module takes its input lines with it, and whole lines go', () => {
  const item = unusedDeclarations(index).find(entry => entry.symbol.name === 'spareBox');
  assert.equal(item.also.length, 2);
  let text = SOURCE;
  for (const change of removalChanges(SOURCE, [item.statement, ...item.also]).reverse()) text = text.slice(0, change.from) + text.slice(change.to);
  assert.ok(!text.includes('spareBox'));
  assert.equal(text.split('\n').length, SOURCE.split('\n').length - 3);
  // on a shared line only the statement goes
  const half = unusedDeclarations(indexSource('MT A {\n  algorithm {\n    let x = 1; let y = 2; module Geometry.Solids.Box b; b.sizeX = y;\n  }\n}')).find(entry => entry.symbol.name === 'x');
  const one = 'MT A {\n  algorithm {\n    let x = 1; let y = 2; module Geometry.Solids.Box b; b.sizeX = y;\n  }\n}';
  const [change] = removalChanges(one, [half.statement]);
  assert.equal(one.slice(0, change.from) + one.slice(change.to), 'MT A {\n  algorithm {\n    let y = 2; module Geometry.Solids.Box b; b.sizeX = y;\n  }\n}');
});

test('a repeated call: same class and the same inputs, strings compared as written; points are exempt', () => {
  assert.deepEqual(repeatedCalls(index, SOURCE).map(item => `${item.symbol.name}=${item.same.name}`), ['twin=box']);
  assert.deepEqual(statementAt(index.masked, SOURCE.indexOf('twin;')), [SOURCE.indexOf('module Geometry.Solids.Box twin'), SOURCE.indexOf('twin;') + 5]);
});

test('build costs: slow is a big share of the build, or one of the three slowest at 50 ms or more', () => {
  const costs = moduleCosts({ screen: 557.7, screw: 291.2, logo: 74.6, a: 5, b: 3 });
  assert.equal(costs.get('screen').slow, true);
  assert.equal(costs.get('logo').slow, true);          // third slowest, over 50 ms
  assert.equal(costs.get('a').slow, false);
  assert.equal(Math.round(costs.get('screen').share * 100), 60);
  assert.deepEqual([formatMs(0.12), formatMs(23.4), formatMs(1234), formatMs(12345)], ['0.1 ms', '23 ms', '1.2 s', '12 s']);
});

test('the result line shows the build time, and a slow module gets a line of its own', () => {
  const modules = [{ name: 'box', class: 'Geometry.Solids.Box' }, { name: 'tiny', class: 'Geometry.Points.PointXYZ' }, { name: 'slow', class: 'Geometry.Solids.Box' }];
  const evaluation = { warnings: [], module_timings: { box: 12.3, tiny: 0.1, slow: 400 }, wireframe: { meshes: [{ geometry_id: 'make_output.box.solid', closed: true, volume: 0.001 }] } };
  const status = moduleBuildStatus({ modules, evaluation });
  assert.equal(status.get('box').text, '→ 1 solid · 1 L · 12 ms');
  assert.equal(status.get('tiny').text, '');                       // fast and makes no output of its own: no line
  assert.match(status.get('tiny').title, /in 0\.1 ms/);
  assert.equal(status.get('slow').slow, true);
  assert.equal(status.get('slow').text, '400 ms · 97% of the build');
});

test('the editor gets faded hints with a Remove fix, and a note on the repeat', () => {
  const found = efficiencyDiagnostics(SOURCE, index, { twin: 14 });
  const half = found.find(item => item.message.startsWith('let half'));
  assert.equal(half.severity, 'hint'); assert.equal(half.markClass, 'cm-mt-unused'); assert.equal(half.actions[0].name, 'Remove half');
  assert.match(found.find(item => item.message.startsWith('module spareBox')).actions[0].name, /Remove spareBox and its 2 input lines/);
  const repeat = found.find(item => item.severity === 'info');
  assert.match(repeat.message, /twin repeats box: same class, same inputs.*\(14 ms\)/);
});

test('the iPhone model (1,184 lines) is checked in well under a frame budget', () => {
  const text = fs.readFileSync(new URL('../model_library/User Library/IPhone18Pro/IPhone18Pro.mt', import.meta.url), 'utf8');
  const big = indexSource(text);
  efficiencyDiagnostics(text, big);
  const started = performance.now();
  for (let i = 0; i < 5; i++) efficiencyDiagnostics(text, big);
  assert.ok((performance.now() - started) / 5 < 60, 'under 60 ms');
});

test('with `values configuration;` a parameter read as inputs.x is used, not unused', async () => {
  const { indexSource } = await import('./src/mtSymbols.js');
  const { unusedDeclarations } = await import('./src/mtEfficiency.js');
  const text = 'MT T {\n  methodSignature {\n    values configuration;\n    output Solid s source algorithm.b.solid;\n  }\n  configuration {\n    parameter Length width default 1 m;\n    parameter Length spare default 1 m;\n  }\n  algorithm {\n    module Geometry.Solids.Box b;\n    b.sizeX = inputs.width;\n  }\n}\n';
  assert.deepEqual(unusedDeclarations(indexSource(text)).filter(row => row.kind === 'parameter').map(row => row.symbol.name), ['spare']);
});
