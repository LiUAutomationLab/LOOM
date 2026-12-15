import { resting } from './mascotRest.js';
import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import './mascot3d.css';
import { PERSONAS, personaOf } from './personas.js';

// The helpers in real, simple 3D (Oscar, and the colleagues in personas.js, who share his build with their own colours, hair and beard): a narrow egg head on a much wider beard and jaw, ears, heavy-lidded eyes with real eyelids, a big
// rounded nose, thick brows and a shirt in the workspace colour. A few ellipsoids per part, so it turns through any angle.
// All instances share ONE WebGL context (rendered to an offscreen canvas, then copied into each instance's own 2D canvas).
// Same API as the 2D Mascot: <Mascot mood size follow label className /> plus `variant`, `yaw`/`pitch` (degrees, override the
// pointer), `animate` (false draws one still frame) and `fallback` (rendered when WebGL is not available).
export const MOODS = ['idle', 'thinking', 'talking', 'happy', 'confused', 'alert', 'reporting', 'sleeping', 'nodding', 'annoyed', 'greet'];
export const VARIANTS = {
  toon: { label: 'A  Toon, smooth beard', look: 'toon', beard: 'smooth', frame: 'none' },
  toonCurls: { label: 'B  Toon, curly beard', look: 'toon', beard: 'curls', frame: 'none' },
  clay: { label: 'C  Soft clay, smooth beard', look: 'clay', beard: 'smooth', frame: 'none' },
  clayCurls: { label: 'D  Soft clay, curly beard', look: 'clay', beard: 'curls', frame: 'none' },
  facet: { label: 'E  Low-poly badge', look: 'facet', beard: 'smooth', frame: 'disc' },
};
export const MAX_UP = 30, MAX_DOWN = 22;   // how far he lifts his chin and bows his head: up reaches further
export const MAX_YAW = 62;   // how far the head follows the pointer each way: 124 degrees in all

const MOOD = {   // lids: how closed each eye is (0 open .. 1 shut); brow: offsets [left outer, control, inner, right outer, control, inner]
  idle: { lid: [.4, .4], brow: [0, 0, 0, 0, 0, 0], mouth: 'idle', pose: [0, 0, 0], gaze: [0, 0] },
  thinking: { lid: [.28, .2], brow: [0, 0, 0, -3, -5, -4], mouth: 'o', pose: [.2, -.24, .05], gaze: [.3, .26] },
  talking: { lid: [.3, .3], brow: [0, -1, 0, 0, -1, 0], mouth: 'talk', pose: [0, 0, 0], gaze: [0, 0] },
  happy: { lid: [1, 1], brow: [-1, -3, -1, -1, -3, -1], mouth: 'smile', pose: [0, -.06, 0], gaze: [0, 0] },
  confused: { lid: [.5, .12], brow: [2, 3, 2, -5, -7, -6], mouth: 'wavy', pose: [0, 0, -.14], gaze: [.1, .05] },
  alert: { lid: [0, 0], brow: [-4, -5, -4, -4, -5, -4], mouth: 'o', pose: [0, 0, 0], gaze: [0, 0] },
  reporting: { lid: [.5, .5], brow: [1, 1, 1, 1, 1, 1], mouth: 'idle', pose: [0, .24, 0], gaze: [.1, -.34] },
  sleeping: { lid: [1, 1], brow: [3, 3, 2, 3, 3, 2], mouth: 'idle', pose: [0, .32, .08], gaze: [0, 0] },
  nodding: { lid: [.75, .75], brow: [-1, -2, -1, -1, -2, -1], mouth: 'smile', pose: [0, 0, 0], gaze: [0, 0] },   // "Helped": a pleased nod
  annoyed: { lid: [.45, .45], brow: [-3, -1, 4, -3, -1, 4], mouth: 'wavy', pose: [0, .06, 0], gaze: [0, 0] },   // "Didn't help": a frown and a small shake of the head
  beam: { lid: [.05, .05], brow: [-4, -5, -4, -4, -5, -4], mouth: 'grin', pose: [0, -.05, 0], gaze: [0, 0] },   // after the nod: looks at you and smiles wide
  greet: { lid: [.2, .2], brow: [-3, -4, -3, -3, -4, -3], mouth: 'smile', pose: [0, -.08, 0], gaze: [0, 0] },   // his name clicked: a smile and a tilt
};
const MOUTH = {   // [lip scale x, y, z, lip y, dark-mouth scale x, y, tilt]
  idle: [.17, .05, .06, -.04, 0, 0, 0], o: [.1, .1, .06, -.05, .06, .065, 0], talk: [.2, .13, .07, -.06, .14, .09, 0],
  smile: [.24, .08, .06, -.03, 0, 0, 0], grin: [.27, .1, .065, -.035, .16, .045, 0], wavy: [.17, .045, .06, -.04, 0, 0, .22],
};

