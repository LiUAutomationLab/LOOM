// Analysis overlays (Inspect, work package P5): what an analysis draws over the part in the 3D view. The kernel computes every value
// (mtstudio/studio/studio_analysis.py); this module only turns them into colours and lines. Nothing here changes the model or the
// viewer's own meshes: an overlay is a separate group in the scene, drawn just in front of the part (polygon offset), and removed again.
//
// Events (window):
//   mt-analysis-overlay  detail: overlay | null       draw an overlay (replacing the last one), or clear it
//   mt-analysis-pick     detail: { active }           Measure: while active, a click on a solid sends mt-measure-pick
//   mt-measure-pick      detail: { body, point, snap } sent by this module: the solid's id, the point in model metres, ~6 px in metres
//
// The overlay format (all in model metres, model axes; the scene's axes are (x, z, -y) of the model's):
//   meshes:  [{ body, positions, normals, indices, values }]   coloured through `legend`, or drawn with `shader`: 'zebra' | 'environment'
//   lines:   [{ points: [[x, y, z], ...], color, width }]
//   glass:   the meshes are a see-through space around the parts (Simulation > Kinematics, swept space)
//   markers: [{ at: [x, y, z], label, color, size }]
//   legend:  { type: 'range', min, max, reverse, diverging } | { type: 'bands', bands: [{ upto, color }] } | { type: 'classes', classes: [{ color }] }
//   highlight / dependents: feature names whose bodies are tinted (Feature dependents); xray: lines drawn through the part
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { modulesOfMesh } from './mtBuildStatus.js';

export const toScene = ([x, y, z]) => [x, z, -y];
export const fromScene = ({ x, y, z }) => [x, -z, y];

const hex = text => { const value = parseInt(String(text || '#888888').replace('#', ''), 16); return [(value >> 16 & 255) / 255, (value >> 8 & 255) / 255, (value & 255) / 255]; };

// A blue-cyan-green-yellow-red ramp, t in [0, 1].
const RAMP = [[0.17, 0.32, 0.85], [0.1, 0.7, 0.85], [0.23, 0.69, 0.33], [0.95, 0.78, 0.15], [0.86, 0.2, 0.18]];
export function rampColor(t) {
  const x = Math.min(1, Math.max(0, Number.isFinite(t) ? t : 0)) * (RAMP.length - 1), i = Math.min(RAMP.length - 2, Math.floor(x)), f = x - i;
  return RAMP[i].map((c, k) => c + (RAMP[i + 1][k] - c) * f);
}
const NO_VALUE = [0.6, 0.62, 0.65];

/** The colour [r, g, b] (0..1) of one value under a legend. null, undefined and non-finite values are grey. */
export function legendColor(legend, value) {
  if (value === null || value === undefined || (typeof value === 'number' && !Number.isFinite(value))) return NO_VALUE;
  if (!legend) return rampColor(0.5);
  if (legend.type === 'classes') return hex(legend.classes?.[value]?.color);
  if (legend.type === 'bands') {
    const band = (legend.bands || []).find(row => row.upto === null || row.upto === undefined || value <= row.upto);
    return hex(band?.color);
  }
  const { min = 0, max = 1 } = legend;
  let t = max > min ? (value - min) / (max - min) : 0.5;
  if (legend.diverging && min < 0 && max > 0) t = value < 0 ? 0.5 - 0.5 * Math.min(1, value / min) : 0.5 + 0.5 * Math.min(1, value / max);
  return rampColor(legend.reverse ? 1 - t : t);
}

/** The CSS colour stops of a legend, for the panel: [{ color, label }]. */
export function legendStops(legend) {
  if (!legend) return [];
  const css = rgb => `rgb(${rgb.map(c => Math.round(c * 255)).join(',')})`;
  if (legend.type === 'classes') return (legend.classes || []).map(row => ({ color: row.color, label: row.label }));
  if (legend.type === 'bands') {
    const seen = new Set();
    return (legend.bands || []).filter(row => { const key = `${row.color}|${row.label}`; if (seen.has(key)) return false; seen.add(key); return true; }).map(row => ({ color: row.color, label: row.label }));
  }
  return [0, 0.25, 0.5, 0.75, 1].map(t => ({ color: css(rampColor(legend.reverse ? 1 - t : t)), value: legend.min + (legend.max - legend.min) * t }));
}

const ZEBRA_VERTEX = `varying vec3 vNormal; varying vec3 vView;
void main() { vec4 world = modelMatrix * vec4(position, 1.0); vNormal = normalize(mat3(modelMatrix) * normal); vView = normalize(world.xyz - cameraPosition);
  gl_Position = projectionMatrix * viewMatrix * world; }`;
const ZEBRA_FRAGMENT = `uniform float stripes; uniform vec3 axis; varying vec3 vNormal; varying vec3 vView;
void main() { vec3 n = normalize(vNormal); if (!gl_FrontFacing) n = -n; vec3 r = reflect(vView, n);
  float s = fract(acos(clamp(dot(r, axis), -1.0, 1.0)) / 3.14159265 * stripes); float band = smoothstep(0.47, 0.5, s) - smoothstep(0.97, 1.0, s);
  gl_FragColor = vec4(vec3(mix(0.06, 0.97, band)), 1.0); }`;

