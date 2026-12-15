// Enter in the typed values while drawing: the shape is placed at the typed size (and dimensioned). Moved out of SketchEditor.jsx
// unchanged (audit SK-046, 2026-12-09).
import { typedPoint } from './sketchTyped.js';
import { typedValues } from './sketchTypedPreview.js';
import { previousDirection, readLineAngle } from './sketchRelAngle.js';
import { arcAngleDimension, addDimension, addEdge, addEllipseDims, addCentreRectangle, addPoint, addRectangle, addRule, edgesOf, evalDimension, pointAt, isConstruction } from './sketchModel.js';
import { circleBy } from './sketchTyped.js';

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runFinishTyped(ctx) {
  const { typed, tool, variants, draft, dimText, parameters, setProblem, cursorStore, toScreen, afterCommit, setDraft, live, setTyped, finishSpline, allPoints, click, resolveStart, holdCorner, palette, commit } = ctx;
  if (!typed) return;
  if (['polygon', 'slot', 'ellipse', 'point', 'arc', 'spline'].includes(tool)) {      // the typed size gives the point the next click would have made, and that click runs as it always does
    const sizes = typedValues(tool, variants, draft, typed.fields, text => evalDimension(dimText(text), parameters));      // the sweep in degrees ("30", "30 deg", "30°"), the rest in metres (SK-012)
    const sweeping = tool === 'arc' && variants.arc === 'centre' && Boolean(draft?.start);
    if (sweeping ? !(sizes[0] > 0 && sizes[0] < 360) : !['point', 'spline'].includes(tool) && !(sizes[0] > 0)) { setProblem(sweeping ? 'An arc sweeps more than 0 and less than 360 degrees.' : 'Type a size above zero, like 20 or 45 mm.'); return; }
    const world = typedPoint(tool, draft, sizes, cursorStore.get()?.world || [0, 0], variants);
    if (!world) { setProblem(tool === 'point' || tool === 'spline' ? 'Type both X and Y, like 12 and -4 (mm from the origin).' : 'That size could not be read.'); return; }
    const [x, y] = toScreen(world), text = dimText(typed.fields[0]);
    // typed values drive: the dimension for what was typed is added with the shape (afterCommit runs on the click's own commit), or kept in the draft until the click that finishes it
    const withDims = (next, fields) => fields.reduce((m, [kind, edge, value]) => value ? addDimension(m, { kind, ...(kind === 'distance' ? edge : { edge }) }, value) : m, next);
    if (tool === 'polygon' && draft?.center) afterCommit.current = next => { const ring = edgesOf(next).filter(row => row.t === 'circle' && isConstruction(next, row.name)).at(-1); return ring ? withDims(next, [['radius', ring.name, text]]) : next; };
    if (tool === 'ellipse' && draft?.center && !draft.major) setTimeout(() => setDraft(old => old?.center ? { ...old, majorText: text } : old), 0);
    if (tool === 'ellipse' && draft?.major) afterCommit.current = next => { const shape = edgesOf(next).filter(row => row.t === 'ellipse').at(-1); return shape ? addEllipseDims(next, shape.name, draft.majorText, text) : next; };
    if (tool === 'slot' && draft?.first && !draft.second) setTimeout(() => setDraft(old => old?.first ? { ...old, lengthText: text } : old), 0);
    if (tool === 'slot' && draft?.second) afterCommit.current = next => {
      const lines = edgesOf(next).filter(row => row.t === 'line').slice(-2);      // the width typed is the width shown: the distance across the two sides, not the end radius
      if (lines.length < 2) return next;
      return addDimension(next, { kind: 'between', a: lines[0].name, b: lines[1].name }, text);
    };
    if (sweeping) afterCommit.current = next => { const arc = edgesOf(next).filter(row => row.t === 'arc').at(-1); return arc ? arcAngleDimension(next, arc.name, typed.fields[0]) : next; };
    if (tool === 'arc' && variants.arc === 'centre' && draft?.centre && !draft.start) setTimeout(() => setDraft(old => old?.centre ? { ...old, radiusText: text } : old), 0);
    if (tool === 'arc' && variants.arc !== 'centre' && draft?.a && !draft.b) setTimeout(() => setDraft(old => old?.a ? { ...old, chordText: text } : old), 0);
    // X and Y typed onto a point already there (the origin, an end) use that point, as a click on it would: a second point on top of it was
    // made before. The first point of the spline being drawn typed again closes it, as clicking it does.
    const same = p => p && Math.abs(p[0] - world[0]) < 1e-9 && Math.abs(p[1] - world[1]) < 1e-9;
    if (tool === 'spline' && draft?.points?.length >= 2 && same(draft.points[0].name ? (p => p && [p.u, p.v])(pointAt(live.current.model, draft.points[0].name)) : draft.points[0].at)) { setTyped(null); finishSpline(true); return; }
    const onPoint = ['point', 'spline'].includes(tool) ? allPoints.find(p => p && same([p.u, p.v])) || null : null;
    setTyped(null); click({ x, y, world, point: onPoint, guides: [], midpoint: null }); afterCommit.current = null;
    return;
  }
  if (!draft) return;
  const cur = live.current.model, [first, second] = typed.fields, text = dimText(first), size1 = evalDimension(text, parameters);
  if (!(size1 > 0)) { setProblem('Type a size above zero, like 120 or 45 mm.'); return; }
  const at = cursorStore.get()?.world || [0, 0];
  if (tool === 'line' || tool === 'axis') {     // the centre line takes a typed length too (typedFields lists it); before, it fell into the rectangle code and threw
    let [m, a] = resolveStart(cur, draft.start); const p = pointAt(m, a);
    // the degree reader, as the preview uses (SK-012); audit SK-068: from the last line when the box's switch is on, or typed as r30
    const typedAngle = readLineAngle(second, { relative: Boolean(palette.relativeAngle), previous: tool === 'line' && draft.start?.name ? previousDirection(cur, draft.start.name) : null });
    if (typedAngle.error) { setProblem(typedAngle.error); return; }
    const angle = typedAngle.angle ?? Math.atan2(at[1] - p.v, at[0] - p.u);
    let b; [m, b] = addPoint(m, p.u + size1 * Math.cos(angle), p.v + size1 * Math.sin(angle));
    let name; [m, name] = addEdge(m, tool, { a, b });
    if (Math.abs(Math.sin(angle)) < 0.05 && tool === 'line') m = addRule(m, 'horizontal', [name]); else if (Math.abs(Math.cos(angle)) < 0.05) m = addRule(m, 'vertical', [name]);
    commit(addDimension(m, { kind: 'distance', a, b }, text));
    setDraft(tool === 'line' ? { start: { name: b }, first: draft.first?.name ? draft.first : { name: a } } : null); setTyped(null); return;
  }
  if (tool === 'circle') {
    let [m, c] = resolveStart(cur, draft.center), name;
    const across = circleBy(variants) === 'diameter';      // audit SK-062: the size typed is the diameter (Preferences > Sketch editing)
    [m, name] = addEdge(m, 'circle', { c, r: across ? size1 / 2 : size1 });
    commit(addDimension(m, { kind: across ? 'diameter' : 'radius', edge: name }, text)); setDraft(null); setTyped(null); return;
  }
  const tall = second.trim() === '' ? Math.abs(at[1] - draft.corner[1]) : evalDimension(dimText(second), parameters);
  if (!(tall > 0)) { setProblem('Type the height in the second box, or move the pointer up or down first.'); return; }
  const [cu, cv] = draft.corner, su = at[0] >= cu ? 1 : -1, sv = at[1] >= cv ? 1 : -1, centred = variants.rect === 'centre';
  // Held as the clicked rectangle is (sketchClick.js): the centre one to its centre, a corner snapped onto an edge to that edge. Typed, a centre
  // rectangle on the origin was four loose corners, so a later change of its width grew it to one side (hand-built stand, 2026-12-13).
  const [held, name] = holdCorner(cur, draft.name, draft.corner, draft.onEdges);
  let m = centred ? addCentreRectangle(held, [cu, cv], [size1 / 2, tall / 2], name) : addRectangle(held, draft.corner, [cu + su * size1, cv + sv * tall], [name, undefined]);
  const sides = m.items.filter(item => item.t === 'line').slice(-4), across = pointAt(m, sides[0].a), along = pointAt(m, sides[0].b), up = pointAt(m, sides[1].a), top = pointAt(m, sides[1].b);
  m = addDimension(m, { kind: 'dx', ...(along.u >= across.u ? { a: sides[0].a, b: sides[0].b } : { a: sides[0].b, b: sides[0].a }) }, text);
  if (second.trim() !== '') m = addDimension(m, { kind: 'dy', ...(top.v >= up.v ? { a: sides[1].a, b: sides[1].b } : { a: sides[1].b, b: sides[1].a }) }, dimText(second));
  commit(m); setDraft(null); setTyped(null);
}
