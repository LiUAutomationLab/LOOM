import { pickToken } from './moduleCommands.js';

// Component pattern and Rigid / flexible (Assemble > Components). Component pattern: the answer typed in the Browser's question, "count, dx, dy, dz" (mm), read into the
// component.pattern command's params. Audit AS-015 (2026-12-08).

// { count, dx, dy, dz } from "3, 50, 0, 0" (spaces or semicolons also part the numbers; missing steps are 0), or null when it cannot be a
// pattern: fewer than 2 in all, or no step at all.
export function patternStep(text) {
  // "edge" in the answer: the axis or the way is the next click in the 3D view (Audit AS-015, 2026-12-09): "6 round edge", "4, 90 deg, edge" turn
  // round the edge, hole or round face clicked; "3, 50, edge" is a row of 3, 50 mm apart, along the straight edge clicked
  if (/\bedge\b/i.test(String(text || ''))) return patternByClick(text);
  if (/deg|°|\bround\b/i.test(String(text || ''))) return patternRound(text);   // a circular pattern (Audit AS-015 round 3)
  const numbers = String(text || '').split(/[,;\s]+/).filter(Boolean).map(Number);
  if (!numbers.length || numbers.some(value => !Number.isFinite(value))) return null;
  const [count, dx = 0, dy = 0, dz = 0] = numbers;
  if (!Number.isInteger(count) || count < 2 || !(dx || dy || dz)) return null;
  return { count, dx, dy, dz };
}

// A sub-assembly is flexible when one of its inputs reads a parameter lifted for it by component.flexible: `legs.fold = inputs.legs_fold`
// (Audit AS-014, 2026-12-08). The Rigid / flexible command turns it the other way.
export function isFlexible(module) {
  const name = module?.name;
  if (!name) return false;
  return Object.entries(module.bindings || {}).some(([port, text]) => String(text ?? '').trim() === `inputs.${name}_${port}`);
}

// A circular pattern: "6, 60 deg" (count and the turn between copies), "6 round" (evenly round), with the centre of the vertical axis after it in mm:
// "4, 90 deg, 50, 30". { count, kind: 'circular', angle, cx, cy } or null. Audit AS-015 round 3 (2026-12-09).
export function patternRound(text) {
  const words = String(text || '').replace(/°/g, ' deg').replace(/\bround\b/i, ' 0 deg').split(/[,;]+|\s+(?![dD]eg)/).map(word => word.trim()).filter(Boolean);
  const numbers = words.map(word => Number(word.replace(/\s*deg$/i, '')));
  if (!numbers.length || numbers.some(value => !Number.isFinite(value))) return null;
  const [count, angle = 0, cx = 0, cy = 0] = numbers;
  if (!Number.isInteger(count) || count < 2 || Math.abs(angle) >= 360) return null;
  return { count, kind: 'circular', angle, cx, cy };
}

// A pattern whose axis (round) or way (row) is a click: { count, kind: 'circular', angle, click: 'axis' } or { count, spacing, click: 'along' }, or null.
export function patternByClick(text) {
  const rest = String(text || '').replace(/\bedge\b/ig, ' ').replace(/[,;\s]+$/, '');
  if (/deg|°|\bround\b/i.test(rest)) {
    const round = patternRound(rest);
    return round ? { count: round.count, kind: 'circular', angle: round.angle, click: 'axis' } : null;
  }
  const numbers = rest.split(/[,;\s]+/).filter(Boolean).map(Number);
  if (numbers.length !== 2 || numbers.some(value => !Number.isFinite(value))) return null;
  const [count, spacing] = numbers;
  return Number.isInteger(count) && count >= 2 && spacing ? { count, spacing, click: 'along' } : null;
}

// The component.pattern params once the click is in: the axis as a pick on the body clicked, or the way along the edge clicked (its direction).
// null when the click cannot give it (no direction from the edge, no body under an axis click).
export function clickedPatternParams(step, detail, body) {
  const { click, ...rest } = step || {};
  const point = detail?.point, direction = detail?.direction;
  if (click === 'along') {
    if (detail?.kind !== 'edge' || !Array.isArray(direction) || !(Math.hypot(...direction) > 0)) return null;
    return { ...rest, along: direction.map(Number) };
  }
  if (click === 'axis') {
    if (!Array.isArray(point) || !body) return null;
    return { ...rest, axisAt: pickToken(point, Array.isArray(direction) ? direction : undefined), axisBody: body };
  }
  return null;
}

// The next click in the 3D view, once: onPick(detail) gets it, Escape calls onCancel. Returns a stop function. The view picks while it waits.
export function pickOnce(onPick, onCancel = () => {}) {
  const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
  const stop = () => { window.removeEventListener('mt-point-picked', got); window.removeEventListener('keydown', key); fire('mt-pick-points', { active: false }); };
  const got = event => { stop(); onPick(event.detail || {}); };
  const key = event => { if (event.key === 'Escape') { stop(); onCancel(); } };
  window.addEventListener('mt-point-picked', got); window.addEventListener('keydown', key);
  fire('mt-pick-points', { active: true });
  return stop;
}

// Mirror component: "YZ", "XZ" or "XY", then how far out along its normal in mm ("YZ, 10"). { plane, offset } or null. AS-015 round 3.
export function mirrorPlane(text) {
  const [plane = '', offset = '0'] = String(text || '').split(/[,;\s]+/).filter(Boolean);
  const upper = plane.toUpperCase(), value = Number(offset);
  return ['YZ', 'XZ', 'XY'].includes(upper) && Number.isFinite(value) ? { plane: upper, offset: value } : null;
}
