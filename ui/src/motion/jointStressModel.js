// Simulation > Dynamics > Joint forces > Send to Solid stress: what the section sends and what it draws (JointStress.jsx).
// The server suggests the face of each force and refuses what does not balance (mtstudio/studio/joint_stress.py).
import { t } from '../i18n/index.js';
import { solidOverlay } from '../simulation/frameCheckModel.js';

/** The request for one part at one moment; time null is the moment of its largest joint force. faces: { force name: picked point }. */
export const stressRequest = (path, part, time, faces, leave = [], pressing = {}, bolts = {}, threads = {}) => {
  const cut = Object.values(threads).filter(row => bolts[row.screw]).map(row => ({ screw: row.screw, hole: row.hole }));
  const contact = Object.values(pressing).map(row => ({ a: row.a, b: row.b, friction: frictionOf(row.friction) }));
  const tight = Object.entries(bolts).map(([key, row]) => (row.torqued ? { part: key, torque: above(row.torque), diameter: above(row.diameter), k: above(row.k) } : { part: key, force: above(row.force) }));
  return { path, part, ...(time == null ? {} : { time }), faces, ...(leave.length ? { leave } : {}), ...(contact.length ? { contact } : {}), ...(tight.length ? { bolts: tight } : {}), ...(cut.length ? { threads: cut } : {}) };
};

/** The friction value a person typed, with a point or a comma; null when it is not a number from 0 to 5. */
export const frictionOf = text => { const value = String(text ?? '').trim().replace(',', '.'); return /^\d*\.?\d+$/.test(value) && Number(value) <= 5 ? Number(value) : null; };
/** A number above 0 a person typed, with a point or a comma; null when it is not one. */
export const above = text => { const value = String(text ?? '').trim().replace(',', '.'); return /^\d*\.?\d+$/.test(value) && Number(value) > 0 ? Number(value) : null; };
/** The tightening force of a bolt in N: as typed, or F = T / (K d) from a typed torque (N m), diameter (mm) and K. null until everything is typed. */
export const boltForce = row => { const [torque, wide, k] = [above(row.torque), above(row.diameter), above(row.k)]; return !row.torqued ? above(row.force) : torque && wide && k ? 1000 * torque / (k * wide) : null; };
export const pairKey = row => `${row.a}|${row.b}`;
export const threadKey = row => `${row.screw}|${row.hole}`;
/** What a screw drawn larger than its threaded hole shares with it, in words. */
export const threadText = row => t('{hole}: a {screw} mm thread in a {drilled} mm hole, over {length} mm, overlaps by {size} mm³', { hole: row.labels[1], screw: three(row.screw_mm), drilled: three(row.hole_mm), length: three(row.length_mm), size: three(row.mm3) });

/** What a pair in contact does, in words. */
export function pairText(row) {
  if (row.state === 'open') return t('open, carries nothing, gap {gap} mm', { gap: three(row.gap_mm) });
  const part = row.whole_mm2 ? Math.round(100 * Math.min(row.area_mm2 / row.whole_mm2, 1)) : null;
  const area = part == null ? t('presses on {area} mm²', { area: three(row.area_mm2) }) : part >= 100 ? t('presses on all of it') : t('presses on {part} % of it', { part: part < 1 ? '<1' : part });
  return [area, ...(row.friction ? [row.state === 'slides' ? t('slides {slip} mm', { slip: three(row.slip_mm) }) : t('does not slide')] : []), ...(row.gap_mm > 1e-5 ? [t('gap up to {gap} mm', { gap: three(row.gap_mm) })] : [])].join(', ');
}

/** What a tightened bolt carries, in words. */
export const boltText = row => [t('{force} N after tightening', { force: three(row.tightened_n) }), t('average shank stress {stress} MPa', { stress: three(row.stress_mpa) }), t('bending {stress} MPa', { stress: three(row.bending_mpa) })].join(', ');

/** The faces the forces go in at, each marked with its force; the picked one stands out. */
export function facesOverlay(setup, chosen = '') {
  if (!setup) return null;
  const rows = setup.forces.filter(row => row.face);
  return { xray: true, lines: [], legend: { type: 'classes', classes: [{ color: '#4c8bf5' }, { color: '#e8590c' }] },
    meshes: rows.map(row => ({ body: row.face.part || setup.part, ...row.face.picture, values: row.face.picture.positions.filter((_, i) => i % 3 === 0).map(() => (row.name === chosen ? 1 : 0)) })),
    markers: rows.map(row => ({ at: row.face.at, label: row.name, color: row.name === chosen ? '#e8590c' : '#1d4ed8', size: 1.2 })) };
}

/** The stress on the part, with the joints named where their forces go in. */
export const stressOverlay = (answer, show) => ({ ...solidOverlay({ ...answer, loads: [] }, show) });

/** What the server says of a face or asks for, in the language of the app. */
export function said(text) {
  const face = /^(hole|pin) of ([\d.e-]+) mm$/.exec(text || ''), many = /^(\d+) round faces could carry this joint \((.+)\)\. Pick the right one\.$/.exec(text || '');
  if (face) return t(`${face[1]} of {d} mm`, { d: face[2] });
  if (many) return t('{n} round faces could carry this joint ({faces}). Pick the right one.', { n: many[1], faces: many[2].split(', ').map(said).join(', ') });
  return t(text || '');
}

/** A size with three figures: 1230, 12.3, 0.0123. */
export const three = value => (value ? String(Number(Number(value).toPrecision(3))) : '0');
export const size = vector => Math.hypot(...(vector || [0]));

/** Why a group cannot be solved as it is, from how its parts meet (/glue); empty when it can. */
export function meetText(found) {
  if (!found?.stopped) return '';
  const four = rows => `${rows.slice(0, 4).join('; ')}${rows.length > 4 ? `; ${t('{n} more', { n: rows.length - 4 })}` : ''}`;
  const words = [];
  if (found.overlaps?.length) words.push(t('Parts overlap: {parts}. In the model, move or resize one of the two until they only touch, or cut one out of the other. Or leave one of the two out.', { parts: four(found.overlaps.map(row => t('{a} and {b} by {size} mm³', { a: row.labels[0], b: row.labels[1], size: three(row.mm3) }))) }));
  const open = (found.threads || []).filter(row => !row.confirmed);
  if (open.length) words.push(t('Screws drawn larger than their holes, as threads are: {parts}. Mark each screw as a bolt and confirm its thread, or leave it out.', { parts: four(open.map(row => t('{a} in {b}', { a: row.labels[0], b: row.labels[1] }))) }));
  if (found.apart?.length) words.push(t('Parts that do not touch the rest: {parts}. In the model, move or resize each until its faces touch the rest, or add the part that holds it. Or leave it out: its mass is kept.', { parts: four(found.apart.map(row => (row.gap_mm > 1e-6 ? t('{part} ({gap} mm away)', { part: row.label, gap: three(row.gap_mm) }) : t('{part} (only an edge or a point)', { part: row.label })))) }));
  if (words.length) return words.join(' ');
  if (found.free_gb != null) return t('This run needs about {need} GB of memory and {free} GB is free. Close other programs, or leave out small parts.', { need: found.gb, free: found.free_gb });
  if (found.why) return t('This group could not be meshed on this computer. {why} Leaving out small parts can help.', { why: found.why });
  return found.stopped;
}

/** What a group's run will take, said before it starts. */
export const sizeText = found => t('Up to {n} elements, about {time} min and {gb} GB of memory.', { n: found.elements.toLocaleString('en').replace(/,/g, ' '), time: Math.max(1, Math.round(found.minutes)), gb: found.gb });
