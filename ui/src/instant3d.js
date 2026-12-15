// Instant3D (audit PF-014, PF-015, Proposal J, 2026-12-08): the sizes of the feature that made a face, on the model.
// - A face dragged along its normal edits the driving value of the feature that made it (an Extrude's distance, its second direction's
//   distance2, the offset of an "up to" end, or the start offset), as SolidWorks' Instant3D does, instead of piling a Press pull on top.
//   Only a face with no such maker (a fillet, a box, a Press pull) still becomes a Press pull (faceDrag.js).
// - A double-click on a face shows the maker's own numbers and its sketch's dimensions as pills on the model; each edits in place.
// Pure functions: the 3D view and the workspace wire them (ThreeWireframe.jsx, useInstant3D.js, FeaturePills.jsx). Tested in test-instant3d.mjs.
import { numberedBindings, sizeBinding, sizeBody, sizeName } from './sketch/sketchSizes.js';
import { lengthMetres, lengthText } from './moduleCommands.js';
import { listItems, readSketch, stringsIn, writeItem } from './sketch/sketchModel.js';
import { groupOfRow, groupOn } from './extrudeGroups.js';
import { BUILT_RULES, builtDrag } from './dragRules.js';

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = v => { const n = Math.hypot(...(v || [])); return n > 0 ? v.map(x => x / n) : null; };
const short = cls => String(cls || '').split('.').pop();
const LITERAL_LENGTH = /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*(?:mm|cm|m|in|ft)?$/i;
const PARAMETER = /^inputs\.(\w+)$/;
const LITERAL_NUMBER = /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?\s*(?:mm|cm|m|in|ft|deg|°|rad)?$/i;
const SQUARE = 0.9999;      // a face counts as square to the extrusion when its normal is this close to the extrusion's line

// How each extrude class reads its sizes: the field of each end, which way Direction 1 goes, and where the start is.
// sign: the field whose truth turns Direction 1 over; signed: Direction 1's distance may be negative (it then goes the other way).
// mid: the class (or end word) that puts half the distance each side. start: the field that moves the start off the sketch plane.
const EXTRUDES = {
  Extrude: { reverse: 'flip', end: 'end', end2: 'end2', distance: 'distance', distance2: 'distance2', offset: 'offset', offset2: 'offset2', start: 'fromOffset', from: 'from', positive: true },
  ExtrudeClosedProfile: { reverse: 'flip', distance: 'distance', start: 'startOffset', signed: true },
  ExtrudeCut: { reverse: 'flip', distance: 'distance', signed: true, oneWay: 'direction' },
  ExtrudeSymmetric: { distance: 'distance', mid: true, positive: true },
  ExtrudeTwoSides: { distance: 'distance', distance2: 'distance2', positive: true },
};
// The ends of Extrude whose face sits `offset` past (or short of) a vertex, face or plane: the offset is what moves that face.
const OFFSET_ENDS = new Set(['up to vertex', 'up to face', 'offset from surface', 'up to plane']);

/** Whether a class is one whose face drag edits its own size. */
export const dragEditable = cls => Boolean(EXTRUDES[short(cls)]) || DRAG_RULES.has(short(cls)) || BUILT_RULES.has(short(cls));

// Audit DM-108: the other features whose faces carry a size of their own: a box's sides, a cylinder's end and wall, a hole's wall.
const DRAG_RULES = new Set(['Box', 'CylinderAt', 'HoleAtPoints']);
/** The classes whose round wall can be dragged: its radius or diameter follows. */
export const ROUND_WALLS = new Set(['CylinderAt', 'HoleAtPoints', 'FilletEdges']);

const word = (bindings, name, fallback) => (bindings?.[name] === undefined ? fallback : String(bindings[name]).trim().replace(/^"|"$/g, ''));
const truth = text => /^true$/i.test(String(text ?? '').trim());

// A Length input's value in metres: written as a number, or the class default when it is not written. `driven`: a parameter or an expression drives it.
function lengthOf(module, name, defaults, units) {
  const written = module.bindings?.[name];
  const text = written === undefined ? defaults?.[name] : String(written).trim();
  if (text === undefined || text === null) return { metres: null };
  if (!LITERAL_LENGTH.test(String(text).trim())) return { metres: null, driven: String(text).trim() };
  return { metres: lengthMetres(text, [], written === undefined ? 'm' : units) };
}

