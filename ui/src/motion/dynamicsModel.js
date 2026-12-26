// Simulation > Dynamics > Joint forces: the sums behind the panel (DynamicsPanel.jsx). The server works in metres, newtons, seconds and radians
// (mtstudio/motion/dynamics.py); the panel shows mm, degrees and turns a minute. A field left empty is zero: no stiffness or friction is made up.
export const EMPTY = { duration: '2', gravity: true, contact: false, motors: [], loads: [], springs: [], joints: [] };
export const newRow = {
  motors: joint => ({ joint, speed: '', limit: '' }),
  loads: () => ({ pick: null, kind: 'force', frame: 'world', vector: ['', '', ''], from: '', to: '' }),
  springs: () => ({ a: null, b: null, stiffness: '', damping: '', length: '' }),
  joints: joint => ({ joint, stiffness: '', damping: '', friction: '', rest: '' }),
};

const TURN = Math.PI / 180, RPM = Math.PI / 30;
/** What one unit in the panel is on the server, for a hinge and for a slide. */
const UNITS = { revolute: { speed: RPM, limit: 1, stiffness: 1 / TURN, damping: 1 / TURN, friction: 1, rest: TURN }, slider: { speed: 1e-3, limit: 1, stiffness: 1e3, damping: 1e3, friction: 1, rest: 1e-3 } };
export const unitNames = kind => (kind === 'slider' ? { speed: 'mm/s', limit: 'N', stiffness: 'N/mm', damping: 'N s/mm', friction: 'N', rest: 'mm' }
  : { speed: 'rpm', limit: 'N m', stiffness: 'N m/°', damping: 'N m s/°', friction: 'N m', rest: '°' });

const blank = text => String(text ?? '').trim() === '';
const number = text => (blank(text) ? 0 : Number(String(text).replace(',', '.')));
const round = value => Number(Number(value).toPrecision(12));
const end = pick => ({ mesh: pick.body, at: pick.point });

/** The run as the server takes it, or { error }. joints: [{ name, type }] of the model. */
export function dynamicsRequest(set, joints) {
  const kindOf = name => joints.find(row => row.name === name)?.type;
  const duration = number(set.duration);
  if (!(duration >= 0.01 && duration <= 30)) return { error: 'Give a time from 0.01 to 30 s' };
  const params = { duration, gravity: Boolean(set.gravity), contact: Boolean(set.contact), motors: [], loads: [], springs: [], joints: [] };
  const wrong = values => values.some(value => !Number.isFinite(value));
  for (const row of set.motors) {
    const unit = UNITS[kindOf(row.joint)];
    if (!unit) return { error: 'Choose a joint for each motor' };
    if (blank(row.speed) || wrong([number(row.speed), number(row.limit)]) || number(row.limit) < 0) return { error: 'Give each motor a speed, and a limit or nothing' };
    params.motors.push({ joint: row.joint, speed: round(number(row.speed) * unit.speed), ...(number(row.limit) ? { limit: number(row.limit) } : {}) });
  }
  for (const row of set.loads) {
    const vector = row.vector.map(number), from = number(row.from), to = blank(row.to) ? null : number(row.to);
    if (!row.pick) return { error: 'Pick where each load acts' };
    if (wrong([...vector, from, to ?? 0]) || !vector.some(Boolean)) return { error: 'Give each load its size along x, y or z' };
    if (from < 0 || (to != null && to <= from)) return { error: 'A load must end after it starts' };
    params.loads.push({ mesh: row.pick.body, at: row.pick.point, kind: row.kind, frame: row.frame, vector, ...(from ? { from } : {}), ...(to != null ? { to } : {}) });
  }
  for (const row of set.springs) {
    const stiffness = number(row.stiffness), damping = number(row.damping), length = number(row.length);
    if (!row.a || !row.b) return { error: 'Pick both ends of each spring' };
    if (wrong([stiffness, damping, length]) || stiffness < 0 || damping < 0 || length < 0 || !(stiffness || damping)) return { error: 'Give each spring a stiffness or a damping' };
    params.springs.push({ a: end(row.a), b: end(row.b), stiffness: round(stiffness * 1e3), damping: round(damping * 1e3), ...(blank(row.length) ? {} : { length: round(length / 1e3) }) });
  }
  for (const row of set.joints) {
    const unit = UNITS[kindOf(row.joint)], keys = ['stiffness', 'damping', 'friction', 'rest'];
    if (!unit) return { error: 'Choose a joint for each joint spring' };
    if (wrong(keys.map(key => number(row[key]))) || keys.slice(0, 3).some(key => number(row[key]) < 0)) return { error: 'Stiffness, damping and friction are zero or more' };
    params.joints.push({ joint: row.joint, ...Object.fromEntries(keys.map(key => [key, round(number(row[key]) * unit[key])])) });
  }
  return { mode: 'forces', params };
}

