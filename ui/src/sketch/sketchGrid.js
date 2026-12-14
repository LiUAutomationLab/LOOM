// The sketch grid's step (audit SK-086, 2026-12-08). With no spacing set it follows the zoom (1, 2 or 5 times a power of ten, at least 16 px
// apart on screen), as before; with a spacing set (Preferences > Sketch editing > Grid spacing, in mm) the grid keeps that step, and only
// when its lines would crowd closer than 6 px does it show every tenth (then every hundredth) line. Snap to grid uses the same step.
// `scale`: screen px per metre; `spacing`: metres, 0 for the adaptive grid. Pure: ui/test-sketch-grid.mjs.
export function gridStep(scale, spacing = 0) {
  if (spacing > 0 && Number.isFinite(spacing) && scale > 0) {
    let step = spacing;
    for (let i = 0; i < 6 && step * scale < 6; i++) step *= 10;
    return step;
  }
  for (let power = -5; power < 3; power++) for (const m of [1, 2, 5]) { const step = m * 10 ** power; if (step * scale >= 16) return step; }
  return 100;
}
