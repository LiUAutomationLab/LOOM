// Camera vision for the Robotics workspace: the pinhole maths of a depth camera (Intel RealSense) and the messages a vision pipeline exchanges.
// Everything here is plain numbers, so it can be tested without a browser. Conventions follow ROS (REP-103/105): SI units, the camera's optical frame has
// x to the right, y down and z forward; poses are [x, y, z] plus a quaternion [x, y, z, w].

// Published stream modes of the RealSense D435i / D455 (field of view is horizontal × vertical, in degrees).
export const CAMERAS = {
  d435i_rgb: { label: 'D435i colour · 1920×1080', width: 1920, height: 1080, hfov: 69.4, vfov: 42.5, minRange: 0.0, maxRange: 10 },
  d435i_depth: { label: 'D435i depth · 1280×720', width: 1280, height: 720, hfov: 87, vfov: 58, minRange: 0.28, maxRange: 3 },
  d455_depth: { label: 'D455 depth · 1280×720', width: 1280, height: 720, hfov: 87, vfov: 58, minRange: 0.4, maxRange: 6 },
  d455_rgb: { label: 'D455 colour · 1280×800', width: 1280, height: 800, hfov: 90, vfov: 65, minRange: 0.0, maxRange: 10 },
};

const radians = degrees => degrees * Math.PI / 180;

/** Pinhole intrinsics of a mode, scaled to an image of `width` × `height` pixels (the same field of view at any resolution). */
export function intrinsics(mode, width = mode.width, height = mode.height) {
  return { width, height, fx: width / (2 * Math.tan(radians(mode.hfov) / 2)), fy: height / (2 * Math.tan(radians(mode.vfov) / 2)), cx: width / 2, cy: height / 2 };
}

/** What the renderer's projection must scale x and y by so that its picture is the one these intrinsics describe: a point lands on the pixel `project`
 * gives. A renderer set up from the vertical field of view alone has square pixels, and the published horizontal field of view does not always go with
 * that (87° × 58° at 16:9 does not), so parts were drawn about 4 % off from where the figures said (audit ROB-007). */
export const projectionScale = k => [2 * k.fx / k.width, 2 * k.fy / k.height];

/** Where the name tag of each box goes so that no tag lies over another (audit ROB-009): above its box when there is room, else the next free line below
 * that, kept inside the picture. `boxes` are { u0, v0 } corners, `widths` the tag widths; returns [{ x, y }] top-left corners, in the same order. */
export function placeLabels(boxes, widths, size, line = 17) {
  const placed = [];
  return boxes.map((box, index) => {
    const width = widths[index], x = Math.max(0, Math.min(box.u0, size.width - width));
    let y = Math.max(0, box.v0 - line);
    const hits = () => placed.some(other => x < other.x + other.width && other.x < x + width && y < other.y + line && other.y < y + line);
    for (let tries = 0; tries < 40 && hits() && y + 2 * line <= size.height; tries += 1) y += line;
    placed.push({ x, y, width });
    return { x, y };
  });
}

/** The ROS sensor_msgs/CameraInfo of a camera (no lens distortion in the simulation). */
export function cameraInfo(mode, size, frameId = 'cam_wrist') {
  const k = intrinsics(mode, size.width, size.height);
  return {
    header: { frame_id: frameId },
    width: k.width, height: k.height, distortion_model: 'plumb_bob', d: [0, 0, 0, 0, 0],
    k: [k.fx, 0, k.cx, 0, k.fy, k.cy, 0, 0, 1],
    r: [1, 0, 0, 0, 1, 0, 0, 0, 1],
    p: [k.fx, 0, k.cx, 0, 0, k.fy, k.cy, 0, 0, 0, 1, 0],
  };
}

/** A pixel with a depth (metres along the optical axis) as a point in the optical frame. */
export const deproject = (k, u, v, depth) => [(u - k.cx) * depth / k.fx, (v - k.cy) * depth / k.fy, depth];

/** A point of the optical frame as a pixel and its depth, or null when it is behind the camera. */
export function project(k, point) {
  if (!(point[2] > 1e-6)) return null;
  return { u: k.fx * point[0] / point[2] + k.cx, v: k.fy * point[1] / point[2] + k.cy, depth: point[2] };
}

/** The depth pass writes a 16-bit depth into two colour channels: depth = (R * 256 + G) / 65535 * maxRange, and 0 means "no measurement". */
export function packDepth(depth, maxRange) {
  const value = Math.round(Math.max(0, Math.min(1, depth / maxRange)) * 65535);
  return [Math.floor(value / 256), value % 256];
}
export const unpackDepth = (high, low, maxRange) => (high * 256 + low) / 65535 * maxRange;

/**
 * Turns the depth pass (RGBA bytes, bottom row first as WebGL reads them) into metres, top row first.
 * Pixels nearer than the sensor's minimum range or beyond its maximum are no measurement (0). With `noise`, each depth gets the Gaussian error
 * of a stereo camera, which grows with the square of the distance (about 2 mm at 1 m).
 */
