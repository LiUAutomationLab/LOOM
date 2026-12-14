// The ground grid is the XY plane around the origin: always centred on (0, 0), never on the model, so the origin sits at its core.
// Its cell is a whole 1, 2 or 5 times a power of ten (metres) and steps with the zoom, so a cell stays about CELL_PX pixels wide.
export const CELL_PX = 64;

const NICE = [1, 2, 5];

// The nice step (1, 2 or 5 times a power of ten) nearest to `wanted` on a log scale.
// Metres in each display unit (the Document Settings "Units"). The grid counts its cells in the unit the file shows lengths in.
export const UNIT_METRES = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
export const unitMetres = unit => UNIT_METRES[unit] || 1;

// niceStep, counted in a unit: 1, 2 or 5 of that unit (1 in, 2 in, 5 in, 10 in...), returned in metres.
export function niceStepIn(wanted, unit) {
  const size = unitMetres(unit);
  return Number((niceStep(wanted / size) * size).toPrecision(6));
}

export function niceStep(wanted) {
  const power = Math.floor(Math.log10(Math.max(wanted, 1e-9)));
  const candidates = [-1, 0, 1].flatMap(shift => NICE.map(factor => factor * 10 ** (power + shift)));
  return candidates.reduce((best, value) => Math.abs(Math.log(value / wanted)) < Math.abs(Math.log(best / wanted)) ? value : best);
}

// The grid for a view: `unitsPerPixel` is how many metres one pixel covers at the origin, `reach` how far the model gets from the origin.
// The grid is at least 6 cells a side, so the whole definite area fits the view; it grows to cover the model and never has more than 60 cells a side.
export function gridForView(unitsPerPixel, reach = 0, cellPixels = CELL_PX, unit) {
  const step = niceStepIn(Math.max(unitsPerPixel, 1e-9) * cellPixels, unit);
  const cells = Math.min(60, Math.max(6, Math.ceil((reach * 1.15) / step)));
  const half = Number((cells * step).toPrecision(10));
  return { step, half, cells, key: `${step}:${cells}` };
}

// How far a box (scene axes: x, z on the ground) reaches from the origin.
export function groundReach(box) {
  if (!box || box.isEmpty?.()) return 0;
  return Math.max(Math.abs(box.min.x), Math.abs(box.max.x), Math.abs(box.min.z), Math.abs(box.max.z));
}

// "2 m per cell", "500 mm per cell".
export function cellLabel(step, unit) {
  if (UNIT_METRES[unit]) return `${Number((step / UNIT_METRES[unit]).toPrecision(3))} ${unit} per cell`;
  const text = step >= 1 ? `${Number(step.toPrecision(3))} m` : step >= 0.001 ? `${Number((step * 1000).toPrecision(3))} mm` : `${Number((step * 1e6).toPrecision(3))} µm`;
  return `${text} per cell`;
}

// "12 m", "500 mm": a length for the edge labels.
export function lengthLabel(metres, unit) {
  if (UNIT_METRES[unit]) return `${Number((metres / UNIT_METRES[unit]).toPrecision(3))} ${unit}`;
  return metres >= 1 ? `${Number(metres.toPrecision(3))} m` : metres >= 0.001 ? `${Number((metres * 1000).toPrecision(3))} mm` : `${Number((metres * 1e6).toPrecision(3))} µm`;
}

