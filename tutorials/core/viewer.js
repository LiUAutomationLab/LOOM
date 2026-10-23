// %% Convert evaluated points and edges into display segments
import * as THREE from 'three';
import { OrbitControls } from '/vendor/OrbitControls.js';

function toThreePoint([x, y, z]) {
  return new THREE.Vector3(x, z, -y);
}

function displayData(wireframe) {
  const points = new Map(wireframe.points.map(point => [point.id, point]));
  const segments = wireframe.edges.map(edge => ({ ...edge,
    from: points.get(edge.source).coordinates, to: points.get(edge.target).coordinates }));
  // The basic course produces lines; this also accepts future sampled curves.
  (wireframe.curves || []).forEach(curve => {
    curve.points.slice(1).forEach((to, index) => segments.push({ id: curve.id,
      source: curve.source, target: curve.target, from: curve.points[index], to }));
  });
  return { points, segments };
}

// %% Build the scene, shared buffers, and camera
function createScene(host, wireframe, previousView = null) {
  const { points, segments } = displayData(wireframe);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  host.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf7f9f9);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 10000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  const box = new THREE.Box3();
  points.forEach(point => box.expandByPoint(toThreePoint(point.coordinates)));
  segments.forEach(segment => {
    box.expandByPoint(toThreePoint(segment.from)); box.expandByPoint(toThreePoint(segment.to));
  });
  if (box.isEmpty()) box.expandByPoint(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
  const radius = Math.max(size.x, size.y, size.z, 1);
  const grid = new THREE.GridHelper(Math.max(radius * 1.8, 4), 12, 0xcbd3d6, 0xe2e7e8);
  grid.position.set(center.x, Math.min(0, box.min.y), center.z);
  scene.add(grid);
  const axes = new THREE.AxesHelper(Math.max(radius * 0.35, 0.75));
  axes.position.copy(center); scene.add(axes);

  const linePositions = segments.flatMap(segment => [
    ...toThreePoint(segment.from).toArray(), ...toThreePoint(segment.to).toArray()]);
  const lineGeometry = new THREE.BufferGeometry();
  lineGeometry.setAttribute('position', new THREE.Float32BufferAttribute(linePositions, 3));
  const lines = new THREE.LineSegments(lineGeometry, new THREE.LineBasicMaterial({ color: 0x18765c }));
  scene.add(lines);
  const pointGeometry = new THREE.SphereGeometry(Math.max(radius * 0.008, 0.025), 10, 8);
  const pointMaterial = new THREE.MeshBasicMaterial({ color: 0x18765c });
  const markers = new Map();
  points.forEach(point => {
    const marker = new THREE.Mesh(pointGeometry, pointMaterial);
    marker.position.copy(toThreePoint(point.coordinates)); marker.userData.objectId = point.id;
    markers.set(point.id, marker); scene.add(marker);
  });
  controls.target.copy(previousView?.target || center);
  if (previousView) camera.position.copy(previousView.position);
  else camera.position.set(center.x + radius*1.4, center.y + radius*0.9, center.z + radius*1.65);
  camera.near = Math.max(radius/1000, 0.01); camera.far = Math.max(radius*20, 100);
  camera.updateProjectionMatrix(); controls.update();
  function resize() {
    const width = Math.max(host.clientWidth, 1), height = Math.max(host.clientHeight, 1);
    renderer.setSize(width, height, false); camera.aspect = width/height; camera.updateProjectionMatrix();
  }
  const observer = new ResizeObserver(resize); observer.observe(host); resize();
  return { renderer, scene, camera, controls, observer, points, segments, markers, lines, pointMaterial };
}

