// The dimension value box, the parts that are not drawing (design tools audit batch 7, 2026-12-08): the words it uses, what it says it
// measures, the name a dimension can carry, the driven toggle in create and in edit, the kind of a dimension that is there, a click on another
// dimension to use its name, the live preview's trial model and the words after `at` that say how a dimension is drawn. Pure: it is tested
// without a browser (ui/test-sketch-dimbox.mjs). DimensionBox.jsx draws the box's parts from these.
import { ANGLE_DIMS, EDGE_DIMS, addDimension, addDriven, anglePointsDimension, arcAngleDimension, dimBase, dimensionText, editAngle, edgesOf, evalAngle, evalDimension, pointAt, readDegrees, removeRule, setAcross, setAngle, setAngleDimension, setDimension } from './sketchModel.js';
import { withPrefix } from '../expressionHints.js';
import { sizeBody, sizeName } from './sizeName.js';
import { sizeNameProblem } from './sketchSizes.js';
import { pairMeasure, placementKind } from './sketchInput.js';

// ---- one glossary (audit SK-054): the box, its switches and the Properties panel name each measure the same way, in short words.
export const DIM_WORDS = {
  dx: 'Horizontal', dy: 'Vertical', distance: 'Aligned', length: 'Length', radius: 'Radius', diameter: 'Diameter', arclength: 'Arc length', arcangle: 'Arc angle',
  angle: 'Angle', corner: 'Angle', anglepts: 'Angle', lineAngle: 'Angle to horizontal', gap: 'Distance to line', between: 'Distance between lines',
  major: 'Long half-axis', minor: 'Short half-axis', chamfer: 'Chamfer', offset: 'Offset',
  driven: 'Driven', doubled: 'Doubled (Ø across axis)', flip: 'Flip', name: 'Name',
};
export const DIM_TIPS = {
  driven: 'Driven (reference): the value shows what the drawing measures and holds nothing, so it is grey and cannot be typed. Click again to make it driving.',
  driving: 'Driving: the value holds the drawing. Click to make it driven (a reference that only measures).',
  doubled: 'The value you type is the whole width, to the same distance on the other side of the centre line; the dimension holds half of it.',
  flipCorner: 'Flip: the other side of the corner (the angle becomes 360 degrees less).',
  flipLines: 'Flip: measure to the other side (the angle becomes 180 degrees less).',
  name: 'The name of this size in the sketch. Other sizes can use it: click a dimension while another box is open to put its name in.',
  lineAngle: 'Measure the line\'s angle to the horizontal instead of its length.',
};
export const dimWord = kind => DIM_WORDS[kind] || 'Dimension';

