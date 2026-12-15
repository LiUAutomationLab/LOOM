// Whether a part stands between the eye and a place in the 3D view: a click snaps only to what can be seen (the 3D sketch's snaps and a mate's joint
// origins). `keeps(hit)`: false for what a section has cut away. A body that is drawn as lines only, or see-through, hides nothing.
import * as THREE from 'three';

export function worldPerPixel(camera, height, distance) {
  const tall = camera.isOrthographicCamera ? (camera.top - camera.bottom) / (camera.zoom || 1) : 2 * distance * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) / (camera.zoom || 1);
  return tall / Math.max(1, height);
}

export function sightLine({ getCamera, meshes = () => [], keeps = () => true, height = () => 800 }) {
  const ray = new THREE.Raycaster(), solid = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
  const blocks = object => object.visible && object.material?.visible !== false && !(object.material?.transparent && object.material.opacity < 0.75) && !object.userData?.preview?.ghost;
  // Aims at the place: how far away it is, and the distance a face may be in front of it and still be the one it lies on.
  const aim = place => {
    const camera = getCamera(), origin = new THREE.Vector3(), way = new THREE.Vector3();
    camera.updateMatrixWorld();
    if (camera.isOrthographicCamera) {
      camera.getWorldDirection(way);
      const back = place.clone().sub(camera.getWorldPosition(new THREE.Vector3())).dot(way) - camera.near;
      origin.copy(place).addScaledVector(way, -Math.max(0, back));
    } else { camera.getWorldPosition(origin); way.copy(place).sub(origin).normalize(); }
    ray.set(origin, way);
    const distance = origin.distanceTo(place);
    return { distance, near: distance - Math.max(distance * 1e-6, 1.2 * worldPerPixel(camera, height(), distance)) };
  };
  const distance = place => aim(place).distance;
  const hides = place => {
    const { near } = aim(place), first = ray.intersectObjects(meshes().filter(blocks), false).find(hit => hit.face && keeps(hit));
    return Boolean(first && first.distance < near);
  };
  // The same for a place that may lie inside its own body (an axis in the middle of a shaft): that one is hidden only by another body, or when it is on
  // the far side of its own.
  const hidesOwn = (place, own) => {
    if (!hides(place)) return false;
    const { distance: far, near } = aim(place), gap = far - near;
    if (ray.intersectObjects(meshes().filter(mesh => mesh !== own && blocks(mesh)), false).some(hit => hit.face && keeps(hit) && hit.distance < near)) return true;
    const both = new THREE.Mesh(own.geometry, solid), hits = [];
    both.matrixWorld.copy(own.matrixWorld);
    both.raycast(ray, hits);
    const walls = hits.map(hit => hit.distance).sort((a, b) => a - b).filter((value, index, all) => !index || value - all[index - 1] > gap * 1e-3);      // an edge two triangles share is one wall
    return walls.some(value => Math.abs(value - far) <= gap * 2) || walls.filter(value => value < near).length % 2 === 0;
  };
  return { distance, hides, hidesOwn, dispose: () => solid.dispose() };
}
