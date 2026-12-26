import { away } from './stillness.js';
import React, { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { FILM, cameraAt, filmCode, filmFade, pieceState, scatterOf } from './homeFilm.js';
import { t } from './i18n/index.js';

// The Start screen's film: the baked triangles of a real model, one group per History step, drawn live. The pieces burst apart as glowing
// wireframes, drift, and come back in build order, each one turning solid as it lands, while the code that makes each step is written on
// both sides. It is drawn by the same three.js the app uses, so it is the model itself, not a recording. The mouse turns it: anywhere on
// the page, moving the pointer swings the camera around the model.
const ACCENT = 0x3fbf9f;

function buildFilm(host, film) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;   // keeps a colour's own hue and depth: the burgundy housing stays burgundy instead of washing out to pink
  renderer.toneMappingExposure = 0.85;
  host.appendChild(renderer.domElement);
  renderer.domElement.className = 'film-canvas';
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 50);
  const key = new THREE.DirectionalLight(0xffffff, 1.2); key.position.set(2, 3, 4); scene.add(key);
  const rim = new THREE.DirectionalLight(ACCENT, 1.8); rim.position.set(-4, 1, -2); scene.add(rim);
  const fill = new THREE.DirectionalLight(0x8fb8ff, 0.9); fill.position.set(3, -2, 3); scene.add(fill);

  // Stand the model up: it lies flat (long side along scene x, thickness along y), so turn x to y, y to z, z to x, then hold it upright.
  const stand = new THREE.Group();
  stand.quaternion.setFromAxisAngle(new THREE.Vector3(1, 1, 1).normalize(), (2 * Math.PI) / 3);
  const turn = new THREE.Group();
  turn.rotation.set(0, Math.PI, Math.PI / 2);
  const upright = new THREE.Group();   // and a half turn about the viewing axis, so the top of the phone (the camera end) is up
  upright.rotation.z = Math.PI;
  turn.add(stand); upright.add(turn); scene.add(upright);

  const box = new THREE.Box3(), groups = [];
  film.steps.forEach(step => {
    const group = new THREE.Group(), materials = [], lines = [], part = new THREE.Box3();
    step.meshes.forEach(mesh => {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(mesh.positions, 3));
      if (mesh.indices?.length) geometry.setIndex(mesh.indices);
      geometry.computeVertexNormals();
      const color = new THREE.Color(mesh.color), average = (color.r + color.g + color.b) / 3, dark = average < 0.08, bright = average > 0.3;
      // Bare metal and bright parts shine; coloured and dark ones keep their own colour (the burgundy housing stays burgundy).
      const material = new THREE.MeshPhysicalMaterial({ color, metalness: dark ? 0.1 : bright ? 0.8 : 0.15, roughness: dark ? 0.12 : bright ? 0.28 : 0.45,
        clearcoat: dark ? 1 : 0.5, clearcoatRoughness: 0.18, envMapIntensity: dark ? 1.2 : bright ? 0.9 : 0.5, side: THREE.DoubleSide,
        emissive: new THREE.Color(ACCENT), emissiveIntensity: 0, transparent: true });
      const object = new THREE.Mesh(geometry, material);
      const wire = new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 24), new THREE.LineBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.3 }));   // the wireframe: the outline of every piece
      group.add(object, wire); materials.push(material); lines.push(wire.material); geometry.computeBoundingBox(); part.union(geometry.boundingBox);
    });
    box.union(part);
    groups.push({ group, materials, lines, part });
  });
  const centre = box.getCenter(new THREE.Vector3()), radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 1e-3);
  groups.forEach(entry => {   // each group turns and moves about its own centre
    const middle = entry.part.isEmpty() ? new THREE.Vector3() : entry.part.getCenter(new THREE.Vector3());
    entry.group.children.forEach(object => object.geometry.translate(-middle.x, -middle.y, -middle.z));
    entry.home = middle.clone().sub(centre);
    entry.group.position.copy(entry.home);
    stand.add(entry.group);
  });

  // A floor under the model, like the grid of the app's own 3D view.
  const floor = new THREE.GridHelper(radius * 7, 28, ACCENT, ACCENT);
  floor.position.y = -radius * 1.05;
  [].concat(floor.material).forEach(material => { material.transparent = true; material.opacity = 0.16; material.depthWrite = false; });
  scene.add(floor);

  const size = () => {
    const width = Math.max(1, host.clientWidth), height = Math.max(1, host.clientHeight);
    renderer.setSize(width, height, false);
    camera.aspect = width / height; camera.updateProjectionMatrix();
  };
  size();
  const watcher = typeof ResizeObserver === 'function' ? new ResizeObserver(size) : null;
  watcher?.observe(host);

  // The mouse swings the camera: the pointer's place on the whole page, smoothed, is added to the film's own orbit.
  const look = { x: 0, y: 0, tx: 0, ty: 0 };
  const onMove = event => { look.tx = (event.clientX / Math.max(1, window.innerWidth) - 0.5) * 2; look.ty = (event.clientY / Math.max(1, window.innerHeight) - 0.5) * 2; };
  window.addEventListener('pointermove', onMove, { passive: true });

  const draw = time => {
    look.x += (look.tx - look.x) * 0.07; look.y += (look.ty - look.y) * 0.07;
    const orbit = cameraAt(time), azimuth = orbit.azimuth + look.x * 1.1, elevation = Math.min(1.2, Math.max(-0.2, orbit.elevation - look.y * 0.4));
    const flat = Math.cos(elevation) * orbit.distance * radius;
    camera.position.set(Math.sin(azimuth) * flat, Math.sin(elevation) * orbit.distance * radius, Math.cos(azimuth) * flat);
    camera.lookAt(0, 0, 0);
    groups.forEach((entry, index) => {
      const state = pieceState(time, index, groups.length), away = scatterOf(index);
      const wobble = Math.sin(time * 0.8 + away.drift[0]) * 0.05 * state.scatter;
      entry.group.position.set(
        entry.home.x + (away.offset[0] + wobble) * radius * state.scatter,
        entry.home.y + (away.offset[1] + Math.sin(time * 0.6 + away.drift[1]) * 0.05) * radius * state.scatter,
        entry.home.z + away.offset[2] * radius * state.scatter);
      entry.group.rotation.set(away.spin[0] * state.scatter, away.spin[1] * state.scatter, away.spin[2] * state.scatter);
      entry.materials.forEach(material => { material.emissiveIntensity = state.glow * 0.9; material.opacity = 0.05 + 0.95 * state.solid; material.depthWrite = state.solid > 0.9; });
      entry.lines.forEach(line => { line.opacity = 0.22 + 0.7 * state.scatter + 0.5 * state.glow; });
    });
    renderer.domElement.style.opacity = String(filmFade(time));
    renderer.render(scene, camera);
  };
  const dispose = () => {
    window.removeEventListener('pointermove', onMove);
    watcher?.disconnect();
    scene.traverse(object => { if (object.geometry) object.geometry.dispose(); if (object.material) [].concat(object.material).forEach(material => material.dispose()); });
    scene.environment?.dispose(); pmrem.dispose(); renderer.dispose();
    renderer.domElement.remove();
  };
  return { draw, dispose };
}