// ---- what a box is about
// The dimension a box edits: its place in model.items, or -1. `index` is a length's #n, `angleEdit` an angle's item, `drivenEdit` a driven one's.
export function editedIndex(model, prompt) {
  if (!prompt || !model) return -1;
  if (prompt.drivenEdit !== undefined) return model.items[prompt.drivenEdit]?.t === 'dim' ? prompt.drivenEdit : -1;
  if (prompt.angleEdit !== undefined) return model.items[prompt.angleEdit]?.t === 'dim' ? prompt.angleEdit : -1;
  if (prompt.index === undefined) return -1;
  return model.items.findIndex(item => item.t === 'dim' && !item.driven && item.value === `#${prompt.index}`);
}
// The fields of the dimension a box is about ({ kind, a, b, c, edge }), for one it makes or one it edits; null for a pattern or a fillet.
export function boxFields(model, prompt) {
  if (!prompt || prompt.pattern || prompt.fillet) return null;
  const index = editedIndex(model, prompt);
  if (index >= 0) { const item = model.items[index]; return { ...item, kind: prompt.drivenEdit === undefined && prompt.kind && PAIR.includes(item.kind) && PAIR.includes(prompt.kind) ? prompt.kind : item.kind }; }
  if (prompt.angleLine) return { kind: 'lineAngle', a: prompt.angleLine };
  if (prompt.anglePts) return { kind: 'anglepts', a: prompt.anglePts.a, b: prompt.anglePts.vertex, c: prompt.anglePts.c };
  if (prompt.angleOf) return { kind: 'angle', a: prompt.angleOf.from, b: prompt.angleOf.edge };
  if (prompt.arcAngle) return { kind: 'arcangle', edge: prompt.arcAngle };
  if (prompt.pathOf) return { kind: 'pathlength', edges: prompt.pathOf };
  if (prompt.arcLength) return { kind: 'arclength', edge: prompt.arcLength };
  if (prompt.ellipseAxis) return { kind: prompt.axis, edge: prompt.ellipseAxis };
  if (prompt.gapOf) return { kind: 'gap', a: prompt.gapOf.point, b: prompt.gapOf.line };
  if (prompt.betweenOf) return { kind: 'between', a: prompt.betweenOf.line, b: prompt.betweenOf.other };
  if (prompt.edge) return { kind: prompt.diameter ? 'diameter' : 'radius', edge: prompt.edge };
  if (prompt.a && prompt.b) return { kind: prompt.kind || 'distance', a: prompt.a, b: prompt.b, line: prompt.line };
  return null;
}
const PAIR = ['dx', 'dy', 'distance'];
// Whether the box takes an angle (degrees) rather than a length.
export const isAngleBox = (model, prompt) => Boolean(prompt) && (Boolean(prompt.angleOf || prompt.anglePts || prompt.arcAngle || prompt.angleLine) || prompt.angleEdit !== undefined || ANGLE_DIMS.includes(boxFields(model, prompt)?.kind));

// The box's header (audit SK-024): what it measures and on what, 'Length · L3', 'Horizontal · p1–p2', 'Diameter · c1'. null: keep the box's own.
export function dimBoxTitle(model, prompt) {
  const fields = boxFields(model, prompt);
  if (!fields) return null;
  const line = fields.a && fields.b && PAIR.includes(fields.kind) ? (fields.line ? edgesOf(model).find(row => row.name === fields.line) : edgesOf(model).find(row => (row.t === 'line' || row.t === 'axis') && [row.a, row.b].sort().join() === [fields.a, fields.b].sort().join())) : null;
  const word = line && fields.kind === 'distance' ? DIM_WORDS.length : dimWord(fields.kind);
  const on = line ? line.name : fields.edge ? fields.edge : fields.kind === 'anglepts' ? `${fields.a}, ${fields.b}, ${fields.c}` : fields.kind === 'gap' ? `${fields.a} to ${fields.b}` : [fields.a, fields.b].filter(Boolean).join(fields.kind === 'dx' || fields.kind === 'dy' || fields.kind === 'distance' ? '–' : ', ');
  return on ? `${word} · ${on}` : word;
}

