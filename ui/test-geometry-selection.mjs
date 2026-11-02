import assert from 'node:assert/strict';
import { test } from 'node:test';
import { geometrySelection, retainGeneratedSelection,reconcileGeneratedSelection } from './src/geometrySelection.js';

test('panel selection follows a discrete source cell when flat output indices shift',()=>{
  const panel=(index,address)=>({id:`panels[${index}]`,provenance:{producer_method_instance_id:'make_output',output_port:'panels',
    element_type:'Surface',source_item_type:'List<Integer>',source_item:address}});
  const before={meshes:[panel(5,[1,1])]},after={meshes:[panel(5,[1,0]),panel(6,[1,1])]};
  assert.deepEqual(reconcileGeneratedSelection(['panels[5]'],before,after,['panels[5]','panels[6]']),['panels[6]']);
  assert.deepEqual(reconcileGeneratedSelection(['panels[5]'],before,{meshes:[panel(5,[1,0])]},['panels[5]']),[]);
  assert.deepEqual(reconcileGeneratedSelection(['panels[5]'],before,{meshes:[panel(6,[1,1]),panel(7,[1,1])]},['panels[6]','panels[7]']),[]);
});

test('nested collection paths and declared station indices retain selection without coordinate matching',()=>{
  const row=(id,extra)=>({id,provenance:{producer_method_instance_id:'make_output',output_port:'result',...extra}});
  const before={meshes:[row('old[0]',{collection_path:[1,6]})],curves:[row('station[0]',{source_item_type:'Station',source_item:{index:10}})]};
  const after={meshes:[row('new[0]',{collection_path:[1,6]})],curves:[row('station[1]',{source_item_type:'Station',source_item:{index:10}})]};
  assert.deepEqual(reconcileGeneratedSelection(['old[0]','station[0]'],before,after,['new[0]','station[1]']),['new[0]','station[1]']);
  assert.deepEqual(reconcileGeneratedSelection(['old[0]'],before,after,[]),[]);
});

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

test('generated geometry follows value connections and excludes unrelated parameters',()=>{
  const geometry={parameters:[{id:'radius'},{id:'unrelated'}],wireframe:{points:[{id:'output.profiles[0]',label:'profile',provenance:{generated_index:0,producer_method_instance_id:'map',configuration_dependencies:['stations','method'],parameter_origin:{parameter:'stations',row:2}}}]}};
  const recipe={objects:[{id:'source',producer_method_instance_id:'input'},{id:'output',producer_method_instance_id:'map'}],methods:[
    {id:'input',output_object_id:'source',values:{value:'radius'}},
    {id:'map',output_object_id:'output',value_port_bindings:{items:{instance_id:'input',port_id:'value'}}}
  ]};
  const info=geometrySelection(geometry,recipe,{});
  assert.deepEqual(info['output.profiles[0]'].parameterIds,['radius']);
  assert.deepEqual(info['output.profiles[0]'].parameterOrigin,{parameter:'stations',row:2});
  assert.deepEqual(info['output.profiles[0]'].configurationDependencies,['stations','method']);
});

test('generated straight edges retain source provenance and belong to their root component hover',()=>{
  const id='frame.each_position[3].rib.topEdge.line';
  const authoredAt={source_path:'User Library/Frame/library/Rib.mt',line:43};
  const geometry={wireframe:{edges:[{id,provenance:{element_type:'Line',generated_index:3,
    output_port:'ribs',producer_method_instance_id:'frame',authored_at:authoredAt}}]}};
  const recipe={objects:[{id:'result',producer_method_instance_id:'frame'}],methods:[{id:'frame',output_object_id:'result'}]};
  const info=geometrySelection(geometry,recipe,{});
  assert.equal(info[id].type,'Line');
  assert.deepEqual(info[id].authoredAt,authoredAt);
  assert.equal(info[id].outputPort,'ribs');
  assert.deepEqual(info[id].hoverObjectIds,[id]);
  assert(info.result.hoverObjectIds.includes(id));
  assert.deepEqual(retainGeneratedSelection([id,'frame.each_position[9].rib.topEdge.line','result'],[id]),[id,'result']);
});

test('a native solid can be selected independently from its axis and skeleton',()=>{
  const geometry={wireframe:{meshes:[{id:'wall.solid',label:'solid',provenance:{element_type:'Solid',
    generated_index:0,producer_method_instance_id:'wall',output_port:'solid',authored_at:{source_path:'Wall.mt',line:32}}}],
    edges:[{id:'wall.axis',provenance:{element_type:'Line',generated_index:0,producer_method_instance_id:'wall',output_port:'axis'}}]}};
  const info=geometrySelection(geometry,{objects:[{id:'wall',producer_method_instance_id:'wall'}],methods:[{id:'wall',output_object_id:'wall'}]},{});
  assert.equal(info['wall.solid'].type,'Solid');
  assert.equal(info['wall.solid'].authoredAt.source_path,'Wall.mt');
  assert.deepEqual(info['wall.solid'].hoverObjectIds,['wall.solid']);
  assert(info.wall.hoverObjectIds.includes('wall.solid'));
  assert(info.wall.hoverObjectIds.includes('wall.axis'));
});
