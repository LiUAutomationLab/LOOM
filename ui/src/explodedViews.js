// Named exploded views (gap audit AS-140 to AS-142): the sums behind the panel (p6/ExplodedPanel.jsx). A view moves the bodies on the screen
// only (mt-body-pose); what is built, checked and exported stays together. Kept in the file by the server (studio/exploded_views.py).
// Lengths here are metres, as the 3D view's; a step's `move` is mm, as the file keeps it.
import { poseFromMatrix } from './motionViewport.js';

const IDENTITY = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]];
const COPIES = /\/[^/]*(?:Pattern|Mirror|Copy|Copies|Array)[^/]*\.mt$/;
const COMPONENT = /\/(?:\d+)?Assembly\/Component\.mt$/;
const EACH = /^each_\w+\[\d+\]$/;

// Which component each body belongs to. `bodies`: [{id, chain, box: [x0, y0, z0, x1, y1, z1]}] (view:bodies). A copy a pattern makes is `row#2`.
export function componentsOf(bodies = []) {
  const turns = new Map();
  return bodies.map(body => {
    const steps = (body.chain || []).slice(0, -1).map(link => ({ ...link, names: String(link.instance_path || '').split('.').filter(part => !EACH.test(part)) }))
      .filter(link => link.names.length === 2).reverse();      // from the last step of the file back to the part itself
    const name = link => link.names[1].replace(/\[\d+\]$/, '');
    const copier = steps.find(link => COPIES.test(link.source_path || ''));
    if (copier) {
      const key = `${copier.instance_path}|${body.chain[0].instance_path}`, turn = (turns.get(key) || 0) + 1;
      turns.set(key, turn);
      return { ...body, part: `${name(copier)}#${turn}` };
    }
    const own = steps.find(link => COMPONENT.test(link.source_path || '')) || steps.find(link => !String(link.source_path || '').startsWith('Standard Library/')) || steps[steps.length - 1];
    return { ...body, part: own ? name(own) : '' };
  });
}

export const inStep = (part, step) => Boolean(part) && (step.parts || []).some(each => each === part || each === part.split('#')[0]);

const multiply = (a, b) => [0, 1, 2].map(i => [0, 1, 2, 3].map(j => a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] + (j === 3 ? a[i][3] : 0)));
export const apply = (m, p) => m.map(row => row[0] * p[0] + row[1] * p[1] + row[2] * p[2] + row[3]);
const centre = box => [0, 1, 2].map(i => (box[i] + box[i + 3]) / 2);
const union = boxes => [0, 1, 2, 3, 4, 5].map(i => (i < 3 ? Math.min : Math.max)(...boxes.map(box => box[i])));

// The move of one step, run `share` of the way (0 to 1): its turn about `middle`, then its shift.
export function stepMatrix(step, middle, share = 1) {
  const [x, y, z] = step.axis || [0, 0, 1], size = Math.hypot(x, y, z) || 1, u = [x / size, y / size, z / size];
  const a = (step.turn || 0) * share * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), v = 1 - c;
  const R = [[c + u[0] * u[0] * v, u[0] * u[1] * v - u[2] * s, u[0] * u[2] * v + u[1] * s], [u[1] * u[0] * v + u[2] * s, c + u[1] * u[1] * v, u[1] * u[2] * v - u[0] * s],
    [u[2] * u[0] * v - u[1] * s, u[2] * u[1] * v + u[0] * s, c + u[2] * u[2] * v]];
  return R.map((row, i) => [...row, middle[i] - row[0] * middle[0] - row[1] * middle[1] - row[2] * middle[2] + (step.move?.[i] || 0) / 1000 * share]);
}

