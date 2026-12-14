// What the selection bar of the 3D view says about the bodies selected: the size of one, how far apart two are. Distances here are between the bounding boxes of the bodies
// (exact for the boxes, a lower bound on the gap between the shapes), and between their centres; for two bodies the kernel's exact distance
// replaces the box gap once it is known (withExactGap, useExactGap.js, audit PF-056). Pure, so it is tested without a browser (ui/test-selection-measure.mjs).

// The axis-aligned box of a list of [x, y, z] vertices (metres), or null when there are none.
export function boundsOf(vertices = []) {
  if (!vertices.length) return null;
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (const v of vertices) for (let i = 0; i < 3; i++) { if (v[i] < min[i]) min[i] = v[i]; if (v[i] > max[i]) max[i] = v[i]; }
  return { min, max };
}
export const sizeOf = box => box && box.max.map((value, i) => value - box.min[i]);
export const centreOf = box => box && box.max.map((value, i) => (value + box.min[i]) / 2);

// The gap between two boxes: the length of the shortest line from one box to the other along each axis (0 on an axis where they overlap), and the distance that makes.
// `overlap` says every axis overlaps, that is the boxes intersect (the bodies may still not touch).
export function boxGap(a, b) {
  if (!a || !b) return null;
  const parts = [0, 1, 2].map(i => Math.max(0, b.min[i] - a.max[i], a.min[i] - b.max[i]));
  const distance = Math.hypot(...parts);
  return { parts, distance, overlap: parts.every(part => part === 0) };
}

// How far the centre of b is from the centre of a, along each axis and in all.
export function centreOffset(a, b) {
  const ca = centreOf(a), cb = centreOf(b);
  if (!ca || !cb) return null;
  const parts = cb.map((value, i) => value - ca[i]);
  return { parts, distance: Math.hypot(...parts) };
}

// A length in millimetres, as short as it can be: "12 mm", "0.4 mm", "1.25 mm".
export const mm = metres => `${Number((metres * 1000).toFixed(Math.abs(metres) < 0.01 ? 2 : 1))} mm`;

// The sentence for the bar. `items`: [{ label, bounds }] of the selected bodies that have a shape. One body: its size. Two: the gap and the centre distance. More: how many and the
// overall size. Returns null when nothing has a shape.
export function describeSelection(items = []) {
  const shaped = items.filter(item => item?.bounds);
  if (!shaped.length) return null;
  if (shaped.length === 1) {
    const [x, y, z] = sizeOf(shaped[0].bounds);
    return { title: shaped[0].label, text: `${mm(x)} × ${mm(y)} × ${mm(z)}` };
  }
  if (shaped.length === 2) {
    const gap = boxGap(shaped[0].bounds, shaped[1].bounds), centre = centreOffset(shaped[0].bounds, shaped[1].bounds);
    const apart = gap.overlap ? 'the boxes overlap' : `box gap ${mm(gap.distance)}`;
    return { title: `${shaped[0].label} ↔ ${shaped[1].label}`, text: `${apart} · centres ${mm(centre.distance)} apart (Δx ${mm(centre.parts[0])}, Δy ${mm(centre.parts[1])}, Δz ${mm(centre.parts[2])})` };
  }
  const all = boundsOf(shaped.flatMap(item => [item.bounds.min, item.bounds.max])), [x, y, z] = sizeOf(all);
  return { title: `${shaped.length} bodies`, text: `together ${mm(x)} × ${mm(y)} × ${mm(z)}` };
}

// The bar's sentence with the exact distance of two bodies in place of the box gap (audit PF-056). `exact`: { distance } in metres, or null.
export function withExactGap(summary, exact) {
  if (!summary || !exact || !Number.isFinite(exact.distance)) return summary;
  const words = exact.distance <= 1e-9 ? 'touching' : `distance ${mm(exact.distance)}`;
  return { ...summary, text: summary.text.replace(/^(box gap [^·]*|the boxes overlap) · /, `${words} · `) };
}