/**
 * The edit a face drag makes to the feature that made the face, or null when that feature has no size that moves this face.
 * module: { name, class, bindings }; plane: { origin, normal } of its sketch plane (metres, model axes); drag: { point, direction, metres }
 * (the face's point and outward normal, and how far it was pulled along that normal); defaults: { field: default text } of the class.
 * Returns { name, bindings, field, metres } (the new value of `field`), { name, refused } (a size that is driven by a parameter, or would go to
 * zero), or null.
 */
export function featureDragEdit(module, plane, drag, { units = 'm', decimals = 2, defaults = {}, built = null } = {}) {
  if (BUILT_RULES.has(short(module?.class))) return builtDragEdit(module, drag, built, { units, decimals });
  if (DRAG_RULES.has(short(module?.class))) return solidDragEdit(module, drag, { units, decimals, defaults });
  const shape = EXTRUDES[short(module?.class)], n = unit(drag?.direction), normal = unit(plane?.normal);
  if (!shape || !n || !normal || !Array.isArray(drag?.point) || !Number.isFinite(drag?.metres) || Math.abs(drag.metres) < 1e-9) return null;
  const b = module.bindings || {};
  if (shape.oneWay && word(b, shape.oneWay, 'one way') !== 'one way') return null;
  const way = truth(word(b, shape.reverse, 'false')) ? -1 : 1, dir1 = normal.map(c => c * way);
  const square = dot(n, dir1);
  if (Math.abs(square) < SQUARE) return null;          // a side wall: it comes from the sketch, not from a size of the feature
  const from = shape.from ? word(b, shape.from, 'sketch plane') : 'sketch plane';
  if (from === 'plane') return null;                   // starts on another plane: where its start lies is not known here
  const shift = shape.start ? lengthOf(module, shape.start, defaults, units).metres ?? 0 : 0;
  const origin = plane.origin || [0, 0, 0], base = origin.map((c, i) => c + shift * normal[i]);
  const along = dot(drag.point.map((c, i) => c - base[i]), dir1);      // where the face stands along Direction 1, from the start
  const moved = drag.metres * square;                                   // how far the drag moves that face along Direction 1
  const end = shape.end ? word(b, shape.end, 'blind') : shape.mid ? 'mid plane' : 'blind';
  const end2 = shape.end2 ? word(b, shape.end2, 'none') : shape.distance2 ? 'blind' : 'none';
  const tolerance = size => Math.max(5e-5, 1e-4 * Math.abs(size || 0));
  const write = (field, metres, { positive = shape.positive } = {}) => {
    if (positive && metres <= 1e-9) return { name: module.name, refused: `${module.name}: that would make ${field} zero or less` };
    return { name: module.name, field, metres, bindings: { [field]: lengthText(metres, units, decimals) } };
  };
  const sized = field => { const value = lengthOf(module, field, defaults, units); return value.driven ? { refused: value.driven } : value; };
  const drivenBy = (field, by) => ({ name: module.name, refused: `${module.name}.${field} is set by ${by}: change it there` });
  if (end === 'mid plane') {                           // half each way: the face pulled out by d makes the whole thickness 2d more
    const size = sized(shape.distance);
    if (size.refused) return drivenBy(shape.distance, size.refused);
    if (size.metres === null || Math.abs(Math.abs(along) - size.metres / 2) > tolerance(size.metres)) return null;
    return write(shape.distance, size.metres + 2 * moved * Math.sign(along));
  }
  if (Math.abs(along) <= tolerance(0) && shape.start && end2 === 'none') {   // the start face: the start moves, the far end stays where it is
    const start = sized(shape.start);
    if (start.refused) return drivenBy(shape.start, start.refused);
    const out = { name: module.name, field: shape.start, metres: (start.metres ?? 0) + drag.metres * dot(n, normal), bindings: {} };
    out.bindings[shape.start] = lengthText(out.metres, units, decimals);
    if (shape.from) out.bindings[shape.from] = '"offset"';
    if (end === 'blind') {
      const size = sized(shape.distance);
      if (size.refused) return drivenBy(shape.distance, size.refused);
      const depth = (size.metres ?? 0) - moved;
      if (shape.positive && depth <= 1e-9) return { name: module.name, refused: `${module.name}: that would make ${shape.distance} zero or less` };
      out.bindings[shape.distance] = lengthText(depth, units, decimals);
    }
    return out;
  }
  if (end === 'blind') {
    const size = sized(shape.distance);
    if (size.refused) return drivenBy(shape.distance, size.refused);
    if (size.metres !== null && Math.abs(along - size.metres) <= tolerance(size.metres)) return write(shape.distance, size.metres + moved);
  } else if (OFFSET_ENDS.has(end) && along > tolerance(0) && shape.offset) {
    const offset = sized(shape.offset);
    if (offset.refused) return drivenBy(shape.offset, offset.refused);
    return write(shape.offset, (offset.metres ?? 0) + moved, { positive: false });
  }
  if (end2 === 'blind' && shape.distance2) {          // Direction 2 goes the other way from the start
    const size = sized(shape.distance2);
    if (size.refused) return drivenBy(shape.distance2, size.refused);
    if (size.metres !== null && Math.abs(-along - size.metres) <= tolerance(size.metres)) return write(shape.distance2, size.metres - moved);
  } else if (OFFSET_ENDS.has(end2) && along < -tolerance(0) && shape.offset2) {
    const offset = sized(shape.offset2);
    if (offset.refused) return drivenBy(shape.offset2, offset.refused);
    return write(shape.offset2, (offset.metres ?? 0) - moved, { positive: false });
  }
  return null;
}