// ---- the one shared renderer -------------------------------------------------------------------------------------
const W = 384, H = 461;
let shared = null;
function gl() {
  if (shared) return shared;
  try {
    const canvas = document.createElement('canvas');
    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
    renderer.setSize(W, H, false); renderer.setPixelRatio(1); renderer.setClearColor(0x000000, 0);
    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xfff1e0, 0x2a1d18, 0.75));
    const key = new THREE.DirectionalLight(0xfff4e6, 2.3); key.position.set(-3, 4, 5); scene.add(key);
    const rim = new THREE.DirectionalLight(0x9bbcff, 1.1); rim.position.set(4, 1.5, -3); scene.add(rim);
    const fill = new THREE.DirectionalLight(0xffe0c0, 0.45); fill.position.set(3, -2, 4); scene.add(fill);
    const camera = new THREE.PerspectiveCamera(28, W / H, 0.1, 60);
    canvas.addEventListener('webglcontextlost', event => { event.preventDefault(); shared = { failed: true }; });
    shared = { renderer, scene, camera, spheres: {}, mats: {} };
  } catch { shared = { failed: true }; }
  return shared;
}
const sphere = (detail) => {
  const g = gl();
  return g.spheres[detail] ||= detail === 'facet' ? new THREE.SphereGeometry(1, 9, 6) : new THREE.SphereGeometry(1, 36, 24);
};
function toonMap() {
  const g = gl();
  if (!g.toonMap) { g.toonMap = new THREE.DataTexture(new Uint8Array([105, 175, 255]), 3, 1, THREE.RedFormat); g.toonMap.minFilter = g.toonMap.magFilter = THREE.NearestFilter; g.toonMap.needsUpdate = true; }
  return g.toonMap;
}
const COLORS = { skin: 0x7a4a38, skinDark: 0x5b3629, nose: 0x6b4132, hair: 0x1e1612, white: 0xf3ece4, iris: 0x2c1a11, pupil: 0x050202, lip: 0x9a5a50, mouth: 0x2c1316, ink: 0x0b0605 };
const paletteOf = persona => { const palette = { ...COLORS, ...(persona?.colors || {}) }; palette.beard ??= palette.hair; return palette; };   // a beard is the hair colour unless the person has another
function material(look, name, persona = PERSONAS.oscar, extra = {}) {
  const g = gl(), key = `${persona.id}:${look}:${name}`;
  if (g.mats[key]) return g.mats[key];
  const color = paletteOf(persona)[name];
  g.mats[key] = look === 'toon' ? new THREE.MeshToonMaterial({ color, gradientMap: toonMap(), ...extra })
    : look === 'facet' ? new THREE.MeshStandardMaterial({ color, roughness: 0.85, flatShading: true, ...extra })
      : new THREE.MeshStandardMaterial({ color, roughness: name === 'white' || name === 'iris' ? 0.25 : name === 'hair' ? 0.9 : 0.62, ...extra });
  return g.mats[key];
}
function shirtMaterial(look, color) {
  return look === 'toon' ? new THREE.MeshToonMaterial({ color, gradientMap: toonMap() }) : new THREE.MeshStandardMaterial({ color, roughness: 0.7, flatShading: look === 'facet' });
}

// ---- building one character ----------------------------------------------------------------------------------------
const surfaceZ = (x, y) => 0.85 * Math.sqrt(Math.max(0, 1 - (x / 0.8) ** 2 - ((y - 0.55) / 0.95) ** 2));   // the head ellipsoid in front
function seeded(seed) { let s = seed; return () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296; }; }

function browGeometry(side, [outer, control, inner], radius = 0.064) {
  const points = [];
  for (let i = 0; i <= 6; i += 1) {
    const t = i / 6, k = (1 - t) ** 2 * inner + 2 * t * (1 - t) * control + t * t * outer;
    const x = side * (0.1 + 0.52 * t), y = 0.93 + 0.085 * Math.sin(Math.PI * t) - 0.05 * t - k * 0.02;
    points.push(new THREE.Vector3(x, y, surfaceZ(x, y) + 0.035));
  }
  return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 18, radius, 8, false);
}

