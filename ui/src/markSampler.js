// The 3D view's side of the Chat's view note and marks (chat/viewRecord.js, MarkOverlay.jsx): one event, `mt-chat-view`, answered by the view of the file on
// screen. detail: { path, reply, points?, light?, clear? }.
//   reply({ rect, state, hits })   where the view is on the screen; what is cut away and hidden and which way it is looked at; and for each of `points`
//                                  (screen pixels) the place on the model under it, or null: { body, point, direction, triangle }
//   light: { body, triangle, rim } lights that face, and draws the mark on the model; clear: true takes both away
// Model axes are metres, z up: the scene's (x, y, z) is the model's (x, -z, y).
import { sectionAt } from './sectionView.js';

const COLOUR = 0xff7a1a;
const model = v => [v.x, -v.z, v.y];
const short = value => `${Number((value * 1000).toFixed(1))} mm`;

/** The cuts of a section view in words: ['x = 0 mm']. */
export function sectionWords(state, box) {
  if (!state?.active) return [];
  const cut = row => `${row.axis} = ${short(sectionAt(row.axis, row.position, box))}`;
  return [state.plane ? 'along a picked face' : cut(state), ...(state.extra || []).map(cut)];
}

export function attachMarkSampler({ THREE, scene, canvas, getCamera, meshes, section, box, display, path, isActive, wake }) {
  const raycaster = new THREE.Raycaster();
  let lit = [];
  const clear = () => { for (const item of lit) { item.removeFromParent(); item.geometry.dispose(); item.material.dispose(); } lit = []; };
  const shown = object => { for (let item = object; item; item = item.parent) if (!item.visible) return false; return true; };
  const idOf = object => object.userData.objectId ?? object.parent?.userData.objectId ?? null;
  const bodies = () => meshes().filter(mesh => mesh.userData.isNativeSolid && shown(mesh));

  const at = ([x, y], rect) => {
    if (x < rect.left || x > rect.right || y < rect.top || y > rect.bottom) return null;
    raycaster.setFromCamera(new THREE.Vector2((x - rect.left) / rect.width * 2 - 1, -(y - rect.top) / rect.height * 2 + 1), getCamera());
    const hit = raycaster.intersectObjects(bodies(), false).find(row => row.face && section.keeps(row.point, row.object));
    if (!hit || !idOf(hit.object)) return null;
    const normal = hit.face.normal.clone(), world = normal.clone().transformDirection(hit.object.matrixWorld);
    if (world.dot(raycaster.ray.direction) > 0) normal.negate();
    // in the body's own place: an exploded or moved view shows it elsewhere than the model has it
    return { body: idOf(hit.object), point: model(hit.object.worldToLocal(hit.point.clone())), direction: model(normal), triangle: hit.faceIndex };
  };

  const light = ({ body, triangle, rim = [] }) => {
    const mesh = bodies().find(item => idOf(item) === body), ends = mesh?.userData.preview?.face_ends, index = mesh?.geometry.index;
    if (!mesh) return;
    const add = item => { item.raycast = () => {}; item.renderOrder = 20; mesh.add(item); lit.push(item); };
    if (ends && index && triangle != null) {
      const face = ends.findIndex(end => triangle < end), geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', mesh.geometry.attributes.position.clone());
      geometry.setIndex([...index.array.slice((face ? ends[face - 1] : 0) * 3, ends[face] * 3)]);
      add(new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color: COLOUR, transparent: true, opacity: 0.35, side: THREE.DoubleSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 })));
    }
    if (rim.length > 1) add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(rim.map(([x, y, z]) => new THREE.Vector3(x, z, -y))), new THREE.LineBasicMaterial({ color: COLOUR, depthTest: false })));
  };

  const answer = event => {
    const ask = event.detail || {};
    if (!isActive() || (ask.path && ask.path !== path())) return;
    if (ask.clear) clear();
    if (ask.light) for (const row of [ask.light].flat()) light(row);
    if (ask.clear || ask.light) wake();
    if (!ask.reply) return;
    const rect = canvas.getBoundingClientRect(), camera = getCamera();
    camera.updateMatrixWorld();
    const axis = k => model(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, k)).map(v => Number(v.toFixed(3)));
    ask.reply({ rect: { left: rect.left, top: rect.top, width: rect.width, height: rect.height }, hits: (ask.points || []).map(point => at(point, rect)),
      state: { section: sectionWords(section.get(), box()), hidden: display()?.hidden || [], camera: { right: axis(0), up: axis(1), toward: axis(2) } } });
  };
  window.addEventListener('mt-chat-view', answer);
  return { dispose() { window.removeEventListener('mt-chat-view', answer); clear(); } };
}
