// How much a pick costs with and without the index, on a grid of N sphere-ish bodies (node bench/bench-pick-index.mjs [N]).
import * as THREE from 'three';
import { createMeshPickIndex } from './src/pickIndex.js';

const count = Number(process.argv[2] || 5000);
const side = Math.ceil(Math.cbrt(count));
const geometry = new THREE.IcosahedronGeometry(0.45, 3);       // 1,280 triangles each, like a modest solid
const material = new THREE.MeshBasicMaterial();
const meshes = [];
for (let i = 0; i < count; i++) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(i % side, Math.floor(i / side) % side, Math.floor(i / side / side));
  mesh.updateMatrixWorld(true);
  meshes.push(mesh);
}
const raycaster = new THREE.Raycaster();
const rays = [];
for (let r = 0; r < 100; r++) rays.push([new THREE.Vector3((r * 7) % side + 0.1, (r * 3) % side + 0.1, -5), new THREE.Vector3(0.02 * ((r % 5) - 2), 0.01 * ((r % 3) - 1), 1).normalize()]);
const index = createMeshPickIndex();
let a = 0, b = 0;
const timeIt = fn => { const t = performance.now(); for (const [o, d] of rays) { raycaster.set(o, d); fn(); } return (performance.now() - t) / rays.length; };
index.candidates(meshes, { origin: rays[0][0], direction: rays[0][1] });
for (let round = 0; round < 3; round++) {
  const plain = timeIt(() => { a += raycaster.intersectObjects(meshes, false).length; });
  const indexed = timeIt(() => { b += raycaster.intersectObjects(index.candidates(meshes, raycaster.ray), false).length; });
  console.log(`${count} bodies: plain ${plain.toFixed(2)} ms per pick, indexed ${indexed.toFixed(2)} ms per pick`);
}
console.log(a === b ? `same hits (${a})` : `DIFFERENT hits ${a} vs ${b}`);
