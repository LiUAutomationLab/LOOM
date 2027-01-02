// Derived preview reconciliation by public geometry ID, never a modelling store.
import * as THREE from 'three';
import { syncDecals } from './decals.js';
import { faceFinishMaterial } from './faceFinish.js';
import { GHOST_OPACITY } from './bodyVisibility.js';
import { getValues } from './settings.js';

export const sameRows=(a,b)=>a===b || Boolean(a && b && a.length===b.length && a.every((row,i)=>
  Array.isArray(row)?sameRows(row,b[i]):row===b[i]));
export const sameSegments=(a,b)=>a.length===b.length && a.every((row,i)=>row.id===b[i].id &&
  row.source===b[i].source && row.target===b[i].target && sameRows(row.from,b[i].from) && sameRows(row.to,b[i].to));
export const scenePoint=([x,y,z])=>[x,z,-y];

export function updatePositions(geometry,positions) {
  const old=geometry.getAttribute('position');
  if(old?.array.length===positions.length){old.array.set(positions);old.needsUpdate=true;}
  else {
    if(old)geometry.dispose();
    geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));
    geometry.deleteAttribute('normal');
  }
  geometry.computeBoundingBox();geometry.computeBoundingSphere();
}

// A moved copy (workspaceTransport.js placeInstances) is the same body as before when its shared mesh and its matrix are; any other row when its
// vertices are. Comparing a copy's world vertices would make them for every body on every update.
function samePlace(old,row){
  if(old?.instance||row.instance){
    return Boolean(old?.instance&&row.instance&&sameRows(old.localVertices,row.localVertices)&&sameRows(old.instance.m,row.instance.m));
  }
  return sameRows(old?.vertices,row.vertices);
}
// The scene positions of a placed copy straight from its shared mesh: the matrix rows m, then the model-to-scene turn (x, z, -y) of scenePoint.
// The local mesh is turned into a typed array once and kept with the list (the same list for every copy).
const LOCAL_ARRAYS=new WeakMap(), INDEX_ARRAYS=new WeakMap();
export function placedScene(local,m){
  let flat=LOCAL_ARRAYS.get(local);
  if(!flat){flat=new Float64Array(local.length*3);local.forEach((p,i)=>{flat[3*i]=p[0];flat[3*i+1]=p[1];flat[3*i+2]=p[2];});LOCAL_ARRAYS.set(local,flat);}
  const out=new Float32Array(flat.length);
  for(let i=0;i<flat.length;i+=3){
    const x=flat[i],y=flat[i+1],z=flat[i+2];
    out[i]=m[0]*x+m[1]*y+m[2]*z+m[3];
    out[i+1]=m[8]*x+m[9]*y+m[10]*z+m[11];
    out[i+2]=-(m[4]*x+m[5]*y+m[6]*z+m[7]);
  }
  return out;
}
// The points that bound a row: a placed copy's two bounds corners (its world vertices are not made just to be measured), else its vertices.
export function boundingPoints(row){
  const b=row?.bounds;
  if(row?.instance&&Array.isArray(b)&&b.length===6)return [[b[0],b[1],b[2]],[b[3],b[4],b[5]]];
  return row?.vertices||[];
}
// One index array per triangle list (the copies of a part share theirs); each body still has its own index attribute, so freeing one body's GPU
// buffers never touches another's.
function indexArray(triangles){
  let array=INDEX_ARRAYS.get(triangles);
  if(!array){array=new Uint32Array(triangles.length*3);triangles.forEach((t,i)=>{array[3*i]=t[0];array[3*i+1]=t[1];array[3*i+2]=t[2];});INDEX_ARRAYS.set(triangles,array);}
  return array;
}

const DEFAULT_SOLID_COLOR=0x60a99c;
// A surface (an open body: no inside) has its own look, as CAD surface workbenches do: light blue and part see-through, so it reads at a
// glance as a skin, not a solid (2026-11-24). A colour given to it (Appearance) still wins.
export const SURFACE_COLOR=0x7fb2e5, SURFACE_OPACITY=.6;
const materialMaps = { baseColorMap: 'map', roughnessMap: 'roughnessMap', metalnessMap: 'metalnessMap', normalMap: 'normalMap' };

