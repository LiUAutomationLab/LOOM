// Browser > body > Mesh detail: a body drawn coarser or finer than the Display quality, per file. Kept in this browser; the server
// meshes those bodies at that detail (the X-Mesh-Detail header, read for the file a request is about).
const KEY = 'mt-mesh-detail';
export const DETAILS = ['coarse', 'normal', 'fine', 'ultra'];

const read = () => { try { const value = JSON.parse(globalThis.localStorage?.getItem(KEY) || '{}'); return value && typeof value === 'object' ? value : {}; } catch { return {}; } };

export const meshDetailFor = path => (path ? read()[path] || {} : {});

export function setMeshDetail(path, body, detail) {
  const all = read(), rows = { ...(all[path] || {}) };
  if (!detail || detail === 'default') delete rows[body]; else rows[body] = detail;
  if (Object.keys(rows).length) all[path] = rows; else delete all[path];
  try { globalThis.localStorage?.setItem(KEY, JSON.stringify(all)); } catch { /* private window: not remembered */ }
  return rows;
}

// The file a request is about: its ?path= or a JSON body's source_path.
export function requestPath(url, body) {
  try { const path = new URL(url, 'http://local').searchParams.get('path'); if (path) return path; } catch { /* not a URL */ }
  if (typeof body === 'string' && body.includes('source_path')) { try { return JSON.parse(body).source_path || ''; } catch { return ''; } }
  return '';
}

export function meshDetailHeader(url, body) {
  const rows = meshDetailFor(requestPath(url, body));
  return Object.keys(rows).length ? { 'X-Mesh-Detail': JSON.stringify(rows) } : {};
}
