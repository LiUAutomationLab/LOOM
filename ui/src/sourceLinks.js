// Links generated 3D objects to the MT statements that produced them.
//
// The Studio source map keys statements, not generated geometry: a module call is
// `body:algorithm.<instance>` and a public output is `body:@outputs/port/<port>`.
// Every generated row carries `mt_call_chain` (innermost call first, ending at the
// open file's own output), which is enough to go either way without new server work.
const bare = segment => String(segment || '').replace(/\[.*$/, '');

// Source-map keys that describe a row, most specific first.
export function sourceKeysForRow(row, sourcePath) {
  const chain = row?.provenance?.mt_call_chain;
  if (!Array.isArray(chain) || !sourcePath) return [];
  let own = -1;
  for (let i = chain.length - 1; i >= 0; i--) if (chain[i]?.source_path === sourcePath) { own = i; break; }
  if (own < 0) return [];
  const keys = [], root = chain[own].instance_path;
  // every module of this file the row passed through, the one nearest the output first: the tabletop is made by `top`
  // and then coloured by `topWood`, and the caret on either line means that body
  for (let i = own - 1; i >= 0 && root; i--) {
    const call = chain[i]?.instance_path || '';
    if (!call.startsWith(root + '.')) continue;
    const instance = bare(call.slice(root.length + 1).split('.')[0]);
    const key = `body:algorithm.${instance}`;
    if (instance && !keys.includes(key)) keys.push(key);
  }
  if (chain[own].output_port) keys.push(`body:@outputs/port/${chain[own].output_port}`);
  return keys;
}

export function sourceLinkIndex(wire, sourcePath) {
  const keysById = new Map(), byKey = new Map();
  for (const kind of ['points', 'edges', 'curves', 'meshes']) {
    for (const row of wire?.[kind] || []) {
      const keys = sourceKeysForRow(row, sourcePath);
      if (!keys.length || keysById.has(row.id)) continue;
      keysById.set(row.id, keys);
      for (const key of keys) if (!byKey.has(key)) byKey.set(key, row.id);
    }
  }
  return { keysById, byKey };
}

// The source span for a selected object: an exact entry wins, then its producing statement.
export function locationForObject(id, locations, links) {
  if (!id) return null;
  if (locations?.[id]) return locations[id];
  for (const key of links?.keysById.get(id) || []) if (locations?.[key]) return locations[key];
  return null;
}

// A scene object for a clicked source-map key: the same key, or its representative output.
// `body:algorithm.truss/port/height` is the same statement as `body:algorithm.truss`.
export function objectForLocationKey(key, links) {
  if (!key) return null;
  return links?.byKey.get(key) ?? links?.byKey.get(String(key).split('/port/')[0]) ?? null;
}