const SHIRT_GREEN = '#34a56f';
// Hair: the cap (a part-sphere over the head, `reach` radians from the crown), then small curls over it for a cut with texture. `long` adds the
// side curtains and the back; `quiff` a little lift at the front. Oscar's numbers are the ones he always had.
const HAIRS = {
  curlcap: { cap: [0.835, 0.985, 0.88], reach: 1.15, tilt: -0.35, curls: { count: 420, radius: [0.036, 0.03], reach: 1.12, lift: [1.0, 0.035] } },
  curlytop: { cap: [0.87, 1.03, 0.92], reach: 1.2, tilt: -0.3, curls: { count: 820, radius: [0.05, 0.045], reach: 1.2, lift: [1.0, 0.12] } },
  short: { cap: [0.84, 1.0, 0.9], reach: 1.12, tilt: -0.3, quiff: true, curls: { count: 360, radius: [0.036, 0.026], reach: 1.1, lift: [1.0, 0.05] } },
  long: { cap: [0.85, 1.0, 0.9], reach: 1.4, tilt: -0.12, long: true, curls: null },
};
// Beards other than Oscar's big one: an ellipsoid on the jaw (`at`, `radii`), cheek pieces, and a moustache that sits on the front of it.
const BEARDS = {
  trim: { at: [0, -0.2, 0.3], radii: [0.5, 0.46, 0.66], cheek: { x: 0.47, y: 0.08, z: 0.42, radii: [0.09, 0.2, 0.26] }, moustache: [0.21, 0.07, 0.13] },   // low: close to the jaw, a short even beard
  full: { at: [0, -0.34, 0.22], radii: [0.72, 0.66, 0.76], cheek: { x: 0.53, y: 0.13, z: 0.36, radii: [0.2, 0.33, 0.38] }, moustache: [0.32, 0.12, 0.2] },
};
const frontZ = (at, radii, y) => at[2] + radii[2] * Math.sqrt(Math.max(0, 1 - ((y - at[1]) / radii[1]) ** 2));   // how far forward the ellipsoid reaches at height y
function build(style, accent, persona = PERSONAS.oscar) {
  const g = gl(), look = style.look, geo = sphere(look);
  const m = name => material(look, name, persona);
  const L = persona.look, H = HAIRS[L.hair] || HAIRS.curlcap, palette = paletteOf(persona);
  const mesh = (material, scale, position, geometry = geo) => { const o = new THREE.Mesh(geometry, material); o.scale.set(...scale); o.position.set(...position); return o; };
  const root = new THREE.Group(), neck = new THREE.Group(), head = new THREE.Group();
  neck.position.set(0, -0.35, 0); head.position.set(0, 0.35, 0); neck.add(head); root.add(neck);
  const disposables = [];
  const outline = (scale, position, base) => {   // toon: an inverted hull, so the shape gets a flat dark outline
    if (look !== 'toon') return null;
    const o = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: COLORS.ink, side: THREE.BackSide }));
    o.scale.set(scale[0] + 0.045, scale[1] + 0.045, scale[2] + 0.045); o.position.set(...position); disposables.push(o.material); return o;
  };
  // shirt (does not turn with the head)
  const shirtMat = shirtMaterial(look, accent); disposables.push(shirtMat);
  const shirt = mesh(shirtMat, [1.32, 0.62, 0.95], [0, -1.6, 0]); root.add(shirt);
  const so = outline([1.32, 0.62, 0.95], [0, -1.6, 0]); if (so) root.add(so);
  // head, ears, cap
  const headR = L.longFace ? [0.8, 1.05, 0.85] : [0.8, 0.95, 0.85], headAt = L.longFace ? [0, 0.45, 0] : [0, 0.55, 0];   // a face without a beard reaches down in one piece, so the skin is one even shade
  head.add(mesh(m('skin'), headR, headAt));
  const ho = outline(headR, headAt); if (ho) head.add(ho);
  for (const side of H.long ? [] : [-1, 1]) {
    const ear = new THREE.Group();   // a small, plain ear: a flattened oval that flares out a little
    ear.position.set(side * 0.79, 0.49, -0.06); ear.rotation.set(0, -side * 0.4, -side * 0.06);
    ear.add(mesh(m('skin'), [0.05, 0.17, 0.115], [side * 0.02, 0, 0]));
    ear.add(mesh(m('skinDark'), [0.03, 0.085, 0.055], [side * 0.052, -0.01, 0.01]));   // a faint hollow
    head.add(ear);
  }
  const cap = mesh(m('hair'), H.cap, [0, 0.57, -0.03], look === 'facet' ? new THREE.SphereGeometry(1, 12, 6, 0, Math.PI * 2, 0, H.reach) : new THREE.SphereGeometry(1, 40, 20, 0, Math.PI * 2, 0, H.reach));
  cap.rotation.x = H.tilt; disposables.push(cap.geometry); head.add(cap);
  if (H.quiff) head.add(mesh(m('hair'), [0.6, 0.27, 0.62], [0, 1.52, 0.2]));
  if (H.long) {   // hair that falls past the jaw: the sides, the back, and a sweep over each side of the forehead
    for (const side of [-1, 1]) {
      head.add(mesh(m('hair'), [0.17, 0.78, 0.44], [side * 0.68, -0.42, 0.0]), mesh(m('hair'), [0.12, 0.5, 0.36], [side * 0.74, 0.3, 0.0]));
      head.add(mesh(m('hair'), [0.16, 0.4, 0.26], [side * 0.62, -1.0, 0.1]));
    }
    head.add(mesh(m('hair'), [0.95, 1.25, 0.64], [0, 0.08, -0.5]), mesh(m('hair'), [0.9, 0.55, 0.5], [0, -0.95, -0.22]));
    for (const side of [-1, 1]) {
      const flat = mesh(m('hair'), [0.3, 0.17, 0.09], [side * 0.4, 1.0, 0.6]); flat.rotation.set(-0.5, 0, -side * 0.55); head.add(flat);   // swept to each side of a middle parting, flat on the forehead
      head.add(mesh(m('hair'), [0.15, 0.62, 0.17], [side * 0.6, -0.95, 0.42]));   // a lock that falls in front of the shoulder
    }
  }
  // eyes with real lids
  const eyes = [];
  for (const side of [-1, 1]) {
    const eye = new THREE.Group(); eye.position.set(side * 0.34, 0.62, 0.7);
    eye.add(mesh(m('white'), [0.165, 0.165, 0.165], [0, 0, 0]));
    const gaze = new THREE.Group();
    gaze.add(mesh(m('iris'), [0.1, 0.1, 0.04], [0, 0, 0.14]), mesh(m('pupil'), [0.052, 0.052, 0.03], [0, 0, 0.165]), mesh(material(look, 'white'), [0.02, 0.02, 0.012], [0.035, 0.04, 0.175]));
    eye.add(gaze);
    const lid = new THREE.Group();
    const cupGeometry = new THREE.SphereGeometry(0.182, look === 'facet' ? 10 : 24, look === 'facet' ? 4 : 12, 0, Math.PI * 2, 0, Math.PI / 2); disposables.push(cupGeometry);
    const cup = new THREE.Mesh(cupGeometry, m('skin').clone()); cup.material.side = THREE.DoubleSide; disposables.push(cup.material);
    const edge = new THREE.Mesh(new THREE.TorusGeometry(0.182, 0.011, 6, 28), m('ink')); edge.rotation.x = Math.PI / 2; disposables.push(edge.geometry);
    lid.add(cup, edge); eye.add(lid);
    const lash = new THREE.Mesh(new THREE.TorusGeometry(0.15, L.hair === 'long' ? 0.019 : 0.012, 6, 20, Math.PI), m('ink')); lash.position.z = 0.15; disposables.push(lash.geometry); eye.add(lash);
    head.add(eye); eyes.push({ eye, gaze, lid, lash, side });
  }
  // brows (rebuilt when the mood changes)
  const brows = [-1, 1].map(side => { const b = new THREE.Mesh(browGeometry(side, [0, 0, 0], L.brow), m('ink')); head.add(b); return { mesh: b, side }; });
  // nose
  const nose = new THREE.Group();   // a small round ball, a touch darker than the face
  const noseSize = L.nose || 0.15;
  nose.add(mesh(m('nose'), [noseSize, noseSize, noseSize], [0, 0.37, 0.78 + noseSize]));
  head.add(nose);
  // beard: Oscar's is much wider than the head, with the moustache, cheek fur and lips on it; the others' sit closer, and a face without a beard gets a jaw
  const big = L.beard === 'big', beardShell = [1.14, 0.9, 1.0], beardAt = [0, -0.42, 0.1];
  let lipZ = 0.985;   // the lips sit on the front of whatever is there: beard, or the jaw
  if (big) {
    const bo = outline(beardShell, beardAt); if (bo) head.add(bo);
    head.add(mesh(m('hair'), style.beard === 'curls' ? [1.04, 0.8, 0.9] : beardShell, style.beard === 'curls' ? [0, -0.42, 0.08] : beardAt));
    for (const side of [-1, 1]) head.add(mesh(m('hair'), [0.3, 0.36, 0.44], [side * 0.68, 0.2, 0.3]));
    head.add(mesh(m('hair'), [0.3, 0.12, 0.2], [-0.22, 0.14, 0.88]), mesh(m('hair'), [0.3, 0.12, 0.2], [0.22, 0.14, 0.88]), mesh(m('hair'), [0.2, 0.1, 0.18], [0, 0.11, 0.91]));
  } else if (BEARDS[L.beard]) {
    const b = BEARDS[L.beard], bo = outline(b.radii, b.at); if (bo) head.add(bo);
    head.add(mesh(m('beard'), b.radii, b.at));
    for (const side of [-1, 1]) head.add(mesh(m('beard'), b.cheek.radii, [side * b.cheek.x, b.cheek.y, b.cheek.z]));
    const mz = frontZ(b.at, b.radii, 0.14) - 0.02, [mw, mh, md] = b.moustache;
    head.add(mesh(m('beard'), [mw, mh, md], [-mw * 0.72, 0.14, mz]), mesh(m('beard'), [mw, mh, md], [mw * 0.72, 0.14, mz]), mesh(m('beard'), [mw * 0.65, mh * 0.85, md * 0.9], [0, 0.11, mz + 0.02]));
    lipZ = frontZ(b.at, b.radii, -0.04) + 0.04;
  } else if (L.longFace) {
    lipZ = frontZ(headAt, headR, -0.04) + 0.02;   // no beard and a face that is one piece: the lips sit on the head itself
  } else {
    const jawAt = [0, -0.08, 0.26], jawRadii = [0.56, 0.5, 0.6];   // no beard: a lower face in skin, so the mouth is not on a stub of chin
    const jo = outline(jawRadii, jawAt); if (jo) head.add(jo);
    head.add(mesh(m('skin'), jawRadii, jawAt));
    lipZ = frontZ(jawAt, jawRadii, -0.04) + 0.01;
  }
  let instanced = null;
  const curlBeard = big && style.beard === 'curls', curlHair = Boolean(H.curls) && (persona.id !== 'oscar' || style.beard === 'curls');
  if (curlBeard || curlHair) {
    const random = seeded(11), spots = [], dummy = new THREE.Object3D(), tint = new THREE.Color();
    const CAP_CURLS = curlHair ? H.curls.count : 0;
    while (curlBeard && spots.length < 520) {
      const u = random() * Math.PI * 2, v = Math.acos(2 * random() - 1), k = 0.97 + random() * 0.07;
      const x = Math.sin(v) * Math.cos(u), y = Math.cos(v), z = Math.sin(v) * Math.sin(u);
      const px = beardAt[0] + beardShell[0] * x * k, py = beardAt[1] + beardShell[1] * y * k, pz = beardAt[2] + beardShell[2] * z * k;
      if (py > 0.34 || (Math.abs(px) < 0.3 && py > -0.14 && py < 0.2 && pz > 0.6) || pz < -0.2) continue;
      spots.push([px, py, pz, 0.1 + random() * 0.06, random()]);
    }
    instanced = new THREE.InstancedMesh(new THREE.SphereGeometry(1, look === 'facet' ? 6 : 10, look === 'facet' ? 4 : 7), m('hair').clone(), spots.length + CAP_CURLS);
    disposables.push(instanced.geometry, instanced.material);
    spots.forEach(([x, y, z, r, shade], i) => { dummy.position.set(x, y, z); dummy.scale.setScalar(r); dummy.updateMatrix(); instanced.setMatrixAt(i, dummy.matrix); instanced.setColorAt(i, tint.setHex(palette.hair).offsetHSL(0, 0, shade * 0.075)); });
    const tilt = H.tilt, cosT = Math.cos(tilt), sinT = Math.sin(tilt), C = H.curls;
    for (let i = 0; i < CAP_CURLS; i += 1) {   // a fine, curly cut: many small curls on the cap, with an uneven hairline
      const reach = C.reach + (random() - 0.5) * 0.1, u = random() * Math.PI * 2, v = Math.acos(1 - random() * (1 - Math.cos(reach)));
      const lx = Math.sin(v) * Math.cos(u), ly = Math.cos(v), lz = Math.sin(v) * Math.sin(u), k = C.lift[0] + random() * C.lift[1];
      dummy.position.set(H.cap[0] * lx * k, 0.57 + (H.cap[1] * ly * cosT - H.cap[2] * lz * sinT) * k, -0.03 + (H.cap[1] * ly * sinT + H.cap[2] * lz * cosT) * k);
      dummy.scale.setScalar(C.radius[0] + random() * C.radius[1]); dummy.updateMatrix();
      instanced.setMatrixAt(spots.length + i, dummy.matrix); instanced.setColorAt(spots.length + i, tint.setHex(palette.hair).offsetHSL(0, 0, random() * 0.07));
    }
    instanced.instanceMatrix.needsUpdate = true; instanced.instanceColor.needsUpdate = true; head.add(instanced);
  }
  // mouth
  const lip = mesh(m('lip'), [0.17, 0.05, 0.06], [0, -0.04, lipZ]), dark = mesh(m('mouth'), [0, 0, 0.05], [0, -0.05, lipZ + 0.015]);
  head.add(lip, dark);
  return { root, neck, eyes, brows, lip, dark, shirtMat, disposables, instanced, lipZ, lidScale: L.lidScale, browRadius: L.brow, lipY: L.lipY || 1 };
}