// ---- names (audit SK-024 / SK-025, choice 2A): the Name field names the sketch's size (`w := 20 mm`, sketchSizes.js), which the statements and the other sizes
// read by its name. `w = 20 mm` typed as the value makes the model parameter inputs.w when the sketch is written (sketch.commit).
const NAMED = /^\s*([A-Za-z_]\w*)\s*=(?!=)\s*(.*)$/s;
export function splitName(text) {
  if (sizeName(text)) return { name: sizeName(text), body: sizeBody(text).trim(), size: true };
  const raw = String(text ?? ''), named = NAMED.exec(raw);
  return named ? { name: named[1], body: named[2] } : { name: '', body: raw.trim() };
}
// The text with `name` in front of its value ('' takes the name off). A name that is not a word is refused (null).
export function withName(text, name) {
  const { name: own, body, size } = splitName(text), clean = String(name ?? '').trim();
  if (!clean) return body;
  return /^[A-Za-z_]\w*$/.test(clean) ? `${clean} ${own && !size ? '=' : ':='} ${body}` : null;
}
// A dimension bound to a parameter is named by it (inputs.w is w): its name is that parameter's, not changed in the box.
export const boundName = text => /^\s*inputs\.(\w+)\s*$/.exec(String(text ?? ''))?.[1] || '';
// Every name the sketch and the document use: the document's parameters and the values named in this sketch (lengths and angles).
export function usedNames(model, parameters = []) {
  const names = new Set(parameters.map(row => row.name));
  for (const text of [...(model?.dims || []), ...(model?.angles || [])]) { const { name } = splitName(text); if (name) names.add(name); const bound = boundName(text); if (bound) names.add(bound); }
  return names;
}
// The name offered for a dimension that has none: D1, D2 ... as SolidWorks names them, the first one free.
export function freshDimName(model, parameters = []) {
  const used = usedNames(model, parameters);
  for (let n = 1; ; n += 1) if (!used.has(`D${n}`)) return `D${n}`;
}
// The document's parameters and the values named in this sketch, so `inputs.D1` reads in another dimension before the sketch is written.
export function sketchParameters(parameters = [], model) {
  const known = new Set(parameters.map(row => row.name)), extra = [], sizes = [];
  const add = (texts, type) => (texts || []).forEach(text => { if (sizeName(text)) sizes.push({ name: sizeName(text), size: true, type, default: sizeBody(text) }); const { name, body } = splitName(sizeBody(text)); if (name && !known.has(name)) { known.add(name); extra.push({ name, type, default: body }); } });
  add(model?.dims, 'Length'); add(model?.angles, 'Angle'); if (model?.counts) add(model.counts, 'Integer');
  return extra.length || sizes.length ? [...sizes, ...parameters, ...extra] : parameters;      // a size of the sketch is read by its bare name
}
// `insert` put in `text` at the caret (or over the selection). A whole-text selection keeps a leading `name =`.
export function insertAtCaret(text, start, end, insert) {
  const raw = String(text ?? ''), { name } = splitName(raw), prefix = name ? raw.slice(0, raw.length - splitName(raw).body.length) : '';
  let from = Number.isFinite(start) ? start : raw.length, to = Number.isFinite(end) ? end : from;
  if (prefix && from <= prefix.length && to >= raw.length) from = prefix.length;      // all of it selected: the value is replaced, the name stays
  const out = raw.slice(0, from) + insert + raw.slice(to);
  return { text: out, caret: from + insert.length };
}
// A click on dimension `index` while a box is open (SK-025): the reference to put in the box (its name, or inputs.NAME for a parameter), and the model with that
// dimension named if it had no name (D1, D2 ...). `angle`: the open box takes an angle. { problem } when it cannot be used.
export function dimensionReference(model, index, parameters = [], angle = false) {
  const item = model?.items?.[index];
  if (!item || item.t !== 'dim') return { problem: 'Click the value of a dimension to use it.' };
  if (item.driven) return { problem: 'A driven (reference) dimension holds no value to use. Make it driving first, or use another one.' };
  const isAngle = ANGLE_DIMS.includes(item.kind);
  if (isAngle !== angle) return { problem: angle ? 'That dimension is a length; this box takes an angle.' : 'That dimension is an angle; this box takes a length.' };
  const value = String(item.value);
  const list = value.startsWith('#') ? 'dims' : value.startsWith('@') ? 'angles' : null;
  const text = list ? model[list]?.[Number(value.slice(1))] : value;
  const bound = boundName(sizeBody(text)), { name, size } = splitName(text);
  if (bound) return { reference: `inputs.${bound}`, model };
  if (name) return { reference: size ? name : `inputs.${name}`, model };
  const fresh = freshDimName(model, parameters);
  if (list === 'dims') return { reference: fresh, model: setDimension(model, Number(value.slice(1)), `${fresh} := ${text}`), named: fresh };
  if (isAngle) return { reference: fresh, model: editAngle(model, index, `${fresh} := ${list ? text : `${value} deg`}`), named: fresh };
  return { problem: 'That dimension has no value to name.' };
}

