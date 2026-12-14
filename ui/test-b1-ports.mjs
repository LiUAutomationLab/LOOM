import './testPortRules.mjs';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { instanceOutputPorts, valuePortOptions, bindValuePort, disconnectValuePort, remapValuePorts, withoutValueSources, computeCallsForInstance } from './src/componentPorts.js';
import { geometrySelection, retainGeneratedSelection } from './src/geometrySelection.js';
import { sourceSelectionRange } from './src/sourceSelection.js';

const fixture = () => ({
  catalog: { methods: [
    { id: 'samples', method_signature: { output: { internal: true }, outputs: [{ name: 'positions', type: 'List<Length>' }, { name: 'count', type: 'Integer' }], value_inputs: [] } },
    { id: 'pairs', method_signature: { output: { internal: true }, outputs: [{ name: 'positions', type: 'List<Length>' }], value_inputs: [{ name: 'positions', type: 'List<Length>' }, { name: 'factor', type: 'Real' }] } },
  ] },
  recipe: { methods: [
    { id: 'source', method_id: 'samples', output_object_id: 'source-object' },
    { id: 'target', method_id: 'pairs', output_object_id: 'target-object', values: {} },
    { id: 'private', method_id: 'samples', output_object_id: 'private-object', composite_parent: 'source' },
  ], objects: [{ id: 'source-object', label: 'Samples' }, { id: 'target-object' }], value_bindings: [], composites: [] },
});

test('scalar and list results stay typed and do not become geometry objects', () => {
  const { recipe, catalog } = fixture();
  const ports = instanceOutputPorts(recipe, catalog, recipe.methods[0]);
  assert.deepEqual(ports.map(p => [p.name, p.shape, p.objectId]), [['positions', 'list', null], ['count', 'item', null]]);
});

test('compatible value choices exclude undeclared/private child outputs', () => {
  const { recipe, catalog } = fixture();
  assert.deepEqual(valuePortOptions(recipe, catalog, 'List<Length>', 'target').map(row => row.value), ['port:source:positions']);
  assert.deepEqual(valuePortOptions(recipe, catalog, 'Length', 'target'), []);
});

test('value connection has explicit endpoint, strict shape and source expression', () => {
  const { recipe, catalog } = fixture();
  const endpoint = { instance_id: 'source', port_id: 'positions' };
  const result = bindValuePort(recipe, catalog, 'target', 'positions', endpoint);
  assert.equal(result.problem, undefined);
  assert.deepEqual(result.recipe.methods[1].value_port_bindings.positions, endpoint);
  assert.equal(result.recipe.methods[1].values.positions, 'result(source.positions)');
  assert.equal(recipe.methods[1].values.positions, undefined);
});

test('scalar/list mismatch, private boundary and value cycles are rejected', () => {
  const { recipe, catalog } = fixture();
  assert.match(bindValuePort(recipe, catalog, 'target', 'positions', { instance_id: 'source', port_id: 'count' }).problem, /strict/);
  assert.match(bindValuePort(recipe, catalog, 'target', 'positions', { instance_id: 'private', port_id: 'positions' }).problem, /containing class/);
  assert.match(bindValuePort(recipe, catalog, 'target', 'positions', { instance_id: 'target', port_id: 'positions' }).problem, /cycle/);
});

test('disconnect removes both value endpoint and expression', () => {
  const { recipe, catalog } = fixture();
  const result = bindValuePort(recipe, catalog, 'target', 'positions', { instance_id: 'source', port_id: 'positions' });
  const disconnected = disconnectValuePort(result.recipe.methods[1], 'positions');
  assert.equal(disconnected.value_port_bindings.positions, undefined);
  assert.equal(disconnected.values.positions, undefined);
});

test('copied value endpoints and expressions remap together; removing a source disconnects consumers', () => {
  const { recipe, catalog } = fixture();
  const connected = bindValuePort(recipe, catalog, 'target', 'positions', { instance_id: 'source', port_id: 'positions' }).recipe.methods[1];
  const remapped = remapValuePorts(connected, new Map([['source', 'source_copy']]));
  assert.equal(remapped.value_port_bindings.positions.instance_id, 'source_copy');
  assert.equal(remapped.values.positions, 'result(source_copy.positions)');
  assert.equal(withoutValueSources(remapped, new Set(['source_copy'])).values.positions, undefined);
});

test('generated station selection retains exact index, producer, port and radius', () => {
  const geometry = { parameters: [{ id: 'count' }], wireframe: { points: [{ id: 'sections.profiles[4]', label: 'Station 4',
    provenance: { generated_index: 4, producer_method_instance_id: 'sections', output_port: 'profiles', station: { position: 4, radius: 0.7 } } }] } };
  const recipe = { methods: [{ id: 'sections', method_id: 'circles', output_object_id: 'sections' }], objects: [] };
  const info = geometrySelection(geometry, recipe, { methods: [] })['sections.profiles[4]'];
  assert.equal(info.hoverInstanceId, 'sections.profiles[4]');
  assert.equal(info.methodInstanceId, 'sections');
  assert.equal(info.outputPort, 'profiles');
  assert.equal(info.generatedIndex, 4);
  assert.equal(info.station.radius, 0.7);
  assert.deepEqual(info.hoverObjectIds, ['sections.profiles[4]']);
});

test('source navigation maps original file spans through CRLF and Unicode normalization', () => {
  for (const prefix of ['line\n', 'line\r\n', 'ðŸ˜€\r\n']) {
    const text = prefix + 'module Pipe pipe';
    const start = Array.from(prefix).length;
    const [a, b] = sourceSelectionRange(text, { start, end: start + 16 });
    assert.equal(text.replace(/\r\n/g, '\n').slice(a, b), 'module Pipe pipe');
  }
});

test('count changes keep surviving station identities and remove deleted station selections', () => {
  assert.deepEqual(retainGeneratedSelection(['sections.profiles[0]', 'sections.profiles[4]', 'surface'],
    ['sections.profiles[0]', 'sections.profiles[1]', 'surface']), ['sections.profiles[0]', 'surface']);
});


test('MT evaluation trace follows composite ancestry and mapped paths', () => {
  const recipe = { methods: [{ id: 'pipe' }, { id: 'sections', composite_parent: 'pipe' }, { id: 'other' }] };
  const trace = [{ instance_path: 'sections' }, { instance_path: 'sections.sections[2].circle' }, { instance_path: 'sections[2].circle' }, { instance_path: 'other' }];
  assert.deepEqual(computeCallsForInstance(recipe, trace, 'pipe'), trace.slice(0, 3));
  assert.deepEqual(computeCallsForInstance(recipe, trace, 'sections'), trace.slice(0, 3));
});

test('generated point lists preserve source-item metadata and prune removed elements', () => {
  const geometry = { parameters: [], wireframe: { points: [{ id: 'chain.points[3]', provenance: {
    element_type: 'Point', generated_index: 3, producer_method_instance_id: 'chain', output_port: 'points', source_item: 3
  } }] } };
  const info = geometrySelection(geometry, { methods: [{ id: 'chain' }], objects: [] }, { methods: [] })['chain.points[3]'];
  assert.equal(info.type, 'Point');
  assert.equal(info.generatedIndex, 3);
  assert.deepEqual(retainGeneratedSelection(['chain.points[3]', 'mesh'], ['mesh']), ['mesh']);
});
