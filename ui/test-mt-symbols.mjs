import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { breadcrumbAt, dottedAt, extractParameter, formatSource, indexSource, localDiagnostics, maskSource, occurrencesOf, resolveAt } from './src/mtSymbols.js';

const table = readFileSync(new URL('../tests/fixtures/Table.mt', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const row = (cls, inputs, outputs = []) => ({ class: cls, name: cls.split('.').pop(), source_path: `Standard Library/${cls.replace(/\./g, '/')}.mt`, inputs: inputs.map(name => ({ name, type: 'Length' })), outputs: outputs.map(name => ({ name, type: 'Solid' })) });
const classes = new Map([['Geometry.Solids.PlanarQuadPlate', row('Geometry.Solids.PlanarQuadPlate', ['ax', 'ay', 'az', 'bx', 'thickness'], ['solid'])],
  ['Geometry.Points.RectangularGrid', row('Geometry.Points.RectangularGrid', ['rows', 'columns'], ['points'])]]);
const at = (text, needle, nth = 0) => { let from = -1; for (let i = 0; i <= nth; i++) from = text.indexOf(needle, from + 1); return from; };

test('masking blanks comments and strings but keeps offsets and newlines', () => {
  const text = 'a // module X y;\nb "module Z q;" c';
  const masked = maskSource(text);
  assert.equal(masked.length, text.length);
  assert.equal(masked.split('\n').length, 2);
  assert.ok(!masked.includes('module'));
});

test('the index finds the class, sections, instances, parameters, values and outputs of Table', () => {
  const index = indexSource(table);
  assert.deepEqual(index.sections.map(item => item.name), ['descriptor', 'naturalLanguage', 'methodSignature', 'configuration', 'algorithm']);
  assert.deepEqual([...index.instances.keys()], ['top', 'corners', 'cornerList', 'raised', 'legs']);
  assert.equal(index.instances.get('cornerList').className, 'Collections.Lists.Flatten');
  assert.equal(index.parameters.size, 6);
  assert.ok(index.values.has('tableLength') && index.outputs.has('legs'));
  const top = index.instances.get('top');
  assert.equal(table.slice(top.from, top.to), 'top');
});

test('resolveAt follows classes, instances, inputs, configuration and ports', () => {
  const index = indexSource(table);
  const classHit = resolveAt(table, at(table, 'PlanarQuadPlate') + 3, index, classes);
  assert.equal(classHit.kind, 'class');
  assert.equal(classHit.row.source_path, 'Standard Library/Geometry/Solids/PlanarQuadPlate.mt');
  const use = at(table, 'top.ax');
  assert.equal(resolveAt(table, use + 1, index, classes).kind, 'instance');
  const port = resolveAt(table, use + 5, index, classes);
  assert.equal(port.kind, 'port'); assert.equal(port.port.direction, 'input');
  assert.equal(resolveAt(table, at(table, 'inputs.tableLength') + 9, index, classes).local.kind, 'value');
  assert.equal(resolveAt(table, at(table, 'configuration.tableLength') + 16, index, classes).local.kind, 'parameter');
  assert.equal(resolveAt(table, at(table, 'algorithm.top.solid') + 11, index, classes).local.name, 'top');
  assert.equal(resolveAt(table, at(table, '// Tabletop') + 5, index, classes), null);
});

test('occurrences cover declarations and uses, not other names', () => {
  const index = indexSource(table);
  const uses = occurrencesOf(index.masked, 'top');
  assert.ok(uses.length >= 4);
  assert.ok(uses.every(([from, to]) => table.slice(from, to) === 'top'));
  assert.ok(!uses.some(([from]) => table.slice(from - 4, from) === 'Top'));
  assert.equal(occurrencesOf(index.masked, 'tableLength').filter(([from]) => table.slice(from - 7, from) === 'inputs.').length >= 1, true);
});

test('local diagnostics: unknown class, unknown input, duplicate name', () => {
  const bad = table.replace('module Geometry.Points.RectangularGrid corners;', 'module Geometry.Points.Nope corners;').replace('corners.rows = 2;', 'top.nothing = 2;');
  const found = localDiagnostics(bad, indexSource(bad), classes);
  assert.ok(found.some(item => /Unknown module class Geometry.Points.Nope/.test(item.message)));
  assert.ok(found.some(item => /PlanarQuadPlate has no input nothing/.test(item.message)));
  assert.deepEqual(localDiagnostics(table, indexSource(table), new Map()), []);
});

test('breadcrumb and format', () => {
  const index = indexSource(table);
  assert.deepEqual(breadcrumbAt(index, at(table, 'top.ax')).map(item => item.label), ['Table', 'algorithm', 'top']);
  assert.deepEqual(dottedAt('a.b.c', 3).parts.map(item => item.name), ['a', 'b', 'c']);
  assert.equal(formatSource(table, { indentBindings: false, alignEquals: false }), table, 'a well-formed flat file is left as it is when bindings are not indented');
  assert.equal(formatSource('MT A {\nalgorithm {\nmodule X y;\n}\n}'), 'MT A {\n  algorithm {\n    module X y;\n  }\n}');
});

const extrude = { class: 'Geometry.Solids.ExtrudedProfile', name: 'ExtrudedProfile', source_path: 'x.mt', inputs: [{ name: 'profile', type: 'Profile', required: true }, { name: 'plane', type: 'Plane', required: true }, { name: 'distance', type: 'Length', required: false }], outputs: [{ name: 'solid', type: 'Solid' }] };

test('a required input that nothing sets is warned about, however it is set when it is', () => {
  const source = [
    'MT A {', '  algorithm {',
    '    module Geometry.Solids.ExtrudedProfile unset;', '    unset.profile = p;',
    '    module Geometry.Solids.ExtrudedProfile bare;',
    '    module Geometry.Solids.ExtrudedProfile oneLine; oneLine.profile = p; oneLine.plane = pl;',
    '    module Geometry.Solids.ExtrudedProfile inBlock { profile = p; plane = pl; };',
    '    module Geometry.Solids.ExtrudedProfile commented; commented.profile = p; // commented.plane = pl;', '  }', '}',
  ].join('\n');
  const found = localDiagnostics(source, indexSource(source), new Map([[extrude.class, extrude]])).filter(item => item.missing);
  assert.deepEqual(found.map(item => [item.instance, item.missing]).sort(), [['bare', ['profile', 'plane']], ['commented', ['plane']], ['unset', ['plane']]]);
  assert.match(found.find(item => item.instance === 'unset').message, /Required input not set on unset: plane/);
  assert.equal(source.slice(found[0].from, found[0].to), found[0].instance);
});

test('the same name in separate blocks is not a duplicate, in one block it is', () => {
  const branches = 'MT A {\n  algorithm {\n    if (a) { module Geometry.Solids.ExtrudedProfile d; } else { module Geometry.Solids.ExtrudedProfile d; }\n  }\n}';
  assert.equal(indexSource(branches).duplicates.length, 0);
  const twice = 'MT A {\n  algorithm {\n    module Geometry.Solids.ExtrudedProfile d;\n    module Geometry.Solids.ExtrudedProfile d;\n  }\n}';
  assert.equal(localDiagnostics(twice, indexSource(twice), new Map([[extrude.class, extrude]])).filter(item => /already declared/.test(item.message)).length, 1);
});

test('several statements on one line, and let with a type, are all indexed', () => {
  const index = indexSource('MT A {\n  algorithm {\n    module X.Y a; module X.Y b;\n    let List<T> items = [];\n    let n = 1;\n  }\n}');
  assert.deepEqual([...index.instances.keys()], ['a', 'b']);
  assert.deepEqual([...index.lets.keys()], ['items', 'n']);
});

import { scaffoldFor } from './src/mtIntelligence.js';
test('a picked class scaffolds its call: a free name and one line per required input', () => {
  const index = indexSource('MT A {\n  algorithm {\n    module Geometry.Solids.ExtrudedProfile extrudedProfile;\n  }\n}');
  assert.equal(scaffoldFor(extrude, index), ['Geometry.Solids.ExtrudedProfile ${1:extrudedProfile_2};', '${1:extrudedProfile_2}.profile = ${3:Profile};', '${1:extrudedProfile_2}.plane = ${4:Plane};'].join('\n'));
  const none = { ...extrude, name: 'Box', class: 'Geometry.Solids.Box', inputs: [{ name: 'length', type: 'Length', required: false }] };
  assert.equal(scaffoldFor(none, indexSource('MT A {\n}')), 'Geometry.Solids.Box ${1:box};');
  const generic = { class: 'Collections.Lists.Flatten', name: 'Flatten', generic: true, inputs: [{ name: 'rows', type: 'List', required: true }] };
  assert.equal(scaffoldFor(generic, indexSource('MT A {\n}')), 'Collections.Lists.Flatten<${2:Type}> ${1:flatten};\n${1:flatten}.rows = ${3:List};');
});

test('an unfinished declaration does not swallow the next line, and every mark stays inside the text', () => {
  const unfinished = 'MT A {\n  algorithm {\n    module Geometry.Solids.Ex\n    top.ax = 1;\n    module Geometry.Solids.ExtrudedProfile real;\n  }\n}';
  const index = indexSource(unfinished);
  assert.deepEqual([...index.instances.keys()], ['real']);
  for (const item of localDiagnostics(unfinished, index, new Map([[extrude.class, extrude]]))) assert.ok(item.from >= 0 && item.to <= unfinished.length && item.from < item.to, JSON.stringify(item));
});

// a module's bindings sit one level deeper than its module line (and flat when asked)
{
  const text = 'MT A {\nalgorithm {\nmodule Geometry.Points.PointXYZ p;\np.x = 1 mm;\np.y = 2 mm;\nmodule Geometry.Solids.Box b;\nb.corner = p.point;\n}\n}';
  const nested = formatSource(text);
  assert.equal(nested, 'MT A {\n  algorithm {\n    module Geometry.Points.PointXYZ p;\n      p.x = 1 mm;\n      p.y = 2 mm;\n    module Geometry.Solids.Box b;\n      b.corner = p.point;\n  }\n}');
  assert.equal(formatSource(nested), nested, 'formatting twice changes nothing');
  assert.equal(formatSource(text, { indentBindings: false, alignEquals: false }), nested.replace(/\n      /g, '\n    '));
}

{
  const text = 'MT A {\nalgorithm {\nmodule X h;\nh.solid = b.solid;\nh.diameter = 5 mm;\nh.at = Pick(1 mm, 2 mm, 3 mm);\nmodule X k;\nk.a = 1;\n}\n}';
  const out = formatSource(text);
  assert.ok(out.includes('      h.solid    = b.solid;\n      h.diameter = 5 mm;\n      h.at       = Pick(1 mm, 2 mm, 3 mm);\n'), out);
  assert.ok(out.includes('      k.a = 1;'), 'a one-line run is left alone');
  assert.equal(formatSource(out), out, 'idempotent with aligned columns');
  assert.ok(formatSource(text, { alignEquals: false }).includes('h.solid = b.solid;'));
}

{
  const text = 'MT A {\n  methodSignature {\n    output Solid s source algorithm.b.solid;\n  }\n  configuration {\n  }\n  algorithm {\n    module X b;\n    b.width = 5 mm;\n  }\n}\n';
  const at = text.indexOf('5 mm'), done = extractParameter(text, at, at + 4, 'width');
  assert.ok(!done.problem, done.problem);
  let out = text;
  for (const change of [...done.changes].sort((a, b) => b.from - a.from)) out = out.slice(0, change.from) + change.insert + out.slice(change.to ?? change.from);
  assert.ok(out.includes('    value Length width source configuration.width;\n  }'), out);
  assert.ok(out.includes('    parameter Length width domain [0 mm,50 mm] default 5 mm;\n  }'), out);
  assert.ok(out.includes('b.width = inputs.width;'), out);
  assert.match(extractParameter(text, at, at + 1, 'w').problem, /length/);
  assert.match(extractParameter(text, at, at + 4, 'b').problem, /already in use/);
}

{
  const { groupRuns } = await import('./src/mtIntelligence.js');
  const text = 'MT A {\nalgorithm {\nmodule Geometry.Operations.HoleAtPoints a;\nmodule Geometry.Operations.HoleAtPoints b;\nmodule Geometry.Operations.HoleAtPoints c;\nmodule Geometry.Solids.Box d;\n}\n}';
  const runs = groupRuns(indexSource(text));
  assert.equal(runs.length, 1);
  assert.equal(runs[0].count, 3);
}

{
  const { importedClasses } = await import('./src/mtSymbols.js');
  const classes = new Map([['Geometry.Hardware.HoleWizard', { name: 'HoleWizard' }], ['Geometry.Solids.Box', { name: 'Box' }]]);
  const seen = importedClasses(classes, 'use Geometry.Hardware.*;\nuse Geometry.Solids.Box;\nMT A {}');
  assert.equal(seen.get('HoleWizard').name, 'HoleWizard');
  assert.equal(seen.get('Box').name, 'Box');
  assert.equal(seen.has('Nope'), false);
  assert.equal(importedClasses(classes, 'MT A {}'), classes, 'no imports, no wrapper');
}

{
  const text = 'MT A {\n  methodSignature {\n    value Length wall source configuration.wall;\n    values configuration;\n    output Solid s source algorithm.b.solid;\n  }\n  configuration {\n    parameter Length wall default 1 mm;\n    parameter Length height default 2 mm;\n  }\n  algorithm {\n    module Geometry.Solids.Box b;\n    b.sizeX = inputs.height;\n  }\n}';
  const index = indexSource(text);
  assert.ok(index.values.has('wall') && index.values.has('height'), 'the short form exposes every parameter');
  assert.equal(index.values.get('wall').implied, undefined, 'a written value line is not marked implied');
  assert.equal(index.values.get('height').implied, true);
  assert.equal(localDiagnostics(text, index, new Map()).filter(item => /height/.test(item.message)).length, 0);
}

test('extract to parameter: one-line sections get the new lines inside them, and language words are refused', () => {
  const text = 'MT T {\n  methodSignature { output Solid s source algorithm.b.solid; }\n  configuration { }\n  algorithm {\n    module Geometry.Solids.Box b;\n    b.width = 5 mm;\n  }\n}\n';
  const at = text.indexOf('5 mm'), done = extractParameter(text, at, at + 4, 'width');
  let out = text;
  for (const change of [...done.changes].sort((a, b) => b.from - a.from)) out = out.slice(0, change.from) + (change.insert || '') + out.slice(change.to ?? change.from);
  const signature = out.indexOf('methodSignature {'), configuration = out.indexOf('configuration {');
  assert.ok(out.indexOf('value Length width') > signature && out.indexOf('value Length width') < configuration, out);
  assert.ok(out.indexOf('parameter Length width') > configuration && out.indexOf('parameter Length width') < out.indexOf('algorithm {'), out);
  for (const word of ['module', 'inputs', 'algorithm', 'true']) assert.match(extractParameter(text, at, at + 4, word).problem, /word of the MT language/);
});