// %% Convert pointer pixels back into model IDs
function attachPicking(state, report) {
  const { renderer, camera, controls, markers, lines, segments, scene, pointMaterial } = state;
  const canvas = renderer.domElement, raycaster = new THREE.Raycaster(), pointer = new THREE.Vector2();
  const selectedMaterial = new THREE.MeshBasicMaterial({ color: 0x2878aa });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(Math.max(6, segments.length*6)), 3));
  geometry.setDrawRange(0, 0);
  const overlay = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({ color: 0x2878aa, depthTest: false }));
  overlay.renderOrder = 2; overlay.frustumCulled = false; scene.add(overlay);
  let selected = [], start = null;
  function pick(event) {
    const rect = canvas.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) return null;
    pointer.set((event.clientX-rect.left)/rect.width*2-1, -(event.clientY-rect.top)/rect.height*2+1);
    raycaster.params.Line.threshold = camera.position.distanceTo(controls.target)*Math.tan(THREE.MathUtils.degToRad(camera.fov/2))*16/rect.height;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects([...markers.values(), lines], false);
    const marker = hits.find(hit => hit.object.userData.objectId);
    if (marker) return marker.object.userData.objectId;
    const hit = hits.find(hit => hit.object === lines);
    return hit ? segments[Math.floor(hit.index/2)]?.id : null;
  }
  function select(id, additive = false) {
    if (!additive) selected = id ? [id] : [];
    else if (id) selected = selected.includes(id) ? selected.filter(item => item !== id) : [...selected, id];
    const ids = new Set(selected), highlighted = segments.filter(segment => ids.has(segment.id));
    highlighted.forEach(segment => { ids.add(segment.source); ids.add(segment.target); });
    markers.forEach((marker, key) => { marker.material = ids.has(key) ? selectedMaterial : pointMaterial; });
    geometry.setDrawRange(0, highlighted.length*2);
    highlighted.forEach((segment, index) => [segment.from, segment.to].forEach((point, vertex) => {
      const p = toThreePoint(point); geometry.attributes.position.setXYZ(index*2+vertex, p.x, p.y, p.z);
    }));
    geometry.attributes.position.needsUpdate = true;
    report(selected);
  }
  const down = event => { if (event.button === 0) start = [event.clientX, event.clientY]; };
  const up = event => {
    if (event.button === 0 && start && Math.hypot(event.clientX-start[0], event.clientY-start[1]) < 5)
      select(pick(event), event.ctrlKey || event.metaKey);
    start = null;
  };
  canvas.addEventListener('pointerdown', down); canvas.addEventListener('pointerup', up);
  return { pick, select, materials: [selectedMaterial, pointMaterial],
    dispose() { canvas.removeEventListener('pointerdown', down); canvas.removeEventListener('pointerup', up); } };
}

// %% Animate continuously, and dispose everything when rebuilding
function mountViewer(host, wireframe, report, previousView = null) {
  const state = createScene(host, wireframe, previousView), picking = attachPicking(state, report);
  let frame = 0, disposed = false;
  function animate() {
    if (disposed) return;
    state.controls.update(); state.renderer.render(state.scene, state.camera);
    frame = requestAnimationFrame(animate);
  }
  animate();
  function dispose() {
    if (disposed) return;
    disposed = true;
    const view = { position: state.camera.position.clone(), target: state.controls.target.clone() };
    cancelAnimationFrame(frame); window.removeEventListener('pagehide', dispose);
    state.observer.disconnect(); picking.dispose(); state.controls.dispose();
    const resources = new Set(picking.materials);
    state.scene.traverse(object => {
      if (object.geometry) resources.add(object.geometry);
      (Array.isArray(object.material) ? object.material : [object.material]).filter(Boolean)
        .forEach(material => resources.add(material));
    });
    resources.forEach(resource => resource.dispose());
    state.renderer.dispose(); state.renderer.forceContextLoss(); host.replaceChildren();
    return view;
  }
  window.addEventListener('pagehide', dispose);
  return { ...state, picking, dispose, get disposed() { return disposed; } };
}

// %% Load evaluated JSON; switching variants preserves the camera
const status = document.querySelector('#status'), menu = document.querySelector('#models');
try {
  const response = await fetch('./models.json');
  if (!response.ok) throw new Error(`Model request failed: ${response.status}`);
  const models = await response.json();
  models.forEach((model, index) => menu.add(new Option(model.title, String(index))));
  let viewer = null;
  function show(index) {
    const previousView = viewer?.dispose();
    viewer = mountViewer(document.querySelector('#scene'), models[index].wireframe, ids => {
      document.querySelector('#selection').textContent = ids.join(', ') || 'No selection';
    }, previousView);
    document.querySelector('#selection').textContent = 'No selection';
    window.tutorialViewer = viewer;
    status.textContent = `${viewer.points.size} points · ${viewer.segments.length} display segments`;
  }
  show(0); menu.onchange = () => show(Number(menu.value));
  document.querySelector('#stop').onclick = () => { viewer.dispose(); status.textContent = 'Viewer stopped'; };
  document.body.dataset.ready = 'true';
} catch (error) {
  status.textContent = `Viewer error: ${error.message}`;
  document.body.dataset.error = error.message;
}
