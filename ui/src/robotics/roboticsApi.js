// How the Robotics panel talks to the server (mtstudio/studio/studio_robotics.py) and to the 3D view. Lengths are metres on the wire and
// millimetres on screen; angles are degrees on both. Pure helpers are exported for the tests (ui/test-robotics.mjs).
import { api } from '../model.js';
import { poseOf } from '../motion/motionPose.js';
import { quatMatrix } from './roboticsViewport.js';

export const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
export const overlay = detail => fire('mt-robotics-overlay', detail);

/** One quick tool: POST /api/robotics/<tool>. */
export const call = (tool, body = {}) => api(`/api/robotics/${tool}`, { method: 'POST', body: JSON.stringify(body) }, true);

/** A slow tool as a job: start it, ask how it goes until it is done. `stage(text)` gets the progress line; `live()` false stops the asking. */
export async function job(tool, body = {}, stage = () => {}, live = () => true) {
  const started = await call('job/start', { ...body, tool });
  for (;;) {
    await new Promise(resolve => window.setTimeout(resolve, 350));
    if (!live()) throw new Error('replaced');
    const state = await api('/api/robotics/job/status', {}, true);
    if (state.ticket !== started.ticket) throw new Error('replaced');
    if (state.state === 'done') return state.result;
    if (state.state === 'failed') throw new Error(state.error || 'The run failed');
    if (state.state === 'stopped') throw new Error('Stopped');
    stage(state.stage || '');
  }
}
export const stopJob = () => call('job/cancel', {}).catch(() => {});

// ---------------------------------------------------------------- numbers on screen
export const mm = metres => Math.round(Number(metres) * 1e5) / 100;      // 0.01 mm
export const metres = millimetres => Number(millimetres) / 1000;
/** A number with at most `digits` decimals and no zeros after them: 1.50 is "1.5", 2.0 is "2". Zeros before the point stay (1370 is not "137", 0 is not ""). */
export const fixed = (value, digits = 1) => (Number.isFinite(Number(value)) ? Number(value).toFixed(digits).replace(/(\.\d*?)0+$/, '$1').replace(/\.$/, '').replace(/^-0$/, '0') : '');
/** "12.5 mm", "1.2 m": a length in metres the way a person reads it. */
export const lengthText = value => (value === null || value === undefined || !Number.isFinite(Number(value)) ? '' : Math.abs(value) >= 10 ? `${fixed(value, 1)} m` : `${fixed(value * 1000, Math.abs(value) < 0.1 ? 1 : 0)} mm`);
/** "512 bytes", "8.4 kB", "186 kB", "2.3 MB": the size of a file. */
export const sizeText = bytes => (!Number.isFinite(Number(bytes)) ? '' : bytes < 1000 ? `${Math.round(bytes)} bytes` : bytes < 1e6 ? `${fixed(bytes / 1000, bytes < 1e4 ? 1 : 0)} kB` : `${fixed(bytes / 1e6, 1)} MB`);
/** "7.7 kg", "163.5 t": a mass the way a person reads it. */
export const massText = kg => (!Number.isFinite(Number(kg)) ? '' : Math.abs(kg) >= 1000 ? `${fixed(kg / 1000, 1)} t` : `${fixed(kg, 2)} kg`);
export const timeText = seconds => (Number.isFinite(Number(seconds)) ? `${fixed(seconds, seconds < 10 ? 2 : 1)} s` : '');
export const shareText = share => (Number.isFinite(Number(share)) ? `${Math.round(share * 100)} %` : '');
/** A number box's text as a number, or null when it is empty or not a number (so the page can say which box is wrong). */
export function numberOf(text) {
  if (text === '' || text === null || text === undefined) return null;
  const value = Number(String(text).replace(',', '.'));
  return Number.isFinite(value) ? value : null;
}
/** Three boxes ("x", "y", "z" in mm) as metres, or null when one is not a number. */
export function pointOf(texts) {
  const values = (texts || []).map(numberOf);
  return values.length === 3 && values.every(value => value !== null) ? values.map(metres) : null;
}
export const pointTexts = point => (point || [0, 0, 0]).map(value => String(mm(value)));

