// A short name for what a model holds, to tell whether it changed: two models with the same content get the same name, also when one is a copy.
// It was the whole model as JSON text, every mesh included: 118 MB for a road bike, and ten such texts were alive after four changes, more than
// half of the page's memory (2026-12-16; a gas turbine froze the page). The numbers are now hashed where they are and nothing is written out.
const number = new Float64Array(1), bits = new Uint32Array(number.buffer);
const step1 = (hash, word) => { const mixed = Math.imul(hash ^ word, 2654435761); return mixed ^ (mixed >>> 15); };
const step2 = (hash, word) => { const mixed = Math.imul(hash ^ word, 1597334677); return mixed ^ (mixed >>> 13); };
let a = 0, b = 0;      // the two halves of the hash being made
const add = word => { a = step1(a, word); b = step2(b, word); };
const addText = text => { add(text.length); for (let at = 0; at < text.length; at += 1) add(text.charCodeAt(at)); };
const lists = new WeakMap();      // a list that a reply brought is not changed after: hashed once, however many models share it

function addList(list) {
  let known = lists.get(list);
  if (!known) {
    const before = [a, b];
    a = 0x9e3779b9; b = 0x85ebca6b; add(list.length);
    for (const item of list) addValue(item, false);
    known = [a, b];
    if (list.length > 16) lists.set(list, known);
    [a, b] = before;
  }
  add(5); add(known[0]); add(known[1]);
}
function addValue(value, inObject) {
  if (typeof value === 'number') { add(1); if (Number.isFinite(value)) { number[0] = value === 0 ? 0 : value; add(bits[0]); add(bits[1]); } else add(0); return; }
  if (typeof value === 'string') { add(2); addText(value); return; }
  if (value === true || value === false) { add(value ? 3 : 4); return; }
  if (value === null || value === undefined || typeof value !== 'object') { add(inObject ? 6 : 7); return; }
  if (Array.isArray(value)) { addList(value); return; }
  add(8);
  // a placed copy (workspaceTransport.js instanceRow) is named by the shared list and its matrix: reading `vertices` would make a list of its own
  const local = Object.prototype.hasOwnProperty.call(value, 'localVertices') ? value.localVertices : null;
  for (const key of Object.keys(value)) {
    if (local && key === 'vertices') { addText('localVertices'); addList(local); continue; }
    const item = value[key];
    if (item === undefined) continue;      // as in JSON: a key without a value is no key
    addText(key); addValue(item, true);
  }
  add(9);
}
export function signatureOf(model) {
  a = 0x1b873593; b = 0xcc9e2d51;
  addValue(model, true);
  return `${(a >>> 0).toString(16).padStart(8, '0')}${(b >>> 0).toString(16).padStart(8, '0')}`;
}

// The undo steps keep their text; the shapes only of those nearest to where you are, up to `most` vertices and triangles together (a list that
// several steps share counts once). A step without shapes is built again from its text when you go back to it (useModelEditing.js restore).
export const HISTORY_ROWS = 3_000_000;
export function leanHistory(entries, cursor, most = HISTORY_ROWS) {
  const seen = new Set(), near = entries.map((entry, index) => index).sort((one, two) => Math.abs(one - cursor) - Math.abs(two - cursor) || two - one);
  let rows = 0, out = entries;
  for (const index of near) {
    const entry = entries[index];
    if (!entry?.geometry) continue;
    if (rows <= most) for (const mesh of entry.geometry.wireframe?.meshes || entry.geometry.meshes || [])
      for (const list of [mesh?.localVertices || (Object.getOwnPropertyDescriptor(mesh || {}, 'vertices') || {}).value, mesh?.triangles])
        if (Array.isArray(list) && !seen.has(list)) { seen.add(list); rows += list.length; }
    if (rows <= most || index === cursor || !entry.source) continue;      // a step with no text can only be shown from its shapes
    if (out === entries) out = entries.slice();
    const { geometry, recipe, ...lean } = entry;      // eslint-disable-line no-unused-vars
    out[index] = lean;
  }
  return out;
}