// ---- driven and driving (audit SK-022 / SK-027): the same in the box as from the right-click menu
// What a dimension item measures and how it is drawn: everything but its value (the class of bug: a list without arcs or the drawing words dropped them).
export const DIM_FIELD_KEYS = ['kind', 'a', 'b', 'c', 'edge', 'edges', 'at', 'ordinate', 'flip', 'hidden', 'arcs', 'note', 'across'];
export const dimFields = item => Object.fromEntries(DIM_FIELD_KEYS.filter(key => item?.[key] !== undefined && item[key] !== null).map(key => [key, item[key]]));
// Dimension `index` made driven: it measures and holds nothing.
export function toDriven(model, index) {
  const item = model.items[index];
  if (!item || item.t !== 'dim' || item.driven) return model;
  const { across, ...fields } = dimFields(item);      // a driven one reads the half it measures
  return addDriven(removeRule(model, index), fields);
}
// Driven dimension `index` made driving with `text` (a length with its unit, or an angle in degrees or a named angle).
export function toDriving(model, index, text) {
  const item = model.items[index];
  if (!item || item.t !== 'dim' || !item.driven) return model;
  const fields = dimFields(item);
  if (ANGLE_DIMS.includes(item.kind)) return setAngleDimension({ ...model, items: model.items.filter((_, number) => number !== index) }, () => false, fields, String(text));
  return addDimension(removeRule(model, index), fields, text);
}

// ---- the kind of a dimension that is there (audit SK-027): Horizontal, Vertical or Aligned between two points
// The two points of a point-pair dimension that can change kind (not an ordinate, not one written as half of a doubled width), or null.
export function editedPair(model, prompt) {
  const index = editedIndex(model, prompt), item = index >= 0 ? model.items[index] : null;
  if (!item || !PAIR.includes(item.kind) || item.ordinate || prompt.doubled) return null;
  return { a: item.a, b: item.b, kind: item.kind };
}
// Dimension `index` as `kind`, written so its value stays positive (dx: b right of a; dy: b above a). Its value text is left to the caller.
export function rekind(model, index, kind) {
  const item = model.items[index];
  if (!item || item.t !== 'dim' || !PAIR.includes(item.kind) || !PAIR.includes(kind) || item.kind === kind) return model;
  let { a, b } = item; const p = pointAt(model, a), q = pointAt(model, b);
  if (p && q && ((kind === 'dx' && q.u < p.u) || (kind === 'dy' && q.v < p.v))) [a, b] = [b, a];
  const { arcs, ...rest } = item;
  return { ...model, items: model.items.map((row, number) => number === index ? { ...rest, kind, a, b, ...(kind === 'distance' && arcs ? { arcs } : {}) } : row) };
}
// A plain value (a number with or without its unit) is measured again when the kind changes; a name or an expression is the user's and stays.
export const plainLength = text => /^\s*-?(\d+(\.\d*)?|\.\d+)\s*(mm|cm|m|in|ft)?\s*$/.test(sizeBody(text));
// The value placed by dragging it to `at` (from the middle of what it measures): a point-pair dimension dragged across takes the kind the
// place says, as when it was placed (above or below: horizontal, beside: vertical, between: aligned). A driving one with a plain value is
// measured again for it; one held by a name or expression keeps its kind. `format(metres)` writes a length. Returns the model.
export function dragPlaced(model, index, at, format, turn = true) {
  const item = model.items[index];
  if (!item) return model;
  const placed = { ...model, items: model.items.map((row, number) => number === index ? { ...row, at } : row) };
  if (!turn || !PAIR.includes(item.kind) || item.ordinate || item.across) return placed;
  const p = pointAt(model, item.a), q = pointAt(model, item.b), base = dimBase(model, item);
  if (!p || !q || !base) return placed;
  const kind = placementKind([p.u, p.v], [q.u, q.v], [base[0] + at[0], base[1] + at[1]]);
  if (kind === item.kind) return placed;
  const number = String(item.value).startsWith('#') ? Number(String(item.value).slice(1)) : -1, text = number >= 0 ? placed.dims[number] : null;
  if (!item.driven && !(number >= 0 && plainLength(text))) return placed;      // held by a name or an expression: its kind is the user's
  const turned = rekind(placed, index, kind);
  return item.driven || !format ? turned : setDimension(turned, number, format(pairMeasure([p.u, p.v], [q.u, q.v], kind)));
}

