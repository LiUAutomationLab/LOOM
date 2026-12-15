// Trim an ellipse, or an elliptical arc, at the shapes that cross it (audit SK-033). What is left is the statement `earc NAME C A B D P Q`
// (audit SK-018): exactly the same ellipse, from point P counter-clockwise to point Q, both held on what they meet. Two pieces are held equal.
import { cutBackTo, cutPoint, cutterPieces, canCut, dropLoosePoints, edgesOf, fresh, mergePoints, pointAt, readSketch, removeSelected, shapeOfEdge, writeItem } from './sketchModel.js';
import { TAU, carrierCrossings, param } from './sketchIntersect.js';

const STEPS = 1440, EPS = 1e-7, wrap = t => ((t % TAU) + TAU) % TAU;
const wordsOf = item => writeItem(item).trim().split(/\s+/);

// The ellipse `edgeName` belongs to: { item, words, name, oval (the name its rules take after a trim), from, to (an arc's end points) } or null.
export function ovalOf(model, edgeName) {
  const name = String(edgeName).replace(/\.k[1-4]$/, '');
  for (const item of model.items) {
    if (item.t !== 'ellipse' && item.t !== 'raw') continue;
    const words = wordsOf(item);
    if (words[1] !== name) continue;
    if (words[0] === 'ellipse' && name === edgeName) return { item, words, name };
    if (words[0] === 'earc' && name !== edgeName && words.length === 8 && pointAt(model, words[6]) && pointAt(model, words[7])) return { item, words, name, from: words[6], to: words[7] };
  }
  return null;
}
// Where it is now: { at(t): the point at a parameter angle, angle(point) }; null before the first solve, or when its turn follows a list of angles.
function frameOf(model, found) {
  const row = found.item.t === 'ellipse' ? found.item : edgesOf(model).find(edge => edge.name === (found.from ? `${found.name}.e` : found.name)), c = pointAt(model, found.words[2]);
  const turn = Number(String(found.words[5] ?? 0).replace(/deg$/, '')) * Math.PI / 180, { rx, ry } = row || {};
  if (!c || !(rx > 0) || !(ry > 0) || !Number.isFinite(turn)) return null;
  const cos = Math.cos(turn), sin = Math.sin(turn);
  return { at: t => { const x = rx * Math.cos(t), y = ry * Math.sin(t); return [c.u + x * cos - y * sin, c.v + x * sin + y * cos]; },
    angle: ([u, v]) => { const x = u - c.u, y = v - c.v; return wrap(Math.atan2((-x * sin + y * cos) / ry, (x * cos + y * sin) / rx)); } };
}
// Every crossing of the ellipse by the shapes that can cut it: { t (the angle there), u, v, line }.
function cutsOn(model, found, frame, curves, only) {
  const run = Array.from({ length: STEPS + 1 }, (_, i) => frame.at(i / STEPS * TAU)), cuts = [];
  for (const other of edgesOf(model)) {
    if (other.name === found.name || other.made === found.name || !canCut(other) || only && !only.includes(other.name)) continue;
    for (const piece of cutterPieces(model, other, curves)) for (let i = 1; i <= STEPS; i += 1) {
      const own = { k: 'line', a: run[i - 1], b: run[i] };
      for (const spot of carrierCrossings(own, piece)) {
        const s = param(own, spot);
        if (s < -1e-9 || s > 1 + 1e-9) continue;
        const t = frame.angle(spot), [u, v] = frame.at(t);
        if (!cuts.some(cut => cut.line === other.name && Math.hypot(cut.u - u, cut.v - v) < 1e-8)) cuts.push({ t, u, v, line: other.name });
      }
    }
  }
  return cuts;
}
// Rules and sizes on the ellipse name the ellipse of the arc from now on, and everything that speaks of it is written after the arc.
function withArcs(model, found, texts, extra) {
  const { name, item: old } = found, oval = `${name}.e`, said = word => word === name || word.startsWith(`${name}.`);
  const swap = word => (found.from ? word : word === name ? oval : word.startsWith(`${name}.`) && /^(right|top|left|bottom|major|minor)$/.test(word.slice(name.length + 1)) ? `${oval}${word.slice(name.length)}` : word), stay = [], after = [];
  for (const item of model.items) {
    if (item === old) continue;
    if (item.t === 'construction') { if (found.from || !item.refs.includes(name)) (item.refs.some(said) ? after : stay).push(item); else { after.push({ ...item, refs: item.refs.flatMap(ref => (ref === name ? [1, 2, 3, 4].map(i => `${name}.k${i}`) : ref)) }); } continue; }
    if (item.t === 'raw' || item.t === 'point' || !wordsOf(item).some(said)) { if (item.t === 'raw' && wordsOf(item).some(said)) after.push({ ...item, text: wordsOf(item).map((word, i) => (i && word !== name ? swap(word) : word)).join(' ') }); else stay.push(item); continue; }
    const next = { ...item };
    for (const key of ['a', 'b', 'c', 'p', 'edge', 'line']) if (typeof next[key] === 'string') next[key] = swap(next[key]);
    if (next.refs) next.refs = next.refs.map(swap);
    if (next.arcs) next.arcs = next.arcs.map(row => ({ ...row, edge: swap(row.edge) }));
    after.push(next);
  }
  return { ...model, items: [...stay, ...readSketch(texts).items, ...after, ...readSketch(extra).items] };
}

