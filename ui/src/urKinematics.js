// Forward kinematics of a Universal Robots arm from its DH lengths (metres): the same maths as mtstudio/robotics/twin.py.
// Frames are 4x4 row-major arrays; the base frame has z up and the arm stretched along -X at the zero pose, like the MT models.

const multiply = (a, b) => a.map((row, i) => b[0].map((_, j) => row.reduce((sum, _x, k) => sum + a[i][k] * b[k][j], 0)));

const link = (theta, d, a, alpha) => {
  const ct = Math.cos(theta), st = Math.sin(theta), ca = Math.cos(alpha), sa = Math.sin(alpha);
  return [[ct, -st * ca, st * sa, a * ct], [st, ct * ca, -ct * sa, a * st], [0, sa, ca, d], [0, 0, 0, 1]];
};

// frames[0] is the base; frames[i] is the frame after joint i. Joint i turns about the z axis of frames[i - 1].
export function jointFrames(arm, q) {
  const rows = [[arm.d1, 0, Math.PI / 2], [0, arm.a2, 0], [0, arm.a3, 0], [arm.d4, 0, Math.PI / 2], [arm.d5, 0, -Math.PI / 2], [arm.d6, 0, 0]];
  let frame = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]];
  const frames = [frame];
  rows.forEach(([d, a, alpha], i) => { frame = multiply(frame, link(q[i] || 0, d, a, alpha)); frames.push(frame); });
  return frames;
}

export const origin = frame => [frame[0][3], frame[1][3], frame[2][3]];
export const column = (frame, index) => [frame[0][index], frame[1][index], frame[2][index]];

export const ARM_NAMES = ['UR10e', 'UR15'];
export const JOINT_NAMES = ['Base', 'Shoulder', 'Elbow', 'Wrist 1', 'Wrist 2', 'Wrist 3'];
export const toDegrees = radians => radians * 180 / Math.PI;