// ---- the line's angle to the horizontal (audit SK-057): the Dimension tool's line box can measure it instead of the length
export function lineAngleDegrees(model, name) {
  const line = edgesOf(model).find(row => row.name === name && (row.t === 'line' || row.t === 'axis')), p = line && pointAt(model, line.a), q = line && pointAt(model, line.b);
  if (!p || !q) return NaN;
  return ((Math.atan2(q.v - p.v, q.u - p.u) * 180 / Math.PI) % 180 + 180) % 180;
}
export function lineAnglePrompt(model, row, format) {
  const degrees = lineAngleDegrees(model, row.line);
  return Number.isFinite(degrees) ? { x: row.x, y: row.y, angleLine: row.line, back: row, text: format(degrees) } : row;
}

// ---- what Enter does with the boxes this file adds (driven in edit, a driven one made driving, the line's angle). null: the editor's own path.
// `unit`: a bare number's unit (the document's). Returns { model } or { problem }.
export function settleBox(model, prompt, parameters = [], unit = 'mm') {
  if (!prompt || prompt.pattern || prompt.fillet) return null;
  const index = editedIndex(model, prompt);
  const angleText = text => { if (!Number.isFinite(readDegrees(text)) && !Number.isFinite(evalAngle(text, parameters))) return null; return String(text).trim(); };
  if (prompt.angleLine) {
    const line = edgesOf(model).find(row => row.name === prompt.angleLine);
    if (!line) return { problem: 'That line is no longer in the sketch.' };
    if (prompt.driven) return { model: addDriven(model, { kind: 'angle', a: line.name, b: null }) };
    const text = angleText(prompt.text);
    if (text === null) return { problem: 'An angle is like 65, 65 deg, 0.5 rad, tilt = 65 deg (makes a parameter) or inputs.tilt.' };
    return { model: setAngle(model, line, null, text) };
  }
  if (prompt.drivenEdit !== undefined) {
    if (index < 0) return { problem: 'That dimension is no longer in the sketch.' };
    const item = model.items[index];
    if (prompt.driven) return { model: prompt.kind && prompt.kind !== item.kind ? rekind(model, index, prompt.kind) : model };
    if (ANGLE_DIMS.includes(item.kind)) {
      const text = angleText(prompt.text);
      return text === null ? { problem: 'An angle is like 65, 65 deg, 0.5 rad, tilt = 65 deg (makes a parameter) or inputs.tilt.' } : { model: toDriving(model, index, text) };
    }
    const text = dimensionText(prompt.text, unit);
    if (!Number.isFinite(evalDimension(text, parameters))) return { problem: 'Use a value like 45 mm, inputs.height, or height = 120 mm to make a new parameter.' };
    return { model: toDriving(prompt.kind && prompt.kind !== item.kind ? rekind(model, index, prompt.kind) : model, index, text) };
  }
  if (prompt.driven && index >= 0) return { model: toDriven(model, index) };
  return null;
}

