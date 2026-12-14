// The values last used per feature type (Audit PF-011, 2026-12-08): as SolidWorks remembers the last end condition, depth and radius, a new Fillet
// opens with the radius the last Fillet was given, a new Extrude with its distance and operation. Kept in the browser (localStorage), one record per
// class. Only typed values are kept: a length, an angle, a number, a true/false or a quoted choice. Picks (faces, edges, points), references to other
// features and expressions of parameters belong to the model they were made in and are never kept. A remembered value only fills a row the panel
// opened empty: a value the file states, or one carried in (a right-click's face, the values of the kind switched from), is never replaced.
const STORE = 'mt.lastUsed';
const MAX_CLASSES = 200;   // the record stays small: the classes used longest ago drop out first

// A plain value that means the same in any model: 5 mm, -30 deg, 3, 0.25, true, "cut". Not a list, a reference or an expression.
const PLAIN = /^(-?\d+(\.\d+)?([eE][-+]?\d+)?(\s*[A-Za-z°%]+(\^?\d)?)?|true|false|"[^"\\]*")$/;
const VALUE_TYPES = new Set(['Length', 'Angle', 'Integer', 'Real', 'Number', 'Boolean', 'String']);
// the edge selector's words, and the way round a feature goes from the face or edge it was put on: both belong to that model's picks
const SIDE_OF_PICK = new Set(['selector', 'reverse', 'flip', 'axisEnds']);

// The rows whose value can be remembered: a typed value, not a pick (`isPick(name)`, from moduleCommands.pickOnlyFor) and not the word list of an
// edge selector. A String only when it is a choice from a list (operation "cut", corner "miter"): free text (a file path, sketch text) belongs to its model.
export function rememberedRows(rows = [], isPick = () => false) {
  return rows.filter(row => VALUE_TYPES.has(row.type) && !isPick(row.name) && !SIDE_OF_PICK.has(row.name) && (row.type !== 'String' || Array.isArray(row.domain?.options)));
}

const read = storage => {
  try { const data = JSON.parse(storage?.getItem(STORE) || '{}'); return data && typeof data === 'object' && !Array.isArray(data) ? data : {}; } catch { return {}; }
};

// Keeps what a feature was inserted with: `sent` is the panel's values as written to the MT (a bare 5 already given its unit).
export function rememberValues(cls, rows, sent = {}, storage = globalThis.localStorage) {
  if (!cls || !storage) return;
  const kept = Object.fromEntries(rows.map(row => [row.name, String(sent[row.name] ?? '').trim()]).filter(([, text]) => text && PLAIN.test(text)));
  if (!Object.keys(kept).length) return;
  const data = read(storage);
  delete data[cls];
  data[cls] = kept;       // newest last: the oldest classes are the first keys
  const names = Object.keys(data);
  for (const old of names.slice(0, Math.max(0, names.length - MAX_CLASSES))) delete data[old];
  try { storage.setItem(STORE, JSON.stringify(data)); } catch { /* full or blocked: the values still apply this time */ }
}

// The remembered values for the rows the panel opened empty (`filled`: the values it opened with). `restate` turns a stored length into the
// document's units (5 mm in a file that works in inches).
export function recalledValues(cls, rows, filled = {}, storage = globalThis.localStorage, restate = text => text) {
  const kept = read(storage)[cls];
  if (!kept || typeof kept !== 'object') return {};
  const out = {};
  for (const row of rows) {
    const text = kept[row.name];
    if (typeof text !== 'string' || !PLAIN.test(text) || String(filled[row.name] ?? '').trim()) continue;
    out[row.name] = row.type === 'Length' ? restate(text) : text;
  }
  return out;
}

// Forgets every remembered value (Settings could offer it; the tests use it).
export function forgetValues(storage = globalThis.localStorage) {
  try { storage?.removeItem(STORE); } catch { /* nothing kept */ }
}
