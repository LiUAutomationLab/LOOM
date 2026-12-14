// Derived preview reconciliation by public geometry ID, never a modelling store.
import * as THREE from 'three';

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

export function reconcileMeshes(scene,meshes,rows) {
  const live=new Set();const counts={created:0,updated:0,reused:0,removed:0};
  for(const row of rows){
    if(live.has(row.id))throw new Error('Duplicate preview geometry ID '+row.id);
    live.add(row.id);let mesh=meshes.get(row.id);
    if(!mesh){
      mesh=new THREE.Mesh(new THREE.BufferGeometry(),new THREE.MeshStandardMaterial({color:0x60a99c,
        side:THREE.DoubleSide,roughness:.65,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}));
      mesh.userData.objectId=row.id;meshes.set(row.id,mesh);scene.add(mesh);counts.created++;
    }
    mesh.userData.displayColor=row.displayColor || '#60a99c';
    mesh.material.color.set(mesh.userData.displayColor);
    const opacity=row.opacity ?? (row.closed?1:.45);
    if(mesh.material.transparent!==(opacity<1))mesh.material.needsUpdate=true;
    mesh.material.transparent=opacity<1;mesh.material.opacity=opacity;mesh.material.depthWrite=opacity===1;
    if(mesh.userData.preview && sameRows(mesh.userData.preview?.vertices,row.vertices) && sameRows(mesh.userData.preview?.triangles,row.triangles)
        && mesh.userData.preview.closed===row.closed){counts.reused++;continue;}
    else if(mesh.userData.preview)counts.updated++;
    updatePositions(mesh.geometry,row.vertices.flatMap(scenePoint));
    if(!sameRows(mesh.userData.preview?.triangles,row.triangles))mesh.geometry.setIndex(row.triangles.flat());
    mesh.geometry.computeVertexNormals();
    mesh.material.needsUpdate=true;mesh.userData.isNativeSolid=row.closed===true;
    mesh.userData.preview=row;
  }
  for(const [id,mesh] of meshes)if(!live.has(id)){
    scene.remove(mesh);mesh.geometry.dispose();mesh.material.dispose();meshes.delete(id);counts.removed++;
  }
  return counts;
}