// ---- the manager: one loop, one renderer ---------------------------------------------------------------------------
const live = new Set();
let frame = 0, lastTick = 0;
const damp = (value, target, rate, dt) => value + (target - value) * (1 - Math.exp(-rate * dt));
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

const NOD = { look: 350, nods: 1450 };   // "Helped": he turns to you, nods while looking at you, then smiles wide (beam); the page ends it at ~2.6 s

function step(inst, dt, now) {
  const beaming = inst.mood === 'nodding' && now - inst.since > NOD.nods;
  const mood = beaming ? MOOD.beam : MOOD[inst.mood] || MOOD.idle, still = !inst.animate;
  const rate = still ? 1000 : 1;
  const pose = inst.pose;
  let yawT = (mood.pose[0] * 57.3) * 1, pitchT = mood.pose[1] * 57.3, rollT = mood.pose[2];
  if (typeof inst.yawOverride === 'number') { yawT = inst.yawOverride; pitchT = inst.pitchOverride ?? pitchT; }
  else if (inst.follow && inst.pointer) { yawT += inst.pointer.yaw * MAX_YAW; pitchT += inst.pointer.pitch * (inst.pointer.pitch < 0 ? MAX_UP : MAX_DOWN); }
  else if (inst.animate) yawT += Math.sin(now / 2600 + inst.phase) * 7;   // a slow, idle glance
  if (inst.mood === 'alert' && inst.animate) rollT += Math.sin(now / 38) * 0.08 * Math.max(0, 1 - (now - inst.since) / 1300);
  if (inst.mood === 'talking' && inst.animate) pitchT += Math.sin(now / 160) * 2.2;
  const fade = ms => Math.max(0, 1 - (now - inst.since) / ms);   // a reaction that settles by itself
  if (inst.mood === 'nodding' && inst.animate) {   // face you first, nod while facing you, then beam
    const t = now - inst.since;
    yawT = 0; pitchT = -4; rollT = beaming ? 0.05 : 0;
    if (t > NOD.look && !beaming) pitchT += Math.abs(Math.sin((t - NOD.look) / 115 * 1.4)) * 15;   // three quick nods (down and back up)
  }
  if (inst.mood === 'annoyed' && inst.animate) yawT += Math.sin((now - inst.since) / 85) * 12 * fade(1300);
  if (inst.mood === 'greet' && inst.animate) rollT += Math.sin((now - inst.since) / 190) * 0.2 * fade(1600);
  pose.yaw = damp(pose.yaw, yawT, 9 * rate, dt); pose.pitch = damp(pose.pitch, pitchT, 9 * rate, dt); pose.roll = damp(pose.roll, rollT, 9 * rate, dt);
  inst.rig.neck.rotation.set(THREE.MathUtils.degToRad(pose.pitch), THREE.MathUtils.degToRad(pose.yaw), pose.roll, 'YXZ');
  const bob = inst.animate ? (inst.mood === 'happy' ? Math.abs(Math.sin((now - inst.since) / 240)) * Math.max(0, 1 - (now - inst.since) / 1800) * 0.18 : inst.mood === 'thinking' ? Math.sin(now / 250) * 0.04 : Math.sin(now / 560 + inst.phase) * 0.012) : 0;
  inst.rig.root.position.y = bob;
  const breathe = inst.animate ? 1 + Math.sin(now / 570 + inst.phase) * 0.012 : 1;
  inst.rig.root.scale.set(breathe, 2 - breathe, breathe);
  // gaze: the pupils lead the head a little
  const lead = inst.follow && inst.pointer ? clamp((inst.pointer.yaw * MAX_YAW - pose.yaw) / 40, -1, 1) * 0.36 : 0;
  inst.rig.eyes.forEach((e, i) => {
    const up = clamp(-pose.pitch / MAX_UP, 0, 1);   // looking up lifts the upper lids
    const open = mood.lid[i] >= 1 ? mood.lid[i] : mood.lid[i] * inst.rig.lidScale;   // a wider-eyed person's lids sit higher, but a shut eye is shut
    const target = inst.blink && !['happy', 'sleeping'].includes(inst.mood) ? 1 : open * (1 - 0.4 * up);
    inst.lid[i] = damp(inst.lid[i], target, 38 * rate, dt);
    const f = clamp(inst.lid[i], 0, 1);
    e.lid.rotation.x = Math.asin(clamp(2 * f - 1, -1, 1));
    e.lash.visible = f > 0.92; e.lash.rotation.z = inst.mood === 'sleeping' ? Math.PI : 0;
    const gazeUp = mood.gaze[1] - (inst.pointer && inst.follow ? inst.pointer.pitch * (inst.pointer.pitch < 0 ? 0.55 : 0.22) : 0);   // positive looks up
    e.gaze.rotation.set(-gazeUp, mood.gaze[0] + lead, 0, 'YXZ');
  });
  // mouth
  const shape = MOUTH[mood.mouth], t = still ? 1 : 0.35, open = inst.mood === 'talking' && inst.animate ? 0.5 + 0.5 * Math.sin(now / 90) : 1;
  const mo = inst.mouth; shape.forEach((v, i) => { mo[i] = still ? v : mo[i] + (v - mo[i]) * t; });
  inst.rig.lip.scale.set(mo[0], mo[1] * inst.rig.lipY, mo[2]); inst.rig.lip.position.y = mo[3]; inst.rig.lip.rotation.z = mo[6];
  inst.rig.dark.scale.set(mo[4], mo[5] * (inst.mood === 'talking' ? 0.25 + open * 0.75 : 1), 0.05); inst.rig.dark.position.y = mo[3] - 0.005; inst.rig.dark.rotation.z = mo[6];
  // the shirt follows the workspace colour, and turns amber on alert
  inst.rig.shirtMat.color.set(inst.mood === 'alert' ? 0xef9f27 : inst.accent);
  if (inst.browMood !== inst.mood) {
    inst.browMood = inst.mood;
    inst.rig.brows.forEach(({ mesh: b, side }) => { b.geometry.dispose(); const o = mood.brow; b.geometry = browGeometry(side, side < 0 ? [o[0], o[1], o[2]] : [o[3], o[4], o[5]], inst.rig.browRadius); });
  }
}

