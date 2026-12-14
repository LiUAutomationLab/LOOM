// Faces a failed feature names, lit in the 3D view (Audit PF-027, round 3, 2026-12-09): a shell that cannot be made says which faces are curved
// more tightly than the wall ("face 3 at (-5, 0, 10) mm, radius 5 mm"); while its panel shows that error, the view lights those faces red,
// as SolidWorks' Check shows the face that failed to offset. The kernel gives a point on each face; the view finds the face under it.

// The points ([x, y, z] in metres) of the faces an error names, [] for none.
export function namedFacePoints(text) {
  const points = [];
  for (const match of String(text || '').matchAll(/\bface \d+ at \((-?[\d.]+(?:e-?\d+)?), (-?[\d.]+(?:e-?\d+)?), (-?[\d.]+(?:e-?\d+)?)\) mm/g))
    points.push([Number(match[1]) / 1000, Number(match[2]) / 1000, Number(match[3]) / 1000]);
  return points;
}

// The triangle of a mesh nearest a point (both in the mesh's own coordinates): { faceIndex, distance }, or null. `positions` and `corners` are the
// geometry's position array and index array; `closest(a, b, c, p)` gives the point of triangle abc nearest p (THREE.Triangle's, passed in so
// this stays pure).
export function nearestTriangle(positions, corners, point, closest) {
  let best = null;
  for (let t = 0; t + 2 < corners.length; t += 3) {
    const at = k => [positions[corners[t + k] * 3], positions[corners[t + k] * 3 + 1], positions[corners[t + k] * 3 + 2]];
    const near = closest(at(0), at(1), at(2), point), distance = Math.hypot(near[0] - point[0], near[1] - point[1], near[2] - point[2]);
    if (!best || distance < best.distance) best = { faceIndex: t / 3, distance };
  }
  return best;
}
