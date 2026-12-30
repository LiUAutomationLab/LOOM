// The Robotics workspace in the 3D view: what stands around the robot, its targets and tool frames, paths, reach clouds, floor maps and sensor
// rays. The server works everything out (mtstudio/robotics); this module only draws it, over the model, and never changes the model.
//
// Event (window), in model metres and model axes (the scene's axes are (x, z, -y) of the model's):
//   mt-robotics-overlay  detail: { <layer>: value | null, ... } | null     draw or replace those layers; null as a value clears one, a null detail clears all
//     shapes   [{ kind: 'box' | 'sphere' | 'cylinder', size, at, rpy (deg), name, held }]            things of the scene
//     frames   [{ at, rotation (3x3 rows) | approach ([x, y, z]), label, tone }]                       tool frames, targets, sensors
//     lines    [{ points: [[x, y, z]...], tone, dashed }]                                              paths and rays
//     cloud    { points: [[x, y, z, value]...], low, high }                                            a reach cloud, coloured by value
//     cells    { rows: [[x, y, good, value]...], step, z }                                             a plane of squares: reached or not
//     map      { origin: [x, y], cell, cells: ['0101...'], z }                                         a floor map: taken cells
//     ring     { centre: [x, y, z], radius }                                                           a keep-clear circle
//     floor    number                                                                                  the floor as a faint square
import * as THREE from 'three';

export const toScene = ([x, y, z]) => [x, z, -y];
export const TONES = { path: 0xe8710a, good: 0x2e9e5b, bad: 0xd0352f, target: 0x3d86dc, sensor: 0x7c3aed, ray: 0xd97706, thing: 0x6b7a88, held: 0xe8710a, route: 0x14876a, plain: 0x8a9199 };
const tone = name => TONES[name] ?? TONES.plain;

/** Roll, pitch, yaw in degrees (about the fixed x, y, z axes, in that order) as a rotation matrix: rows of numbers. */
export function rpyMatrix(rpy = [0, 0, 0]) {
  const [r, p, y] = rpy.map(v => (Number(v) || 0) * Math.PI / 180);
  const cr = Math.cos(r), sr = Math.sin(r), cp = Math.cos(p), sp = Math.sin(p), cy = Math.cos(y), sy = Math.sin(y);
  return [[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr], [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr], [-sp, cp * sr, cp * cr]];
}

/** A model rotation (rows) and position as a three.js matrix in scene axes. */
export function sceneMatrix(rotation, at) {
  const m = rotation, [x, y, z] = at;      // scene = C * model with C = [[1,0,0],[0,0,1],[0,-1,0]]; a model turn R shows as C R C^T
  return new THREE.Matrix4().set(
    m[0][0], m[0][2], -m[0][1], x,
    m[2][0], m[2][2], -m[2][1], z,
    -m[1][0], -m[1][2], m[1][1], -y,
    0, 0, 0, 1);
}

/** A unit quaternion [w, x, y, z] as rotation rows. */
export function quatMatrix([w, x, y, z]) {
  return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]];
}

/** A colour between red (0) and green (1) for a share. */
export function shareColour(share) {
  const k = Math.max(0, Math.min(1, share));
  return new THREE.Color().setHSL(0.02 + 0.33 * k, 0.72, 0.48);
}

/** The cells of a floor map as squares to fill: [[column, row]...] of the taken ones. */
export function takenCells(cells) {
  const out = [];
  (cells || []).forEach((row, r) => { for (let c = 0; c < row.length; c += 1) if (row[c] === '1') out.push([c, r]); });
  return out;
}

function label(text, colour) {
  const canvas = document.createElement('canvas'), ctx = canvas.getContext('2d'), font = '600 28px "IBM Plex Sans", system-ui, sans-serif';
  ctx.font = font;
  canvas.width = Math.ceil(ctx.measureText(text).width) + 20; canvas.height = 40;
  ctx.font = font; ctx.fillStyle = 'rgba(20, 24, 30, 0.72)'; ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = '#fff'; ctx.textBaseline = 'middle'; ctx.fillText(text, 10, 21);
  ctx.fillStyle = `#${colour.toString(16).padStart(6, '0')}`; ctx.fillRect(0, 0, 4, canvas.height);
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(canvas), depthTest: false, transparent: true, sizeAttenuation: false }));
  sprite.scale.set(canvas.width / canvas.height * 0.02, 0.02, 1); sprite.center.set(-0.08, 0.5); sprite.renderOrder = 45; sprite.raycast = () => {};
  return sprite;
}