function draw(inst) {
  const g = gl();
  if (g.failed) return;
  const { renderer, scene, camera } = g, disc = inst.style.frame === 'disc';
  camera.position.set(0, disc ? 0 : -0.1, disc ? 8.4 : 6.9); camera.lookAt(0, disc ? 0 : -0.1, 0);
  scene.add(inst.rig.root); renderer.render(scene, camera); scene.remove(inst.rig.root);
  const { ctx, canvas } = inst, cw = canvas.width, ch = canvas.height;
  ctx.clearRect(0, 0, cw, ch);
  if (disc) {
    ctx.fillStyle = inst.mood === 'alert' ? '#ef9f27' : inst.accent;
    ctx.beginPath(); ctx.arc(cw / 2, ch * 0.5, cw * 0.49, 0, Math.PI * 2); ctx.fill();
    ctx.save(); ctx.beginPath(); ctx.arc(cw / 2, ch * 0.5, cw * 0.49, 0, Math.PI * 2); ctx.clip(); ctx.drawImage(renderer.domElement, 0, 0, W, H, 0, 0, cw, ch); ctx.restore();
  } else ctx.drawImage(renderer.domElement, 0, 0, W, H, 0, 0, cw, ch);
  inst.dirty = false;
}

let pointer = null, movedAt = 0;
function onPointer(event) { movedAt = performance.now(); pointer = { x: event.clientX, y: event.clientY }; }
function tick(now) {
  frame = requestAnimationFrame(tick);
  if (document.hidden) return;
  if (now - lastTick < 30) return;   // about 30 frames a second is plenty for a mascot
  const dt = Math.min(0.08, (now - lastTick) / 1000); lastTick = now;
  for (const inst of live) {
    if (!inst.visible || !inst.canvas.isConnected) continue;
    if (!inst.animate && !inst.dirty) continue;
    if (inst.follow && pointer && inst.animate) {
      const box = inst.canvas.getBoundingClientRect(), dx = pointer.x - (box.left + box.width / 2), dy = pointer.y - (box.top + box.height * 0.4);
      inst.pointer = { yaw: clamp(dx / 240, -1, 1), pitch: clamp(dy / 230, -1, 1) };
    }
    if (inst.animate) {
      if (!inst.blink && now > inst.nextBlink) { inst.blink = true; inst.nextBlink = now + 140; } else if (inst.blink && now > inst.nextBlink) { inst.blink = false; inst.nextBlink = now + 1800 + Math.random() * 4200; }
    }
    if (inst.blink) inst.blinkedAt = now;
    if (!inst.dirty && resting(inst, now, movedAt)) continue;
    step(inst, dt, now); draw(inst);
  }
}
function register(inst) { live.add(inst); if (live.size === 1) { window.addEventListener('pointermove', onPointer); lastTick = 0; frame = requestAnimationFrame(tick); } }
function unregister(inst) {
  live.delete(inst);
  inst.rig.disposables.forEach(d => d.dispose?.()); inst.rig.brows.forEach(({ mesh: b }) => b.geometry.dispose()); inst.rig.instanced?.dispose();
  if (!live.size) { window.removeEventListener('pointermove', onPointer); cancelAnimationFrame(frame); }
}