// ---- the live preview (audit SK-021): the model Enter would make from what is typed now, to solve and draw ghosted. null when there is
// nothing to show (a pattern, a fillet, a driven value, text that does not read yet).
// A size added at the value it measures over-defines the sketch when the solver cannot meet it, or finds one more repeat than before (DM-038).
export const alreadyFixed = (before, result) => Boolean(before?.solved && result && (result.solved === false || (result.redundant || []).length > (before.redundant || []).length));
export function previewModel(model, prompt, parameters = [], unit = 'mm') {
  if (!prompt || prompt.pattern || prompt.fillet || prompt.driven) return null;
  const across = prompt.doubled ? { across: true } : {};      // the whole width across a centre line (DM-013)
  const raw = withPrefix(prompt.text, parameters);
  if (isAngleBox(model, prompt)) {
    if (!Number.isFinite(readDegrees(raw)) && !Number.isFinite(evalAngle(raw, parameters))) return null;
    const edges = edgesOf(model), find = name => edges.find(row => row.name === name);
    if (prompt.angleEdit !== undefined) return editAngle(model, prompt.angleEdit, raw);
    if (prompt.angleLine) return find(prompt.angleLine) ? setAngle(model, find(prompt.angleLine), null, raw) : null;
    if (prompt.angleOf) return find(prompt.angleOf.edge) && find(prompt.angleOf.from) ? setAngle(model, find(prompt.angleOf.edge), find(prompt.angleOf.from), raw) : null;
    if (prompt.anglePts) return anglePointsDimension(model, prompt.anglePts.a, prompt.anglePts.vertex, prompt.anglePts.c, raw);
    if (prompt.arcAngle) return arcAngleDimension(model, prompt.arcAngle, raw);
    return null;
  }
  const minus = prompt.index === undefined && !prompt.edge && PAIR.includes(prompt.kind) && /^\s*-/.test(raw);
  const text = dimensionText(minus ? raw.replace(/^\s*-\s*/, '') : raw, unit), value = evalDimension(text, parameters);
  if (!Number.isFinite(value) || ((prompt.edge || prompt.kind === 'radius') && !(value > 0))) return null;
  if (prompt.index !== undefined) {
    const index = editedIndex(model, prompt);
    const turned = index >= 0 && prompt.kind && PAIR.includes(prompt.kind) ? rekind(model, index, prompt.kind) : model;
    return setDimension((prompt.doubled && setAcross(turned, prompt.index)) || turned, prompt.index, text);
  }
  if (prompt.drivenEdit !== undefined) return null;
  const held = (kind, fields) => { const found = model.items.find(item => item.t === 'dim' && !item.driven && item.kind === kind && item.edge === fields.edge && String(item.value).startsWith('#')); return found ? setDimension(model, Number(String(found.value).slice(1)), text) : addDimension(model, fields, text); };
  if (prompt.ellipseAxis && prompt.doubled) return addDimension(model, { kind: prompt.axis, edge: prompt.ellipseAxis, across: true }, text);
  if (prompt.pathOf) return addDimension(model, { kind: 'pathlength', edges: prompt.pathOf }, text);
  if (prompt.ellipseAxis) return held(prompt.axis, { kind: prompt.axis, edge: prompt.ellipseAxis });
  if (prompt.arcLength) return held('arclength', { kind: 'arclength', edge: prompt.arcLength });
  if (prompt.gapOf) return addDimension(model, { kind: 'gap', a: prompt.gapOf.point, b: prompt.gapOf.line, ...(prompt.arcs?.length ? { arcs: prompt.arcs } : {}) }, text);
  if (prompt.betweenOf) return addDimension(model, { kind: 'between', a: prompt.betweenOf.line, b: prompt.betweenOf.other, ...across }, text);
  if (prompt.edge) return addDimension(model, { kind: prompt.diameter ? 'diameter' : 'radius', edge: prompt.edge }, text);
  if (!prompt.a || !prompt.b || !PAIR.includes(prompt.kind)) return null;
  let { a, b } = prompt; const p = pointAt(model, a), q = pointAt(model, b);
  if (!p || !q) return null;
  const behind = (prompt.kind === 'dx' && q.u < p.u) || (prompt.kind === 'dy' && q.v < p.v);
  if (behind !== minus) [a, b] = [b, a];
  return addDimension(model, { kind: prompt.kind, a, b, ...across, ...(prompt.kind === 'distance' && prompt.arcs ? { arcs: prompt.arcs } : {}) }, text);
}
// The outlines that would move: the solved runs of `after` that differ from `before` (both { name: [[u, v], ...] }), by more than `tol`.
export function movedRuns(before = {}, after = {}, tol = 1e-7) {
  const differs = (one, two) => !one || one.length !== two.length || two.some((p, i) => Math.hypot(p[0] - one[i][0], p[1] - one[i][1]) > tol);
  return Object.entries(after).filter(([name, run]) => Array.isArray(run) && run.length > 1 && differs(before[name], run)).map(([, run]) => run);
}

