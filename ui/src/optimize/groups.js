// Grouping a run's designs (OPT-040): k-means clusters with the group count chosen by the silhouette, and a self-organising map (SOM)
// whose component planes show how each variable and goal changes across the map. Both work on the designs that built, with every
// column scaled to 0..1 so a length in metres and a mass in kilograms weigh the same. Seeded: the same run always gives the same picture.

/** A small seeded random generator (mulberry32), so a chart does not change each time it is drawn. */
export function seeded(seed = 1) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/** Rows of 0..1 values for the designs and keys given, with each key's low and high to turn them back. A column that never changes is 0.5. */
export function scaled(designs, keys, valueOf) {
  const ranges = keys.map(k => {
    const v = designs.map(d => valueOf(d, k)).filter(Number.isFinite);
    return v.length ? [Math.min(...v), Math.max(...v)] : [0, 1];
  });
  const rows = designs.map(d => keys.map((k, j) => {
    const v = valueOf(d, k), [lo, hi] = ranges[j];
    return !Number.isFinite(v) ? 0.5 : hi > lo ? (v - lo) / (hi - lo) : 0.5;
  }));
  return { rows, ranges };
}

const dist2 = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) { const d = a[i] - b[i]; s += d * d; } return s; };

/** k-means with k-means++ starts. Returns {labels, centres}. */
export function kmeans(rows, k, seed = 1, iterations = 60) {
  const rand = seeded(seed), n = rows.length;
  if (!n) return { labels: [], centres: [] };
  k = Math.max(1, Math.min(k, n));
  const centres = [rows[Math.floor(rand() * n)].slice()];
  while (centres.length < k) {   // the next start is far from the ones chosen, with a chance that grows with the distance
    const d = rows.map(r => Math.min(...centres.map(c => dist2(r, c))));
    const total = d.reduce((a, b) => a + b, 0);
    if (!total) { centres.push(rows[centres.length % n].slice()); continue; }
    let pick = rand() * total, i = 0;
    while (pick > d[i] && i < n - 1) { pick -= d[i]; i++; }
    centres.push(rows[i].slice());
  }
  let labels = new Array(n).fill(0);
  for (let it = 0; it < iterations; it++) {
    const next = rows.map(r => { let best = 0, bd = Infinity; centres.forEach((c, j) => { const v = dist2(r, c); if (v < bd) { bd = v; best = j; } }); return best; });
    const changed = next.some((v, i) => v !== labels[i]);
    labels = next;
    centres.forEach((c, j) => {
      const members = rows.filter((_, i) => labels[i] === j);
      if (members.length) for (let m = 0; m < c.length; m++) c[m] = members.reduce((s, r) => s + r[m], 0) / members.length;
    });
    if (!changed && it > 0) break;
  }
  return { labels, centres };
}

/** Mean silhouette of a grouping: near 1 when groups are tight and apart, near 0 when they overlap. */
export function silhouette(rows, labels) {
  const n = rows.length, groups = [...new Set(labels)];
  if (groups.length < 2 || n < 3) return 0;
  let total = 0;
  for (let i = 0; i < n; i++) {
    const mean = g => { const m = rows.filter((_, j) => j !== i && labels[j] === g); return m.length ? m.reduce((s, r) => s + Math.sqrt(dist2(rows[i], r)), 0) / m.length : null; };
    const a = mean(labels[i]);
    if (a === null) continue;   // a group of one counts 0
    const b = Math.min(...groups.filter(g => g !== labels[i]).map(mean).filter(v => v !== null));
    total += Number.isFinite(b) && Math.max(a, b) > 0 ? (b - a) / Math.max(a, b) : 0;
  }
  return total / n;
}

/** How clear a grouping is, from its silhouette (Kaufman and Rousseeuw's reading): over 0.5 clear, 0.26 to 0.5 weak (the designs spread
 *  fairly evenly and the groups are slices of that spread), under that none. */
