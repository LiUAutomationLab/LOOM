// Analysis > Strength > Frame check: the pure part of the panel (audit SIM-002, SIM-003). The server solves the frame
// (mtstudio/studio/studio_simulation.py); this module turns its answer into an Inspect overlay (analysisOverlays.js) and the
// panel's words. Model metres and newtons throughout; the panel shows millimetres.

import { t } from '../i18n/index.js';
export const FIXITIES = [['fixed', 'Fixed'], ['pinned', 'Pinned'], ['roller_x', 'Roller along X'], ['roller_y', 'Roller along Y'], ['roller_z', 'Roller along Z']];
export const SHOW = [['use', 'Use of the material'], ['deformed', 'Deformed shape'], ['buckling', 'Buckling shape']];

// Use of the material (stress over yield), on the usual blue-to-red scale from nothing to yield: red is at or over yield.
export const USE_LEGEND = { type: 'range', min: 0, max: 1 };
// The same scale in words, for the lines drawn when the model is too big to colour.
export const USE_BANDS = [{ upto: 0.5, color: '#3a9d5d', label: 'under 50 %' }, { upto: 0.8, color: '#8fbf3f', label: '50-80 %' },
  { upto: 1.0, color: '#e8b030', label: '80-100 %' }, { upto: null, color: '#d64534', label: 'over yield' }];

export function useColor(use) {
  if (use === null || use === undefined || !Number.isFinite(use)) return '#9aa0a6';
  return USE_BANDS.find(band => band.upto === null || use <= band.upto).color;
}

const add = (a, b, k) => [a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2]];
const norm = v => Math.hypot(v[0], v[1], v[2]);

/** A scale that shows the largest displacement as about a tenth of the frame's size, and the words for it. */
export function shapeScale(nodes, moves) {
  if (!nodes?.length) return 1;
  const lo = [0, 1, 2].map(i => Math.min(...nodes.map(n => n[i]))), hi = [0, 1, 2].map(i => Math.max(...nodes.map(n => n[i])));
  const size = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], 1e-6);
  const most = Math.max(...moves.map(norm), 0);
  return most > 0 ? 0.1 * size / most : 1;
}

/** The overlay for one answer and what to show: lines per member piece, markers for supports, loads and reactions. */
export function frameOverlay(answer, show = 'use', picked = []) {
  if (!answer) return pickOverlay(picked);
  const { nodes, members } = answer;
  const lines = [], markers = [];
  if (show === 'use') {   // the solids coloured by use; the lines too when the model was too big to colour
    if (!answer.surface?.length) for (const m of members) lines.push({ points: [nodes[m.a], nodes[m.b]], color: useColor(m.use), width: 4 });
  } else if (show === 'deformed') {
    const k = shapeScale(nodes, answer.displacements);
    for (const m of members) {
      lines.push({ points: [nodes[m.a], nodes[m.b]], color: '#9aa0a6', width: 1 });
      lines.push({ points: [add(nodes[m.a], answer.displacements[m.a], k), add(nodes[m.b], answer.displacements[m.b], k)], color: '#2f6fdf', width: 3 });
    }
  } else if (show === 'buckling' && answer.buckling?.nodes?.length) {
    const rows = answer.buckling.nodes, k = shapeScale(rows.map(r => r.slice(0, 3)), rows.map(r => r.slice(3)));
    for (const m of members) lines.push({ points: [nodes[m.a], nodes[m.b]], color: '#9aa0a6', width: 1 });
    for (const [a, b] of answer.buckling.edges) lines.push({ points: [add(rows[a], rows[a].slice(3), k), add(rows[b], rows[b].slice(3), k)], color: '#c2410c', width: 3 });
  }
  for (const s of answer.supports || []) markers.push({ at: s.at, label: s.fixity || 'support', color: '#1d4ed8', size: 1.4 });
  for (const l of answer.loads || []) markers.push({ at: l.at, label: `${forceText(l.force)}`, color: '#b91c1c', size: 1.4 });
  const summary = answer.summary;
  if (summary?.max_deflection_at && show === 'deformed') markers.push({ at: summary.max_deflection_at, label: `max ${(summary.max_deflection_m * 1000).toFixed(2)} mm`, color: '#2f6fdf' });
  const meshes = show === 'use' ? answer.surface || [] : [];
  return { meshes, lines, markers, xray: true, legend: show === 'use' ? USE_LEGEND : null };
}

/** Before a run: the points picked so far. */
export function pickOverlay(picked) {
  return picked.length ? { lines: [], markers: picked.map(p => ({ at: p.at, label: p.kind === 'support' ? (p.fixity || 'support') : pickText(p), color: p.kind === 'support' ? '#1d4ed8' : '#b91c1c', size: 1.4 })) } : null;
}

export function forceText(force) {
  const [x, y, z] = force || [0, 0, 0];
  const size = Math.hypot(x, y, z);
  return `${size.toFixed(size < 10 ? 1 : 0)} N`;
}

/** The load case the panel's picks make, in the form harness/loadcases.json keeps. */
export function caseFromPicks(picked, gravity, factor = 1) {
  const supports = picked.filter(p => p.kind === 'support').map(p => ({ at: p.at, fixity: p.fixity || 'fixed' }));
  const loads = picked.filter(p => p.kind === 'load').map(p => ({ at: p.at, force: p.force, ...(p.moment ? { moment: p.moment } : {}) }));
  const out = { supports, loads, gravity: Boolean(gravity) };
  if (factor !== 1) out.factor = factor;
  return out;
}

