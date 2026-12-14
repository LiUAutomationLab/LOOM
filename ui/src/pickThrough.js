// Hands-on HS-15 (2026-12-08): Vent's centre, clicked on the floor of a small tray, kept landing on the walls in front of it. Alt + click while a
// face or point row is open now picks through: the faces in front that are parallel to the first one hit (the near wall's outer and inner
// sides, a plate's top and bottom) are passed, and the click lands on the first face that turns another way (the floor behind the wall).
// With nothing behind, the click lands where it always did. Without Alt nothing changes. (Outside a pick, Alt + click opens Select Other.)

// `hits`: the ray's face hits, nearest first; `normalOf(hit)`: the face's unit normal there ({ x, y, z }).
export function hitThrough(hits, normalOf) {
  const first = hits?.[0];
  if (!first) return null;
  const n0 = normalOf(first);
  if (!n0) return first;
  for (const hit of hits.slice(1)) {
    const n = normalOf(hit);
    if (n && Math.abs(n.x * n0.x + n.y * n0.y + n.z * n0.z) < 0.9) return hit;
  }
  return first;
}