/** The zebra as a material for any mesh with normals: the 3D view's own Zebra style draws it on the model itself, so it follows every edit (gap 15). */
export function zebraMaterial({ stripes = 12, axis = [0, 0, 1] } = {}) {
  return new THREE.ShaderMaterial({ uniforms: { stripes: { value: stripes }, axis: { value: new THREE.Vector3(...toScene(axis)).normalize() } }, vertexShader: ZEBRA_VERTEX,
    fragmentShader: ZEBRA_FRAGMENT, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
}

function meshGeometry(row, legend) {
  const geometry = new THREE.BufferGeometry(), count = row.positions.length / 3;
  const positions = new Float32Array(row.positions.length), normals = new Float32Array(row.positions.length);
  for (let i = 0; i < count; i++) {
    const p = toScene(row.positions.slice(3 * i, 3 * i + 3)), n = toScene((row.normals || []).slice(3 * i, 3 * i + 3).map(Number));
    positions.set(p, 3 * i); normals.set(n.map(v => v || 0), 3 * i);
  }
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  geometry.setIndex(row.indices);
  if (row.values) {
    const colors = new Float32Array(row.positions.length);
    for (let i = 0; i < count; i++) colors.set(legendColor(legend, row.values[i]), 3 * i);
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  }
  geometry.computeBoundingSphere();
  return geometry;
}

function labelSprite(text, color) {
  const canvas = document.createElement('canvas'), context = canvas.getContext('2d');
  if (!context) return null;
  context.font = '600 28px system-ui, sans-serif';
  const width = Math.ceil(context.measureText(text).width) + 16;
  canvas.width = width; canvas.height = 40;
  context.font = '600 28px system-ui, sans-serif';
  context.fillStyle = 'rgba(255,255,255,0.86)'; context.fillRect(0, 0, width, 40);
  context.fillStyle = color || '#222'; context.textBaseline = 'middle'; context.fillText(text, 8, 21);
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(canvas), depthTest: false, sizeAttenuation: false }));
  sprite.scale.set(0.032 * width / 40, 0.032, 1); sprite.center.set(-0.08, -0.2); sprite.renderOrder = 41; sprite.raycast = () => {};
  return sprite;
}

/** Build the group for one overlay. `environment` is a prepared reflection texture (or null); `sceneMeshes` the viewer's solids, for tints. */
export function buildOverlay(overlay, { environment = null, sceneMeshes = [] } = {}) {
  const group = new THREE.Group();
  group.name = 'p5-analysis-overlay';
  const legend = overlay.legend, front = { polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 };
  for (const row of overlay.meshes || []) {
    if (!row.positions?.length) continue;
    const geometry = meshGeometry(row, legend);
    let material;
    if (overlay.shader === 'zebra') {
      const axis = new THREE.Vector3(...toScene(overlay.direction || [0, 0, 1])).normalize();
      material = new THREE.ShaderMaterial({ uniforms: { stripes: { value: overlay.stripes || 12 }, axis: { value: axis } }, vertexShader: ZEBRA_VERTEX, fragmentShader: ZEBRA_FRAGMENT, side: THREE.DoubleSide, ...front });
    } else if (overlay.shader === 'environment') {
      material = new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: 1, roughness: 0.04, envMap: environment, envMapIntensity: 1.1, side: THREE.DoubleSide, ...front });
    } else {
      const see = Boolean(overlay.ghost);   // compare: the changed material shows through the part
      material = new THREE.MeshStandardMaterial({ vertexColors: Boolean(row.values), color: row.values ? 0xffffff : 0xf08a5d, roughness: 0.7, metalness: 0, side: THREE.DoubleSide,
        transparent: see, opacity: see ? 0.72 : 1, depthTest: !see, ...front });
      if (overlay.glass) Object.assign(material, { color: new THREE.Color(0x4c8bf5), transparent: true, opacity: 0.28, depthWrite: false });   // a swept space: the parts show through it
    }
    const mesh = new THREE.Mesh(geometry, material);
    mesh.renderOrder = overlay.ghost ? 38 : 5; mesh.raycast = () => {};
    mesh.userData.analysisBody = row.body;
    group.add(mesh);
  }
  const onTop = overlay.xray ?? !overlay.meshes?.length;   // lines of a measure or a section are seen through the part; isocurves and combs sit on it
  for (const line of overlay.lines || []) {
    if (!line.points || line.points.length < 2) continue;
    const geometry = new THREE.BufferGeometry().setFromPoints(line.points.map(p => new THREE.Vector3(...toScene(p))));
    const material = new THREE.LineBasicMaterial({ color: new THREE.Color(...hex(line.color)), depthTest: !onTop, transparent: onTop, opacity: 1 });
    const drawn = new THREE.Line(geometry, material);
    drawn.renderOrder = 40; drawn.raycast = () => {};
    group.add(drawn);
  }
  for (const marker of overlay.markers || []) {
    if (!marker.at) continue;
    const at = new THREE.Vector3(...toScene(marker.at));
    const dot = new THREE.Points(new THREE.BufferGeometry().setFromPoints([at]), new THREE.PointsMaterial({ color: new THREE.Color(...hex(marker.color)), size: 9 * (marker.size || 1), sizeAttenuation: false, depthTest: false }));
    dot.renderOrder = 42; dot.raycast = () => {};
    group.add(dot);
    if (marker.label) { const sprite = labelSprite(marker.label, marker.color); if (sprite) { sprite.position.copy(at); group.add(sprite); } }
  }
  const tinted = new Set([...(overlay.highlight || []), ...(overlay.dependents || [])]);
  if (tinted.size) {
    for (const solid of sceneMeshes) {
      const names = modulesOfMesh(solid.userData?.preview);
      const own = names.some(name => (overlay.highlight || []).includes(name)), after = names.some(name => (overlay.dependents || []).includes(name));
      if (!own && !after) continue;
      const tint = new THREE.Mesh(solid.geometry, new THREE.MeshBasicMaterial({ color: own ? 0xe0533d : 0xe8b030, transparent: true, opacity: 0.55, depthWrite: false, ...front }));
      tint.renderOrder = 6; tint.raycast = () => {}; tint.userData.sharedGeometry = true;
      tint.matrixAutoUpdate = false; tint.matrix.copy(solid.matrixWorld);
      group.add(tint);
    }
  }
  return group;
}

