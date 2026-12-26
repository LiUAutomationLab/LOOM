import './testPortRules.mjs';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { defaultMapBindings, mappableClasses } from './src/collectionComponents.js';
import { bindValuePort, instanceOutputPorts } from './src/componentPorts.js';

test('Map choices exclude generic templates, specializations and classes with no inputs or outputs', () => {
  const method = { id: 'scale', selectable: true, qualified_class: 'Collections.Math.ScaleLength', method_signature: { value_inputs: [{name:'length'}], outputs: [{type:'Length'}] } };
  assert.deepEqual(mappableClasses({methods:[method, {...method,id:'generic',generic:true},
    {...method,id:'closed',compiler_generated:true}, {...method,id:'noInputs',method_signature:{outputs:[{type:'Length'}]}},
    {...method,id:'noOutputs',method_signature:{value_inputs:[{name:'length'}],outputs:[]}}]}).map(m => m.id), ['scale']);
});

test('Station mapping exposes actual typed field bindings', () => {
  const method = {method_signature:{value_inputs:[{name:'position',type:'Length'}, {name:'radius',type:'Length'}, {name:'nx',type:'Real'}]}};
  assert.deepEqual(defaultMapBindings(method,'Station'), {position:'item.position',radius:'item.radius',nx:'item.normal[0]'});
});

test('Mapped named outputs connect as lists and reject scalar receivers', () => {
  const catalog = {methods:[
    {id:'map',method_signature:{output:{internal:true},outputs:[{name:'point',type:'List<Point>'}]}},
    {id:'listConsumer',method_signature:{value_inputs:[{name:'items',type:'List<Point>'}]}},
    {id:'scalarConsumer',method_signature:{value_inputs:[{name:'point',type:'Point'}]}}
  ]};
  const recipe = {objects:[],methods:[{id:'a',method_id:'map'}, {id:'b',method_id:'listConsumer'}, {id:'c',method_id:'scalarConsumer'}]};
  assert.deepEqual(instanceOutputPorts(recipe,catalog,recipe.methods[0]).map(p=>[p.name,p.type,p.typed]),[['point','List<Point>',true]]);
  assert.ok(bindValuePort(recipe,catalog,'b','items',{instance_id:'a',port_id:'point'}).recipe);
  assert.match(bindValuePort(recipe,catalog,'c','point',{instance_id:'a',port_id:'point'}).problem,/Incompatible/);
});
