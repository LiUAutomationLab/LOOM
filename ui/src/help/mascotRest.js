// When the 3D helper figure may stand still. It was drawn 30 times a second for as long as the page was open: without a graphics card the
// idle home page took 9 processor cores (measured 2026-12-14, 0.02 with reduced motion). At rest it only blinks.
const BUSY = new Set(['thinking', 'talking']);      // these moods move until they end
const SETTLES = 8000;      // ms after the last mood change or pointer move
const AFTER_BLINK = 400;   // ms the lids need to open again

export function resting(figure, now, movedAt) {
  if (BUSY.has(figure.mood) || figure.blink) return false;
  return now - figure.since > SETTLES && now - movedAt > SETTLES && now - (figure.blinkedAt ?? -Infinity) > AFTER_BLINK;
}
