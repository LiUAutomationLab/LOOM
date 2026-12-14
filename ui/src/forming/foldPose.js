// Where each body of the DielessFolding model is at a given time, as rigid poses for the 3D view (model coordinates, metres).
// The same kinematics as the stand-in simulator in mtstudio/forming/standin.py, but with each half of the sheet as a flap on a hinge.
export const PUSH_TIME = 0.1, WHEEL_DROP = 0.011, COUPLING = 0.45, DURATION = 3;

const id = name => `geometry_mt_outputs.${name}`;
const unit = ([x, y, z]) => { const n = Math.hypot(x, y, z); return [x / n, y / n, z / n]; };
// base centre and rim centre of each cone, as in the model file
const CONES = { left: { base: [-0.062, 0, -0.0528], top: [-0.0299, 0, -0.0145] }, right: { base: [0.062, 0, -0.0528], top: [0.0299, 0, -0.0145] } };
const rad = degrees => degrees * Math.PI / 180;
const axisOf = cone => unit(cone.top.map((v, i) => v - cone.base[i]));

/** Poses at `time` seconds for cone speeds in deg/s (left negative, right positive). */
export function foldPoses(time, left, right) {
  const t = Math.min(Math.max(time, 0), DURATION), press = WHEEL_DROP * Math.min(t / PUSH_TIME, 1), folding = Math.max(t - PUSH_TIME, 0);
  const crease = [0, 0, -press];
  return {
    [id('creaseWheel')]: { move: crease },
    [id('sheetLeft')]: { pivot: [0, 0, 0], axis: [0, 1, 0], angle: rad(COUPLING * Math.abs(left) * folding), move: crease },
    [id('sheetRight')]: { pivot: [0, 0, 0], axis: [0, 1, 0], angle: -rad(COUPLING * Math.abs(right) * folding), move: crease },
    [id('leftCone')]: { pivot: CONES.left.base, axis: axisOf(CONES.left), angle: rad(left * t) },
    [id('rightCone')]: { pivot: CONES.right.base, axis: axisOf(CONES.right), angle: rad(right * t) },
  };
}

/** The playback clock: 0 to 3 s over four seconds, then a one second hold before it starts again. */
export const loopTime = elapsedMs => Math.min(DURATION, ((elapsedMs / 1000) % 5) * 0.75);