function disposeGroup(group) {
  group.traverse(item => {
    if (item.geometry && !item.userData.sharedGeometry) item.geometry.dispose();
    if (item.material) { item.material.map?.dispose(); item.material.dispose(); }
  });
}

/** Units per screen pixel at a world point: how far 1 px reaches there, for the measure snap. */
function unitsPerPixel(camera, point, height) {
  if (camera.isOrthographicCamera) return (camera.top - camera.bottom) / camera.zoom / Math.max(height, 1);
  return 2 * camera.position.distanceTo(point) * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) / Math.max(height, 1);
}

/** Wire the overlays into a viewer. Returns { dispose }. */
export function attachAnalysisOverlays({ scene, getCamera, renderer, wake = () => {}, meshes = () => [], keeps = () => true, solidOfMesh = () => '' }) {
  let group = null, environment = null, picking = false, down = null;
  const environmentMap = () => {
    if (environment) return environment;
    try {
      const generator = new THREE.PMREMGenerator(renderer);
      environment = generator.fromScene(new RoomEnvironment(), 0.03).texture;
      generator.dispose();
    } catch (error) { console.warn('Reflection map not available', error); }
    return environment;
  };
  const clear = () => { if (group) { scene.remove(group); disposeGroup(group); group = null; } };
  const onOverlay = event => {
    clear();
    const overlay = event.detail;
    if (overlay) {
      group = buildOverlay(overlay, { environment: overlay.shader === 'environment' ? environmentMap() : null, sceneMeshes: meshes() });
      scene.add(group);
    }
    wake();
    globalThis.requestAnimationFrame?.(wake);   // a long run ends while the window is away: the view would be asleep again before it is next drawn
  };
  const raycaster = new THREE.Raycaster(), pointer = new THREE.Vector2();
  const onDown = event => { if (picking && event.button === 0) down = [event.clientX, event.clientY]; };
  const onUp = event => {
    if (!picking || !down || event.button !== 0) return;
    const moved = Math.hypot(event.clientX - down[0], event.clientY - down[1]);
    down = null;
    if (moved > 5) return;   // a drag turned the view: not a pick
    const rect = renderer.domElement.getBoundingClientRect(), camera = getCamera();
    pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const hit = raycaster.intersectObjects(meshes().filter(mesh => mesh.visible && mesh.userData?.isNativeSolid), false).find(row => keeps(row.point));
    if (!hit) return;
    const way = hit.face ? fromScene(hit.face.normal.clone().transformDirection(hit.object.matrixWorld)) : null;
    window.dispatchEvent(new CustomEvent('mt-measure-pick', { detail: { body: hit.object.userData.objectId, solid: solidOfMesh(hit.object), way, point: fromScene(hit.point), snap: 6 * unitsPerPixel(camera, hit.point, rect.height) } }));
  };
  const onPick = event => { picking = Boolean(event.detail?.active); renderer.domElement.style.cursor = picking ? 'crosshair' : ''; };
  window.addEventListener('mt-analysis-overlay', onOverlay);
  window.addEventListener('mt-analysis-pick', onPick);
  renderer.domElement.addEventListener('pointerdown', onDown, true);
  renderer.domElement.addEventListener('pointerup', onUp, true);
  return {
    dispose() {
      window.removeEventListener('mt-analysis-overlay', onOverlay);
      window.removeEventListener('mt-analysis-pick', onPick);
      renderer.domElement.removeEventListener('pointerdown', onDown, true);
      renderer.domElement.removeEventListener('pointerup', onUp, true);
      clear();
      environment?.dispose();
    },
  };
}
