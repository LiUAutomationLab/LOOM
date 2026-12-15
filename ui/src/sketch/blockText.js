// How a sketch block and its copies are written (audit SK-114, kernel/sketch_blocks.py), and nothing else: sketchModel.js reads it too.
//   block link = point b 40mm 0mm; line bar O b        the definition, O its base point
//   insert link1 link 10mm 20mm turn 30 scale 2 fixed  one copy: its shapes are link1.bar, link1.b
const wordsOf = text => String(text ?? '').trim().match(/"(?:[^"\\]|\\.)*"|\S+/g) || [];
export const isBlock = item => item.t === 'raw' && /^block\s/.test(item.text.trim());
export const isCopy = item => item.t === 'raw' && /^insert\s/.test(item.text.trim());

// The definition as { name, rows: the statements in it }.
export function readBlock(item) {
  const [, name, body] = /^block\s+(\S+)\s*=\s*([\s\S]*)$/.exec(item.text.trim()) || [];
  if (!name) return null;
  const rows = [''];
  for (const piece of body.match(/"(?:[^"\\]|\\.)*"|;|[^;"]+|"/g) || []) { if (piece === ';') rows.push(''); else rows[rows.length - 1] += piece; }
  return { name, rows: rows.map(row => row.trim()).filter(Boolean) };
}
export const writeBlock = (name, rows) => `block ${name} = ${rows.join('; ')}`;

// A copy as { name, block, u, v (as typed), turn, scale (numbers), fixed }.
export function readCopy(text) {
  const words = wordsOf(text), out = { name: words[1], block: words[2], u: words[3], v: words[4], turn: 0, scale: 1, fixed: words.includes('fixed', 5) };
  for (let i = 5; i < words.length; i += 1) if (words[i] === 'turn' || words[i] === 'scale') out[words[i]] = Number(words[i + 1]);
  return out;
}
const tidy = value => String(Number(Number(value).toFixed(7)));
// The words after U V, so a derived sketch (the same words after its entry) is written the same way.
export const placeWords = ({ u, v, turn = 0, scale = 1, fixed = false }) => [u, v, ...(turn ? ['turn', tidy(turn)] : []), ...(scale !== 1 ? ['scale', tidy(scale)] : []), ...(fixed ? ['fixed'] : [])].join(' ');
export const writeCopy = copy => `insert ${copy.name} ${copy.block} ${placeWords(copy)}`;

// Is the copy this shape belongs to held where it is? null: it belongs to no copy.
export const copyHeld = (model, name) => { const item = copyOf(model, name); return item ? readCopy(item.text).fixed : null; };
export const holdCopy = (model, name, fixed) => { const held = copyOf(model, name); return { ...model, items: model.items.map(item => (item === held ? { ...item, text: writeCopy({ ...readCopy(item.text), fixed }) } : item)) }; };
// What the next click of Insert shape does: (model, pick) => the new model, set by SketchBlocks.jsx when a shape is chosen
export const toPlace = { now: null };

const millimetres = metres => `${Number((metres * 1000).toFixed(6))}mm`;
const LENGTHS = { mm: 1e-3, cm: 1e-2, m: 1, in: 0.0254, ft: 0.3048 };
export function metresOf(text) {
  const [, number, unit] = /^([-+\d.eE]+?)(mm|cm|m|in|ft)?$/.exec(String(text)) || [];
  return number === undefined ? NaN : Number(number) * (unit ? LENGTHS[unit] : 1);
}
export const placeText = (u, v) => ({ u: millimetres(u), v: millimetres(v) });

// The sketch with each copy where the solver put it: `places` is its answer's `blocks` ({ copy: { u, v (metres), turn (degrees) } }). A copy that
// did not move keeps its text as typed. Returns { items, texts: Map(old text -> new) } or null when nothing moved.
export function copiesAt(items, places = {}) {
  const texts = new Map();
  const next = items.map(item => {
    const copy = isCopy(item) && readCopy(item.text), at = copy && places?.[copy.name];
    if (!at) return item;
    const round = (a, b) => Math.abs(((a - b) % 360 + 540) % 360 - 180);
    if (Math.abs(metresOf(copy.u) - at.u) < 5e-10 && Math.abs(metresOf(copy.v) - at.v) < 5e-10 && round(copy.turn, at.turn) < 1e-7) return item;
    const turn = Number(at.turn.toFixed(7)), text = writeCopy({ ...copy, ...placeText(at.u, at.v), turn });
    if (text === item.text) return item;
    texts.set(item.text, text);
    return { ...item, text };
  });
  return texts.size ? { items: next, texts } : null;
}
// The copy a shape or a point belongs to (`link1.bar` -> the item of link1), or null.
export const copyOf = (model, name) => model.items.find(item => { const copy = isCopy(item) && readCopy(item.text).name; return copy && (name === copy || String(name).startsWith(`${copy}.`)); }) || null;
