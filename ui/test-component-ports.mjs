import assert from 'node:assert/strict';
import { test } from 'node:test';
import { instanceOutputPorts, inputPortOptions, projectedEdgeKey, projectedOutputPort, recordPortConnection, withInputIds } from './src/componentPorts.js';
import { geometrySelection } from './src/geometrySelection.js';

const fixture = () => ({
  recipe: { objects: [{ id: 'carrier', producer_method_instance_id: 'pair' }, { id: 'a' }, { id: 'b' }],
    methods: [{ id: 'pair', method_id: 'definition', output_object_id: 'carrier', inputs: {} },
      { id: 'consumer', inputs: { points: ['a', 'b'] }, input_port_bindings: { points: [
        { instance_id: 'pair', port_id: 'near', object_id: 'a' }, { instance_id: 'pair', port_id: 'far', object_id: 'b' }] } }],
    composites: [{ method_instance_id: 'pair', output_object_id: 'carrier', member_object_ids: ['a', 'b'], exposed_ports: { near: 'a', far: 'b' } }] },
  catalog: { methods: [{ id: 'definition', method_signature: { output: { internal: true, name: 'mtOutputs' },
    outputs: [{ name: 'near', type: 'Point' }, { name: 'far', type: 'Point' }] } }] },
});

test('public outputs contain no synthetic primary port', () => {
  const { recipe, catalog } = fixture();
  assert.deepEqual(instanceOutputPorts(recipe, catalog, recipe.methods[0]).map(row => [row.name, row.objectId]), [['near', 'a'], ['far', 'b']]);
});

test('input choices address compatible component outputs directly', () => {
  const { recipe, catalog } = fixture();
  assert.deepEqual(inputPortOptions(recipe, catalog, ['Point'], 'consumer').map(row => row.value),
    ['port:pair:near', 'port:pair:far']);
  assert.deepEqual(inputPortOptions(recipe, catalog, ['Line'], 'consumer'), []);
  assert.deepEqual(inputPortOptions(recipe, catalog, ['Point'], 'pair'), []);
});

test('distinct source ports between the same nodes never collapse', () => {
  const edge = { source: 'pair', target: 'consumer', targetHandle: 'input:points' };
  assert.notEqual(projectedEdgeKey({ ...edge, sourceHandle: 'export:near', data: { objectId: 'a' } }),
    projectedEdgeKey({ ...edge, sourceHandle: 'export:far', data: { objectId: 'b' } }));
});

test('primitive edges tolerate absent endpoints and component aliases remain distinct', () => {
  assert.equal(projectedOutputPort({ source: 'a', data: { sourceEndpoint: null } }, undefined), undefined);
  const group = fixture().recipe.composites[0];
  assert.equal(projectedOutputPort({ source: 'a' }, group), 'near');
  assert.equal(projectedOutputPort({ source: 'a', data: { sourceEndpoint: { instance_id: 'pair', port_id: 'alias' } } }, group), 'alias');
});

test('disconnect keeps the remaining named connection aligned', () => {
  const instance = fixture().recipe.methods[1];
  const result = withInputIds(instance, 'points', ['b']);
  assert.equal(result.input_port_bindings.points[0].port_id, 'far');
  assert.equal(withInputIds(instance, 'points', ['c']).input_port_bindings.points[0], null);
});

test('new named connection preserves earlier addresses and source identity', () => {
  const { recipe } = fixture();
  recipe.methods[1] = withInputIds(recipe.methods[1], 'points', ['a']);
  recipe.methods[1].inputs.points.push('b');
  const result = recordPortConnection(recipe, { target: 'consumer', targetHandle: 'input:points' },
    { instance_id: 'pair', port_id: 'far', object_id: 'b' });
  assert.deepEqual(result.methods[1].input_port_bindings.points.map(row => row.port_id), ['near', 'far']);
});

test('named output selection highlights that result rather than the entire component', () => {
  const { recipe, catalog } = fixture();
  const info = geometrySelection({}, recipe, catalog);
  assert.equal(info.a.outputPort, 'near');
  assert.equal(info.a.methodInstanceId, 'pair');
  assert.equal(info.a.hoverInstanceId, 'a');
  assert.deepEqual(info.a.hoverObjectIds, ['a']);
});