export function attachRoboticsViewport({ scene, wake = () => {}, meshes }) {
  const group = new THREE.Group();
  group.name = 'robotics-overlay';
  scene.add(group);
  const layers = {};
  const disposeObject = object => object.traverse(child => { child.geometry?.dispose(); child.material?.map?.dispose(); child.material?.dispose(); });
  const quiet = object => { object.raycast = () => {}; return object; };
  const onTop = object => { object.renderOrder = 40; object.material.depthTest = false; object.material.transparent = true; return quiet(object); };
  const reach = () => {      // a length to size markers by: the model's diagonal, or what is drawn when there is no model
    const box = new THREE.Box3();
    for (const mesh of meshes().values()) if (mesh.visible) box.expandByObject(mesh);
    return box.isEmpty() ? 1 : Math.max(0.2, box.getSize(new THREE.Vector3()).length());
  };
  const line = (points, colour, dashed, r) => {
    const geometry = new THREE.BufferGeometry().setFromPoints(points.map(p => new THREE.Vector3(...toScene(p))));
    const made = new THREE.Line(geometry, dashed ? new THREE.LineDashedMaterial({ color: colour, dashSize: r * 2, gapSize: r * 1.4 }) : new THREE.LineBasicMaterial({ color: colour }));
    if (dashed) made.computeLineDistances();
    return onTop(made);
  };
  const build = (key, value) => {
    const layer = new THREE.Group(), r = reach() * 0.008;
    if (key === 'shapes') for (const thing of value) {
      const [a, b, c] = thing.size || [0.1, 0.1, 0.1];
      const geometry = thing.kind === 'sphere' ? new THREE.SphereGeometry(a / 2, 24, 16) : thing.kind === 'cylinder' ? new THREE.CylinderGeometry(a / 2, a / 2, b, 28) : new THREE.BoxGeometry(a, b, c);
      if (thing.kind === 'cylinder') geometry.rotateX(Math.PI / 2);      // three.js draws a cylinder along its y: a model cylinder stands along z
      const colour = tone(thing.held ? 'held' : 'thing');
      const mesh = quiet(new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: colour, transparent: true, opacity: 0.42, roughness: 0.8, depthWrite: false })));
      const edges = quiet(new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 30), new THREE.LineBasicMaterial({ color: colour })));
      const holder = new THREE.Group();
      holder.add(mesh, edges);
      holder.matrixAutoUpdate = false;
      holder.matrix.copy(sceneMatrix(thing.rotation || rpyMatrix(thing.rpy), thing.at || [0, 0, 0])).multiply(new THREE.Matrix4().makeRotationX(-Math.PI / 2));      // the shape's own axes are the model's
      layer.add(holder);
      if (thing.name) { const text = label(thing.name, colour); text.position.fromArray(toScene(thing.at || [0, 0, 0])); layer.add(text); }
    }
    if (key === 'frames') for (const frame of value) {
      const colour = tone(frame.tone || 'target'), s = r * (frame.size || 6), at = new THREE.Vector3(...toScene(frame.at));
      const ball = onTop(new THREE.Mesh(new THREE.SphereGeometry(r * 0.55, 14, 10), new THREE.MeshBasicMaterial({ color: colour })));
      ball.position.copy(at); layer.add(ball);
      if (frame.rotation) {
        const axes = [[0xe5484d, 0], [0x30a46c, 1], [0x3d86dc, 2]].map(([colourOf, n]) => line([frame.at, frame.at.map((v, i) => v + frame.rotation[i][n] * s)], colourOf, false, r));
        layer.add(...axes);
      } else if (frame.approach) {
        const from = frame.at.map((v, i) => v - frame.approach[i] * s * 1.6);      // the arrow ends at the point, coming the way the tool comes
        layer.add(line([from, frame.at], colour, false, r));
      }
      if (frame.label) { const text = label(frame.label, colour); text.position.copy(at); layer.add(text); }
    }
    if (key === 'lines') for (const row of value) if (row.points?.length > 1) layer.add(line(row.points, tone(row.tone || 'path'), row.dashed, r));
    if (key === 'cloud' && value.points?.length) {
      const positions = new Float32Array(value.points.length * 3), colours = new Float32Array(value.points.length * 3);
      const low = value.low ?? 0, high = value.high ?? 1;
      value.points.forEach((p, i) => {
        positions.set(toScene(p), i * 3);
        const c = shareColour(((p[3] ?? high) - low) / ((high - low) || 1));
        colours.set([c.r, c.g, c.b], i * 3);
      });
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3)); geometry.setAttribute('color', new THREE.BufferAttribute(colours, 3));
      layer.add(quiet(new THREE.Points(geometry, new THREE.PointsMaterial({ size: r * 1.4, vertexColors: true, transparent: true, opacity: 0.85 }))));
    }
    if (key === 'cells' && value.rows?.length) {
      const side = value.step * 0.86, plane = new THREE.PlaneGeometry(side, side);
      plane.rotateX(-Math.PI / 2);
      const made = quiet(new THREE.InstancedMesh(plane, new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.6, side: THREE.DoubleSide, depthWrite: false }), value.rows.length));
      value.rows.forEach((row, i) => {
        made.setMatrixAt(i, new THREE.Matrix4().makeTranslation(...toScene([row[0], row[1], value.z ?? 0])));
        made.setColorAt(i, row[2] ? shareColour(0.55 + 0.45 * Math.min(1, (row[3] ?? 0.2) / 0.2)) : new THREE.Color(0xb0b6c0));
      });
      made.instanceColor.needsUpdate = true;
      layer.add(made);
    }
    if (key === 'map' && value.cells?.length) {
      const taken = takenCells(value.cells), plane = new THREE.PlaneGeometry(value.cell, value.cell);
      plane.rotateX(-Math.PI / 2);
      const z = (value.z ?? 0) + 0.002;
      if (taken.length) {
        const made = quiet(new THREE.InstancedMesh(plane, new THREE.MeshBasicMaterial({ color: 0x38404c, transparent: true, opacity: 0.55, side: THREE.DoubleSide, depthWrite: false }), taken.length));
        taken.forEach(([c, row], i) => made.setMatrixAt(i, new THREE.Matrix4().makeTranslation(...toScene([value.origin[0] + (c + 0.5) * value.cell, value.origin[1] + (row + 0.5) * value.cell, z]))));
        layer.add(made);
      }
      const w = value.cells[0].length * value.cell, h = value.cells.length * value.cell, [x, y] = value.origin;
      layer.add(line([[x, y, z], [x + w, y, z], [x + w, y + h, z], [x, y + h, z], [x, y, z]], tone('plain'), true, r));
    }
    if (key === 'ring' && value.radius > 0) {
      const points = Array.from({ length: 97 }, (_, i) => { const a = i / 96 * Math.PI * 2; return [value.centre[0] + Math.cos(a) * value.radius, value.centre[1] + Math.sin(a) * value.radius, value.centre[2] ?? 0]; });
      layer.add(line(points, tone('bad'), true, r));
    }
    if (key === 'floor' && Number.isFinite(value)) {
      const half = reach() * 0.9, grid = quiet(new THREE.GridHelper(half * 2, 16, 0x8a9199, 0x8a9199));
      grid.material.transparent = true; grid.material.opacity = 0.28; grid.material.depthWrite = false;
      grid.position.set(0, value, 0);
      layer.add(grid);
    }
    return layer;
  };
  const setLayer = (key, value) => {
    if (layers[key]) { group.remove(layers[key]); disposeObject(layers[key]); delete layers[key]; }
    if (value === null || value === undefined || (Array.isArray(value) && !value.length)) return;
    layers[key] = build(key, value); group.add(layers[key]);
  };
  const onOverlay = event => {
    const detail = event.detail;
    if (!detail) Object.keys(layers).forEach(key => setLayer(key, null));
    else Object.entries(detail).forEach(([key, value]) => setLayer(key, value));
    wake();
  };
  window.addEventListener('mt-robotics-overlay', onOverlay);
  return { dispose() { window.removeEventListener('mt-robotics-overlay', onOverlay); Object.keys(layers).forEach(key => setLayer(key, null)); scene.remove(group); } };
}