// The grid as flat arrays (positions in scene axes, colours as RGB 0-1): a definite square of `cells` a side each way from the origin.
// The lines hold full strength inside and ease out over the last `easeCells` cells, so the edge is clear but never hard; a short bright
// tick marks each corner. The two lines through the origin take the colours of the X axis (scene x) and the Y axis (scene -z); every
// fifth line is a little stronger. `blend(colour, background, amount)` mixes a colour toward the background, which is how a line fades.
export function softGridLines({ half, cells, step, base, major, background, tick, xAxis = 0xe5604f, yAxis = 0x43b36f, easeCells = 2 }, blend) {
  const positions = [], colours = [], pieces = 4;
  const ease = distance => { const t = Math.min(1, Math.max(0, (half - distance) / (easeCells * step))); return 0.15 + 0.85 * t * t * (3 - 2 * t); };
  const push = (a, b, colour, strength) => {
    const middle = Math.max(Math.abs(a[0] + b[0]) / 2, Math.abs(a[2] + b[2]) / 2);
    positions.push(...a, ...b); const mixed = blend(colour, background, ease(middle) * strength); colours.push(...mixed, ...mixed);
  };
  for (let index = -cells; index <= cells; index += 1) {
    const offset = index * step, colour = index === 0 ? null : index % 5 === 0 ? major : base;
    for (let piece = 0; piece < pieces * 2; piece += 1) {
      const from = -half + piece * half / pieces, to = from + half / pieces;
      push([offset, 0, from], [offset, 0, to], index === 0 ? yAxis : colour, index === 0 ? 0.8 : 0.9);   // along scene z: the line x = offset
      push([from, 0, offset], [to, 0, offset], index === 0 ? xAxis : colour, index === 0 ? 0.8 : 0.9);   // along scene x: the line z = offset
    }
  }
  const length = Math.min(2 * step, half * 0.25), bright = blend(tick, background, 0.8);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    for (const [along, across] of [[[-sx * length, 0, 0], [0, 0, 0]], [[0, 0, -sz * length], [0, 0, 0]]]) {
      positions.push(sx * half + along[0], 0, sz * half + along[2], sx * half + across[0], 0, sz * half + across[2]); colours.push(...bright, ...bright);
    }
  }
  return { positions, colours };
}

// ---- The frame grid: a definite bright frame that follows the model, with calm lines that fade out from the origin ----
export const FRAME_MIN_HALF = 0.05;   // metres: the least the frame reaches from the origin

// Where the frame should be: a little past everything the model reaches, never less than FRAME_MIN_HALF. It does not depend on the zoom.
export const frameHalfTarget = (reach, minimum = FRAME_MIN_HALF) => Math.max(minimum, (Number(reach) || 0) * 1.5);

// A length to two significant digits, for the edge labels.
export const roundedLength = (metres, unit) => { const size = unitMetres(unit); return Number((Number(Number(metres / size).toPrecision(2)) * size).toPrecision(10)); };

// The frame grid as flat arrays (scene axes, colours RGB 0-1). Lines are `step` apart, at most 60 a side, clipped to the frame, and fade
// out smoothly from the origin; the two through the origin take the axis colours. The frame itself is four plain bright lines at `half`.
export function frameGridLines({ half, step, base, major, background, border, xAxis = 0xe5604f, yAxis = 0x43b36f, strength = 0.7 }, blend) {
  const positions = [], colours = [], pieces = 6;
  const cells = Math.min(60, Math.floor(half / step)), reach = Math.min(half, 60 * step);
  const push = (a, b, colour, amount) => {
    const middle = Math.hypot((a[0] + b[0]) / 2, (a[2] + b[2]) / 2), fade = Math.max(0, 1 - middle / (reach * 1.35)) ** 1.3 * amount;
    positions.push(...a, ...b); const mixed = blend(colour, background, fade); colours.push(...mixed, ...mixed);
  };
  for (let index = -cells; index <= cells; index += 1) {
    const offset = index * step, colour = index === 0 ? null : index % 5 === 0 ? major : base, amount = (index === 0 ? 0.85 : 1) * strength;
    for (let piece = 0; piece < pieces; piece += 1) {
      const from = -reach + piece * 2 * reach / pieces, to = from + 2 * reach / pieces;
      push([offset, 0, from], [offset, 0, to], index === 0 ? yAxis : colour, amount);   // along scene z: the line x = offset
      push([from, 0, offset], [to, 0, offset], index === 0 ? xAxis : colour, amount);   // along scene x: the line z = offset
    }
  }
  const edge = blend(border, background, 0.75);
  for (const [a, b] of [[[-half, 0, -half], [half, 0, -half]], [[half, 0, -half], [half, 0, half]], [[half, 0, half], [-half, 0, half]], [[-half, 0, half], [-half, 0, -half]]]) {
    positions.push(...a, ...b); colours.push(...edge, ...edge);
  }
  return { positions, colours };
}

// Bright L-shaped marks at the four corners of the frame, for the frame style that wears the corners of the soft style.
export function frameCornerMarks({ half, step, tick, background }, blend) {
  const length = Math.min(2 * step, half * 0.25), bright = blend(tick, background, 0.95), positions = [], colours = [];
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    positions.push(sx * half, 0, sz * half, sx * (half - length), 0, sz * half, sx * half, 0, sz * half, sx * half, 0, sz * (half - length));
    colours.push(...bright, ...bright, ...bright, ...bright);
  }
  return { positions, colours };
}
