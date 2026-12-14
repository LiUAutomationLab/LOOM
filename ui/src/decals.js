// Decals in the 3D view: each decal record on a solid (see mtstudio/kernel/geometry_decal.py) is a flat textured plate just above its face.
// The plate is a child of the solid's mesh, so it is shown, hidden and removed with it; it cannot be picked. Text is drawn on a canvas, an image is
// loaded from the model library by its path. Derived preview only: nothing here is stored.
import * as THREE from 'three';

const toScene = ([x, y, z]) => new THREE.Vector3(x, z, -y);   // the viewer's axes: scene x = x, y = z, z = -y (see scenePoint)
const cache = new Map();

function textTexture(words, color) {
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('2d');
  const size = 256;
  context.font = `bold ${size * 0.7}px Arial, Helvetica, sans-serif`;
  const width = Math.max(size, Math.ceil(context.measureText(words).width + size * 0.3));
  canvas.width = width; canvas.height = size;
  context.font = `bold ${size * 0.7}px Arial, Helvetica, sans-serif`;
  context.fillStyle = color; context.textAlign = 'center'; context.textBaseline = 'middle';
  context.fillText(words, width / 2, size / 2 + size * 0.04);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return { texture, aspect: width / size };
}

function loadTexture(decal, onReady) {
  const key = `${decal.source}|${decal.color}`;
  if (cache.has(key)) { onReady(cache.get(key)); return; }
  if (decal.source.startsWith('text:')) {
    const made = textTexture(decal.source.slice(5), decal.color);
    cache.set(key, made); onReady(made); return;
  }
  new THREE.TextureLoader().load(`/api/library/asset?path=${encodeURIComponent(decal.source)}`, texture => {
    texture.colorSpace = THREE.SRGBColorSpace;
    const made = { texture, aspect: texture.image.width / Math.max(1, texture.image.height) || 1 };
    cache.set(key, made); onReady(made);
  });
}

function plate(decal) {
  const u = toScene(decal.u).normalize(), n = toScene(decal.normal).normalize(), v = new THREE.Vector3().crossVectors(n, u).normalize();
  const material = new THREE.MeshBasicMaterial({ transparent: true, opacity: decal.opacity, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), material);
  mesh.matrixAutoUpdate = false;
  const place = aspect => {
    const height = decal.height || decal.width / aspect;
    mesh.matrix.makeBasis(u.clone().multiplyScalar(decal.width), v.clone().multiplyScalar(height), n).setPosition(toScene(decal.origin));
    mesh.matrixWorldNeedsUpdate = true;
  };
  place(1);
  loadTexture(decal, ({ texture, aspect }) => { material.map = texture; material.needsUpdate = true; place(aspect); });
  mesh.raycast = () => {};
  mesh.renderOrder = 3;
  mesh.userData.isDecal = true;
  return mesh;
}

/** Make the decal plates of `row` the children of its `mesh`: nothing is rebuilt when the decals have not changed. */
export function syncDecals(mesh, row) {
  const decals = row?.decals || [];
  const signature = JSON.stringify(decals);
  if (mesh.userData.decalSignature === signature) return;
  mesh.userData.decalSignature = signature;
  for (const child of [...mesh.children].filter(item => item.userData.isDecal)) { mesh.remove(child); child.material.dispose(); child.geometry.dispose(); }
  for (const decal of decals) mesh.add(plate(decal));
}
