import { away } from './stillness.js';
import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { PACK, boxState, libraryLift, openPose, packCamera, packCode, packFade, poseBetween, toolDrop } from './packFilm.js';

// The ToolBox film on the Start screen (packFilm.js has the timeline): the box appears, its tools drop into their compartments as their
// module lines are written, each shows the library file it comes from, and the box closes and opens again on two numbers. The triangles
// are the open box; every other pose is one rigid move per part, baked from the model by ui/tools/bake_pack_film.py.
const ACCENT = 0x3fbf9f;

const bytes = text => Uint8Array.from(atob(text), char => char.charCodeAt(0));
const int16 = text => { const raw = bytes(text); return new Int16Array(raw.buffer, raw.byteOffset, raw.byteLength / 2); };
const uint16 = text => { const raw = bytes(text); return new Uint16Array(raw.buffer, raw.byteOffset, raw.byteLength / 2); };

function buildFilm(host, film) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 0.9;
  host.appendChild(renderer.domElement);
  renderer.domElement.className = 'film-canvas';
  const scene = new THREE.Scene(), pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 50);
  const key = new THREE.DirectionalLight(0xffffff, 1.3); key.position.set(2, 4, 3); scene.add(key);
  const rim = new THREE.DirectionalLight(ACCENT, 1.4); rim.position.set(-4, 1, -2); scene.add(rim);
  const fill = new THREE.DirectionalLight(0x8fb8ff, 0.8); fill.position.set(3, -1, 3); scene.add(fill);

  const model = new THREE.Group();          // the model is z up: turn it so z is the scene's up
  model.rotation.x = -Math.PI / 2;
  scene.add(model);

  // Each pose's move for each part, as a quaternion and a translation, so two poses can be blended smoothly.
  const poses = film.poses.transforms.map(row => row.map(numbers => {
    const m = new THREE.Matrix4().set(numbers[0], numbers[1], numbers[2], numbers[9], numbers[3], numbers[4], numbers[5], numbers[10], numbers[6], numbers[7], numbers[8], numbers[11], 0, 0, 0, 1);
    const q = new THREE.Quaternion(), t = new THREE.Vector3(), s = new THREE.Vector3();
    m.decompose(t, q, s);
    return { q, t };
  }));

  const box = new THREE.Box3(), parts = film.meshes.map(mesh => {
    const geometry = new THREE.BufferGeometry(), raw = int16(mesh.positions), positions = new Float32Array(raw.length);
    for (let i = 0; i < raw.length; i++) positions[i] = raw[i] / 1000;
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geometry.setIndex(new THREE.BufferAttribute(uint16(mesh.indices), 1));
    geometry.computeVertexNormals(); geometry.computeBoundingBox();
    box.union(geometry.boundingBox);
    const color = new THREE.Color(mesh.color), average = (color.r + color.g + color.b) / 3, bright = average > 0.45, dark = average < 0.08;
    const material = new THREE.MeshPhysicalMaterial({ color, metalness: bright ? 0.75 : dark ? 0.1 : 0.2, roughness: bright ? 0.3 : 0.5, clearcoat: 0.4, clearcoatRoughness: 0.25,
      envMapIntensity: bright ? 0.9 : 0.5, side: THREE.DoubleSide, emissive: new THREE.Color(ACCENT), emissiveIntensity: 0, transparent: true });
    const object = new THREE.Mesh(geometry, material);
    const wire = new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 28), new THREE.LineBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.25 }));
    const holder = new THREE.Group();
    holder.matrixAutoUpdate = false;
    holder.add(object, wire); model.add(holder);
    return { holder, material, line: wire.material, centre: geometry.boundingBox.getCenter(new THREE.Vector3()) };
  });
  const centre = box.getCenter(new THREE.Vector3()), radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 1e-3);
  model.position.set(-centre.x, -centre.z, centre.y);   // the box's middle at the origin (after the turn: z up becomes y up)

  // The tools and their labels: a chip per tool, placed on the screen where the tool is.
  const tools = (film.tools || []).map(tool => {
    const middle = new THREE.Vector3();
    tool.meshes.forEach(index => middle.add(parts[index].centre));
    middle.divideScalar(Math.max(1, tool.meshes.length));
    const label = document.createElement('span');
    label.className = 'pack-file'; label.textContent = tool.file;
    host.appendChild(label);
    return { ...tool, middle, label };
  });

  const floor = new THREE.GridHelper(radius * 6, 24, ACCENT, ACCENT);
  floor.position.y = -(centre.z - box.min.z) - radius * 0.02;
  [].concat(floor.material).forEach(material => { material.transparent = true; material.opacity = 0.14; material.depthWrite = false; });
  scene.add(floor);

  const size = () => {
    const width = Math.max(1, host.clientWidth), height = Math.max(1, host.clientHeight);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.setViewOffset(width, height, -width * 0.16, 0, width, height);   // the model sits right of centre, clear of the code column on the left
    camera.updateProjectionMatrix();
  };
  size();
  const watcher = typeof ResizeObserver === 'function' ? new ResizeObserver(size) : null;
  watcher?.observe(host);
  const look = { x: 0, y: 0, tx: 0, ty: 0 };
  const onMove = event => { look.tx = (event.clientX / Math.max(1, window.innerWidth) - 0.5) * 2; look.ty = (event.clientY / Math.max(1, window.innerHeight) - 0.5) * 2; };
  window.addEventListener('pointermove', onMove, { passive: true });

  const boxSet = new Set(film.box?.meshes || []), owner = new Map();
  tools.forEach((tool, index) => tool.meshes.forEach(mesh => owner.set(mesh, index)));
  const q = new THREE.Quaternion(), t = new THREE.Vector3(), lift = new THREE.Matrix4(), place = new THREE.Matrix4(), point = new THREE.Vector3();
  const draw = time => {
    look.x += (look.tx - look.x) * 0.07; look.y += (look.ty - look.y) * 0.07;
    const orbit = packCamera(time), azimuth = orbit.azimuth + look.x * 0.9, elevation = Math.min(1.2, Math.max(0.05, orbit.elevation - look.y * 0.35));
    const flat = Math.cos(elevation) * orbit.distance * radius;
    camera.position.set(Math.sin(azimuth) * flat, Math.sin(elevation) * orbit.distance * radius, Math.cos(azimuth) * flat);
    camera.lookAt(0, 0, 0); camera.updateMatrixWorld();
    const between = poseBetween(film.poses.s, openPose(time)), boxNow = boxState(time);
    parts.forEach((part, index) => {
      const a = poses[between.from][index], b = poses[between.to][index];
      q.slerpQuaternions(a.q, b.q, between.t); t.lerpVectors(a.t, b.t, between.t);
      let up = 0, solid = 1, glow = 0, visible = true;
      if (boxSet.has(index)) { up = boxNow.rise * 0.08 * radius; solid = boxNow.solid; glow = boxNow.glow; }
      else if (owner.has(index)) {
        const tool = owner.get(index), drop = toolDrop(time, tool, tools.length), raised = libraryLift(time, tool, tools.length);
        visible = drop.shown; up = drop.height * 0.6 * radius + raised.lift * (0.05 + 0.006 * tool) * radius; solid = drop.solid; glow = drop.glow + raised.lift * 0.25;
      }
      part.holder.visible = visible;
      place.compose(t, q, new THREE.Vector3(1, 1, 1));
      lift.makeTranslation(0, 0, up);
      part.holder.matrix.multiplyMatrices(lift, place);
      part.material.opacity = 0.06 + 0.94 * solid; part.material.depthWrite = solid > 0.9; part.material.emissiveIntensity = glow * 0.8;
      part.line.opacity = 0.12 + 0.6 * (1 - solid) + 0.4 * glow;
    });
    model.updateMatrixWorld(true);
    const width = host.clientWidth, height = host.clientHeight;
    tools.forEach((tool, index) => {   // the file chips follow their tools on the screen
      const shown = libraryLift(time, index, tools.length);
      if (shown.label <= 0.01) { tool.label.style.opacity = '0'; return; }
      const holder = parts[tool.meshes[0]].holder;
      point.copy(tool.middle).applyMatrix4(holder.matrix).applyMatrix4(model.matrixWorld).project(camera);
      tool.label.style.opacity = String(shown.label);
      tool.label.style.transform = `translate(${((point.x + 1) / 2) * width}px, ${((1 - point.y) / 2) * height}px) translate(-50%, -140%)`;
    });
    renderer.domElement.style.opacity = String(packFade(time));
    renderer.render(scene, camera);
  };
  const dispose = () => {
    window.removeEventListener('pointermove', onMove);
    watcher?.disconnect();
    tools.forEach(tool => tool.label.remove());
    scene.traverse(object => { if (object.geometry) object.geometry.dispose(); if (object.material) [].concat(object.material).forEach(material => material.dispose()); });
    scene.environment?.dispose(); pmrem.dispose(); renderer.dispose();
    renderer.domElement.remove();
  };
  return { draw, dispose };
}