// ---- how one dimension is drawn (audit SK-058 flip, SK-060 hidden): words after `at DU DV`, so a value needs a place first
// Dimension `index` with `flag` ('flip' or 'hidden') on or off; `at` is where it is drawn now (atOfAnchor), written when it has no place yet.
export function setDimFlag(model, index, flag, on, at = null) {
  const item = model.items[index];
  if (!item || item.t !== 'dim' || !['flip', 'hidden'].includes(flag)) return model;
  // An angle is drawn as a mark beside what it measures and has no place of its own: `at 0mm 0mm` carries its words (SK-060, round 3).
  const place = item.at || at || (ANGLE_DIMS.includes(item.kind) ? [0, 0] : null);
  if (on && !place) return model;
  const next = { ...item, ...(place ? { at: place } : {}) };
  if (on) next[flag] = true; else delete next[flag];
  return { ...model, items: model.items.map((row, number) => number === index ? next : row) };
}
export const hiddenDims = model => (model?.items || []).map((item, index) => (item.t === 'dim' && item.hidden ? index : -1)).filter(index => index >= 0);
export function showAllDims(model) {
  return hiddenDims(model).reduce((current, index) => setDimFlag(current, index, 'hidden', false), model);
}
export { EDGE_DIMS };

// ---- the kind held while a dimension is placed (audit SK-056): a right-click holds the kind the pointer shows now, as SolidWorks does, so
// moving on to a clear spot does not change it; another right-click lets it follow the pointer again.
export const lockablePlacing = target => Boolean(target?.a && target.b && !target.toLine && !target.edge && !target.rim && !target.arcs && (target.locked || !target.kind || PAIR.includes(target.kind)));
// The status line's words about it, short (SK-050): `key` is the hold key now (sketchKeys.sketchKeyOf('lock-kind')), '' when it has none.
export function lockNote(placing, key = '') {
  if (!lockablePlacing(placing)) return '';
  const how = key ? `${key} or right-click` : 'Right-click';
  return placing.locked ? ` Held as ${DIM_WORDS[placing.kind] || placing.kind}: ${how.charAt(0).toLowerCase() + how.slice(1)} frees it.` : ` ${how} holds this kind.`;
}
export function lockPlacing(model, target, world) {
  if (!lockablePlacing(target)) return target;
  if (target.locked) { const { locked, kind, ...free } = target; return free; }
  const p = pointAt(model, target.a), q = pointAt(model, target.b);
  if (!p || !q || !world) return target;
  return { ...target, kind: target.kind || placementKind([p.u, p.v], [q.u, q.v], world), locked: true };
}

// A name typed in the box that cannot be used: not a word, or one the document or this sketch already uses for something else. null when fine.
export function nameProblem(model, prompt, parameters = []) {
  const draft = prompt?.nameDraft;
  if (draft === undefined || !String(draft).trim()) return null;
  const clean = String(draft).trim();
  if (!/^[A-Za-z_]\w*$/.test(clean)) return 'A name is one word: letters, digits and _, starting with a letter (D1, width).';
  const own = prompt.index !== undefined ? splitName(model.dims?.[prompt.index]).name : prompt.angleEdit !== undefined ? splitName(String(model.items[prompt.angleEdit]?.value ?? '').startsWith('@') ? model.angles?.[Number(String(model.items[prompt.angleEdit].value).slice(1))] : '').name : '';
  const ownText = prompt.index !== undefined ? model.dims?.[prompt.index] : '';
  if (!splitName(prompt.text).name || splitName(prompt.text).size) {      // a name for the sketch's size, not for a model parameter
    const problem = sizeNameProblem(model, clean, own);
    if (problem) return problem;
    if (boundName(sizeBody(prompt.text)) === clean || boundName(sizeBody(ownText)) === clean) return null;
  }
  return clean !== own && usedNames(model, parameters.filter(row => !row.size)).has(clean) ? `${clean} is already a parameter or another dimension's name. Pick another, or type inputs.${clean} to use it.` : null;
}
// The dimensions whose arrowheads a click turns in or out (SK-058): the straight ones, drawn as a bracket or a gap.
export const FLIP_KINDS = ['dx', 'dy', 'distance', 'gap', 'between'];