// `bounds`: the two shapes that alone cut (Trim inside or outside); `keep` is then what stays, 'outside' them or 'inside'. The same model when nothing is cut.
export function trimOval(model, edgeName, click, curves = null, bounds = null, keep = 'outside') {
  const found = ovalOf(model, edgeName), frame = found && frameOf(model, found);
  if (!frame) return model;
  const full = !found.from, start = full ? 0 : frame.angle(Object.values(pick(model, found.from))), span = full ? TAU : wrap(frame.angle(Object.values(pick(model, found.to))) - start) || TAU;
  const along = t => wrap(t - start), here = along(frame.angle(click));
  if (here > span + 1e-3 && here < TAU - 1e-3) return model;      // the click is on the part that is gone already
  const cuts = cutsOn(model, found, frame, curves, bounds).map(cut => ({ ...cut, s: along(cut.t) })).filter(cut => full || cut.s > EPS && cut.s < span - EPS).sort((a, b) => a.s - b.s);
  const gone = () => removeSelected(model, new Set((full ? [found.name] : [1, 2, 3, 4].map(i => `${found.name}.k${i}`)).map(name => `e:${name}`)));
  let before = [...cuts].reverse().find(cut => cut.s < here) || (full ? cuts.at(-1) : null), after = cuts.find(cut => cut.s >= here) || (full ? cuts[0] : null);
  if (bounds) { if (!before || !after || before.line === after.line) return model; }
  else if (full ? cuts.length < 2 : !cuts.length) return gone();
  let m = model, near = null, far = null;
  const cutting = full ? found.name : `${found.name}.e`;
  if (before) [m, near] = cutPoint(m, before, cutting);
  if (after) [m, far] = cutPoint(m, after, cutting);
  const ends = keep === 'inside' ? [[near, far]] : full ? [[far, near]] : [near && [found.from, near], far && [far, found.to]].filter(Boolean);
  const second = ends.length > 1 ? fresh(m, 'ea') : null, head = [...found.words.slice(2, 5), found.words[5] ?? '0'].join(' ');
  const texts = ends.map(([p, q], i) => `earc ${i ? second : found.name} ${head} ${p} ${q}`);
  const thin = second && model.items.some(item => item.t === 'construction' && item.refs.includes(`${found.name}.k1`));
  m = withArcs(m, found, texts, second ? [`equal ${found.name}.e ${second}.e`, ...(thin ? [`construction ${[1, 2, 3, 4].map(i => `${second}.k${i}`).join(' ')}`] : [])] : []);
  return full ? m : dropLoosePoints(m, [found.from, found.to]);
}
// Corner trim with an elliptical arc in it: the arc and the other shape (a line, arc, spline or another elliptical arc) are cut back, or made longer, to the
// corner where they meet, and joined there. The same model when they never meet, or when one is a whole ellipse: it has no end to cut back.
export function cornerOval(model, nameA, clickA, nameB, clickB, samples = null) {
  const sides = [[nameA, clickA], [nameB, clickB]].map(([name, click]) => ({ name, click, found: ovalOf(model, name) }));
  if (sides.some(side => side.found && !side.found.from) || sides[0].found && sides[0].found.name === sides[1].found?.name) return model;
  sides.sort((x, y) => !x.found - !y.found);      // the elliptical arc first: the other is then brought to its end
  const [first, second] = sides, frame = frameOf(model, first.found);
  const runOf = own => Array.from({ length: STEPS + 1 }, (_, i) => own.at(i / STEPS * TAU));
  const pieces = run => run.slice(1).map((b, i) => ({ k: 'line', a: run[i], b }));
  const edge = second.found ? null : edgesOf(model).find(row => row.name === second.name), frame2 = second.found && frameOf(model, second.found);
  if (!frame || (second.found ? !frame2 : !edge || edge.t === 'circle')) return model;
  let other;      // the whole line, circle or ellipse the other shape lies on; a spline as it is drawn
  if (second.found) other = pieces(runOf(frame2));
  else if (edge.t === 'spline') { if (edge.points[0] === edge.points.at(-1)) return model; other = cutterPieces(model, edge, samples); }
  else {
    const own = shapeOfEdge(model, edge), far = 1e4, d = own.k === 'line' && [own.b[0] - own.a[0], own.b[1] - own.a[1]];
    other = [d ? { k: 'line', a: [own.a[0] - far * d[0], own.a[1] - far * d[1]], b: [own.b[0] + far * d[0], own.b[1] + far * d[1]] } : { k: 'circle', c: own.c, r: own.r }];
  }
  const spots = pieces(runOf(frame)).flatMap(own => other.flatMap(piece => carrierCrossings(own, piece).filter(spot => {
    const s = param(own, spot), t = edge?.t === 'line' || edge?.t === 'arc' ? 0 : param(piece, spot);
    return s > -1e-9 && s < 1 + 1e-9 && t > -1e-9 && t < 1 + 1e-9;
  })));
  if (!spots.length) return model;
  const reach = spot => Math.hypot(spot[0] - clickA[0], spot[1] - clickA[1]) + Math.hypot(spot[0] - clickB[0], spot[1] - clickB[1]);
  const corner = frame.at(frame.angle(spots.reduce((best, spot) => (reach(spot) < reach(best) ? spot : best)))), old = [];
  const bring = (m, side, shared = null) => {      // the clicked side of an elliptical arc stays: its end on the other side of the corner moves there
    const own = ovalOf(m, side.name), f = frameOf(m, own), start = f.angle(Object.values(pick(m, own.from))), along = spot => wrap(f.angle(spot) - start);
    const span = along(Object.values(pick(m, own.to))) || TAU, here = along(side.click), at = along(corner);
    if (Math.abs(here - at) < 1e-9) return null;
    const last = at <= span ? here < at : at - span <= TAU - at, [next, point] = shared ? [m, shared] : cutPoint(m, { u: corner[0], v: corner[1] });
    old.push(last ? own.to : own.from);
    return [withArcs(next, own, [`earc ${own.name} ${own.words.slice(2, 6).join(' ')} ${last ? own.from : point} ${last ? point : own.to}`], []), point];
  };
  const made = bring(model, first);
  if (!made) return model;
  let m = made[0], end;
  if (second.found) { const next = bring(m, second, made[1]); if (!next) return model; return dropLoosePoints(next[0], old); }
  else {
    const next = cutBackTo(m, edgesOf(m).find(row => row.name === second.name), second.click, corner, samples);
    if (!next) return model;
    m = next.model; end = next.end; old.push(...(edge.t === 'spline' ? edge.points : [edge.a, edge.b]));
  }
  return dropLoosePoints(mergePoints(m, made[1], end), old);
}
const pick = (model, name) => { const { u, v } = pointAt(model, name); return { u, v }; };
// The part that a trim took off a whole ellipse, as a construction arc (Trim's "Keep cut").
export function keptOval(before, after, edgeName) {
  const found = ovalOf(before, edgeName), now = found && !found.from && ovalOf(after, `${edgeName}.k1`);
  if (!now) return after;
  const name = fresh(after, 'ea');
  return { ...after, items: [...after.items, ...readSketch([`earc ${name} ${now.words.slice(2, 6).join(' ')} ${now.to} ${now.from}`, `equal ${edgeName}.e ${name}.e`, `construction ${[1, 2, 3, 4].map(i => `${name}.k${i}`).join(' ')}`]).items] };
}
