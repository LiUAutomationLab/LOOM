// A turntable (LGT-013): the same look seen from `count` places evenly round the model, one shot for each, so they render, save and play
// as a set. The camera turns about the model's vertical axis (the view's Y) round its target; nothing else about the view changes.

export const TURNTABLE_COUNTS = [12, 24, 36];

/** `count` cameras from `camera` ({position, target, up, height}) turned about the vertical axis in equal steps; the first is the camera itself. */
export function turntableCameras(camera, count) {
  const n = Math.max(2, Math.min(72, Math.round(Number(count) || 0)));
  const [tx, ty, tz] = camera.target, [px, py, pz] = camera.position;
  const dx = px - tx, dz = pz - tz;
  return Array.from({ length: n }, (_, i) => {
    const angle = (2 * Math.PI * i) / n, cos = Math.cos(angle), sin = Math.sin(angle);
    const round = v => Number(v.toPrecision(7));
    return { ...camera, position: [round(tx + dx * cos + dz * sin), py, round(tz - dx * sin + dz * cos)] };
  });
}

/** The shots of a turntable: `base` (a shot made from the view) with each camera and a numbered name and id. */
export function turntableShots(base, count, firstNumber = 1, existing = []) {
  const taken = new Set(existing.map(shot => shot.id));
  return turntableCameras(base.camera, count).map((camera, i) => {
    let id = `turn${String(firstNumber + i).padStart(3, '0')}`;
    while (taken.has(id)) id += 'x';
    taken.add(id);
    return { ...base, id, name: `Turntable ${String(i + 1).padStart(2, '0')}`, camera };
  });
}
