// Simulation > Motion > By hand: the sums behind the panel (TryItPanel.jsx). It takes the open model apart with one slider and moves its joints by hand.
// Only the picture moves (mt-body-pose): nothing is built again and the file is not touched. Lengths are metres, angles radians.
import { posesOf } from '../explodedViews.js';

const IDENTITY = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]];
const multiply = (a, b) => [0, 1, 2].map(i => [0, 1, 2, 3].map(j => a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] + (j === 3 ? a[i][3] : 0)));
const clamp = (value, low, high) => Math.min(high ?? Infinity, Math.max(low ?? -Infinity, value));
const centre = box => [0, 1, 2].map(i => (box[i] + box[i + 3]) / 2);
const union = boxes => [0, 1, 2, 3, 4, 5].map(i => (i < 3 ? Math.min : Math.max)(...boxes.map(box => box[i])));
const SPREAD = 1.1;        // how far things move out, as a share of their distance from the middle
const GAP = 0.12;          // things with the same middle go up one after another by this share of the whole

/** The parts that belong together: the component (sub-assembly) each body is in, else the output it comes from. */
export function groupsOf(bodies) {
  const groups = new Map();
  for (const body of bodies) {
    if (!body.box) continue;
    const key = body.part || String(body.id).replace(/\[\d+\]$/, '');
    groups.set(key, [...(groups.get(key) || []), body]);
  }
  return groups;
}

// One shift for each box, away from the middle of them all. Boxes whose middle is that middle go up, each a little further.
function spread(boxes) {
  const whole = union(boxes), middle = centre(whole), size = Math.hypot(...[0, 1, 2].map(i => whole[i + 3] - whole[i])) || 1;
  let stacked = 0;
  return boxes.map(box => {
    const away = centre(box).map((v, i) => v - middle[i]);
    if (boxes.length > 1 && Math.hypot(...away) < 0.01 * size) { stacked += 1; return [0, 0, GAP * size * (stacked - 1)]; }
    return away.map(v => v * SPREAD);
  });
}

/** Map(body id -> [x, y, z]) with the model taken apart by `amount` (0 to 1): the sub-assemblies over the first half, the parts of each over the second. */
export function explodeShifts(bodies, amount) {
  const shifts = new Map(), share = clamp(Number(amount) || 0, 0, 1), groups = [...groupsOf(bodies).values()];
  if (!share || !groups.length) return shifts;
  const both = groups.length > 1 && groups.some(group => group.length > 1);
  const first = both ? Math.min(1, share * 2) : share, second = both ? Math.max(0, share * 2 - 1) : share;
  const outer = groups.length > 1 ? spread(groups.map(group => union(group.map(body => body.box)))) : [[0, 0, 0]];
  groups.forEach((group, n) => {
    const inner = group.length > 1 ? spread(group.map(body => body.box)) : [[0, 0, 0]];
    group.forEach((body, m) => shifts.set(body.id, [0, 1, 2].map(i => outer[n][i] * first + inner[m][i] * second)));
  });
  return shifts;
}

/** A turn about, or a slide along, `axis` by `amount`, as a 3 x 4 matrix. */
export function jointMatrix({ type, axis, pos }, amount) {
  if (type === 'slide') return IDENTITY.map((row, i) => [row[0], row[1], row[2], axis[i] * amount]);
  const [x, y, z] = axis, c = Math.cos(amount), s = Math.sin(amount), v = 1 - c;
  const R = [[c + x * x * v, x * y * v - z * s, x * z * v + y * s], [y * x * v + z * s, c + y * y * v, y * z * v - x * s], [z * x * v - y * s, z * y * v + x * s, c + z * z * v]];
  return R.map((row, i) => [...row, pos[i] - row[0] * pos[0] - row[1] * pos[1] - row[2] * pos[2]]);
}

/** A joint's offset from where the model is drawn, kept within its limits. */
export const within = (joint, offset) => clamp(Number(offset) || 0, joint.range?.[0], joint.range?.[1]);

/** Map(body id -> 3 x 4 matrix) with each joint at its offset. `joints` come parents first, so a part's moves are multiplied in that order. */
export function jointMatrices(joints, offsets) {
  const matrices = new Map();
  const add = (id, matrix) => matrices.set(id, multiply(matrices.get(id) || IDENTITY, matrix));
  for (const joint of joints) {
    const offset = within(joint, offsets[joint.parameter]);
    if (!offset) continue;
    const matrix = jointMatrix(joint, offset * joint.ratio);
    for (const id of joint.parts) add(id, matrix);
    for (const rider of joint.riders || []) { const own = jointMatrix(rider, offset * rider.ratio); for (const id of rider.parts) add(id, own); }
  }
  return matrices;
}

/** The 3D view's poses: the joints first, then the parts moved out. null when everything is where it is drawn. */
export function tryPoses(bodies, joints, offsets, amount) {
  const matrices = jointMatrices(joints, offsets);
  for (const [id, shift] of explodeShifts(bodies, amount)) matrices.set(id, (matrices.get(id) || IDENTITY).map((row, i) => [row[0], row[1], row[2], row[3] + shift[i]]));
  return posesOf(matrices);
}

/** What the 3D view needs to drag a part (motionViewport.js): each joint where its parents have taken it. The joint nearest the part comes first. */
export function tryHandles(joints, offsets) {
  const byName = new Map(joints.map(joint => [joint.parameter, joint]));
  return joints.map(joint => {
    let carried = IDENTITY;
    for (let parent = byName.get(joint.parent); parent; parent = byName.get(parent.parent)) carried = multiply(jointMatrix(parent, within(parent, offsets[parent.parameter]) * parent.ratio), carried);
    const riders = new Set((joint.riders || []).flatMap(rider => rider.parts));
    return { parameter: joint.parameter, kind: joint.type === 'slide' ? 'slider' : 'revolute', rate: joint.ratio, value: within(joint, offsets[joint.parameter]), unit: '', live: true,
      min: joint.range?.[0], max: joint.range?.[1], meshes: joint.parts.filter(id => !riders.has(id)),
      axis: carried.map(row => row[0] * joint.axis[0] + row[1] * joint.axis[1] + row[2] * joint.axis[2]),
      point: carried.map(row => row[0] * joint.pos[0] + row[1] * joint.pos[1] + row[2] * joint.pos[2] + row[3]) };
  }).reverse();
}

/** A joint's slider in the units people read: mm or degrees, as the parameter's own value. A joint with no limits gets a turn, or 100 mm, each way. */
export function sliderOf(joint, offset) {
  const turn = joint.unit === 'deg', scale = turn ? 180 / Math.PI : 1000, start = turn ? joint.default : joint.default * 1000, free = turn ? Math.PI : 0.1;
  const tidy = value => Number(value.toFixed(turn ? 1 : 1));
  const [low, high] = [joint.range?.[0] ?? -free, joint.range?.[1] ?? free];
  return { unit: turn ? '°' : 'mm', min: tidy(start + low * scale), max: tidy(start + high * scale), value: tidy(start + (Number(offset) || 0) * scale), offsetOf: value => within(joint, (Number(value) - start) / scale) };
}

/** "seatHeight" as people read it: "Seat height". */
export const nameOf = parameter => { const words = String(parameter).replace(/_/g, ' ').replace(/([a-z\d])([A-Z])/g, '$1 $2').toLowerCase(); return words.charAt(0).toUpperCase() + words.slice(1); };