function syncMaps(mesh, maps) {
  const geometry = mesh.geometry;
  if (maps && Object.keys(maps).length && !geometry.getAttribute('uv')) {
    const positions = geometry.getAttribute('position'), normals = geometry.getAttribute('normal');
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox;
    const scale = Math.max(max.x-min.x, max.y-min.y, max.z-min.z, 1e-9);
    const uv = [];
    for (let i = 0; i < positions.count; i++) {
      const x = positions.getX(i)-min.x, y = positions.getY(i)-min.y, z = positions.getZ(i)-min.z;
      const nx = Math.abs(normals.getX(i)), ny = Math.abs(normals.getY(i)), nz = Math.abs(normals.getZ(i));
      const [u,v] = nx >= ny && nx >= nz ? [z,y] : ny >= nz ? [x,z] : [x,y];
      uv.push(u/scale,v/scale);
    }
    geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  }
  for (const [key, slot] of Object.entries(materialMaps)) {
    const path = maps?.[key], material = mesh.material;
    if ((material[slot]?.userData.path || '') === (path || '')) continue;
    material[slot]?.dispose();
    material[slot] = path ? new THREE.TextureLoader().load('/api/library/asset?path=' + encodeURIComponent(path)) : null;
    if (path) {
      material[slot].userData.path = path;
      if (slot === 'map') material[slot].colorSpace = THREE.SRGBColorSpace;
    }
    if (slot === 'metalnessMap') material.metalness = path ? 1 : 0;
    material.needsUpdate = true;
  }
  if (maps?.roughnessMap) mesh.material.roughness = 1;
}
/** A solid's material colour (#rrggbb) if it has one; otherwise the standard preview teal. */
export function solidColor(row){return /^#[0-9a-f]{6}$/i.test(row?.color||'')?parseInt(row.color.slice(1),16):DEFAULT_SOLID_COLOR;}
function syncTrail(mesh, ends) {
  const key = JSON.stringify(ends || null);
  if (key === mesh.userData.trailKey) return;
  mesh.userData.trailKey = key;
  const old = mesh.userData.trail;
  if (old) { mesh.remove(old); old.geometry.dispose(); old.material.dispose(); delete mesh.userData.trail; }
  if (!ends) return;
  const points = ends.map(p => new THREE.Vector3(...scenePoint(p)));
  const dash = points[0].distanceTo(points[1]) / 24;
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),
    new THREE.LineDashedMaterial({ color: 0xeda64b, dashSize: dash, gapSize: dash, depthTest: false, depthWrite: false }));
  line.computeLineDistances();
  line.renderOrder = 3;
  line.raycast = () => {};
  mesh.add(line);
  mesh.userData.trail = line;
}

function applyColor(mesh,row){
  syncTrail(mesh, row.explodeTrail);
  mesh.userData.baseColor=row.closed===false&&!/^#[0-9a-f]{6}$/i.test(row?.color||'')?SURFACE_COLOR:solidColor(row);mesh.material.color.setHex(mesh.userData.baseColor);
  if(row.ghost){   // a faded body: still there to look at and snap to, but out of the way
    mesh.material.transparent=true;mesh.material.opacity=getValues()['graphics.ghostOpacity']??GHOST_OPACITY;mesh.material.depthWrite=false;mesh.material.roughness=.65;mesh.renderOrder=1;mesh.material.needsUpdate=true;return;
  }
  const clear=row.closed&&row.opacity!==undefined&&row.opacity<1;   // glass: see through it, draw it after what it contains, and give it a shine
  const full=row.closed||Boolean(row.stand_in);   // a simplified part (AS-150) is drawn solid, though it is an open mesh
  mesh.material.transparent=!full||clear;mesh.material.opacity=full?(clear?row.opacity:1):SURFACE_OPACITY;mesh.material.depthWrite=full&&!clear;
  mesh.material.roughness=clear?.08:.65;mesh.renderOrder=clear?2:0;mesh.material.needsUpdate=true;
  syncMaps(mesh, row.appearance_maps);
}

function syncCloud(mesh, display) {
  const old = mesh.userData.cloud;
  if (old && display === old.userData.display) return;
  if (old) {
    mesh.remove(old);
    old.geometry.dispose();
    old.material.dispose();
    delete mesh.userData.cloud;
  }
  if (!display?.points?.length) return;
  const geometry = new THREE.BufferGeometry();
  updatePositions(geometry, display.points.flatMap(scenePoint));
  let min = display.min, max = display.max;
  if (min === max) {
    min = geometry.boundingBox.min.y;
    max = geometry.boundingBox.max.y;
  }
  const low = new THREE.Color(display.low), high = new THREE.Color(display.high), colour = new THREE.Color();
  const rgb = new Float32Array(display.points.length * 3);
  display.points.forEach((point, index) => {
    colour.copy(low);
    if (display.mode === 'height') colour.lerp(high, THREE.MathUtils.clamp((point[2] - min) / (max - min || 1), 0, 1));
    if (display.mode === 'file' && display.colours?.[index]) {
      const values = display.colours[index].map(v => THREE.MathUtils.clamp(v / 255, 0, 1));
      colour.setRGB(...values, THREE.SRGBColorSpace);
    }
    colour.toArray(rgb, index * 3);
  });
  geometry.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
  const cloud = new THREE.Points(geometry, new THREE.PointsMaterial({ size: display.size, sizeAttenuation: false, vertexColors: true }));
  cloud.userData.display = display;
  mesh.userData.cloud = cloud;
  mesh.add(cloud);
}

