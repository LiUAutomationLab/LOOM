// The film on the Start screen: a real model (its baked triangles, grouped by History step) falls apart, drifts, and is
// put back together step by step while the MT code that makes each step is written down both sides of it.
// Everything here is a pure function of time, so the film is a lookup and its rules are tested without a browser.
import { clamp01 } from './homeHero.js';

export const FILM_SECONDS = 19.5;
export const FILM = { shot: 1.3, burst: 1.3, drift: 3.9, assembleFrom: 5.6, assembleTo: 16.4, piece: 1.7, end: 19.5, fadeFrom: 18.8 };

export const easeInOutCubic = x => { const t = clamp01(x); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
export const easeOutExpo = x => { const t = clamp01(x); return t >= 1 ? 1 : 1 - Math.pow(2, -10 * t); };

// A repeatable pseudo-random number in [0, 1) for a piece and a purpose, so the scatter is the same every loop.
export function seeded(index, salt = 0) {
  const value = Math.sin((index + 1) * 12.9898 + salt * 78.233) * 43758.5453;
  return value - Math.floor(value);
}

// Where step `index` of `count` starts being put back, and how long the steps are spaced.
export function assembleStart(index, count) {
  const span = FILM.assembleTo - FILM.assembleFrom - FILM.piece;
  return FILM.assembleFrom + (count > 1 ? (index / (count - 1)) * span : 0);
}

// How far step `index` is from its place: 0 is assembled, 1 fully scattered; `glow` lights the piece as it lands.
export function pieceState(time, index, count) {
  const burst = easeOutExpo((time - FILM.burst - index * 0.035) / 1.7);
  const start = assembleStart(index, count), landing = easeInOutCubic((time - start) / FILM.piece);
  const scatter = burst * (1 - landing);
  // `solid` is how much of the piece is filled in: apart, a piece is only its glowing wireframe; it turns solid as it lands.
  return { scatter, solid: 1 - scatter, glow: landing > 0 && landing < 1 ? Math.sin(Math.PI * landing) : 0, landing };
}

// Where each scattered step floats to: a direction and distance (in model radii), a spin and a slow drift.
export function scatterOf(index) {
  const angle = seeded(index, 1) * Math.PI * 2, lift = (seeded(index, 2) - 0.5) * 1.6, reach = 0.45 + seeded(index, 3) * 0.75;
  return {
    offset: [Math.cos(angle) * reach, lift, Math.sin(angle) * reach],
    spin: [(seeded(index, 4) - 0.5) * 2.4, (seeded(index, 5) - 0.5) * 3.2, (seeded(index, 6) - 0.5) * 2.4],
    drift: [seeded(index, 7) * 6, seeded(index, 8) * 6],
  };
}

// The camera orbits the whole time and pulls back while the pieces are apart. Angles are radians; distance is in model radii.
export function cameraAt(time) {
  const apart = easeInOutCubic((time - FILM.burst) / 2.2) * (1 - easeInOutCubic((time - (FILM.assembleTo - 1.4)) / 3.0));
  return { azimuth: -0.6 + 2 * Math.PI * easeInOutCubic(time / FILM.end), elevation: 0.62 - 0.2 * apart + 0.04 * Math.sin(time * 0.5), distance: 5.7 + 2.3 * apart };
}

// The film fades out at the end of the loop.
export const filmFade = time => (time > FILM.fadeFrom ? 1 - clamp01((time - FILM.fadeFrom) / (FILM.end - FILM.fadeFrom)) : 1);

// Which step is being written at `time` (or -1), how much of it is typed, and the text on both sides.
// Even steps are written on the left, odd steps on the right; the left side also opens with `header` while the pieces drift apart.
export function filmCode(film, time) {
  const count = film.steps.length, span = (FILM.assembleTo - FILM.assembleFrom - FILM.piece) / Math.max(1, count - 1);
  const sides = { left: [], right: [] };
  const type = (side, lines, typed) => {
    let budget = Math.floor(clamp01(typed) * lines.reduce((sum, text) => sum + text.length + 1, 0));
    for (const text of lines) {
      if (budget <= 0) break;
      sides[side].push({ text: text.slice(0, budget), typing: budget < text.length });
      budget -= text.length + 1;
    }
  };
  type('left', film.header || [], (time - (FILM.burst + 0.4)) / (FILM.drift + 0.9 - FILM.burst));
  let active = -1;
  film.steps.forEach((step, index) => {
    const from = assembleStart(index, count) - 0.25;
    if (time < from) return;
    const typed = (time - from) / Math.max(0.6, span * 0.8 + 0.4);
    if (typed < 1) active = index;
    type(index % 2 === 0 ? 'left' : 'right', [`// ${step.label}`, ...(step.code || [])], typed);
  });
  const number = lines => lines.map((line, index) => ({ ...line, number: index + 1 }));
  return { active, left: number(sides.left), right: number(sides.right) };
}