export default function PackFilm({ film, time, paused, onToggle }) {
  const host = useRef(null), clock = useRef({ time, visible: true });
  clock.current.time = time;
  useEffect(() => {
    if (!host.current || !film) return undefined;
    let built = null, frame = 0;
    try { built = buildFilm(host.current, film); } catch (error) { console.warn('The film could not start', error); }
    const watcher = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([row]) => { clock.current.visible = row.isIntersecting; }) : null;
    watcher?.observe(host.current);
    const loop = () => {
      if (built && clock.current.visible && !document.hidden && !away()) built.draw(clock.current.time);
      frame = window.requestAnimationFrame(loop);
    };
    frame = window.requestAnimationFrame(loop);
    return () => { window.cancelAnimationFrame(frame); watcher?.disconnect(); built?.dispose(); };
  }, [film]);
  const code = useMemo(() => (film ? packCode(film, time) : { lines: [], caption: '' }), [film, time]);
  const titleOpacity = time < 2.6 ? Math.min(1, (time - 0.1) / 0.6) * (1 - Math.max(0, (time - 1.9) / 0.7)) : 0;
  return <div className="hero-film pack-film" data-time={time.toFixed(1)} data-paused={paused ? 'yes' : 'no'} onClick={onToggle} title={paused ? 'Click to play' : 'Click to pause. Move the mouse to turn the model.'} role="img"
    aria-label={`A film: ${film?.title || 'a tool box'} is packed tool by tool, each tool shows the library file it comes from, and the box closes and opens on two numbers.`}>
    <div className="film-glow" />
    <div className="film-scene" ref={host} />
    <div className="pack-code" aria-hidden="true">
      {code.lines.slice(-8).map((line, index) => <div key={index} className={`pack-line${line.hot ? ' hot' : ''}`}><code>{line.text}{line.typing && <b className="film-cursor" />}</code></div>)}
    </div>
    <div className="film-title" style={{ opacity: titleOpacity }}><b>{film?.title}</b><small>Designed in LOOM</small></div>
    {time > PACK.boxFrom + 0.4 && time < PACK.end - 0.6 && <div className="pack-caption">
      {code.section && <span className="pack-section">{code.section}</span>}<span>{code.caption}</span>{code.file && <span className="pack-from">{code.file}</span>}
    </div>}
  </div>;
}