const Panel = ({ side, lines }) => <div className={`film-code film-code-${side}`} aria-hidden="true">
  {lines.slice(-9).map((line, index, shown) => <div key={line.number} className="film-line" style={{ opacity: 0.35 + 0.65 * (index + 1) / shown.length }}>
    <i>{line.number}</i><code>{line.text}{index === shown.length - 1 && line.typing && <b className="film-cursor" />}</code></div>)}
</div>;

export default function HeroFilm({ film, time, paused, onToggle }) {
  const host = useRef(null), clock = useRef({ time, visible: true });
  clock.current.time = time;
  useEffect(() => {
    if (!host.current || !film) return undefined;
    let built = null, frame = 0;
    try { built = buildFilm(host.current, film); } catch (error) { console.warn('The film could not start', error); }
    const watcher = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([row]) => { clock.current.visible = row.isIntersecting; }) : null;
    watcher?.observe(host.current);
    const loop = () => {   // drawn every frame, paused or not, so the mouse can turn the model while the film holds still
      if (built && clock.current.visible && !document.hidden && !away()) built.draw(clock.current.time);
      frame = window.requestAnimationFrame(loop);
    };
    frame = window.requestAnimationFrame(loop);
    return () => { window.cancelAnimationFrame(frame); watcher?.disconnect(); built?.dispose(); };
  }, [film]);
  const code = useMemo(() => (film ? filmCode(film, time) : { active: -1, left: [], right: [] }), [film, time]);
  const steps = film?.steps || [];
  const active = time > FILM.assembleTo ? steps.length - 1 : code.active;
  const intro = time < 3;
  const titleOpacity = time < 2.8 ? Math.min(1, (time - 0.1) / 0.8) * (1 - Math.max(0, (time - 2.0) / 0.8)) : time > FILM.assembleTo + 1.2 ? Math.min(1, (time - FILM.assembleTo - 1.2) / 0.8) * Math.max(0, 1 - (time - 18.5) / 0.9) : 0;
  return <div className="hero-film" data-time={time.toFixed(1)} data-paused={paused ? 'yes' : 'no'} onClick={onToggle} title={paused ? t('Click to play') : t('Click to pause. Move the mouse to turn the model.')} role="img"
    aria-label={`A film: ${film?.title || 'a model'} falls apart and is put back together piece by piece, with its MT code written on both sides.`}>
    <div className="film-glow" />
    <div className="film-scene" ref={host} />
    <Panel side="left" lines={code.left} />
    <Panel side="right" lines={code.right} />
    <div className="film-title" style={{ opacity: titleOpacity }}>
      <b>{intro ? film?.title : t('Every line, a part.')}</b><small>{intro ? t('Designed in LOOM') : t('Written as text. Built as a solid.')}</small>
    </div>
    <span className="film-label">{active >= 0 && time < FILM.end - 0.8 ? steps[active]?.label : ''}</span>
  </div>;
}