// ---------------------------------------------------------------- the picture
/** { mesh id: pose } for the 3D view from a server pose list ([[qw, qx, qy, qz, x, y, z] per moving body]) and its bodies. */
export function partPoses(bodies, poses) {
  if (!bodies || !poses) return null;
  const out = {};
  bodies.forEach((body, i) => { if (!poses[i]) return; const pose = poseOf(poses[i]); (body.parts || []).forEach(id => { out[id] = pose; }); });
  return out;
}
export const showPose = (bodies, poses) => fire('mt-body-pose', { poses: partPoses(bodies, poses) });

/** The frame of a run at `time`: its index (the last frame at or before it). Frames are [t, ...]. */
export function frameAt(frames, time) {
  if (!frames?.length) return -1;
  let low = 0, high = frames.length - 1;
  if (time >= frames[high][0]) return high;
  while (high - low > 1) { const mid = (low + high) >> 1; if (frames[mid][0] <= time) low = mid; else high = mid; }
  return low;
}

/** What stands in the station as overlay layers: the things, the floor, targets and sensors. `moved` is { name: [qw, qx, qy, qz, x, y, z] } for things a run carries. */
export function stationLayers(station, { moved = null, held = [], targets = true, sensors = false, marks = {} } = {}) {
  if (!station) return { shapes: null, frames: null, floor: null };
  const scene = station.scene || {};
  const shapes = (scene.objects || []).map(thing => {
    const pose = moved?.[thing.name];
    return pose ? { ...thing, at: pose.slice(4, 7), rotation: quatMatrix(pose.slice(0, 4)), rpy: undefined, held: held.includes(thing.name) } : { ...thing, held: held.includes(thing.name) };
  });
  const frames = [];
  const named = targetLabels(station.targets);
  if (targets) for (const target of station.targets || []) {
    frames.push({ at: target.position, approach: target.approach || undefined, label: named(target.name), tone: marks[target.name] === false ? 'bad' : marks[target.name] ? 'good' : 'target' });
  }
  if (sensors) for (const sensor of station.sensors || []) if (!sensor.on) frames.push({ at: sensor.at, label: sensor.name, tone: 'sensor', approach: undefined });
  return { shapes, frames, floor: typeof scene.floor === 'number' ? scene.floor : null };
}
/** "pick and place: above pick" -> "above pick": the part of a made name that tells its targets apart. */
export const shortName = name => { const text = String(name || ''); const cut = text.lastIndexOf(': '); return cut > 0 ? text.slice(cut + 2) : text; };
/** How the targets of a station are named on screen: the short name where no other target has the same one, else the whole name, so a list never
 * shows two rows that read alike ("place" of the person and "pick and place: place" of a written program). Returns name -> label. */
export function targetLabels(targets) {
  const count = new Map();
  for (const row of targets || []) { const short = shortName(row.name); count.set(short, (count.get(short) || 0) + 1); }
  return name => { const short = shortName(name); return count.get(short) > 1 ? String(name || '') : short; };
}

/** A name not taken yet: "pose", "pose 2", "pose 3". */
export function freeName(base, taken) {
  const names = new Set(taken || []);
  if (!names.has(base)) return base;
  for (let n = 2; ; n += 1) if (!names.has(`${base} ${n}`)) return `${base} ${n}`;
}

/** Save a file the server sent ({ name, base64 }) to the person's downloads. */
export function saveFile(file) {
  const bytes = Uint8Array.from(atob(file.base64), c => c.charCodeAt(0));
  saveBlob(new Blob([bytes], { type: 'application/zip' }), file.name);
}
export function saveText(name, text) { saveBlob(new Blob([text], { type: 'text/plain;charset=utf-8' }), name); }
function saveBlob(blob, name) {
  const link = document.createElement('a'), url = URL.createObjectURL(blob);
  link.href = url; link.download = name; document.body.appendChild(link); link.click(); link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** The points of a polyline scaled into a plot: "x,y x,y". `rows` are [x, y]. */
export function plotLine(rows, width, height, pad = 6, range = null) {
  if (!rows?.length) return { line: '', low: 0, high: 0 };
  const xs = rows.map(row => row[0]), ys = rows.map(row => row[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), low = range ? range[0] : Math.min(...ys), high = range ? range[1] : Math.max(...ys);
  const x = value => pad + (value - x0) / ((x1 - x0) || 1) * (width - 2 * pad), y = value => height - pad - (value - low) / ((high - low) || 1) * (height - 2 * pad);
  return { line: rows.map(row => `${x(row[0]).toFixed(1)},${y(row[1]).toFixed(1)}`).join(' '), low, high, x, y };
}