const text = (value, unit = 1) => (value ? String(Number((value / unit).toPrecision(9))) : '');
/** The panel's settings from a saved study (its data.params), so it opens as it was run; null for another kind of study. */
export function fromStudy(record) {
  const params = record?.data?.params;
  if (record?.values?.kind !== 'forces' || !params) return null;
  const types = Object.fromEntries((record.data.result?.rows || []).map(row => [row.joint, row.type])), unit = name => UNITS[types[name]] || UNITS.revolute;
  const pick = one => ({ body: one.mesh, point: one.at });
  return { duration: String(params.duration ?? 2), gravity: params.gravity !== false, contact: Boolean(params.contact),
    motors: (params.motors || []).map(row => ({ joint: row.joint, speed: text(row.speed, unit(row.joint).speed) || '0', limit: text(row.limit) })),
    loads: (params.loads || []).map(row => ({ pick: pick(row), kind: row.kind, frame: row.frame, vector: row.vector.map(value => text(value)), from: text(row.from), to: text(row.to) })),
    springs: (params.springs || []).map(row => ({ a: pick(row.a), b: pick(row.b), stiffness: text(row.stiffness, 1e3), damping: text(row.damping, 1e3), length: row.length == null ? '' : text(row.length, 1e-3) || '0' })),
    joints: (params.joints || []).map(row => ({ joint: row.joint, ...Object.fromEntries(['stiffness', 'damping', 'friction', 'rest'].map(key => [key, text(row[key], unit(row.joint)[key])])) })) };
}

/** The number of the kept moment nearest `time` (the moments are not evenly spaced: the peaks are kept too). */
export function nearest(times, time) {
  let low = 0, high = times.length - 1;
  while (high - low > 1) { const mid = (low + high) >> 1; if (times[mid] <= time) low = mid; else high = mid; }
  return Math.abs(times[high] - time) < Math.abs(times[low] - time) ? high : low;
}

const COLOURS = ['x', 'y', 'z'], OWN = ['along', 'across 1', 'across 2'];
function graph(key, title, unit, lines) {
  const all = lines.flatMap(line => line.values), low = Math.min(0, ...all), high = Math.max(0, ...all);
  return { key, title, unit, lines, low, high, peak: Math.max(high, -low) };
}
/** The graphs of one joint: the force and torque it carries (directions: 'world' or 'joint'), its motor's torque and power. */
export function graphsOf(result, name, directions = 'world') {
  const row = result?.rows?.find(one => one.joint === name), motor = result?.motors?.find(one => one.joint === name);
  if (!row) return [];
  const own = directions === 'joint', names = own ? OWN : COLOURS, lines = values => names.map((label, k) => ({ name: label, values: values.map(v => v[k]) }));
  const out = [graph('force', 'Force', 'N', lines(own ? row.force_joint : row.force))];
  if (row.torque) out.push(graph('torque', 'Torque', 'N m', lines(own ? row.torque_joint : row.torque)));
  if (motor) out.push(graph('motor', motor.type === 'slider' ? 'Motor force' : 'Motor torque', motor.type === 'slider' ? 'N' : 'N m', [{ name: '', values: motor.torque }]), graph('power', 'Motor power', 'W', [{ name: '', values: motor.power }]));
  return out;
}

/** The picked points in the 3D view: a mark at each load with a line along it, a line for each spring. */
export function sceneOf(set, size = 0.05) {
  const markers = [], lines = [];
  for (const row of set.loads) {
    if (!row.pick?.point) continue;
    markers.push({ at: row.pick.point, color: '#e8590c' });
    const vector = row.vector.map(number), long = Math.hypot(...vector);
    if (row.kind === 'force' && long > 0) lines.push({ points: [row.pick.point, row.pick.point.map((v, k) => v + (vector[k] / long) * size)], color: '#e8590c', width: 2 });
  }
  for (const row of set.springs) {
    for (const one of [row.a, row.b]) if (one?.point) markers.push({ at: one.point, color: '#2f9e44' });
    if (row.a?.point && row.b?.point) lines.push({ points: [row.a.point, row.b.point], color: '#2f9e44', width: 2 });
  }
  return markers.length ? { xray: true, markers, lines } : null;
}
