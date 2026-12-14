// F-h: the end tangent handles of a LoftOptions. Each end of the loft gets an arrow that starts at the centre of its end section, runs along the tangent direction
// (square to the section, heading into the loft; or the direction vector) and whose length is the tangent length (startTangent, endTangent). The sections are not in the
// MT text, so they are read from the build's call trace: rows { instance_path, outputs: { profile: { center, normal, radius } | { points } | { loops } | { samples } } }.

const NAME = /([A-Za-z_]\w*)\.profile\b/g;

// "[a.profile, b.profile]" -> ['a', 'b']: the section modules of the profiles field, in order; null when the field is not a plain list of them.
export function sectionNames(text) {
  const value = String(text ?? '').trim();
  if (!value) return null;
  const rest = value.replace(NAME, '').replace(/[\s,[\]]/g, '');
  const names = [...value.matchAll(NAME)].map(match => match[1]);
  return rest === '' && names.length >= 2 ? names : null;
}

const asPoint = item => {
  const at = Array.isArray(item) ? item : item?.coordinates;
  return Array.isArray(at) && at.length === 3 && at.every(Number.isFinite) ? at : null;
};
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = a => { const size = Math.hypot(...a); return size > 1e-12 ? a.map(part => part / size) : null; };

// The outline points of a profile value, whatever shape it takes.
function outline(profile) {
  const lists = [profile.points, profile.loops?.[0], profile.samples?.[0]];
  for (const list of lists) {
    const points = Array.isArray(list) ? list.map(asPoint) : [];
    if (points.length >= 3 && points.every(Boolean)) return points;
  }
  return null;
}

// { centre, normal } of the section module `name` in the trace, in model coordinates (metres); null when it is not there or has no flat outline.
export function sectionOf(trace, name) {
  const row = (Array.isArray(trace) ? trace : []).find(item => String(item?.instance_path || '').split('.').pop() === name && item?.outputs?.profile);
  const profile = row?.outputs?.profile;
  if (!profile || typeof profile !== 'object') return null;
  const given = Array.isArray(profile.normal) && profile.normal.length === 3 ? unit(profile.normal) : null;
  if (asPoint(profile.center) && given) return { centre: asPoint(profile.center), normal: given };
  const points = outline(profile);
  if (!points) return null;
  const centre = points.reduce((sum, point) => [sum[0] + point[0], sum[1] + point[1], sum[2] + point[2]], [0, 0, 0]).map(part => part / points.length);
  if (given) return { centre, normal: given };
  const normal = [0, 0, 0];   // Newell's normal of the outline
  points.forEach((a, index) => { const b = points[(index + 1) % points.length]; normal[0] += (a[1] - b[1]) * (a[2] + b[2]); normal[1] += (a[2] - b[2]) * (a[0] + b[0]); normal[2] += (a[0] - b[0]) * (a[1] + b[1]); });
  return unit(normal) ? { centre, normal: unit(normal) } : null;
}

// The two end handles: { start, end }, each { origin, direction, reach } or null. origin: the centre of the end section; direction: unit vector the skin leaves along;
// reach: how far along it the next section is (the tangent must stay shorter). `vectors` { start, end }: a direction written by the user ([x, y, z], or null for the section's normal).
export function loftEnds(profilesText, trace, vectors = {}) {
  const names = sectionNames(profilesText);
  if (!names) return { start: null, end: null };
  const sections = names.map(name => sectionOf(trace, name));
  const one = (here, next, vector) => {
    if (!here || !next) return null;
    const toward = sub(next.centre, here.centre);
    const direction = vector ? unit(vector) : unit(dot(here.normal, toward) >= 0 ? here.normal : here.normal.map(part => -part));
    const reach = direction ? dot(direction, toward) : 0;
    return direction && reach > 1e-9 ? { origin: here.centre, direction, reach } : null;
  };
  return { start: one(sections[0], sections[1], vectors.start), end: one(sections.at(-1), sections.at(-2), vectors.end) };
}

// A direction written as numbers in the text of a Point ("Point(0, 0, 1)", "[0, 0, 1]"): exactly three numbers, any units ignored; else null.
export function vectorIn(text) {
  const found = [...String(text ?? '').matchAll(/-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?/g)].map(match => Number(match[0]));
  return found.length === 3 && found.some(Boolean) ? found : null;
}

// The direction word of a field: "vector" (quotes allowed), default "normal" when empty.
export const directionMode = text => (String(text ?? '').replace(/["'\s]/g, '').toLowerCase() || 'normal');