/** The little symbols over a head for a mood (thinking dots, sleeping z's, an alert spark, a question mark, a note), in a 80 x 96 drawing. */
export function Symbols({ mood }) {
  return <>
    {mood === 'thinking' && <g className="e3-dots"><circle cx="68" cy="9" r="2.4" /><circle cx="73.5" cy="3.5" r="1.8" /><circle cx="77.5" cy="-1" r="1.2" /></g>}
    {mood === 'sleeping' && <g className="e3-zz"><path d="M64 10 h6 l-6 6 h6" /><path d="M71 1 h4.5 l-4.5 4.5 h4.5" /></g>}
    {mood === 'alert' && <g className="e3-spark"><path d="M70 -3 v7" /><circle cx="70" cy="9" r="1.8" /></g>}
    {mood === 'confused' && <g className="e3-why"><path d="M64 4 a4 4 0 1 1 5.4 3.8 q-2.2 1 -2.2 3.6" /><circle cx="67.2" cy="15.4" r="1.7" /></g>}
    {mood === 'reporting' && <g className="e3-note"><rect x="50" y="70" width="19" height="22" rx="2.4" /><path d="M54 77h11M54 82h11M54 87h7" /></g>}
  </>;
}

export default function Mascot({ mood = 'idle', size = 56, follow = true, label, className = '', variant = 'clayCurls', persona: personaId = 'oscar', yaw, pitch, animate = true, fallback = null }) {
  const canvasRef = useRef(null), instRef = useRef(null), persona = personaOf(personaId);
  label = label || `${persona.name}, one of the LOOM helpers`;
  const [failed, setFailed] = useState(() => Boolean(gl().failed));
  const style = VARIANTS[variant] || VARIANTS.toon;
  const reduce = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  useEffect(() => {
    if (failed) return undefined;
    const canvas = canvasRef.current, ratio = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(size * ratio); canvas.height = Math.round(size * 1.2 * ratio);
    const accent = persona.shirt || SHIRT_GREEN;   // each helper wears a colour of their own
    let rig; try { rig = build(style, accent, persona); } catch { setFailed(true); return undefined; }
    const inst = { canvas, ctx: canvas.getContext('2d'), rig, style, accent, mood, follow, animate: animate && !reduce, yawOverride: yaw, pitchOverride: pitch, pose: { yaw: 0, pitch: 0, roll: 0 }, lid: [.4 * rig.lidScale, .4 * rig.lidScale], mouth: [...MOUTH.idle],
      accentAt: 0, blink: false, nextBlink: performance.now() + 2000, since: performance.now(), phase: Math.random() * 6, visible: true, dirty: true, pointer: null, browMood: '' };
    instRef.current = inst; register(inst);
    const observer = typeof IntersectionObserver !== 'undefined' ? new IntersectionObserver(entries => { inst.visible = entries[0]?.isIntersecting !== false; inst.dirty = true; }) : null;
    observer?.observe(canvas);
    return () => { observer?.disconnect(); unregister(inst); instRef.current = null; };
  }, [variant, size, failed, persona.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // props that change without rebuilding
    const inst = instRef.current; if (!inst) return;
    if (inst.mood !== mood) inst.since = performance.now();
    Object.assign(inst, { mood, follow, animate: animate && !reduce, yawOverride: yaw, pitchOverride: pitch, dirty: true });
  }, [mood, follow, animate, yaw, pitch]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (failed) return fallback;
  return <span className={`e3 e3-${mood} e3-${persona.id} ${className}`} style={{ width: size, height: size * 1.2 }} role="img" aria-label={label}>
    <canvas ref={canvasRef} style={{ width: size, height: size * 1.2 }} aria-hidden="true" />
    <svg className="e3-sym" viewBox="0 0 80 96" aria-hidden="true">
      <Symbols mood={mood} />
    </svg>
  </span>;
}
