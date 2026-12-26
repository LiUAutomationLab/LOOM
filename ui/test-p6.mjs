import assert from 'node:assert/strict';
import test from 'node:test';
import { checkRules, drivenBy, evaluateRule, parameterGraph, readRules, setCell, tableColumns, tableCsv, valueOf, writeRules } from './src/p6/configTools.js';
import { buildRibbon } from './src/commandMap.js';
import { existsSync, readdirSync } from 'node:fs';

const store = () => { const data = {}; return { getItem: key => (key in data ? data[key] : null), setItem: (key, value) => { data[key] = String(value); } }; };
const PARAMETERS = [
  { name: 'width', default: '40 mm', users: ['plate'] },
  { name: 'length', default: '2 * width', users: ['plate', 'rail'] },
  { name: 'wall', default: '2 mm', users: ['shell'] },
  { name: 'tilt', default: '30 deg', users: [] },
];

test('values are read in SI from their units', () => {
  assert.equal(valueOf('40 mm'), 0.04);
  assert.equal(valueOf('2.5'), 2.5);
  assert.equal(valueOf('90 deg'), Math.PI / 2);
  assert.equal(valueOf('2 * width'), null);
  assert.equal(valueOf('4 furlongs'), null);
});

test('a configuration rule compares values with units, and and or', () => {
  const values = { width: 0.04, length: 0.08, wall: 0.002 };
  assert.equal(evaluateRule('length >= 2 * width', values), true);
  assert.equal(evaluateRule('length > 2 * width', values), false);
  assert.equal(evaluateRule('width < 50 mm and wall >= 1.5 mm', values), true);
  assert.equal(evaluateRule('width > 50 mm || wall == 2 mm', values), true);
  assert.equal(evaluateRule('!(wall > 3 mm)', values), true);
  assert.throws(() => evaluateRule('height < 1 m', values), /No parameter called height/);
  assert.throws(() => evaluateRule('width + 1', values), /must compare/);
  assert.throws(() => evaluateRule('width < (2 mm', values), /"\)" is missing/);
});

test('rules are checked against a configuration over the model values', () => {
  const slim = { name: 'slim', values: { width: '20 mm' } }, fat = { name: 'fat', values: { width: '60 mm', wall: '0.5 mm' } };
  assert.deepEqual(checkRules(['width < 50 mm', 'wall >= 1 mm'], slim, PARAMETERS).map(row => row.ok), [true, true]);
  assert.deepEqual(checkRules(['width < 50 mm', 'wall >= 1 mm'], fat, PARAMETERS).map(row => row.ok), [false, false]);
  const storage = store();
  assert.deepEqual(writeRules('a.mt', ['width < 50 mm', ' width < 50 mm ', '', 'wall >= 1 mm'], storage), ['width < 50 mm', 'wall >= 1 mm']);
  assert.deepEqual(readRules('a.mt', storage), ['width < 50 mm', 'wall >= 1 mm']);
  assert.deepEqual(readRules('b.mt', storage), []);
});

test('the configuration table: configured columns first, an empty cell leaves a parameter out', () => {
  const rows = [{ name: 'small', values: { wall: '1 mm' } }, { name: 'big', values: { width: '80 mm', wall: '3 mm' } }];
  assert.deepEqual(tableColumns(rows, PARAMETERS), ['width', 'wall', 'length', 'tilt']);
  const changed = setCell(rows, 'small', 'width', ' 30 mm ');
  assert.deepEqual(changed[0].values, { wall: '1 mm', width: '30 mm' });
  assert.deepEqual(setCell(changed, 'small', 'wall', '')[0].values, { width: '30 mm' });
  assert.equal(tableCsv(rows, ['width', 'wall']), 'configuration,width,wall\nsmall,,1 mm\nbig,80 mm,3 mm\n');
});

test('the parameter graph says which parameter drives what', () => {
  const graph = parameterGraph(PARAMETERS);
  assert.deepEqual(graph.nodes.map(node => [node.id, node.level]), [['p:width', 0], ['p:length', 1], ['p:wall', 0], ['p:tilt', 0], ['m:plate', 2], ['m:rail', 2], ['m:shell', 2]]);
  assert.deepEqual(graph.edges, [{ from: 'p:width', to: 'm:plate' }, { from: 'p:width', to: 'p:length' }, { from: 'p:length', to: 'm:plate' }, { from: 'p:length', to: 'm:rail' }, { from: 'p:wall', to: 'm:shell' }]);
  assert.deepEqual([...drivenBy(graph, 'p:width')].sort(), ['m:plate', 'm:rail', 'p:length']);
  assert.deepEqual([...drivenBy(graph, 'p:tilt')], []);
});

test('the P6 commands are on their ribbon tabs', () => {
  const root = '../model_library/Standard Library/Geometry';
  const catalog = existsSync(root) ? readdirSync(root).filter(dir => /^\d\d/.test(dir)).flatMap(dir => readdirSync(`${root}/${dir}`).filter(file => file.endsWith('.mt')).map(file => ({ class: `Geometry.${dir.replace(/^\d+/, '')}.${file.replace(/\.mt$/, '')}`, name: file, summary: '', inputs: [] }))) : [];
  const tabs = buildRibbon(catalog);
  const find = (tab, panel) => tabs.find(row => row.id === tab).panels.find(row => row.label === panel).commands.map(row => row.action || row.class);
  // Configure, the table and the rules moved to Review > What if with the Explore tools (2026-12-18): one button per job in Review
  assert.deepEqual(find('manage', 'Parameters'), ['parameters', 'parameters:graph']);
  assert.deepEqual(find('whatif', 'Parameters'), ['explore:gallery', 'parameters:sweep', 'parameters:configurations', 'parameters:table', 'parameters:drive', 'parameters:rules']);
  assert.ok(find('manage', 'Materials').includes('manage:appearance') && find('manage', 'Materials').includes('manage:material'));
  assert.deepEqual(find('plastic', 'Mould').slice(4), ['Geometry.Operations.AnglePin', 'Geometry.Operations.MouldLifter', 'rules:plastic', 'Geometry.Operations.AssignPlasticRule', 'export:moldcheck']);
  assert.ok(find('sheetmetal', 'Flat').includes('Geometry.SheetMetal.Refold'));
  assert.ok(find('make', 'Output').includes('make:slicer'));
  assert.equal(tabs.flatMap(tab => tab.panels).flatMap(panel => panel.commands).filter(row => ['Plastic rules', 'Nest flats'].includes(row.label) && row.planned).length, 0);
});
