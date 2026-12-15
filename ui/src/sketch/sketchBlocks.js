// Sketch blocks in the editor (audit SK-114, SK-030, SK-139): make one from the selection, put in copies, change the block once for all copies,
// and write one copy out as plain shapes. Pure functions on the sketch model; SketchBlocks.jsx has the dialog, blockText.js the two statements.
import { ORIGIN, appendItems, edgesOf, pointAt, pruneDimensions, readSketch, writeItem, writtenOut } from './sketchModel.js';
import { copyOf, isBlock, isCopy, metresOf, placeText, readBlock, readCopy, writeBlock, writeCopy } from './blockText.js';
import { freshName, takenNames } from './sketchTools.js';
import { sizeName } from './sizeName.js';
import { sizeNameProblem } from './sketchSizes.js';

export { copyOf, isBlock, isCopy, readBlock, readCopy };
const NAME = /^[A-Za-z][A-Za-z0-9_]*$/;
const SHAPE_KINDS = ['point', 'line', 'axis', 'arc', 'circle', 'ellipse', 'spline', 'fillet'];
// Raw statements that are no shape: they name shapes (as the model's own NAMES_ONLY), or belong to the sketch itself
const ABOUT = ['infinite', 'oneway', 'weight', 'concentric', 'collinear', 'bisect', 'along', 'smooth', 'curvature', 'flow', 'equallength', 'intersection', 'coradial'];
const OF_THE_SKETCH = ['region', 'canvas', 'block'];
const NEVER = ['block', 'region', 'canvas', 'project', 'silhouette', 'intersect', 'include', 'face', 'spun', 'sketch', 'curve', 'pierce', 'datum', 'spot', 'derived'];      // kernel sketch_blocks NOT_INSIDE
const PARTS = /"(?:[^"\\]|\\.)*"|[^\s;"]+|;|"/g;
const wordsOf = text => String(text).match(/"(?:[^"\\]|\\.)*"|\S+/g) || [];
const headOf = item => (item.t === 'raw' ? wordsOf(item.text)[1] : item.name);
const isShape = item => SHAPE_KINDS.includes(item.t) || (item.t === 'raw' && !ABOUT.includes(wordsOf(item.text)[0]) && !OF_THE_SKETCH.includes(wordsOf(item.text)[0]));
const many = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;

export const blocksOf = model => model.items.filter(isBlock).map(readBlock).filter(Boolean);
export const copiesOf = (model, block) => model.items.filter(item => isCopy(item) && (!block || readCopy(item.text).block === block)).map(item => readCopy(item.text));

// Why a block cannot have this name, in words; '' when it can.
export function blockNameProblem(model, name) {
  const clean = String(name ?? '').trim();
  if (!NAME.test(clean)) return 'A name is one word: letters, digits and _, starting with a letter (link, slot_2).';
  if (takenNames(model).has(clean)) return `${clean} is the name of something in this sketch. Pick another name.`;
  return '';
}
export function freshBlockName(model, base) {
  const clean = String(base).replace(/\W/g, '_');
  if (!blockNameProblem(model, clean)) return clean;
  for (let n = 2; ; n += 1) if (!blockNameProblem(model, `${clean}_${n}`)) return `${clean}_${n}`;
}

// The statement's words from the first name on, each through `change`
const renamed = (text, change) => { let at = 0; return String(text).replace(PARTS, word => (at++ ? change(word) : word)); };

