import * as THREE from 'three';
import { scenePoint } from './sceneGeometry.js';
import { shapeEdgesGeometry } from './shapeEdges.js';

// Explore > Gallery: a still picture of one variant's solids. One small WebGL renderer is shared by every card (a canvas each would run out
// of WebGL contexts at a dozen); every picture uses the same frame (sharedFrame), so the variants compare at one scale from one angle.
let renderer = null;
const SIZE = 220;

function shared() {
  if (renderer) return renderer;
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(SIZE, SIZE, false);
  return renderer;
}

// A PNG data URL of the solids seen from the front-right, above, as the 3D view's isometric view; null without WebGL or solids.
export function variantPicture(meshes, frame, accent = '#3fb79c') {
  if (!meshes?.length || !frame) return null;
  let draw;
  try { draw = shared(); } catch { return null; }   // no WebGL here (a test, an old driver): the card shows its figures only
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x445566, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.set(1, 2, 1.5);
  scene.add(sun);
  const geometries = [];
  for (const mesh of meshes) {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(mesh.vertices.flatMap(point => scenePoint(point)), 3));
    geometry.setIndex(mesh.triangles.flat());
    geometry.computeVertexNormals();
    geometries.push(geometry);
    scene.add(new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: mesh.color || accent, metalness: 0.1, roughness: 0.6, side: THREE.DoubleSide })));
    scene.add(new THREE.LineSegments(shapeEdgesGeometry(geometry, mesh.face_ends), new THREE.LineBasicMaterial({ color: 0x1b2a2a, transparent: true, opacity: 0.45 })));
  }
  const [cx, cy, cz] = scenePoint(frame.centre), r = frame.radius;
  const camera = new THREE.OrthographicCamera(-r * 0.9, r * 0.9, r * 0.9, -r * 0.9, r * 0.01, r * 20);
  camera.position.set(cx + r * 2.2, cy + r * 1.8, cz + r * 2.2);   // the model's +x, +y and up: an isometric look
  camera.lookAt(cx, cy, cz);
  draw.render(scene, camera);
  const url = draw.domElement.toDataURL('image/png');
  geometries.forEach(geometry => geometry.dispose());
  scene.traverse(item => { item.material?.dispose?.(); if (item.isLineSegments) item.geometry.dispose(); });
  return url;
}