export const groupStrength = score => score > 0.5 ? 'clear' : score >= 0.26 ? 'weak' : 'none';

/** The group count from 2 to `most` with the best silhouette; one group when there are too few designs or no groups (score < 0.26). */
export function clusters(rows, most = 6, seed = 1) {
  const n = rows.length;
  if (n < 6) return { k: 1, labels: new Array(n).fill(0), score: 0, centres: n ? [rows[0].map((_, m) => rows.reduce((s, r) => s + r[m], 0) / n)] : [] };
  let best = null;
  for (let k = 2; k <= Math.min(most, Math.floor(n / 3)); k++) {
    const run = kmeans(rows, k, seed + k), score = silhouette(rows, run.labels);
    if (!best || score > best.score + 1e-9) best = { k, score, ...run };
  }
  if (!best || best.score < 0.26) return { k: 1, labels: new Array(n).fill(0), score: best?.score || 0, centres: [rows[0].map((_, m) => rows.reduce((s, r) => s + r[m], 0) / n)] };
  return best;
}

/** A self-organising map: a w x h grid of nodes, each a row of 0..1 values; nearby nodes end up alike, so the map lays the designs out
 *  by likeness. Returns {w, h, nodes, hits (designs per node), best (each design's node)}. */
export function som(rows, { w = 0, h = 0, seed = 1 } = {}) {
  const n = rows.length, dims = rows[0]?.length || 0;
  if (!w || !h) { const side = Math.max(3, Math.min(8, Math.round(Math.sqrt(5 * Math.sqrt(Math.max(n, 1)))))); w = side; h = side; }
  const rand = seeded(seed);
  const nodes = Array.from({ length: w * h }, (_, i) => {   // start as a smooth sheet over the first two columns, with a little noise
    const x = (i % w) / Math.max(w - 1, 1), y = Math.floor(i / w) / Math.max(h - 1, 1);
    return Array.from({ length: dims }, (_, m) => m === 0 ? x : m === 1 ? y : 0.5 + (rand() - 0.5) * 0.1);
  });
  const nearest = r => { let best = 0, bd = Infinity; nodes.forEach((c, j) => { const v = dist2(r, c); if (v < bd) { bd = v; best = j; } }); return best; };
  if (n) {
    const steps = Math.min(6000, Math.max(400, n * 30)), r0 = Math.max(w, h) / 2;
    for (let t = 0; t < steps; t++) {
      const f = t / steps, rate = 0.5 * (1 - f) + 0.02, radius = r0 * (1 - f) + 0.5;
      const row = rows[Math.floor(rand() * n)], b = nearest(row), bx = b % w, by = Math.floor(b / w);
      nodes.forEach((c, j) => {
        const dx = (j % w) - bx, dy = Math.floor(j / w) - by, g = Math.exp(-(dx * dx + dy * dy) / (2 * radius * radius));
        if (g < 1e-3) return;
        for (let m = 0; m < dims; m++) c[m] += rate * g * (row[m] - c[m]);
      });
    }
  }
  const best = rows.map(nearest), hits = new Array(w * h).fill(0);
  best.forEach(b => { hits[b]++; });
  return { w, h, nodes, hits, best };
}

/** The feasible designs no other beats on both goals, sorted along x (for the overlay's front lines). */
export function frontOf(designs, gx, gy) {
  const sign = g => g.goal === 'max' ? -1 : 1;
  const score = (d, g) => g.goal === 'target' ? Math.abs(d.outputs[g.response] - (g.value ?? 0)) : sign(g) * d.outputs[g.response];
  const ok = designs.filter(d => d.feasible);
  return ok.filter(d => !ok.some(e => e !== d && score(e, gx) <= score(d, gx) && score(e, gy) <= score(d, gy) && (score(e, gx) < score(d, gx) || score(e, gy) < score(d, gy))))
    .sort((p, q) => p.outputs[gx.response] - q.outputs[gx.response]);
}