// ---------------------------------------------------------------- making a block
// What goes into a block made of `names` (shapes and points): { items: Set, base: 'O' when it must be, points: [names] } or { error }.
export function blockParts(model, names) {
  const byName = new Map(), edges = new Map(edgesOf(model).map(edge => [edge.name, edge]));
  for (const item of model.items) if (isShape(item) && headOf(item) && !byName.has(headOf(item))) byName.set(headOf(item), item);
  const ownerOf = word => {
    if (edges.get(word)?.made && byName.has(edges.get(word).made)) return byName.get(edges.get(word).made);
    let name = word;
    while (name) { if (byName.has(name)) return byName.get(name); if (!name.includes('.')) return null; name = name.slice(0, name.lastIndexOf('.')); }
    return null;
  };
  const items = new Set(), queue = [...names].map(ownerOf).filter(Boolean);
  let origin = [...names].includes(ORIGIN);
  while (queue.length) {
    const item = queue.pop();
    if (items.has(item)) continue;
    if (item.linkedStatement) return { error: `${headOf(item)} follows the part. Right-click it, Break link, then make the block.` };
    items.add(item);
    if (isCopy(item)) continue;
    for (const word of wordsOf(writeItem(item)).slice(2)) { if (word === ORIGIN) origin = true; const owner = ownerOf(word); if (owner) queue.push(owner); }
  }
  if (![...items].some(item => item.t !== 'point') && items.size < 2) return { error: 'Select the lines of the block first.' };
  const points = [...items].filter(item => item.t === 'point').map(item => item.name);
  return { items, ownerOf, base: origin ? ORIGIN : null, points };
}
// Where a block's base point goes when nobody said: the point furthest down and left.
export const likelyBase = (model, parts) => parts.base || [...parts.points].sort((a, b) => { const p = pointAt(model, a), q = pointAt(model, b); return (p.u + p.v) - (q.u + q.v); })[0] || ORIGIN;

// The sketch with the selection as block `name` and one copy of it in its place: { model, copy } or { error }. `base`: the point that becomes O.
// Rules and sizes between its own shapes go in with them; the ones that reach outside stay, and name the copy's points.
export function makeBlock(model, names, name, base = null) {
  const problem = blockNameProblem(model, name);
  if (problem) return { error: problem };
  const parts = blockParts(model, names);
  if (parts.error) return parts;
  const from = parts.base || base || likelyBase(model, parts), origin = pointAt(model, from), atOrigin = from === ORIGIN;
  if (!origin || (!atOrigin && !parts.points.includes(from))) return { error: `${from} is not a point of the selection. Pick one of its points as the base point.` };
  const copy = freshName(model, name), frame = [ORIGIN, 'H', 'V'], rows = [], points = new Map();
  let fixed = atOrigin, first = -1;
  const inside = word => Boolean(parts.items.has(parts.ownerOf(word)));
  const own = word => (word === from && !atOrigin ? ORIGIN : word);
  const out = word => (word === from && !atOrigin ? `${copy}.O` : inside(word) ? `${copy}.${word}` : word);
  const items = [];
  for (const item of model.items) {
    const words = wordsOf(writeItem(item));
    if (parts.items.has(item)) {
      if (first < 0) first = items.length;
      if (item.t === 'point') {
        fixed ||= Boolean(item.fixed);
        if (item.name !== from) { points.set(item.name, true); rows.push(writeItem({ ...item, u: item.u - origin.u, v: item.v - origin.v, fixed: false })); }
      } else if (isCopy(item)) {
        const row = readCopy(item.text);
        rows.push(writeCopy({ ...row, ...placeText(metresOf(row.u) - origin.u, metresOf(row.v) - origin.v) }));
      } else if (item.t === 'raw' && !atOrigin && (words[0] === 'equation' || (['line', 'axis', 'arc', 'circle', 'cline', 'xline', 'ray'].includes(words[0]) && Number.isFinite(metresOf(words[2]))))) {
        return { error: `${words[1]} is written with places of its own. Make the block about the origin, or draw it with points.` };
      } else rows.push(renamed(writeItem(item), own));
      continue;
    }
    if (isBlock(item) || item.linkedStatement || (item.t === 'raw' && wordsOf(item.text)[0] === 'canvas')) { items.push(item); continue; }
    const refs = words.slice(1), mine = refs.filter(inside), theirs = refs.filter(word => !inside(word) && (parts.ownerOf(word) || (frame.includes(word) && !atOrigin)));
    if (!mine.length) { items.push(item); continue; }
    if (item.t === 'construction') {      // a list: the block's own names go in, the others stay
      rows.push(writeItem({ ...item, refs: item.refs.filter(inside) }));
      if (item.refs.some(word => !inside(word))) items.push({ ...item, refs: item.refs.filter(word => !inside(word)) });
      continue;
    }
    if (item.t === 'fix' || item.t === 'fixcurve') {
      fixed = true;
      const rest = item.t === 'fixcurve' ? item.refs.filter(word => !inside(word)) : [];
      if (rest.length) items.push({ ...item, refs: rest });
      continue;
    }
    if (!theirs.length && !isShape(item) && !OF_THE_SKETCH.includes(words[0])) {
      const { at, hidden, flip, ordinate, ...plain } = item;      // where a value is drawn is the sketch's business
      rows.push(renamed(writeItem(plain), own));
    } else items.push(readSketch([renamed(writeItem(item), out)]).items[0]);
  }
  if (!rows.length) return { error: 'Select the lines of the block first.' };
  const made = readSketch([writeBlock(name, rows), writeCopy({ name: copy, block: name, ...placeText(origin.u, origin.v), fixed })]).items;
  return { model: { ...model, items: [...items.slice(0, first), ...made, ...items.slice(first)] }, copy, fixed };
}

