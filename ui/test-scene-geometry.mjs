import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {reconcileMeshes,sameSegments,updatePositions} from './src/sceneGeometry.js';

const face=(id,z=0)=>({id,closed:false,vertices:[[0,0,z],[1,0,z],[0,1,z]],triangles:[[0,1,2]]});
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

test('a body whose vertices were rewritten in place has its GPU copy dropped, one that did not change keeps it (pass 17b: a pin kept drawing where it was)',()=>{
  const scene=new THREE.Scene(),meshes=new Map();reconcileMeshes(scene,meshes,[face('a'),face('b')]);
  let a=0,b=0;meshes.get('a').geometry.addEventListener('dispose',()=>a++);meshes.get('b').geometry.addEventListener('dispose',()=>b++);
  reconcileMeshes(scene,meshes,[face('a',3),face('b')]);
  assert.equal(a,1);assert.equal(b,0);
  assert.equal(meshes.get('a').geometry.attributes.position.getY(0),3);
});
