import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';
import { indexSource, localDiagnostics, usesOfDeclarationAt } from './src/mtSymbols.js';

// Every model in the library compiles, so the editor's own checks must say nothing about any of them.
// A warning here is either a real mistake in a library file or a false alarm in the checker.
const project = new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const python = [process.env.PYTHON_PATH || '', join(project, '.venv/Scripts/python.exe'), join(project, '.venv/bin/python')].find(existsSync);

test('the editor checks raise no warning on any library model', { skip: python ? false : 'no virtual environment' }, () => {
  const rows = JSON.parse(execFileSync(python, ['-c', "import json;from pathlib import Path;from mtstudio.studio.studio_commands import library_symbols;print(json.dumps(library_symbols(Path('model_library').resolve())))"], { cwd: project, maxBuffer: 1 << 26 }).toString());
  const classes = new Map(rows.map(row => [row.class, row]));
  const walk = dir => readdirSync(dir).flatMap(name => { const path = join(dir, name); return statSync(path).isDirectory() ? walk(path) : path.endsWith('.mt') ? [path] : []; });
  const problems = [];
  let instances = 0;
  for (const path of walk(join(project, 'model_library'))) {
    const text = readFileSync(path, 'utf8').replace(/\r\n/g, '\n'), index = indexSource(text);
    instances += index.instances.size;
    for (const item of localDiagnostics(text, index, classes)) problems.push(`${path.slice(project.length)}: ${item.message}`);
  }
  assert.ok(instances > 800, `only ${instances} instances were checked`);
  assert.deepEqual(problems, []);
});

test('a required input is not missing when the input it may be replaced by is set (`required unless solids`)', () => {
  const classes = new Map([['Geometry.Joints.RigidJoint', { class: 'Geometry.Joints.RigidJoint', name: 'RigidJoint', inputs: [
    { name: 'solid', type: 'Solid', required: true, unless: 'solids' }, { name: 'solids', type: 'List<Solid>', required: false }, { name: 'toPoint', type: 'Point', required: true }] }]]);
  const check = text => localDiagnostics(text, indexSource(text), classes).filter(item => item.missing).map(item => item.missing.join(','));
  assert.deepEqual(check('MT A { steps {\n module Geometry.Joints.RigidJoint j;\n j.solids = [];\n j.toPoint = p;\n} }'), []);
  assert.deepEqual(check('MT A { steps {\n module Geometry.Joints.RigidJoint j;\n j.toPoint = p;\n} }'), ['solid']);
});

test('inputs given in the brackets of a step are set; one that is left out is still named', () => {
  const classes = new Map([['A.Part', { class: 'A.Part', name: 'Part', inputs: [{ name: 'solids', type: 'List<Solid>', required: true }, { name: 'plane', type: 'Plane', required: true }, { name: 'name', type: 'String', required: false }] }]]);
  const check = text => localDiagnostics(text, indexSource(text), classes).filter(item => item.missing).map(item => item.missing.join(','));
  assert.deepEqual(check('MT B { steps {\n module A.Part p(solids: [a.solid, b.parts[0]], name: "x: (y",\n   plane: top.plane);\n} }'), []);
  assert.deepEqual(check('MT B { steps {\n module A.Part p(solids: pick(1, plane: 1), name: "plane: no");\n} }'), ['plane']);
  assert.deepEqual(check('MT B { steps {\n module A.Part p(solids: s) { plane = t; }\n} }'), []);
});

test('renaming a parameter leaves an input of the same name in the brackets of a step alone', () => {
  const text = 'MT B { parameters { parameter Length width default 1 mm; } steps {\n module A.Part p(width: inputs.width, depth: width);\n} }', index = indexSource(text);
  const uses = usesOfDeclarationAt(index, text.indexOf('width')).map(([from]) => from);
  assert.ok(!uses.includes(text.indexOf('width:')), 'the input is not renamed');
  assert.ok(uses.includes(text.lastIndexOf('width')), 'the value is');
});
