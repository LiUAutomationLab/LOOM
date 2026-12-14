// The curvature comb on the sketch's curves (audit SK-069, 2026-12-08). SolidWorks and Fusion draw it on a spline while you shape it: a
// tooth at each sample stands out from the curve by how sharply it bends there, and a line joins the tooth tips, so a flat spot, a kink in
// the curvature or a change of side shows at a glance. Worked out from the drawn outline the solver sends back (solved.samples), so it
// follows every drag without a round trip of its own.

// The curves the comb is drawn on: the fit-point and control-point splines and conics (lines have none; circles and arcs bend the same everywhere).
export const COMB_KINDS = ['spline', 'bspline', 'conic'];

// Signed curvature at the middle of three points: 1 / the radius of the circle through them, positive when the run turns left.
export function curvatureAt(a, b, c) {
  const ab = Math.hypot(b[0] - a[0], b[1] - a[1]), bc = Math.hypot(c[0] - b[0], c[1] - b[1]), ca = Math.hypot(a[0] - c[0], a[1] - c[1]);
  const cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  return ab && bc && ca ? 2 * cross / (ab * bc * ca) : 0;
}

/**
 * The comb of one drawn curve `run` ([[u, v], ...] in metres): its teeth as [foot, tip] and the tips in order (the line along them).
 * `length` is how long, in metres, the tallest tooth is drawn (the editor passes a screen size turned into metres), so the comb keeps a
 * readable size whatever the zoom; a straight run gives no teeth.
 */
export function curvatureComb(run, { length = 0.005 } = {}) {
  if (!Array.isArray(run) || run.length < 3) return { teeth: [], tips: [], peak: 0 };
  const rows = [];
  for (let i = 1; i < run.length - 1; i++) {
    const a = run[i - 1], b = run[i], c = run[i + 1], du = c[0] - a[0], dv = c[1] - a[1], l = Math.hypot(du, dv);
    if (!l) continue;
    rows.push({ at: b, k: curvatureAt(a, b, c), n: [-dv / l, du / l] });
  }
  const peak = Math.max(0, ...rows.map(row => Math.abs(row.k)));
  if (!(peak > 1e-9)) return { teeth: [], tips: [], peak: 0 };
  // the teeth stand on the outside of the bend, as the CAD combs do (away from the centre of curvature)
  const teeth = rows.map(({ at, k, n }) => { const h = -k / peak * length; return [at, [at[0] + n[0] * h, at[1] + n[1] * h]]; });
  return { teeth, tips: teeth.map(([, tip]) => tip), peak };
}

// The combs to draw: one per curve of these kinds that has a drawn outline. `kindOf(name)` gives an edge's kind (null for a derived one).
export function sketchCombs(samples, kindOf, options) {
  return Object.entries(samples || {}).filter(([name, run]) => COMB_KINDS.includes(kindOf(name)) && Array.isArray(run) && run.length > 2)
    .map(([name, run]) => ({ name, ...curvatureComb(run, options) })).filter(comb => comb.teeth.length);
}
