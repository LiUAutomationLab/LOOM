import assert from 'node:assert/strict';
import { CAMERAS, intrinsics, cameraInfo, project, deproject, packDepth, unpackDepth, decodeDepth, depthColour, plyFromDepth, detectPart, detection3DArray, placeLabels, projectionScale } from './src/cameraVision.js';
import * as THREE from 'three';

const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, `${a} vs ${b}`);

// intrinsics: the field of view is kept at any resolution
const full = intrinsics(CAMERAS.d435i_depth), small = intrinsics(CAMERAS.d435i_depth, 640, 360);
near(full.fx / 2, small.fx, 1e-9);
near(2 * Math.atan(full.width / 2 / full.fx) * 180 / Math.PI, 87, 1e-6);
near(2 * Math.atan(full.height / 2 / full.fy) * 180 / Math.PI, 58, 1e-6);
const info = cameraInfo(CAMERAS.d435i_rgb, { width: 960, height: 540 }, 'cam_wrist');
assert.equal(info.header.frame_id, 'cam_wrist');
assert.equal(info.k.length, 9);
near(info.k[2], 480); near(info.k[5], 270); assert.equal(info.p[10], 1);

// projection and back
const k = intrinsics(CAMERAS.d435i_depth, 320, 180);
const p = [0.2, -0.1, 1.5], px = project(k, p);
const back = deproject(k, px.u, px.v, px.depth);
p.forEach((value, i) => near(value, back[i], 1e-9));
assert.equal(project(k, [0, 0, -1]), null);

// the picture and the figures agree: a point lands on the pixel the intrinsics give, in every mode (audit ROB-007). A renderer set up from the
// vertical field of view alone draws the same point up to 4 % of the half width away.
for (const [name, mode] of Object.entries(CAMERAS)) {
  const size = { width: 480, height: Math.round(480 * mode.height / mode.width) }, kMode = intrinsics(mode, size.width, size.height);
  const camera = new THREE.PerspectiveCamera(mode.vfov, size.width / size.height, 0.02, 40);
  camera.updateProjectionMatrix();
  const plain = new THREE.Vector3(0.6, 0.2, -1.5).applyMatrix4(camera.projectionMatrix);   // three looks along -z, y up; the optical frame has z forward, y down
  const [scaleX, scaleY] = projectionScale(kMode);
  camera.projectionMatrix.elements[0] = scaleX; camera.projectionMatrix.elements[5] = scaleY;
  const drawn = new THREE.Vector3(0.6, 0.2, -1.5).applyMatrix4(camera.projectionMatrix);
  const pixel = project(kMode, [0.6, -0.2, 1.5]);
  near((drawn.x + 1) / 2 * size.width, pixel.u, 1e-4);
  near((1 - drawn.y) / 2 * size.height, pixel.v, 1e-4);
  near((1 - plain.y) / 2 * size.height, pixel.v, 1e-4);   // the vertical field of view was always right
  if (name === 'd435i_depth') assert.ok(Math.abs((plain.x + 1) / 2 * size.width - pixel.u) > 3, 'this mode was drawn several pixels off sideways before');
}

// name tags: parts that stand in a row had their tags one over the other (audit ROB-009)
{
  const boxes = [{ u0: 100, v0: 60 }, { u0: 104, v0: 62 }, { u0: 110, v0: 58 }, { u0: 300, v0: 4 }, { u0: 470, v0: 100 }], widths = [80, 90, 70, 60, 50], size = { width: 480, height: 270 };
  const spots = placeLabels(boxes, widths, size);
  for (let i = 0; i < spots.length; i += 1) for (let j = i + 1; j < spots.length; j += 1) {
    const a = spots[i], b = spots[j], apart = a.x + widths[i] <= b.x || b.x + widths[j] <= a.x || a.y + 17 <= b.y || b.y + 17 <= a.y;
    assert.ok(apart, `tags ${i} and ${j} overlap`);
  }
  assert.deepEqual(spots[0], { x: 100, y: 43 });                       // the first stays above its box
  assert.equal(spots[3].y, 0);                                        // a box at the top edge keeps its tag inside the picture
  assert.equal(spots[4].x, 430);                                      // and one at the right edge too
}

// depth packing is lossless to 16 bits
for (const d of [0.3, 1, 2.9999]) { const [hi, lo] = packDepth(d, 3); near(unpackDepth(hi, lo, 3), d, 3 / 65535); }

// decoding flips the rows (WebGL reads bottom row first), drops out-of-range pixels
const bytes = new Uint8Array(2 * 2 * 4);
const put = (index, d) => { const [hi, lo] = packDepth(d, 3); bytes.set([hi, lo, 0, 255], index * 4); };
put(0, 1.0); put(1, 2.0); put(2, 0.1);   // bottom row: 1 m, 2 m; top row: 0.1 m (too near), nothing
const depth = decodeDepth(bytes, 2, 2, 3, { minRange: 0.28 });
near(depth[2], 1.0, 1e-3); near(depth[3], 2.0, 1e-3); assert.equal(depth[0], 0); assert.equal(depth[1], 0);
// noise stays small near the camera and grows with distance
let n = 0; const seeded = () => ((n = (n * 9301 + 49297) % 233280) / 233280) || 0.5;
const noisy = decodeDepth(bytes, 2, 2, 3, { minRange: 0.28, noise: true, random: seeded });
assert.ok(Math.abs(noisy[2] - 1.0) < 0.02 && Math.abs(noisy[3] - 2.0) < 0.1);

assert.deepEqual(depthColour(0, 0.3, 3), [0, 0, 0]);
assert.notDeepEqual(depthColour(0.5, 0.3, 3), depthColour(2.5, 0.3, 3));

// point cloud
const cloud = plyFromDepth(new Float32Array([1, 0, 0, 2]), { width: 2, height: 2, fx: 2, fy: 2, cx: 1, cy: 1 });
assert.match(cloud, /element vertex 2/);
assert.match(cloud, /end_header\n-0\.5000 -0\.5000 1\.0000\n/);

// detection: a small box 1 m ahead is seen, one hidden behind a wall in the depth image is not
const kk = { width: 100, height: 100, fx: 100, fy: 100, cx: 50, cy: 50 };
const wall = new Float32Array(100 * 100).fill(0.8);
const frontBox = []; for (const x of [-0.05, 0.05]) for (const y of [-0.05, 0.05]) for (const z of [0.95, 1.05]) frontBox.push([x, y, z]);
assert.equal(detectPart('hidden', frontBox, kk, wall), null);
const clear = new Float32Array(100 * 100).fill(1.0);
const seen = detectPart('part_a', frontBox, kk, clear);
assert.ok(seen && seen.score > 0.4);
near(seen.centre[2], 1.0, 0.06);
assert.ok(seen.box.u0 < 50 && seen.box.u1 > 50);
assert.equal(detectPart('behind', [[0, 0, -1], [0.1, 0, -1], [0, 0.1, -1]], kk, clear), null);

const message = detection3DArray([seen], 'cam_wrist', 12.5);
assert.equal(message.header.frame_id, 'cam_wrist');
assert.equal(message.header.stamp.sec, 12); assert.equal(message.header.stamp.nanosec, 500000000);
assert.equal(message.detections[0].results[0].hypothesis.class_id, 'part_a');
console.log('camera vision ok');
