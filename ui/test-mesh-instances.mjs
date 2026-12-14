// Moved copies sent as one shared mesh plus a 3 x 4 matrix (mtstudio/studio/studio_transport.py place_instances, docs/benchmarks/ASSEMBLY_BUNDLES_2026-11-26.md).
import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import {hydrateWorkspace,placedVertices} from './src/workspaceTransport.js';
import {reconcileMeshes,boundingPoints,scenePoint} from './src/sceneGeometry.js';

const local=[[0,0,0],[1,0,0],[0,1,0]], triangles=[[0,1,2]];
const turn=(dx)=>[0,-1,0,dx, 1,0,0,0, 0,0,1,0.5];      // a quarter turn about z, then a shift
const reply=()=>({mt_transport:'shared-workspace-v1',value:{wireframe:{meshes:[
  {id:'a',closed:true,vertices:local,triangles,instance:{mesh:'k',m:turn(2)},bounds:[1,0,0.5,2,1,0.5]},
  {id:'b',closed:true,vertices:null,triangles:null,instance:{mesh:'k',m:turn(5)},bounds:[4,0,0.5,5,1,0.5]},
  {id:'c',closed:true,vertices:[[9,9,9],[9,8,9],[8,9,9]],triangles}]},geometry:{wireframe:null}},
  refs:[[['wireframe','meshes',1,'vertices'],['wireframe','meshes',0,'vertices']],[['wireframe','meshes',1,'triangles'],['wireframe','meshes',0,'triangles']],[['geometry','wireframe'],['wireframe']]]});

test('a placed copy reads as world vertices, keeps the shared list, and plain rows are untouched',()=>{
  const root=hydrateWorkspace(reply());
  const [a,b,c]=root.wireframe.meshes;
  assert.equal(root.geometry.wireframe.meshes[0],a);
  assert.equal(a.localVertices,b.localVertices);
  assert.deepEqual(a.vertices,[[2,0,0.5],[2,1,0.5],[1,0,0.5]]);
  assert.deepEqual(b.vertices,[[5,0,0.5],[5,1,0.5],[4,0,0.5]]);
  assert.deepEqual(c.vertices,[[9,9,9],[9,8,9],[8,9,9]]);
  assert.equal(Object.prototype.hasOwnProperty.call(c,'localVertices'),false);
  assert.deepEqual(JSON.parse(JSON.stringify(a)).vertices,a.vertices);        // a copy or a saved row has the world vertices
  assert.deepEqual(boundingPoints(a),[[1,0,0.5],[2,1,0.5]]);
  assert.deepEqual(placedVertices(local,turn(0))[1],[0,1,0.5]);
});

test('the 3D view draws a copy where its matrix puts it, and reuses it until the matrix changes',()=>{
  const scene=new THREE.Scene(),meshes=new Map();
  const rows=hydrateWorkspace(reply()).wireframe.meshes;
  assert.equal(reconcileMeshes(scene,meshes,rows).created,3);
  const position=meshes.get('b').geometry.attributes.position;
  rows[1].vertices.forEach((p,i)=>{const [x,y,z]=scenePoint(p);
    assert.ok(Math.abs(position.getX(i)-x)<1e-6&&Math.abs(position.getY(i)-y)<1e-6&&Math.abs(position.getZ(i)-z)<1e-6);});
  assert.equal(meshes.get('b').matrixAutoUpdate,true);           // world positions in the geometry: picking, sections and poses read them as before
  assert.equal(reconcileMeshes(scene,meshes,hydrateWorkspace(reply()).wireframe.meshes).reused,3);
  const moved=reply();moved.value.wireframe.meshes[1].instance.m=turn(7);
  const counts=reconcileMeshes(scene,meshes,hydrateWorkspace(moved).wireframe.meshes);
  assert.equal(counts.updated,1);assert.equal(counts.reused,2);
  assert.ok(Math.abs(meshes.get('b').geometry.attributes.position.getX(0)-7)<1e-6);
});