// Where every body is with the first `progress` steps open (2.5: two steps and half of the third), and the trails of the parts that moved.
// {matrices: Map(id -> 3 x 4), trails: [[point, ...], ...]}; a trail has a corner where the next step begins.
export function explode(view, components, progress = Infinity) {
  const matrices = new Map(), paths = new Map();
  const parts = new Map();
  for (const body of components) if (body.box) parts.set(body.part, [...(parts.get(body.part) || []), body]);
  for (const [index, step] of (view?.steps || []).entries()) {
    const share = Math.max(0, Math.min(1, progress - index)), moved = components.filter(body => body.box && inStep(body.part, step));
    if (!share || !moved.length) continue;
    const middle = centre(union(moved.map(body => corners(body.box).map(point => apply(matrices.get(body.id) || IDENTITY, point))).map(boxOf)));
    const matrix = stepMatrix(step, middle, share);
    for (const part of new Set(moved.map(body => body.part))) {
      const bodies = parts.get(part), from = apply(matrices.get(bodies[0].id) || IDENTITY, centre(union(bodies.map(body => body.box)))), to = apply(matrix, from);
      if (step.trail !== false && Math.hypot(...to.map((v, i) => v - from[i])) > 1e-9) paths.set(part, [...(paths.get(part) || []), [from, to]]);
    }
    for (const body of moved) matrices.set(body.id, multiply(matrix, matrices.get(body.id) || IDENTITY));
  }
  return { matrices, trails: view?.trails === false ? [] : [...paths.values()].flatMap(joined) };
}
const corners = box => [0, 3].flatMap(x => [1, 4].flatMap(y => [2, 5].map(z => [box[x], box[y], box[z]])));
const boxOf = points => [0, 1, 2, 3, 4, 5].map(i => (i < 3 ? Math.min : Math.max)(...points.map(point => point[i % 3])));
// Legs that follow on from each other are one line with corners.
function joined(legs) {
  const lines = [];
  for (const [from, to] of legs) {
    const last = lines[lines.length - 1], end = last?.[last.length - 1];
    if (end && Math.hypot(...end.map((v, i) => v - from[i])) < 1e-9) last.push(to); else lines.push([from, to]);
  }
  return lines;
}

export const posesOf = matrices => (matrices.size ? Object.fromEntries([...matrices].map(([id, matrix]) => [id, poseFromMatrix(matrix)])) : null);

const tidy = value => { const number = Number(value.toFixed(3)); return number === 0 ? 0 : number; };
// A drag of the triad (a 3 x 4 move, metres) as a step of `parts`, whose middle is `middle` now.
export function stepFromDrag(matrix, parts, middle) {
  const { axis, angle } = poseFromMatrix(matrix), to = apply(matrix, middle), step = { parts, move: to.map((v, i) => tidy((v - middle[i]) * 1000)) };
  return Math.abs(angle) > 1e-6 ? { ...step, turn: tidy(angle * 180 / Math.PI), axis: axis.map(v => Number(v.toFixed(6))) } : step;
}
// The middle of the parts as the view shows them now.
export function middleOf(components, matrices, parts) {
  const bodies = components.filter(body => body.box && inStep(body.part, { parts }));
  return bodies.length ? centre(union(bodies.map(body => boxOf(corners(body.box).map(point => apply(matrices.get(body.id) || IDENTITY, point)))))) : null;
}

// The step list changed: a step added, replaced, taken out or moved; a new view object each time.
export const withStep = (view, index, step) => ({ ...view, steps: index == null ? [...view.steps, step] : view.steps.map((row, i) => (i === index ? step : row)) });
export const withoutStep = (view, index) => ({ ...view, steps: view.steps.filter((_, i) => i !== index) });
export function movedStep(view, index, delta) {
  const steps = [...view.steps], to = index + delta;
  if (to < 0 || to >= steps.length) return view;
  [steps[index], steps[to]] = [steps[to], steps[index]];
  return { ...view, steps };
}
export function freeName(views, wanted = 'Exploded') {
  const taken = new Set(views.map(view => view.name));
  let name = wanted;
  for (let count = 2; taken.has(name); count += 1) name = `${wanted} ${count}`;
  return name;
}
