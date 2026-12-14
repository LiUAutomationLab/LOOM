import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {reconcileMeshes,sameSegments,updatePositions} from './src/sceneGeometry.js';

const face=(id,z=0)=>({id,closed:false,vertices:[[0,0,z],[1,0,z],[0,1,z]],triangles:[[0,1,2]]});
test('MT opacity changes reuse geometry while updating native solid transparency',()=>{
  const scene=new THREE.Scene(),meshes=new Map(),row={...face('glass'),closed:true};
  reconcileMeshes(scene,meshes,[{...row,opacity:.35}]);
  const mesh=meshes.get('glass'),positions=mesh.geometry.attributes.position;
  assert.equal(mesh.material.opacity,.35);assert.equal(mesh.material.transparent,true);assert.equal(mesh.material.depthWrite,false);
  assert.equal(reconcileMeshes(scene,meshes,[{...row,opacity:1}]).reused,1);
  assert.equal(mesh.geometry.attributes.position,positions);
  assert.equal(mesh.material.opacity,1);assert.equal(mesh.material.transparent,false);assert.equal(mesh.material.depthWrite,true);
});
test('display colour changes reuse native geometry and GPU buffers',()=>{
  const scene=new THREE.Scene(),meshes=new Map(),row=face('a');
  reconcileMeshes(scene,meshes,[{...row,displayColor:'#d55e00'}]);
  const mesh=meshes.get('a'),positions=mesh.geometry.attributes.position;
  assert.equal(mesh.material.color.getHexString(),'d55e00');
  assert.equal(reconcileMeshes(scene,meshes,[{...row,displayColor:'#2878b5'}]).reused,1);
  assert.equal(mesh.geometry.attributes.position,positions);assert.equal(mesh.material.color.getHexString(),'2878b5');
});
test('unchanged native objects keep GPU geometry, materials and buffers across reevaluation',()=>{
  const scene=new THREE.Scene(),meshes=new Map();
  assert.equal(reconcileMeshes(scene,meshes,[face('a'),face('b')]).created,2);
  const a=meshes.get('a'),b=meshes.get('b'),positions=a.geometry.attributes.position;
  assert.equal(reconcileMeshes(scene,meshes,[face('a'),face('b')]).reused,2);
  assert.equal(meshes.get('a'),a);assert.equal(a.geometry.attributes.position,positions);
  const counts=reconcileMeshes(scene,meshes,[face('a',2),face('b')]);
  assert.equal(counts.updated,1);assert.equal(counts.reused,1);
  assert.equal(meshes.get('a'),a);assert.equal(meshes.get('b'),b);
  assert.equal(a.geometry.attributes.position,positions);assert.equal(positions.getY(0),2);
});
test('topology changes resize buffers and removed objects are disposed without touching survivors',()=>{
  const scene=new THREE.Scene(),meshes=new Map();reconcileMeshes(scene,meshes,[face('a'),face('b')]);
  const a=meshes.get('a'),b=meshes.get('b');let geometryDisposed=0,materialDisposed=0;
  b.geometry.addEventListener('dispose',()=>geometryDisposed++);b.material.addEventListener('dispose',()=>materialDisposed++);
  const quad={...face('a'),vertices:[[0,0,0],[1,0,0],[1,1,0],[0,1,0]],triangles:[[0,1,2],[0,2,3]]};
  assert.equal(reconcileMeshes(scene,meshes,[quad]).removed,1);
  assert.equal(meshes.get('a'),a);assert.equal(a.geometry.attributes.position.count,4);
  assert.equal(a.geometry.attributes.normal.count,4);
  assert.equal(a.geometry.index.count,6);assert.equal(geometryDisposed,1);assert.equal(materialDisposed,1);
});
test('unchanged beam batches do not need a buffer update when only joint radius changes',()=>{
  const beam={id:'beam',source:'a',target:'b',from:[0,0,0],to:[1,0,0]};
  assert(sameSegments([beam],structuredClone([beam])));
  assert(!sameSegments([beam],[{...beam,to:[2,0,0]}]));
  const geometry=new THREE.BufferGeometry();updatePositions(geometry,[0,0,0,1,0,0]);
  const positions=geometry.attributes.position;updatePositions(geometry,[0,0,0,2,0,0]);
  assert.equal(geometry.attributes.position,positions);
});
