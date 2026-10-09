import assert from 'node:assert/strict';
import { test } from 'node:test';
import { geometrySelection } from './src/geometrySelection.js';

const group = (id, members) => ({ output_object_id: id, method_instance_id: `${id}_method`, member_object_ids: members });
const fixture = () => ({
  objects: ['a', 'a0', 'a1', 'a2', 'a3', 'al0', 'al1', 'al2', 'al3', 'b', 'b0', 'rail'].map((id) =>
    ({ id, type: id.length === 1 ? 'Profile' : id.includes('l') ? 'Line' : 'Point', producer_method_instance_id: `${id}_method` })),
  methods: ['a', 'a0', 'a1', 'a2', 'a3', 'al0', 'al1', 'al2', 'al3', 'b', 'b0', 'rail'].map((id) =>
    ({ id: `${id}_method`, method_id: 'method', output_object_id: id, composite_parent: id.startsWith('a') && id !== 'a' ? 'a_method' : id === 'b0' ? 'b_method' : undefined })),
  composites: [group('a', ['a0', 'a1', 'a2', 'a3', 'al0', 'al1', 'al2', 'al3']), group('b', ['b0'])],
});

test('a corner or edge highlights only its complete reusable instance', () => {
  const info = geometrySelection({}, fixture(), {});
  for (const hit of ['a0', 'al1', 'a']) {
    assert.equal(info[hit].hoverInstanceId, 'a');
    assert.deepEqual(info[hit].hoverObjectIds, ['a', 'a0', 'a1', 'a2', 'a3', 'al0', 'al1', 'al2', 'al3']);
    assert(!info[hit].hoverObjectIds.includes('b0'));
    assert(!info[hit].hoverObjectIds.includes('rail'));
  }
});

test('connecting lines stay separate even when their inputs belong to composites', () => {
  const recipe = fixture();
  recipe.methods.find((row) => row.id === 'rail_method').inputs = { startPoint: ['a0'], endPoint: ['b0'] };
  const info = geometrySelection({}, recipe, {});
  assert.equal(info.rail.hoverInstanceId, 'rail');
  assert.deepEqual(info.rail.hoverObjectIds, ['rail']);
});

test('nested instances highlight the nearest instance and expand only their own members', () => {
  const recipe = fixture();
  recipe.composites.unshift(group('outer', ['a', 'a0', 'a1', 'b', 'b0']));
  recipe.objects.push({ id: 'outer', type: 'GeometricAssembly' });
  recipe.methods.find((row) => row.id === 'a_method').composite_parent = 'outer_method';
  const info = geometrySelection({}, recipe, {});
  assert.equal(info.a0.hoverInstanceId, 'a');
  assert.equal(info.a.hoverInstanceId, 'a');
  assert.deepEqual(new Set(info.outer.hoverObjectIds), new Set(['outer', 'a', 'a0', 'a1', 'a2', 'a3', 'al0', 'al1', 'al2', 'al3', 'b', 'b0']));
});

test('membership fallback works without producer metadata', () => {
  const recipe = fixture(); recipe.methods = [];
  const info = geometrySelection({}, recipe, {});
  assert.equal(info.al1.hoverInstanceId, 'a');
});

test('membership cycles cannot recurse forever', () => {
  const recipe = fixture(); recipe.composites[0].member_object_ids.push('a');
  assert.equal(geometrySelection({}, recipe, {}).a.hoverObjectIds.length, 9);
});

test('primitive selection and driving parameters are unchanged', () => {
  const geometry = { geometry_objects: [{ id: 'point', type: 'Point', coordinate_expressions: { x: 'offset' } }], parameters: [{ id: 'offset' }] };
  const info = geometrySelection(geometry, null, null);
  assert.equal(info.point.hoverInstanceId, 'point');
  assert.deepEqual(info.point.hoverObjectIds, ['point']);
  assert.deepEqual(info.point.parameterIds, ['offset']);
});

test('an MT geometry group highlights its ordered point and line members', () => {
  const geometry = {
    geometry_objects: [{ id: 'group', type: 'GeometricAssembly' }, { id: 'point', type: 'Point' }, { id: 'line', type: 'Line' }],
    geometry_relations: [
      { subject_id: 'group', predicate: 'OrderedMember', object_id: 'point' },
      { subject_id: 'group', predicate: 'OrderedMember', object_id: 'line' },
    ],
  };
  const info = geometrySelection(geometry, null, null);
  assert.deepEqual(info.group.hoverObjectIds, ['group', 'point', 'line']);
  assert.deepEqual(info.point.hoverObjectIds, ['point']);
});
