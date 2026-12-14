// Play an exploded view (Manage > Exploded views): the frames a Play button steps through. Audit AS-022 (2026-12-08).
// An ordered explosion (rows with a step of 1 or more) plays by `progress`: 0 (all in), then each step in turn. An explosion with no
// steps plays by `factor`: from 0 up to each row's own factor in FACTOR_FRAMES parts. Each frame is the bindings to give each row.

export const FACTOR_FRAMES = 5;

const number = text => { const value = Number.parseFloat(String(text ?? '').trim()); return Number.isFinite(value) ? value : null; };

// [{ name: { progress | factor: text } }, ...]: one object per frame, the rows (module list rows of ExplodeSolid(s)) that change in it
export function explodeFrames(rows = []) {
  const steps = [...new Set(rows.map(row => number(row.bindings?.step)).filter(step => step !== null && step >= 1))].sort((a, b) => a - b);
  if (steps.length) {
    return [0, ...steps].map(progress => Object.fromEntries(rows.map(row => [row.name, { progress: String(progress) }])));
  }
  const factors = rows.map(row => [row.name, number(row.bindings?.factor) ?? 0.5]).filter(([, factor]) => factor !== 0);
  if (!factors.length) return [];
  return Array.from({ length: FACTOR_FRAMES + 1 }, (_, index) =>
    Object.fromEntries(factors.map(([name, factor]) => [name, { factor: String(Math.round(factor * index / FACTOR_FRAMES * 1000) / 1000) }])));
}

// The step list of the explode panel (Audit AS-022, 2026-12-09): the exploded steps in the order they open, with the value each is moved by.
// An ordered row (step 1, 2 ...) comes in its step's place; a row with step 0 (always moved in full) comes after them, in file order.
// how: 'distance' for a step that moves its own way (direction vector), else 'factor' (away from the centre).
const unquoted = text => String(text ?? '').trim().replace(/^"(.*)"$/, '$1');
export function explodeStepRows(rows = []) {
  return rows.map((row, index) => {
    const step = number(row.bindings?.step) ?? 0, vector = unquoted(row.bindings?.direction) === 'vector';
    const how = vector ? 'distance' : 'factor';
    return { name: row.name, step, index, how, amount: String(row.bindings?.[how] ?? (vector ? '0 mm' : '0.5')).trim(), turn: String(row.bindings?.turn ?? '0 deg').trim(),
      turns: !/ExplodeSolids$/.test(row.class || '') };   // a list's step (ExplodeSolids) moves only; one part's step also turns

  }).sort((a, b) => (a.step >= 1 ? a.step : Infinity) - (b.step >= 1 ? b.step : Infinity) || a.index - b.index);
}

// Moving a step up (-1) or down (+1) in the list: every step renumbered 1, 2, 3 ... in the new order. { name: { step } } for the rows whose step
// changes; {} when the row is already at that end.
export function reorderedSteps(rows = [], name, delta) {
  const list = explodeStepRows(rows), at = list.findIndex(row => row.name === name), to = at + delta;
  if (at < 0 || to < 0 || to >= list.length) return {};
  const order = list.map(row => row.name);
  [order[at], order[to]] = [order[to], order[at]];
  const steps = Object.fromEntries(list.map(row => [row.name, row.step]));
  // the always-moved rows (step 0) after the last ordered one keep step 0, unless one of them is the row moved or the one it swaps with
  const last = Math.max(at, to, ...order.map((row, index) => (steps[row] >= 1 ? index : -1)));
  return Object.fromEntries(order.map((row, index) => [row, index + 1]).filter(([row, step]) => step - 1 <= last && steps[row] !== step).map(([row, step]) => [row, { step: String(step) }]));
}

// A typed amount as the MT text: a bare number is mm for a distance and degrees for a turn; a factor is a plain number. null when it is not a value.
export function amountText(text, how) {
  const value = String(text ?? '').trim();
  if (!value) return null;
  if (how === 'factor') return /^[-+]?\d*\.?\d+(e[-+]?\d+)?$/i.test(value) ? value : null;
  if (/^[-+]?\d*\.?\d+(e[-+]?\d+)?$/i.test(value)) return `${value} ${how === 'turn' ? 'deg' : 'mm'}`;
  return /^[-+]?\d*\.?\d+(e[-+]?\d+)?\s*[a-z°]+$/i.test(value) ? value.replace('°', ' deg') : null;
}
