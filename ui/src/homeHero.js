// The scripted demo on the Start screen: a plate is sketched, extruded, drilled and then widened by changing one
// number. Pure functions of time, so the animation is a plain lookup and its rules are tested without a browser.

export const LOOP = 9.4;   // seconds before the demo starts again
export const STEPS = [
  { id: 'sketch', label: 'Sketch', caption: 'Sketch a profile', from: 0.4, to: 1.8, code: 'plate = Rectangle(width, depth)' },
  { id: 'extrude', label: 'Extrude', caption: 'Extrude it into a solid', from: 1.8, to: 3.5, code: 'body = ExtrudeSolid(plate, 12 mm)' },
  { id: 'hole', label: 'Hole', caption: 'Drill an M2.5 hole', from: 3.5, to: 5.2, code: 'body = HoleSolid(body, 2.5 mm)' },
  { id: 'parameter', label: 'Parameter', caption: 'Change a number and the model follows', from: 5.2, to: 8.0, code: 'width = 84 mm' },
];
export const FADE_OUT = 8.8;   // the picture fades from here to LOOP

export const clamp01 = value => Math.min(1, Math.max(0, value));
export const easeInOut = x => { const t = clamp01(x); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
export const easeOut = x => 1 - Math.pow(1 - clamp01(x), 3);

const BASE_WIDTH = 84, WIDE_WIDTH = 118, DEPTH = 56, THICKNESS = 12, HOLE_RADIUS = 11;

export const progressOf = (step, time) => clamp01((time - step.from) / (step.to - step.from));

// Everything the drawing needs at `time` (seconds, wrapped into the loop).
export function sceneAt(time) {
  const t = ((time % LOOP) + LOOP) % LOOP;
  const [sketch, extrude, hole, parameter] = STEPS.map(step => progressOf(step, t));
  const width = BASE_WIDTH + (WIDE_WIDTH - BASE_WIDTH) * easeInOut(parameter);
  const activeIndex = STEPS.reduce((found, step, index) => (t >= step.from ? index : found), -1);
  return {
    t, activeIndex,
    sketch: easeInOut(sketch), extrude: easeInOut(extrude), hole: easeOut(hole), parameter: easeInOut(parameter),
    width, depth: DEPTH, height: THICKNESS * easeInOut(extrude), holeRadius: HOLE_RADIUS * easeOut(hole),
    fade: t > FADE_OUT ? 1 - clamp01((t - FADE_OUT) / (LOOP - FADE_OUT)) : 1,
    // The playhead along the history bar, 0..1 across the steps.
    playhead: clamp01((t - STEPS[0].from) / (STEPS.at(-1).to - STEPS[0].from)),
  };
}

// Isometric projection: model x runs to the right and down, model y to the left and down, z straight up.
export function iso(x, y, z, { originX = 320, originY = 220, scale = 2.1 } = {}) {
  const cos = Math.cos(Math.PI / 6), sin = Math.sin(Math.PI / 6);
  return [originX + (x - y) * cos * scale, originY + (x + y) * sin * scale - z * scale];
}

// A circle on the plane z, as a closed path through its projected points.
export function isoCircle(cx, cy, z, radius, frame, points = 48) {
  if (radius <= 0.01) return '';
  const path = [];
  for (let i = 0; i < points; i++) {
    const angle = (i / points) * Math.PI * 2;
    const [px, py] = iso(cx + Math.cos(angle) * radius, cy + Math.sin(angle) * radius, z, frame);
    path.push(`${i ? 'L' : 'M'}${px.toFixed(1)} ${py.toFixed(1)}`);
  }
  return path.join('') + 'Z';
}

export const polygon = points => points.map(([x, y], index) => `${index ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('') + 'Z';

// The baked showcase: each step of a real model gets this long; the code is typed over the first TYPING of it, then the picture fades in.
export const FRAME_SECONDS = 2.3, HOLD_SECONDS = 2.4, TYPING = 0.6;
export const showcaseLength = entry => entry.frames.length * FRAME_SECONDS + HOLD_SECONDS;

// Where the show is at `time`: the step being written, how far its picture has faded in, and the text typed so far.
export function showcaseState(entry, time) {
  const count = entry.frames.length, step = Math.min(count - 1, Math.floor(time / FRAME_SECONDS));
  const local = (time - step * FRAME_SECONDS) / FRAME_SECONDS, typed = clamp01(local / TYPING);
  const lines = [];
  entry.frames.forEach((frame, index) => {
    const source = [`// ${frame.label}`, ...(frame.code || [])];
    if (index > step) return;
    let budget = index < step ? Infinity : Math.floor(typed * source.reduce((sum, text) => sum + text.length + 1, 0));
    for (const text of source) {
      if (budget <= 0) break;
      const shown = text.slice(0, budget);
      lines.push({ text: shown, typing: index === step && shown.length < text.length });
      budget -= text.length + 1;
    }
  });
  return { step, local, picture: local >= TYPING ? step : step - 1, lines: lines.map((line, number) => ({ ...line, number: number + 1 })) };
}