/** A drag of a face whose size is exactly a parameter (audit DM-112): { name, value, message } for the parameter's new value, null when it is worked out from others. */
export function parameterDrag(module, plane, drag, named, options) {
  const bindings = { ...(module.bindings || {}) }, used = {};
  for (const [field, text] of Object.entries(bindings)) {
    const found = named.find(row => row.name === PARAMETER.exec(String(text).trim())?.[1]);
    if (found && LITERAL_NUMBER.test(String(found.default ?? '').trim())) { bindings[field] = String(found.default).trim(); used[field] = found; }
  }
  const edit = featureDragEdit({ ...module, bindings }, plane, drag, options), found = edit?.field && used[edit.field];
  if (!found) return null;
  const others = (found.users || []).filter(name => name !== module.name);
  return { name: found.name, value: edit.bindings[edit.field], message: `The parameter ${found.name} sets this size${others.length ? `. ${others.join(', ')} ${others.length === 1 ? 'uses' : 'use'} it too` : ''}.` };
}

// A face whose place against the built feature gives the new size (dragRules.js).
function builtDragEdit(module, drag, built, { units, decimals }) {
  const found = Math.abs(drag?.metres || 0) > 1e-9 ? builtDrag(short(module.class), built, drag) : null;
  if (!found) return null;
  const written = module.bindings?.[found.field];
  if (written !== undefined && !LITERAL_NUMBER.test(String(written).trim())) return { name: module.name, refused: `${module.name}.${found.field} is set by ${String(written).trim()}: change it there` };
  if (found.refused) return { name: module.name, refused: `${module.name}: ${found.refused}` };
  const step = found.angle ? Math.PI / 180 : found.field === 'radius' ? 1e-4 : 0, whole = step ? Math.round(found.value / step) * step : 0;      // whole degrees, tenths of a millimetre
  const size = whole > 0 ? whole : found.value, text = found.angle ? `${Number((size * 180 / Math.PI).toFixed(decimals))} deg` : lengthText(size, units, decimals);
  return { name: module.name, field: found.field, metres: size, bindings: { [found.field]: text } };
}