// ---------------------------------------------------------------- copies
// One more copy of a block at a click: { model, name }. `on`: the point clicked, which its base point is then joined to.
export function insertCopy(model, block, [u, v], { turn = 0, scale = 1, fixed = false, on = null } = {}) {
  const name = freshName(model, block), next = appendItems(model, readSketch([writeCopy({ name, block, ...placeText(u, v), turn, scale, fixed })]).items);
  return { name, model: on ? appendItems(next, [{ t: 'coincident', a: `${name}.O`, b: on }]) : next };
}
export function changeCopy(model, name, change) {
  return { ...model, items: model.items.map(item => (isCopy(item) && readCopy(item.text).name === name ? { ...item, text: writeCopy({ ...readCopy(item.text), ...change }) } : item)) };
}
// One copy as plain shapes that can be changed on their own: the other copies and the block stay.
export function explodeCopy(model, name) {
  const edges = edgesOf(model).filter(edge => edge.made === name).map(edge => edge.name);
  return edges.length ? writtenOut(model, edges, true) : model;
}

// ---------------------------------------------------------------- changing the block itself
// The sketch with only what is in the block on the paper, its base point at the origin; closeBlock puts it back. The sketch round it waits in
// `editing.outer`, so undo, sizes and the solver work as in any sketch.
export function openBlock(model, name) {
  const item = model.items.find(row => isBlock(row) && readBlock(row)?.name === name);
  if (!item) return null;
  const others = model.items.filter(row => isBlock(row) && row !== item);
  const { made, derived, ...plain } = model;
  return { ...plain, derived: {}, items: [...others, ...readSketch(readBlock(item).rows).items], editing: { name, outer: model.items.map(row => (row === item ? { t: 'raw', text: `block ${name} =`, slot: true } : row)).filter(row => row.slot || !isBlock(row)) } };
}
export function closeBlock(model) {
  const { editing, made, derived, ...plain } = model;
  if (!editing) return { model };
  const own = model.items.filter(item => !isBlock(item)), wrong = own.find(item => item.linkedStatement || (item.t === 'raw' && NEVER.includes(wordsOf(item.text)[0])));
  if (wrong) return { error: `${headOf(wrong)} reads another part of the model, and a block cannot. Break its link or delete it.` };
  if (!own.length) return { error: 'The block has nothing in it. Draw something, or undo.' };
  const rows = own.map(item => { const { at, hidden, flip, ordinate, ...rest } = item; return writeItem(item.t === 'dim' ? rest : item); });
  const slot = { t: 'raw', text: writeBlock(editing.name, rows) }, blocks = model.items.filter(isBlock);
  return { model: pruneDimensions({ ...plain, derived: {}, items: editing.outer.flatMap(item => (item.slot ? [...blocks, slot] : [item])) }), copies: copiesOf({ items: editing.outer }, editing.name).length };
}
// A block no copy uses, taken out.
export function dropBlock(model, name) {
  const used = copiesOf(model, name).length + blocksOf(model).filter(row => row.rows.some(text => new RegExp(`^insert\\s+\\S+\\s+${name}\\s`).test(text))).length;
  if (used) return { error: `${many(used, 'copy').replace('copys', 'copies')} of ${name} ${used === 1 ? 'is' : 'are'} in use. Delete ${used === 1 ? 'it' : 'them'} first.` };
  return { model: pruneDimensions({ ...model, items: model.items.filter(item => !(isBlock(item) && readBlock(item)?.name === name)) }) };
}