export function reconcileMeshes(scene,meshes,rows) {
  const live=new Set();const counts={created:0,updated:0,reused:0,removed:0};
  for(const row of rows){
    if(live.has(row.id))throw new Error('Duplicate preview geometry ID '+row.id);
    live.add(row.id);let mesh=meshes.get(row.id);
    if(!mesh){
      mesh=new THREE.Mesh(new THREE.BufferGeometry(),new THREE.MeshStandardMaterial({color:0x60a99c,
        side:THREE.DoubleSide,roughness:.65,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}));
      mesh.userData.objectId=row.id;meshes.set(row.id,mesh);scene.add(mesh);counts.created++;
    }else if(samePlace(mesh.userData.preview,row) && sameRows(mesh.userData.preview?.triangles,row.triangles)
        && mesh.userData.preview.closed===row.closed){applyColor(mesh,row);syncDecals(mesh,row);syncFaceTints(mesh,row);syncCloud(mesh,row.cloudDisplay);mesh.userData.preview=row;counts.reused++;continue;}
    else counts.updated++;
    // the shape changed: a new version, so the edge lines are worked out again (P8: they were redone for every body, reused ones too, on
    // each scene update, because they were keyed on the row object, which is new in every reply)
    mesh.userData.shapeVersion=(mesh.userData.shapeVersion||0)+1;
    updatePositions(mesh.geometry,row.localVertices&&row.instance?placedScene(row.localVertices,row.instance.m):row.vertices.flatMap(scenePoint));
    if(!sameRows(mesh.userData.preview?.triangles,row.triangles))mesh.geometry.setIndex(new THREE.BufferAttribute(indexArray(row.triangles),1));
    mesh.geometry.computeVertexNormals();
    // The vertices were rewritten in place: drop the GPU copy so it is made again from them. Without this a body could keep drawing where it was
    // (a pin mated into a hole stayed there after the Mate was deleted, while its edge lines, bounds and volume were already right): the position
    // buffer is shared with the preview tint and face highlights, and a buffer one of them freed was not always uploaded again after an in-place edit.
    mesh.geometry.dispose();
    mesh.geometry.deleteAttribute('uv');
    mesh.userData.tintKey = null;
    mesh.userData.isNativeSolid=row.closed===true;mesh.userData.standIn=row.stand_in||null;
    mesh.userData.preview=row;applyColor(mesh,row);syncDecals(mesh,row);syncFaceTints(mesh,row);syncCloud(mesh,row.cloudDisplay);
  }
  for(const [id,mesh] of meshes)if(!live.has(id)){
    mesh.userData.weldLine?.geometry.dispose();mesh.userData.weldLine?.material.dispose();syncTrail(mesh,null);syncCloud(mesh,null);syncMaps(mesh,null);syncFaceTints(mesh,{});scene.remove(mesh);mesh.geometry.dispose();mesh.material.dispose();meshes.delete(id);counts.removed++;
  }
  return counts;
}

// Faces with their own appearance (Manage > Appearance on a face): a coloured copy of just those triangles over the body, sharing its vertices.
export function syncFaceTints(mesh,row){
  const key=JSON.stringify(row.face_tints||[]);
  if(mesh.userData.tintKey===key)return;
  // the tint shares the body's vertex buffers: detach them first, or dispose() frees them on the GPU and the body keeps drawing a stale copy
  for(const child of mesh.userData.tints||[]){mesh.remove(child);syncMaps(child,null);child.material.dispose();child.geometry.deleteAttribute('position');child.geometry.deleteAttribute('normal');child.geometry.dispose();}
  mesh.userData.tints=[];mesh.userData.tintKey=key;
  const ends=row.face_ends||[],index=mesh.geometry.index;
  if(!index)return;
  const polished=new Map();   // the polished faces of one colour are one drawing: a part with a hundred of them stays quick
  for(const [face,colour,maps,look] of row.face_tints||[]){
    const start=face===0?0:ends[face-1],end=ends[face];
    if(!(end>start))continue;
    if(look?.finish==='polished'&&!Object.keys(maps||{}).length){
      if(!polished.has(colour))polished.set(colour,{look,parts:[]});
      polished.get(colour).parts.push(index.array.subarray(start*3,end*3));continue;
    }
    add(index.array.slice(start*3,end*3),colour,maps,look);
  }
  for(const [colour,{look,parts}] of polished){
    const all=new index.array.constructor(parts.reduce((sum,part)=>sum+part.length,0));let at=0;
    for(const part of parts){all.set(part,at);at+=part.length;}
    add(all,colour,null,look);
  }
  function add(corners,colour,maps,look){
    const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',mesh.geometry.attributes.position);geometry.setAttribute('normal',mesh.geometry.attributes.normal);
    geometry.setIndex(new THREE.BufferAttribute(corners,1));
    const tint=new THREE.Mesh(geometry,look?.finish?faceFinishMaterial(colour,look):new THREE.MeshStandardMaterial({color:new THREE.Color(colour),side:THREE.DoubleSide,roughness:.6,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1}));
    syncMaps(tint, maps);
    tint.raycast=()=>{};tint.renderOrder=2;mesh.add(tint);mesh.userData.tints.push(tint);
  }
}