/** The headline: the safety factor and what sets it, in plain words. */
export function verdict(summary) {
  if (!summary) return '';
  const sf = summary.safety_factor;
  const what = summary.governs === 'buckling' ? `buckling of ${summary.buckling_member}` : `yield in ${summary.max_von_mises_member}`;
  const word = sf >= 1.5 ? 'Holds' : sf >= 1 ? 'Holds, with little margin' : 'Fails';
  return `${word}: safety factor ${sf.toFixed(2)}, set by ${what}.`;
}

/** The point on the nearest member centre line: a click lands on a member's skin, the solver works on its axis. */
export function snapToLines(point, lines) {
  let best = null, at = point;
  for (const [a, b] of lines || []) {
    const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], dd = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
    const t = dd > 0 ? Math.min(1, Math.max(0, ((point[0] - a[0]) * d[0] + (point[1] - a[1]) * d[1] + (point[2] - a[2]) * d[2]) / dd)) : 0;
    const q = [a[0] + d[0] * t, a[1] + d[1] * t, a[2] + d[2] * t], gap = Math.hypot(point[0] - q[0], point[1] - q[1], point[2] - q[2]);
    if (best === null || gap < best) { best = gap; at = q; }
  }
  return at;
}

// ---- Solid stress (audit SIM-042): the same panel on a voxel finite element answer ----
export const SOLVERS = [['quick', 'Quick: cubes, seconds'], ['fitted', 'Fitted mesh: exact shape, slower']];

/** Said when the peak stress of a fitted run still moves between the two meshes, or is at the edge of a support. */
export const changeText = summary => summary.peak_at_support && Math.abs(summary.peak_change) <= 0.05 ? 'The peak stress is at a support, where it has no true value. Read the stress a little away from it.'
  : `The peak stress has not settled: it changed by ${Math.abs(summary.peak_change * 100).toFixed(0)} % between the two meshes (limit 5 %). Do not rely on it yet; the notes say why.`;

export const SOLID_SHOW = [['stress', 'Stress (von Mises)'], ['deformed', 'Deformed shape']];

/** The overlay for a Solid stress answer: the part's own surface coloured by stress, on its place or moved by the scaled displacement. */
export function solidOverlay(answer, show = 'stress', picked = []) {
  if (!answer) return pickOverlay(picked);
  const markers = [];
  for (const s of answer.supports || []) markers.push({ at: s.at, label: 'held', color: '#1d4ed8', size: 1.4 });
  for (const l of answer.loads || []) markers.push({ at: l.at, label: forceText(l.force), color: '#b91c1c', size: 1.4 });
  const summary = answer.summary;
  if (summary?.max_von_mises_at && show === 'stress') markers.push({ at: summary.max_von_mises_at, label: `max ${stressText(summary.max_von_mises_mpa)} MPa`, color: '#b91c1c' });
  return { meshes: show === 'deformed' ? answer.deformed : answer.surface, lines: [], markers, xray: true, legend: stressLegend(answer) };
}

export const stressLegend = answer => ({ type: 'range', min: 0, max: Math.max(answer?.max_legend_mpa || 0, 1e-6) });

/** A stress in MPa: one decimal, or two figures when it is small, so a light load does not read as none. */
export const stressText = mpa => (mpa > 0 && mpa < 1 ? String(Number(mpa.toPrecision(2))) : mpa.toFixed(1));

/** The headline of a Solid stress run. */
export function solidVerdict(summary) {
  if (!summary) return '';
  const sf = summary.safety_factor;
  if (sf === null || sf === undefined) return t('Most stress {stress} MPa (no yield strength known for the material).', { stress: stressText(summary.max_von_mises_mpa) });
  const word = sf >= 1.5 ? 'Holds' : sf >= 1 ? 'Holds, with little margin' : 'Yields';
  return t('{word}: safety factor {factor} against yield, most stress {stress} MPa.', { word: t(word), factor: sf >= 100 ? sf.toFixed(0) : sf.toFixed(2), stress: stressText(summary.max_von_mises_mpa) });
}

/** The case the picks make for a solid: each pick keeps the face it was on (its normal) and how far it reaches. */
export function solidCaseFromPicks(picked, gravity, factor = 1) {
  const region = p => ({ ...(p.normal ? { normal: p.normal } : {}), ...(p.radius ? { radius: p.radius } : {}) });
  const supports = picked.filter(p => p.kind === 'support').map(p => ({ at: p.at, fixity: p.fixity || 'fixed', ...region(p) }));
  const loads = picked.filter(p => p.kind === 'load').map(p => ({ at: p.at, force: p.force, ...region(p) }));
  const out = { supports, loads, gravity: Boolean(gravity) };
  if (factor !== 1) out.factor = factor;
  return out;
}

/** A picked load in words: its force, and its moment when it has one (a joint's torque from Motion). */
export const pickText = p => [p.force?.some(v => v) ? `${forceText(p.force)}` : '', p.moment?.some(v => v) ? `${Math.hypot(...p.moment).toFixed(1)} N m` : ''].filter(Boolean).join(' + ') || '0 N';

// Picks handed over from another panel (Motion > Sweep > Check this joint, audit SIM-017): the next Frame check that opens starts with them.
let handed = null;
export function handPicks(picks) { handed = picks; }
export function takePicks() { const out = handed; handed = null; return out || []; }

/** The load a joint's peak torque puts on the parts it joins: a moment about its axis at its place, for a revolute joint; a force along it for a slider. */
export function jointPick(joint, peak) {
  const axis = joint.axis || [0, 0, 1], size = Math.hypot(...axis) || 1, unit = axis.map(v => v / size);
  const scaled = unit.map(v => Math.round(v * peak * 1000) / 1000);
  return joint.type === 'slider' ? { kind: 'load', at: joint.pos, force: scaled, from: joint.parameter } : { kind: 'load', at: joint.pos, force: [0, 0, 0], moment: scaled, from: joint.parameter };
}