// The box's keys (audit SK-026): Tab and Shift+Tab go between the value and the name and nowhere else (the suggestion list, the kind switch and
// the tick boxes are for the pointer and their own keys); Enter accepts from anywhere in the box, a focused switch button too (it used to press
// that button), except on ✗. Space over the whole value switches the kind (the editor's own promptKeys). Returns true when it took the key.
// SK-053 (round 3): a key in the box with the suggestion list open. `count` suggestions are listed, `at` is the one marked (undefined: none).
// { at }: mark another; { pick }: take that one; { close: true }: hide the list for this text; null: not the list's key (Shift or Alt
// arrows step the value as before).
export function hintListKey(event, count, at) {
  if (!count || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return null;
  if (event.key === 'ArrowDown') return { at: at === undefined ? 0 : (at + 1) % count };
  if (event.key === 'ArrowUp') return { at: at === undefined ? count - 1 : (at - 1 + count) % count };
  if (event.key === 'Enter' && at !== undefined && at < count) return { pick: at };
  if (event.key === 'Escape') return { close: true };
  return null;
}
export function dimBoxKeys(event, { value, name }) {
  const target = event.target;
  if (event.key === 'Tab' && !event.ctrlKey && !event.altKey && !event.metaKey) {
    const next = target === value ? name : value;
    if (!next || next === target) { event.preventDefault(); return true; }
    event.preventDefault(); next.focus(); next.select?.();
    return true;
  }
  if (event.key === 'Enter' && !event.shiftKey && target.tagName === 'BUTTON' && !target.classList.contains('vb-cancel') && target.type !== 'submit') {
    event.preventDefault(); event.stopPropagation(); target.form?.requestSubmit();
    return true;
  }
  return false;
}

// ---- what the box's field shows and takes
// The name field is for a value that is typed: not a driven one (it has none), not a pattern or fillet box.
export const nameShown = prompt => Boolean(prompt) && !prompt.pattern && !prompt.fillet && !prompt.driven && prompt.kind !== 'chamfer' && prompt.kind !== 'offset';
// What the field shows: the measured value in brackets for a driven one (greyed, it cannot be typed); with the name field there, the value
// alone (the name is in the header, SK-024); else the text.
const split = prompt => (nameShown(prompt) || Boolean(sizeName(prompt.text))) && !boundName(prompt.text);
export const shownValue = prompt => prompt.driven && !prompt.pattern && !prompt.fillet ? `(${String(prompt.measured ?? prompt.text).replace(/^\((.*)\)$/, '$1')})` : split(prompt) ? splitName(prompt.text).body : prompt.text;
// The box's text after the field is typed in: the header's name stays in front of the value; a name typed in the field (h = 120 mm, as the
// help says) is taken as it is and moves to the header.
export function fromField(row, value) {
  if (row.driven && !row.pattern && !row.fillet) return row;
  if (!split(row)) return { ...row, text: value };
  if (sizeName(row.text)) return { ...row, text: `${sizeName(row.text)} := ${value}` };      // the size keeps its name, whatever is typed for its value
  if (splitName(value).name) return { ...row, text: value, nameDraft: undefined };
  return { ...row, text: withName(value, splitName(row.text).name) ?? value };
}