// ---------------------------------------------------------------- shapes from the list
const LISTS = [['angles', '@', /deg|rad/], ['counts', '%', /^\s*\d+\s*$/], ['dims', '#', /./]];
// A shape of the Insert shape list put in this sketch as a block: { model, name }. `sizes`: { name: text } as typed in the dialog. The blocks it
// needs come along; a name that is taken here gets a number.
export function bringShape(model, shape, sizes = {}) {
  const found = blocksOf(model).find(row => row.name === shape.name), given = shape.sizes.map(size => ({ ...size, value: String(sizes[size.name] ?? size.value).trim() }));
  let next = { ...model, dims: [...(model.dims || [])], angles: [...(model.angles || [])], counts: [...(model.counts || [])] };
  if (shape.group === 'This sketch' && found) return { model, name: shape.name };
  const names = new Map(), tokens = new Map(), rows = shape.statements.map(text => readBlock({ t: 'raw', text }));
  for (const row of rows) names.set(row.name, freshBlockName(next, row.name));
  const taken = new Set([...takenNames(model), ...names.values()]);
  const label = new Map(given.map(({ name }) => {
    let free = name;
    for (let n = 2; taken.has(free) || sizeNameProblem(next, free); n += 1) free = `${names.get(shape.name)}_${name}${n > 2 ? n : ''}`;
    taken.add(free);
    return [name, free];
  }));
  for (const { name, value } of given) {
    const body = value.replace(/(?<![\w.])[A-Za-z_]\w*(?![\w.])/g, word => label.get(word) || word), [list, sign] = LISTS.find(([, , pattern]) => pattern.test(body));
    tokens.set(name, `${sign}${next[list].length}`);
    next[list] = [...next[list], `${label.get(name)} := ${body}`];
  }
  const texts = rows.map(row => writeBlock(names.get(row.name), row.rows.map(text => {
    let at = 0;
    return text.replace(PARTS, word => {
      at += 1;
      if (at === 3 && /^insert\s/.test(text)) return names.get(word) || word;
      const [, minus, size, times] = at > 2 ? /^([-+]?)([A-Za-z_]\w*)(\*[-+]?[\d.]+)?$/.exec(word) || [] : [];
      return size && tokens.has(size) ? `${minus}${tokens.get(size)}${times || ''}` : word;
    });
  })));
  next = appendItems(next, readSketch(texts).items);
  return { model: model.counts || next.counts.length ? next : (({ counts, ...rest }) => rest)(next), name: names.get(shape.name) };
}
// What saving a block as your own shape sends: its statements and the blocks it needs, with each size as a number under its name.
export function shapeToSave(model, name, { length, angle, count }) {
  const all = new Map(blocksOf(model).map(row => [row.name, row])), order = [];
  const add = (one, above = []) => { if (above.includes(one) || order.includes(one) || !all.has(one)) return; for (const text of all.get(one).rows) if (/^insert\s/.test(text)) add(readCopy(text).block, [...above, one]); order.push(one); };
  add(name);
  const sizes = new Map(), says = { '#': ['dims', value => `${Number((length(value) * 1000).toFixed(6))} mm`], '@': ['angles', value => `${Number((angle(value) * 180 / Math.PI).toFixed(7))} deg`], '%': ['counts', value => String(count(value))] };
  const statements = order.map(one => writeBlock(one, all.get(one).rows).replace(/"(?:[^"\\]|\\.)*"|(^|\s)([-+]?)([#@%])(\d+)(?![\w.])/g, (whole, before, minus, sign, index) => {
    if (!sign) return whole;
    const [list, text] = says[sign], own = model[list]?.[index], label = sizeName(own) || `size_${{ '#': '', '@': 'a', '%': 'n' }[sign]}${Number(index) + 1}`;
    sizes.set(label, text(own));
    return `${before}${minus}${label}`;
  }));
  return { name, statements, sizes: [...sizes].map(([label, value]) => ({ name: label, value })) };
}