// A drag of `metres` along the face's outward normal, on a box, a cylinder or a hole. Null: this face is not set by one size (a box's side at its corner).
function solidDragEdit(module, drag, { units, decimals, defaults }) {
  const n = unit(drag?.direction), b = module.bindings || {}, cls = short(module.class);
  if (!n || !Number.isFinite(drag?.metres) || Math.abs(drag.metres) < 1e-9) return null;
  const change = (field, grow) => {
    const size = lengthOf(module, field, defaults, units);
    if (size.driven) return { name: module.name, refused: `${module.name}.${field} is set by ${size.driven}: change it there` };
    if (size.metres === null) return null;
    const metres = size.metres + grow * (Math.sign(size.metres) || 1);
    if (metres * (Math.sign(size.metres) || 1) <= 1e-9) return { name: module.name, refused: `${module.name}: that would make ${field} zero or less` };
    return { name: module.name, field, metres, bindings: { [field]: lengthText(metres, units, decimals) } };
  };
  if (cls === 'Box') {
    const k = n.findIndex(c => Math.abs(c) > SQUARE), field = ['sizeX', 'sizeY', 'sizeZ'][k];
    if (k < 0) return null;
    const centred = word(b, 'anchor', 'corner') === 'centre', size = lengthOf(module, field, defaults, units).metres;
    const far = size === null || Math.sign(n[k]) === Math.sign(size || 1);
    return centred ? change(field, 2 * drag.metres) : far ? change(field, drag.metres) : null;      // the side at the corner moves the corner point too: a Press pull does that
  }
  const way = { X: [1, 0, 0], Y: [0, 1, 0], Z: [0, 0, 1] }[word(b, 'direction', 'Z')];
  if (!drag.round) {
    if (cls !== 'CylinderAt' || !way || b.at) return null;
    const height = lengthOf(module, 'height', defaults, units), square = dot(n, way);
    if (Math.abs(square) < SQUARE) return null;
    return height.metres !== null && Math.sign(square) !== Math.sign(height.metres || 1) ? null : change('height', drag.metres);
  }
  const cut = cls === 'HoleAtPoints' || word(b, 'operation', 'new') === 'cut', grow = cut ? -drag.metres : drag.metres;      // out of the wall of a hole is into the hole: it gets smaller
  const diameter = cls === 'HoleAtPoints' || (b.diameter !== undefined && lengthOf(module, 'diameter', defaults, units).metres !== 0);
  return change(diameter ? 'diameter' : 'radius', diameter ? 2 * grow : grow);
}

/** The fields of a feature a face drag can set as things stand (its blind distances): shown as pills even when the MT leaves them to the class default. */
export function drivingFields(module) {
  const shape = EXTRUDES[short(module?.class)], b = module?.bindings || {};
  if (!shape) return [];
  const out = [];
  const end = shape.end ? word(b, shape.end, 'blind') : 'blind';
  if (end === 'blind' || end === 'mid plane') out.push(shape.distance);
  else if (OFFSET_ENDS.has(end) && shape.offset) out.push(shape.offset);
  const end2 = shape.end2 ? word(b, shape.end2, 'none') : shape.distance2 ? 'blind' : 'none';
  if (end2 === 'blind' && shape.distance2) out.push(shape.distance2);
  else if (OFFSET_ENDS.has(end2) && shape.offset2) out.push(shape.offset2);
  return out;
}

const NUMERIC = new Set(['Length', 'Angle', 'Integer', 'Real', 'Number', 'Double', 'Float', 'Ratio']);

/**
 * The pills a double-click shows for a feature: its numeric inputs written in the MT (and its driving sizes even when left to the default), then the
 * dimensions of the sketch its profile comes from. parameters: the class's inputs ({ name, type, default }, from module.describe); modules: the model's.
 * Each row: { key, kind: 'feature' | 'sketch', module, field, label, text, editable, type, index?, list? }.
 */
export function featurePillRows(module, parameters = [], modules = [], named = []) {
  if (!module) return [];
  return builtPillRows(module, parameters, modules).map(row => throughParameter(row, named));
}

/** A size a parameter gives (audit DM-106): shown as "t = 10 mm" and changed in the parameter, with what else uses it. `named`: the file's parameters ({ name, default, users }). */
function throughParameter(row, named) {
  const found = named.find(item => item.name === PARAMETER.exec(row.text)?.[1]);
  if (!found || found.default === undefined || found.default === null) return row;
  const others = (found.users || []).filter(name => name !== row.module);
  return { ...row, parameter: found.name, text: String(found.default).trim(), editable: LITERAL_NUMBER.test(String(found.default).trim()), others };
}

function builtPillRows(module, parameters, modules) {
  const b = module.bindings || {}, rows = [], driving = new Set(drivingFields(module));
  const defaults = Object.fromEntries((parameters || []).map(row => [row.name, row.default]));
  const valueOf = name => b[name] ?? defaults[name];          // the panel's own rule: a row of a group that is off (Direction 2, Thin) is no pill (live check 2026-12-08)
  for (const row of parameters || []) {
    if (!NUMERIC.has(row.type)) continue;
    const group = groupOfRow(module.class, row.name);
    if (group && !groupOn(group, valueOf)) continue;
    const written = b[row.name] !== undefined, text = written ? String(b[row.name]).trim() : String(row.default ?? '').trim();
    if (!written && !driving.has(row.name)) continue;        // a default nobody chose: left out (an Extrude has 13 of them)
    if (!text) continue;
    rows.push({ key: `f:${row.name}`, kind: 'feature', module: module.name, field: row.name, label: row.name, text, type: row.type, editable: LITERAL_NUMBER.test(text) });
  }
  const sketch = /Sketches\.Sketch$/.test(module.class || '') ? module : sketchOf(module, modules);   // a sketch's own dimensions (a label clicked, Round 3 PF-055)
  if (sketch) rows.push(...sketchPillRows(sketch));
  return rows;
}

