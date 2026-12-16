// The web page with models to turn: no server, no kernel. The shapes were baked from the real models (ui/tools/bake_model_page.py).
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { matrixOf, pointsOf, sourceLines, stopFor, valueText } from './pageModel.js';

const files = import.meta.glob('./data/*.json', { query: '?url', import: 'default', eager: true });
const link = import.meta.env.VITE_REPOSITORY;
const $ = id => document.getElementById(id), canvas = $('canvas');
if (link) { $('get').href = link; $('get').hidden = false; }

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.toneMapping = THREE.NeutralToneMapping;
const scene = new THREE.Scene();
scene.background = new THREE.Color('#262b36');
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.7;
const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(2, -3, 5); scene.add(sun);
const camera = new THREE.PerspectiveCamera(32, 1, 0.001, 100);
camera.up.set(0, 0, 1);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = !matchMedia('(prefers-reduced-motion: reduce)').matches;
let group = null, floor = null, model = null, asked = 0;   // what is on the screen, and which click was the last one
const held = new Map();

const draw = () => { controls.update(); renderer.render(scene, camera); };
controls.addEventListener('change', () => renderer.render(scene, camera));
renderer.setAnimationLoop(() => { if (controls.enableDamping) controls.update(); });

function fit() {
  const { clientWidth: w, clientHeight: h } = canvas.parentElement;
  renderer.setSize(w, h, false); camera.aspect = w / Math.max(h, 1); camera.updateProjectionMatrix(); draw();
}
new ResizeObserver(fit).observe(canvas.parentElement);

function geometryOf(shape) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(pointsOf(shape), 3));
  const raw = Uint8Array.from(atob(shape.i), c => c.charCodeAt(0));
  geometry.setIndex(new THREE.BufferAttribute(shape.n < 65536 ? new Uint16Array(raw.buffer) : new Uint32Array(raw.buffer), 1));
  geometry.computeVertexNormals();     // the points are per face, so faces stay crisp where they meet
  const edges = new THREE.EdgesGeometry(mergeVertices(new THREE.BufferGeometry().setAttribute('position', geometry.attributes.position).setIndex(geometry.index), 1e-6), 35);
  return { geometry, edges };
}
const line = new THREE.LineBasicMaterial({ color: '#10141b', transparent: true, opacity: 0.55 });

function show(stop) {
  const old = group, places = new Map();
  for (const [shape, colour, ...m] of model.data.states[stop]) {
    const key = `${shape} ${colour}`;
    if (!places.has(key)) places.set(key, { shape, colour, list: [] });
    places.get(key).list.push(matrixOf(m));
  }
  group = new THREE.Group();
  for (const { shape, colour, list } of places.values()) {
    const made = model.shapes[shape] ||= geometryOf(model.data.shapes[shape]);
    const mesh = new THREE.InstancedMesh(made.geometry, model.materials[colour], list.length);
    const own = made.edges.attributes.position, all = new Float32Array(own.array.length * list.length), point = new THREE.Vector3();
    list.forEach((numbers, i) => {
      const matrix = new THREE.Matrix4().set(...numbers);
      mesh.setMatrixAt(i, matrix);
      for (let k = 0; k < own.count; k++) point.fromBufferAttribute(own, k).applyMatrix4(matrix).toArray(all, i * own.array.length + k * 3);
    });
    const edges = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(all, 3)), line);   // one draw for all copies: a turbine has over a thousand
    group.add(mesh, edges);
  }
  scene.add(group);
  if (old) { scene.remove(old); old.traverse(o => { if (o.isInstancedMesh) o.dispose(); else if (o.isLineSegments) o.geometry.dispose(); }); }
  const values = model.data.stops[stop];
  $('value').textContent = valueText(values);
  $('slider').setAttribute('aria-valuetext', valueText(values));
  const { lines } = sourceLines(model.data.source, values), box = $('source');
  if (box.childElementCount !== lines.length) box.replaceChildren(...lines.map(() => document.createElement('span')));
  lines.forEach((row, i) => {
    const span = box.children[i];
    span.className = row.hot ? 'hot' : /^\s*\/\//.test(row.text) ? 'note' : '';
    if (!row.hot) { span.textContent = row.text || ' '; return; }
    const value = document.createElement('b'); value.textContent = row.value;
    span.replaceChildren(row.before, value, row.after);
  });
}

function frame() {
  const { clientWidth, clientHeight } = canvas.parentElement, aspect = clientWidth / Math.max(clientHeight, 1);
  const box = new THREE.Box3().setFromObject(group), size = box.getSize(new THREE.Vector3()).length(), middle = box.getCenter(new THREE.Vector3());
  camera.near = size / 100; camera.far = size * 20; camera.position.copy(middle).add(new THREE.Vector3(0.75, -1.15, 0.6).normalize().multiplyScalar(size * 1.75 * Math.max(1, 1.15 / aspect)));   // a narrow screen stands further back
  controls.target.copy(middle); controls.minDistance = size * 0.2; controls.maxDistance = size * 6;
  if (floor) { scene.remove(floor); floor.geometry.dispose(); }
  floor = new THREE.GridHelper(size * 2.4, 24, '#485062', '#363d4a'); floor.rotation.x = Math.PI / 2; floor.position.set(middle.x, middle.y, box.min.z - size * 0.002); scene.add(floor);
  fit();
}

async function open(name) {
  const turn = ++asked;
  for (const button of $('models').children) button.setAttribute('aria-pressed', String(button.dataset.name === name));
  $('state').textContent = 'Loading the model...';
  try {
    if (!held.has(name)) {
      const reply = await fetch(files[`./data/${name}.json`]);
      if (!reply.ok) throw new Error(String(reply.status));
      const data = await reply.json();
      held.set(name, { data, shapes: [], materials: data.colours.map(colour => new THREE.MeshStandardMaterial({ color: colour, roughness: 0.5, metalness: 0.25, side: THREE.DoubleSide })) });
    }
  } catch { if (turn === asked) $('state').textContent = 'This model could not be loaded. Check your connection and pick it again.'; return; }
  if (turn !== asked) return;
  model = held.get(name);
  const { data } = model;
  $('slider-name').textContent = data.slider; $('file').textContent = data.path.split('/').pop(); $('line').textContent = data.line;
  $('slider').max = data.stops.length - 1; $('slider').value = stopFor(data);
  $('source').replaceChildren();
  show(stopFor(data)); frame();
  const hot = $('source').querySelector('.hot');
  $('source').scrollTop = Math.max(0, hot.offsetTop - $('source').clientHeight / 3);
  $('state').textContent = '';
  history.replaceState(null, '', `#${name}`);
}
$('slider').addEventListener('input', event => { if (model) { show(Number(event.target.value)); draw(); } });

const rows = await fetch(files['./data/index.json']).then(reply => reply.json());
$('models').append(...rows.map(row => Object.assign(document.createElement('button'), { type: 'button', textContent: row.title, onclick: () => open(row.name) })));
[...$('models').children].forEach((button, i) => { button.dataset.name = rows[i].name; });
open(rows.find(row => `#${row.name}` === location.hash)?.name || rows[0].name);