// The blocks of this sketch as the list shows them, before the ones the server knows. `draw(rows)`: their outline, when the solver has said it.
export const ownShapes = (model, pictures = {}) => blocksOf(model).map(row => ({ name: row.name, title: row.name, group: 'This sketch', statements: [], sizes: [], copies: copiesOf(model, row.name).length, ...(pictures[row.name] || {}) }));
// The outline of a block from one of its copies on the paper: { path, box } in mm, v up.
export function pictureOfCopy(model, samples = {}) {
  const out = {};
  for (const copy of copiesOf(model)) {
    if (out[copy.block]) continue;
    const edges = edgesOf(model).filter(edge => edge.made === copy.name && !edge.construction && edge.t !== 'axis'), runs = edges.map(edge => runOf(model, edge, samples)).filter(run => run?.length > 1 && run.flat().every(Number.isFinite));
    if (!runs.length) continue;
    const us = runs.flatMap(run => run.map(p => p[0] * 1000)), vs = runs.flatMap(run => run.map(p => -p[1] * 1000)), u = Math.min(...us), v = Math.min(...vs);
    out[copy.block] = { path: runs.map(run => `M${run.map(p => `${(p[0] * 1000).toFixed(3)} ${(-p[1] * 1000).toFixed(3)}`).join('L')}`).join(''), box: [u, v, Math.max(...us) - u, Math.max(...vs) - v] };
  }
  return out;
}
function runOf(model, edge, samples) {
  const at = name => { const p = pointAt(model, name); return p && [p.u, p.v]; };
  if (edge.t === 'line') return [at(edge.a), at(edge.b)];
  if (samples[edge.name]?.length) return samples[edge.name];
  const c = edge.c && at(edge.c), a = edge.a && at(edge.a), b = edge.b && at(edge.b), r = edge.t === 'circle' ? edge.r : c && a && Math.hypot(a[0] - c[0], a[1] - c[1]);
  if (!c || !r) return null;
  const start = a ? Math.atan2(a[1] - c[1], a[0] - c[0]) : 0, stop = b ? Math.atan2(b[1] - c[1], b[0] - c[0]) : 0, full = 2 * Math.PI;
  let turn = edge.t === 'circle' ? full : ((stop - start) % full + full) % full || full;
  if (edge.cw) turn -= full;
  return Array.from({ length: 33 }, (_, i) => [c[0] + r * Math.cos(start + turn * i / 32), c[1] + r * Math.sin(start + turn * i / 32)]);
}

// ---------------------------------------------------------------- what moves (SK-139)
// How a sketch of blocks is held, in words for the note after a change: 'Two copies, 1 degree free'. '' without copies.
export function mechanismNote(model, solved) {
  const copies = copiesOf(model).length;
  if (!copies || !solved?.solved || !Number.isFinite(solved.dof)) return '';
  return solved.dof === 0 ? `${many(copies, 'copy').replace('copys', 'copies')}, nothing left to move` : `${many(copies, 'copy').replace('copys', 'copies')}, ${many(solved.dof, 'way')} left to move: drag one to turn the mechanism`;
}
