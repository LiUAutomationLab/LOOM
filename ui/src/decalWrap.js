// Where a point of a decal lies on its curved face (Production audit PRD-038), in model metres. s and t are distances from the decal's centre along
// its width (u) and height (v = n x u). A cylinder (decal.wrap.kind 'cylinder', with its axis): the decal rolls round the axis, keeping its lengths;
// a doubly curved face ('double', principal radii): it lies on the sphere of the mean radius (exact on a sphere); else it is flat.
const add = (a, b, k = 1) => a.map((c, i) => c + k * b[i]);
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = a => { const l = Math.hypot(...a) || 1; return a.map(c => c / l); };

export function wrapPoint(decal, s, t, lift = 0) {
  const { origin, normal: n, u, wrap } = decal;
  const v = cross(n, u);
  const flat = add(add(origin, u, s), v, t);
  if (wrap?.kind === 'cylinder' && wrap.axis && wrap.radius > 0) {
    const a = unit(wrap.axis);
    const centre = add(wrap.axis_point, a, dot(add(origin, wrap.axis_point, -1), a));   // the axis point level with the decal's centre
    const radial = unit(add(origin, centre, -1));
    const outward = dot(radial, n) >= 0 ? 1 : -1;                                           // outside a shaft, or inside a bore
    const tangent = cross(a, radial);
    const d = add(flat, origin, -1);
    const angle = dot(d, tangent) / wrap.radius;
    const r = wrap.radius + outward * lift;
    return add(add(centre, a, dot(d, a)), add(radial.map(c => c * Math.cos(angle) * r), tangent, Math.sin(angle) * r));
  }
  if (wrap?.kind === 'double' && wrap.radii?.length === 2) {
    const radius = Math.sqrt(Math.abs(wrap.radii[0] * wrap.radii[1]));      // laid on the sphere of the mean radius, distances from the centre kept
    const rho = Math.hypot(s, t);
    if (rho < 1e-12) return add(origin, n, lift);
    const centre = add(origin, n, -radius), way = unit(add(flat, origin, -1)), angle = rho / radius, r = radius + lift;
    return add(centre, add(n.map(c => c * Math.cos(angle) * r), way, Math.sin(angle) * r));
  }
  return add(flat, n, lift);
}