// The sketch a feature's profile (or its first sketch input) is read from.
function sketchOf(module, modules) {
  const names = Object.values(module.bindings || {}).flatMap(text => [...String(text).matchAll(/(?<![\w.])([A-Za-z_]\w*)\.(?:profile|profiles|region|regions|loops|path|curve)\b/g)].map(match => match[1]));
  return names.map(name => modules.find(row => row.name === name && /Sketches\.Sketch$/.test(row.class || ''))).find(Boolean) || null;
}

/** The dimensions of a sketch as pills: each `dim` of its entities whose value is an entry of the dimensions (#i) or angles (@i) list. */
export function sketchPillRows(sketch) {
  const b = numberedBindings(sketch.bindings), dims = listItems(b.dimensions), angles = listItems(b.angles);
  const read = readSketch(stringsIn(b.entities), dims, angles), rows = [];
  for (const item of read.items) {
    if (item?.t !== 'dim' || item.driven) { rows.push(...writtenSizes(item, read.items, sketch.name, dims)); continue; }
    const at = /^([#@])(\d+)$/.exec(String(item.value || ''));
    if (!at) { rows.push(...writtenSizes(item, read.items, sketch.name, dims)); continue; }
    const list = at[1] === '#' ? 'dimensions' : 'angles', index = Number(at[2]), text = (list === 'dimensions' ? dims : angles)[index];
    if (text === undefined) continue;
    const what = [item.edge, item.a, item.b, item.c].filter(Boolean).join('–');
    rows.push({ item: read.items.indexOf(item), key: `s:${list}:${index}`, kind: 'sketch', module: sketch.name, field: list, index, list, label: `${item.kind} ${what}`.trim(), text: sizeBody(text).trim(),
      type: list === 'angles' ? 'Angle' : 'Length', editable: LITERAL_NUMBER.test(sizeBody(text).trim()), ...(sizeName(text) ? { size: sizeName(text) } : {}) });
  }
  return rows;
}

// Audit DM-105: the sizes written in a sketch's statements themselves (`rectangle r a 60mm 30mm`, `circle c m 6mm`, `fillet f p 3mm`, `dim dx a b 40mm`) have a pill too. A place
// (point P 10mm 5mm) is no size. A circle that a dimension sizes shows that dimension only.
const SHAPE_SIZES = { rectangle: ['width', 'height'], slot: ['width'], eslot: ['width', 'reach'], polygon: ['radius'], fillet: ['radius'], chamfer: ['size'], circle: ['radius'], offset: ['distance'], major: ['length'], minor: ['length'] };
const LENGTH_WORD = /^(?:-?(?:\d+\.?\d*|\.\d+)(?:mm|cm|m|in)|#\d+)$/;      // #0: an entry of the sketch's own dimensions
function writtenSizes(item, items, module, dims = []) {
  const index = items.indexOf(item), text = writeItem(item), words = text.split(/\s+/), head = words[0];
  const listed = /^#(\d+)$/;
  const pill = (word, label, type = 'Length') => listed.test(words[word]) ? listPill(word, label) : ({ item: index, words, key: `e:${index}:${word}`, kind: 'sketch', module, field: 'entities', list: 'entities', index, word, label, text: words[word], type, editable: true });
  const listPill = (word, label) => {
    const at = Number(words[word].slice(1)), text = dims[at];
    return text === undefined ? null : { item: index, words, key: `s:dimensions:${at}`, kind: 'sketch', module, field: 'dimensions', index: at, list: 'dimensions', label, text: sizeBody(text).trim(), type: 'Length',
      editable: LITERAL_NUMBER.test(sizeBody(text).trim()), ...(sizeName(text) ? { size: sizeName(text) } : {}) };
  };
  if (head === 'dim') {
    const word = words.findIndex((token, at) => at > 2 && LITERAL_NUMBER.test(token));
    return word < 0 ? [] : [pill(word, words.slice(1, word).join(' '), ['angle', 'corner', 'anglepts', 'arcangle', 'doubleangle'].includes(words[1]) ? 'Angle' : 'Length')];
  }
  const names = SHAPE_SIZES[head];
  if (!names) return [];
  if (head === 'circle' && items.some(other => other.t === 'dim' && other.edge === words[1] && ['radius', 'diameter'].includes(other.kind))) return [];
  const found = words.map((token, at) => [token, at]).filter(([token, at]) => at > 1 && LENGTH_WORD.test(token));
  if (words[2] === 'tangent' || found.length > 6) return [];
  const named = [];
  let free = found.map(([, at]) => at).filter(at => !['round', 'chamfer', 'dia'].includes(words[at - 1]));
  if (head === 'rectangle' && words[2] === 'centre' && free.length === 4) free = free.slice(2);      // centre U V W H: the first two are a place
  free.slice(0, names.length).forEach((at, number) => named.push(pill(at, `${head} ${words[1]} ${names[number]}`)));
  for (const [, at] of found) if (['round', 'chamfer', 'dia'].includes(words[at - 1])) named.push(pill(at, `${head} ${words[1]} ${words[at - 1] === 'dia' ? 'diameter' : words[at - 1]}`));
  return named.filter(Boolean);
}

/**
 * The bindings a pill's new text writes: the feature's one input, or the sketch's whole dimensions (or angles) list with that one entry changed.
 * A bare number takes the file's unit (Length) or degrees (Angle). null when the text is empty or the row cannot be edited.
 */
export function pillEditBindings(row, text, modules = [], units = 'm') {
  const typed = String(text ?? '').trim();
  if (!row?.editable || !typed) return null;
  const bare = /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/.test(typed);
  const value = !bare ? typed : row.type === 'Length' ? `${typed} ${units}` : row.type === 'Angle' ? `${typed} deg` : typed;
  if (row.parameter) return { parameter: row.parameter, default: value };
  if (row.kind === 'feature') return { name: row.module, bindings: { [row.field]: value } };
  const sketch = modules.find(item => item.name === row.module);
  if (!sketch) return null;
  if (row.list === 'entities') return entityEdit(sketch, row, value);
  if (row.size) { const bindings = sizeBinding(sketch.bindings, `${row.size} := `, value); return bindings && { name: row.module, bindings }; }
  const items = listItems(sketch.bindings?.[row.list]);
  if (row.index >= items.length) return null;
  items[row.index] = value;
  return { name: row.module, bindings: { [row.list]: `[${items.join(', ')}]` } };
}

// One size inside a sketch statement: a plain length only, since the statement has no room for an expression.
function entityEdit(sketch, row, value) {
  const statements = listItems(sketch.bindings?.entities), b = numberedBindings(sketch.bindings);
  const written = value.replace(/\s+/g, '').replace(/^(-?[\d.]+)deg$/, '$1');
  if (!LITERAL_NUMBER.test(written) || row.index >= statements.length) return { refused: 'This size is written in the sketch itself and takes a plain number. Edit the sketch to make it a dimension.' };
  const item = readSketch(stringsIn(b.entities), listItems(b.dimensions), listItems(b.angles)).items[row.index], own = String(stringsIn(sketch.bindings?.entities)[row.index] ?? '').trim().split(/\s+/);
  const words = writeItem(item).split(/\s+/);
  if (sketch.bindings?.sizes && own.length === words.length) words.splice(0, words.length, ...own);      // as it is written, with the names of its sizes
  words[row.word] = written;
  statements[row.index] = JSON.stringify(words.join(' '));
  return { name: row.module, bindings: { entities: `[${statements.join(', ')}]` } };
}

/** The class defaults of a described class, by input name ({ parameters: [{ name, default }] }). */
export const defaultsOf = described => Object.fromEntries((described?.parameters || []).filter(row => row.default !== undefined && row.default !== null).map(row => [row.name, String(row.default).trim()]));

/** The face's maker can be edited from its face only when the face is the module's own (not made by a call inside a module of the user's own). */
export const ownStep = step => Boolean(step?.module) && String(step.path || '') === `make_output.${step.module}`;
