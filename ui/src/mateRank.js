// The ways a part can still move when several face mates hold it together (gap audit AS-087). The mates are read from the last build: each Constrain leaves a
// record on the part it moved (geometry_mate_check.stamp_constrain: where, along which axis, and what it leaves free). A small move of the part is a slide
// v and a turn w; every mate says which of them it stops, and what is left is counted and drawn.
const dot = (a, b) => a.reduce((sum, c, i) => sum + c * b[i], 0);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = v => { const n = Math.hypot(...v); return n > 1e-12 ? v.map(c => c / n) : null; };
const beside = n => { const u = unit(cross(Math.abs(n[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0], n)); return [u, cross(n, u)]; };

// Rows [v, w] a move has to be square to. The point p is measured from `about`, in units of `size`, so turns and slides weigh alike.
function stops(record, about, size) {
  const n = unit(record.axis || []), p = (record.at || []).map((c, i) => (c - about[i]) / size);
  if (!n || p.length !== 3) return null;
  const noTilt = beside(n).map(u => [0, 0, 0, ...u]);      // the direction n stays: no turn about the two axes square to it
  const noSlide = u => [...u, ...cross(p, u)];             // the point does not go along u
  if (record.free === 'plane') return [noSlide(n), ...noTilt];
  if (record.free === 'line') return [...beside(n).map(noSlide), ...noTilt];
  if (record.free === 'turn') return noTilt;
  return null;
}

// The directions square to every row (Gauss-Jordan with the largest pivot): [vector ...].
export function leftOver(rows, width, tiny = 1e-6) {
  const m = rows.map(row => [...row]), pivots = [];
  let at = 0;
  for (let col = 0; col < width && at < m.length; col++) {
    let best = at;
    for (let i = at; i < m.length; i++) if (Math.abs(m[i][col]) > Math.abs(m[best][col])) best = i;
    if (Math.abs(m[best][col]) < tiny) continue;
    [m[at], m[best]] = [m[best], m[at]];
    const lead = m[at][col]; m[at] = m[at].map(c => c / lead);
    for (let i = 0; i < m.length; i++) if (i !== at && m[i][col]) { const by = m[i][col]; m[i] = m[i].map((c, j) => c - by * m[at][j]); }
    pivots.push(col); at++;
  }
  return Array.from({ length: width }, (_, col) => col).filter(col => !pivots.includes(col)).map(free => {
    const v = Array(width).fill(0); v[free] = 1; pivots.forEach((col, row) => { v[col] = -m[row][free]; }); return v;
  });
}

const AXES = ['X', 'Y', 'Z'];
const named = v => { const at = v.findIndex(c => Math.abs(Math.abs(c) - 1) < 1e-4); return at < 0 ? null : AXES[at]; };
const clean = v => unit(v).map(c => Math.abs(c) < 1e-9 ? 0 : c);

/** { dof, slides, turns, text } left by the records, or null when one of them does not say. `body` gives the size ({ bounds }). */
export function freedomLeft(records = [], body = {}) {
  if (!records.length) return null;
  const box = body.bounds || [], about = box.length === 6 ? [0, 1, 2].map(i => (box[i] + box[i + 3]) / 2) : records[0].at;
  const size = box.length === 6 ? Math.max(Math.hypot(...[0, 1, 2].map(i => box[i + 3] - box[i])) / 2, 1e-6) : 0.1;
  const rows = records.map(record => stops(record, about, size));
  if (rows.includes(null)) return null;
  const all = leftOver(rows.flat(), 6), slides = leftOver(rows.flat().map(row => row.slice(0, 3)), 3).map(clean);
  const turning = all.map(v => v.slice(3)).filter(w => Math.hypot(...w) > 1e-6), turns = turning.length === 1 ? [clean(turning[0])] : turning.map(clean);
  const way = (list, verb) => { const names = list.map(named); return list.length ? `${verb} ${names.every(Boolean) ? names.join(' and ') : list.length === 1 ? 'one way' : `${list.length} ways`}` : ''; };
  return { dof: all.length, slides, turns, text: [way(slides, 'slides along'), way(turns, 'turns about')].filter(Boolean).join('; ') || 'cannot move' };
}

/** The same for the Constrain mates `names` of one part, from the build's trace: null when the build has not all their records. */
export function heldFreedom(names = [], trace = null) {
  let best = null;
  for (const row of Array.isArray(trace) ? trace : []) {
    const path = String(row?.instance_path || '').split('.');
    if (path.length !== 2 || !names.includes(path[1])) continue;
    const out = row.outputs || {}, body = out.solid || (Array.isArray(out.solids) ? out.solids[0] : null);
    if (body?.mated && (!best || body.mated.length > best.mated.length)) best = body;
  }
  const held = (best?.mated || []).filter(record => record.free !== 'turn').length;
  return best && held === names.length ? freedomLeft(best.mated, best) : null;
}