export function decodeDepth(bytes, width, height, maxRange, { minRange = 0, noise = false, random = Math.random } = {}) {
  const out = new Float32Array(width * height);
  for (let y = 0; y < height; y += 1) {
    const source = (height - 1 - y) * width * 4;
    for (let x = 0; x < width; x += 1) {
      const i = source + x * 4;
      let depth = bytes[i + 3] > 0 ? unpackDepth(bytes[i], bytes[i + 1], maxRange) : 0;
      if (depth >= maxRange * 0.9999 || depth < minRange) depth = 0;
      if (depth > 0 && noise) {
        const gauss = Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
        depth = Math.max(0, depth + gauss * 0.002 * depth * depth);
      }
      out[y * width + x] = depth;
    }
  }
  return out;
}

/** A colour for a depth on the usual blue (near) to red (far) ramp; no measurement is black. */
export function depthColour(depth, minRange, maxRange) {
  if (!(depth > 0)) return [0, 0, 0];
  const t = Math.max(0, Math.min(1, (depth - minRange) / Math.max(1e-6, maxRange - minRange)));
  const stops = [[0.0, [48, 18, 59]], [0.25, [70, 107, 227]], [0.5, [34, 220, 170]], [0.75, [249, 186, 56]], [1.0, [122, 4, 3]]];
  for (let i = 1; i < stops.length; i += 1) {
    if (t <= stops[i][0]) {
      const [t0, c0] = stops[i - 1], [t1, c1] = stops[i], f = (t - t0) / (t1 - t0);
      return c0.map((c, k) => Math.round(c + (c1[k] - c) * f));
    }
  }
  return stops[stops.length - 1][1];
}

/** The depth image as an ASCII PLY point cloud in the optical frame (metres), taking every `step`-th pixel. */
export function plyFromDepth(depth, k, step = 1, colour = null) {
  const points = [];
  for (let v = 0; v < k.height; v += step) {
    for (let u = 0; u < k.width; u += step) {
      const z = depth[v * k.width + u];
      if (!(z > 0)) continue;
      const [x, y] = deproject(k, u, v, z);
      const rgb = colour ? colour(u, v) : null;
      points.push(`${x.toFixed(4)} ${y.toFixed(4)} ${z.toFixed(4)}${rgb ? ` ${rgb[0]} ${rgb[1]} ${rgb[2]}` : ''}`);
    }
  }
  const header = ['ply', 'format ascii 1.0', 'comment optical frame, metres', `element vertex ${points.length}`, 'property float x', 'property float y', 'property float z'];
  if (colour) header.push('property uchar red', 'property uchar green', 'property uchar blue');
  return [...header, 'end_header', ...points].join('\n') + '\n';
}

/**
 * The detections of one part seen by the camera, from points on its surface in the optical frame and the depth image.
 * `points` are [x, y, z] samples of the part's surface; a point counts as seen when nothing in the depth image is clearly in front of it.
 * Returns null when too little of the part is in view.
 */
export function detectPart(label, points, k, depth, { tolerance = 0.012, minVisible = 0.05, minPixels = 4 } = {}) {
  let inFront = 0, seen = 0;
  const all = [], visible = [];
  let u0 = Infinity, v0 = Infinity, u1 = -Infinity, v1 = -Infinity;
  for (const point of points) {
    const pixel = project(k, point);
    if (!pixel) continue;
    inFront += 1;
    all.push(point);
    const iu = Math.round(pixel.u), iv = Math.round(pixel.v);
    if (iu < 0 || iv < 0 || iu >= k.width || iv >= k.height) continue;
    u0 = Math.min(u0, pixel.u); v0 = Math.min(v0, pixel.v); u1 = Math.max(u1, pixel.u); v1 = Math.max(v1, pixel.v);
    const seenDepth = depth[iv * k.width + iu];
    if (seenDepth > 0 && pixel.depth <= seenDepth + tolerance) { seen += 1; visible.push(point); }
  }
  if (!inFront || !visible.length || seen / inFront < minVisible) return null;
  u0 = Math.max(0, u0); v0 = Math.max(0, v0); u1 = Math.min(k.width - 1, u1); v1 = Math.min(k.height - 1, v1);
  if ((u1 - u0) * (v1 - v0) < minPixels) return null;
  const lo = [0, 1, 2].map(axis => Math.min(...visible.map(p => p[axis]))), hi = [0, 1, 2].map(axis => Math.max(...visible.map(p => p[axis])));
  return {
    label, score: seen / inFront,
    box: { u0, v0, u1, v1 },
    centre: lo.map((value, axis) => (value + hi[axis]) / 2),
    size: hi.map((value, axis) => value - lo[axis]),
  };
}

/** vision_msgs/Detection3DArray for the detections of one frame (the shape the WARA vision contract publishes on /vision/detections). */
export function detection3DArray(detections, frameId = 'cam_wrist', stamp = null) {
  const time = stamp ?? Date.now() / 1000;
  return {
    header: { stamp: { sec: Math.floor(time), nanosec: Math.round((time % 1) * 1e9) }, frame_id: frameId },
    detections: detections.map((d, index) => ({
      id: String(index),
      results: [{ hypothesis: { class_id: d.label, score: Number(d.score.toFixed(3)) }, pose: { pose: { position: { x: d.centre[0], y: d.centre[1], z: d.centre[2] }, orientation: { x: 0, y: 0, z: 0, w: 1 } } } }],
      bbox: { center: { position: { x: d.centre[0], y: d.centre[1], z: d.centre[2] }, orientation: { x: 0, y: 0, z: 0, w: 1 } }, size: { x: d.size[0], y: d.size[1], z: d.size[2] } },
    })),
  };
}
