// What a click on the drawing does under each tool (draw, dimension, relate, trim, extend, fillet, mirror ...). Moved out of
// SketchEditor.jsx unchanged (audit SK-046, 2026-12-09).
import { noLength, SECOND_PLACE } from './outlineCheck.js';
import { ROUNDED } from './sketchCurveFillet.js';
import { copyOf } from './blockText.js';
import { lastValue, sharedCorner } from './sketchCorners.js';
import { arcBetween, arcEndsDimension, midpointOf, runPick } from './sketchDimKinds.js';
import { arcPrompt } from './DimPromptBox.jsx';
import { getValues } from '../settings.js';
import { lineGap, pointLine, pointsAngle, angleOf, addDimension, addEdge, addPlacedPoint, addPoint, addRectangle, addRule, arcThrough, edgesOf, extendEdge, extendEdgeToSegments, mirrorEdges, pointAt, cornerEdges, addCentreRectangle, ellipseFrom, addPolygon, addSlot } from './sketchModel.js';
import { clickToolOf, meshSection } from './sketchTools.js';
import { planeAxes } from './sketchUnderlay.js';
import { trimWithOptions, cornerTrimWith, trimBetweenWith, trimNote, ignoredByTrim } from './sketchGaps.js';
import { rimTarget, rimPairTarget } from './sketchArcCondition.js';
import { ORDINATE_STRAIGHT, isSlanted, lineStep } from './sketchRuns.js';
import { ARC_IN_LINE, ZERO_SIZE } from './sketchHints.js';
import { isCentreLine, heldSquare, placedTarget, axisSide, partnerLine } from './sketchModel.js';
import { SNAP_PX, constraintClick, sizePoint, placementKind, angleSideChoice, tangentArcFrom, pointToLineKind, toggleSelection } from './sketchInput.js';

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runClick(ctx, at) {
  const { live, tool, variants, runClickTool, commit, CONSTRAINT_TOOLS, draft, applyRule, nearestEdge, applyConstraint, setDraft, setProblem, palette, setSelection, session, meshes, setPrompt, FILLET_KEY, filletFirst, setInferred, dynamicPick, mirrorLineAt, dynSeen, setDynMirror, setDynamicPick, setTool, selectedEdges, shownLength, allPoints, v, shownAngle, startPlacing, askDimension, shownRef, curveOverPoint, prompt, resolveStart, ensure, startValue, relateOn, autoRule, holdCorner, toWorld, slotHalf, toScreen, finishSpline, offsetPick, pickKey, askPathLength } = ctx;
  const current = live.current.model;
  const clickTool = clickToolOf(tool, variants), said = next => { const note = trimNote(current, next, live.current.solved?.samples); if (note) setInferred(note); };
  if (clickTool) { runClickTool(clickTool, at); return; }
  if (tool === 'point') { if (!at.point) commit(addPlacedPoint(current, at.world[0], at.world[1])[0]); return; }
  if (CONSTRAINT_TOOLS.includes(tool)) {
    // Two selected points still work for Horizontal and Vertical; otherwise the two items are clicked one after the other.
    if ((tool === 'horizontal' || tool === 'vertical') && !draft && applyRule(tool)) return;
    const step = constraintClick(tool, draft, { point: at.point?.name || null, edge: at.point ? null : nearestEdge(at.x, at.y) });
    if (!step) return;
    if (step.apply) { applyConstraint(current, step.apply); setDraft(null); } else setDraft(step.draft);
    return;
  }
  if (tool === 'trim' && ['corner', 'inside', 'outside'].includes(variants.trim)) {      // S-i: corner trim, and trim inside or outside two bounds
    const edge = nearestEdge(at.x, at.y), picks = draft?.trimPicks || [];
    const bounding = variants.trim !== 'corner' && picks.length < 2;
    if (!edge || !['line', 'arc', 'spline', 'circle', 'ellipse'].includes(edge.t)) { setProblem(variants.trim === 'corner' ? 'Click a line, an arc or a spline.' : bounding ? 'Click a shape to bound, then the shapes to trim.' : 'Click a line, arc, circle, ellipse or spline to trim.'); return; }
    const trimOptions = { samples: live.current.solved?.samples, keepConstruction: !!palette.trimKeep, ignoreConstruction: !!palette.trimIgnore };
    if (variants.trim === 'corner') {
      if (edge.t === 'ellipse') { setProblem('Corner trim works on lines, arcs and splines (not a whole ellipse: it has no end to cut back. Trim it at a line first).'); return; }
      if (edge.t === 'circle') { setProblem('Corner trim works on lines, arcs and splines (not a full circle: it has no end to cut back).'); return; }
      if (!picks.length) { setProblem(''); setDraft({ trimPicks: [{ name: edge.name, world: at.world }] }); setSelection(new Set([`e:${edge.name}`])); return; }
      const next = cornerTrimWith(current, picks[0].name, picks[0].world, edge.name, at.world, trimOptions);
      setDraft(null); setSelection(new Set());
      if (next === current && ignoredByTrim(current, [picks[0].name, edge.name], trimOptions)) setProblem('Construction geometry is ignored (Trim options): nothing was cut.');
      else if (next === current) setProblem('Those two cannot meet at a corner (parallel lines, the same edge, or curves that never cross).'); else { setProblem(''); commit(next); said(next); }
      return;
    }
    if (picks.length < 2) {      // the two bounds
      if (picks.some(pick => pick.name === edge.name)) return;
      const bounds = [...picks, { name: edge.name }];
      setProblem(''); setDraft({ trimPicks: bounds }); setSelection(new Set(bounds.map(pick => `e:${pick.name}`))); return;
    }
    const next = trimBetweenWith(current, picks[0].name, picks[1].name, edge.name, variants.trim === 'inside' ? 'outside' : 'inside', at.world, trimOptions);
    if (next === current && ignoredByTrim(current, [edge.name], trimOptions)) setProblem('Construction geometry is ignored (Trim options): nothing was cut.');
    else if (next === current) setProblem('That shape does not cross both of the bounds.'); else { setProblem(''); commit(next); said(next); }
    return;
  }
  if (tool === 'trim' || tool === 'extend') {
    const edge = nearestEdge(at.x, at.y);
    const toSurfaceNow = tool === 'extend' && variants.extend === 'surface';
    const fits = tool === 'trim' ? ['line', 'arc', 'circle', 'ellipse', 'spline'] : toSurfaceNow ? ['line', 'arc'] : ['line', 'arc', 'spline'];
    if (edge && copyOf(current, edge.name)) { setProblem('That line belongs to a block or a derived sketch. Right-click it to edit the block, explode this copy or unlink it.'); return; }      // SK-114
    if (!edge || !fits.includes(edge.t)) { setProblem(tool === 'trim' ? 'Trim works on lines, arcs, circles, ellipses and splines.' : toSurfaceNow ? 'Extend to a surface works on lines and arcs.' : 'Extend works on lines, arcs and open splines. A circle is already closed.'); return; }
    setProblem('');
    const toSurface = tool === 'extend' && variants.extend === 'surface';   // up to the body where the sketch plane cuts it
    const section = () => { const n = session.plane.normal, l = Math.hypot(...n) || 1; return meshSection(meshes, session.plane, { origin: session.plane.origin || [0, 0, 0], ...planeAxes(session.plane), n: n.map(c => c / l) }); };
    const next = tool === 'trim' ? trimWithOptions(current, edge.name, at.world[0], at.world[1], live.current.solved?.samples, { keepConstruction: !!palette.trimKeep, ignoreConstruction: !!palette.trimIgnore })
      : toSurface ? extendEdgeToSegments(current, edge.name, at.world[0], at.world[1], section()) : extendEdge(current, edge.name, at.world[0], at.world[1], live.current.solved?.samples);
    if (next === current) setProblem(tool === 'trim' ? 'Nothing to trim there.' : toSurface ? 'That end does not run into the body on this sketch plane.' : 'There is nothing ahead of that end to meet.'); else { commit(next); if (tool === 'trim') said(next); }
    return;
  }
  if (tool === 'fillet') {      // a corner point, or two lines (or arcs) that meet at one; several corners are selected first, then Fillet is picked
    const open = names => setPrompt({ fillet: names, x: at.x, y: at.y, text: lastValue(window.localStorage, FILLET_KEY, '5 mm') });
    const rows = edgesOf(current), edge = at.point ? null : nearestEdge(at.x, at.y);
    if (at.point && cornerEdges(current, at.point.name)) { filletFirst.current = null; setProblem(''); open([at.point.name]); return; }
    if (edge && ROUNDED.includes(edge.t) && !copyOf(current, edge.name)) {
      if (!filletFirst.current) { filletFirst.current = { name: edge.name, world: at.world }; setSelection(new Set([`e:${edge.name}`])); setProblem(''); setInferred('Now click the other shape, on the side that should stay (or click the corner itself).'); return; }
      const first = filletFirst.current, corner = sharedCorner(rows, first.name, edge.name);
      if (first.name === edge.name) return;
      filletFirst.current = null; setSelection(new Set());
      if (!corner || !cornerEdges(current, corner)) { setProblem(''); setPrompt({ fillet: [], curves: [first, { name: edge.name, world: at.world }], x: at.x, y: at.y, text: lastValue(window.localStorage, FILLET_KEY, '5 mm') }); return; }      // no plain corner: an arc of its own, tangent to both (SK-039)
      setProblem(''); open([corner]); return;
    }
    setProblem('Click a corner, or the two shapes to round between. To round several corners, select them first, then pick Fillet.');
    return;
  }
  if (tool === 'mirror' && dynamicPick) {
    const edge = mirrorLineAt(at.x, at.y);
    if (!edge) return;
    dynSeen.current = new Set(edgesOf(current).map(row => row.name)); setDynMirror(edge.name); setDynamicPick(false); setTool('select'); setProblem('');
    setInferred(`Dynamic mirror is on about ${edge.name === 'H' ? 'the horizontal axis' : edge.name === 'V' ? 'the vertical axis' : edge.name}: what you draw now is mirrored. Click Dynamic mirror again to stop.`);
    return;
  }
  if (tool === 'mirror') {
    const edge = mirrorLineAt(at.x, at.y), chosen = selectedEdges();
    if (!edge || chosen.includes(edge.name)) return;
    commit(mirrorEdges(current, chosen, edge.name, variants.mirror === 'linked')); setSelection(new Set()); setTool('select');
    return;
  }
  if (tool === 'dimension' && variants.dimension && variants.dimension !== 'smart') {     // a run of dimensions: chain, baseline or ordinate
    const mode = variants.dimension;
    // a line or a round shape instead of a point (DM-027): an upright or level line is measured along the run square to it, a circle or arc at its centre
    const shape = !at.point && (!draft?.series || draft.series.along || draft.series.slanted) ? nearestEdge(at.x, at.y) : null;
    if (shape && !draft?.series && isSlanted(current, shape)) {      // DM-027: a run square to a slanted line
      if (mode === 'ordinate') { setProblem(ORDINATE_STRAIGHT); return; }
      setProblem(''); setDraft({ series: { slanted: true, line: shape.name, last: { line: shape.name }, row: null, count: 0 } }); setInferred('A run square to that line. Click where its values go, or the next line, point or circle.'); return;
    }
    if (draft?.series?.slanted && !shape && !at.point) {
      if (draft.series.count) { setProblem('Click a line, a point or a circle to measure, or Esc to end the run.'); return; }
      setProblem(''); setDraft({ series: { ...draft.series, row: at.world } }); setInferred('Now click each line, point or circle to measure.'); return;
    }
    const toSide = shape && at.shift && (shape.t === 'circle' || shape.t === 'arc') && draft?.series;
    if (toSide && !draft.series.slanted && !draft.series.line) { setProblem('The side of a circle is measured from a line. Start the run on a line.'); return; }
    if (draft?.series?.slanted || toSide) {
      const series = draft.series, gap = 24 / v.scale, spots = allPoints.slice(1).filter(Boolean), level = series.along === 'dx';
      const row = series.slanted ? series.row : series.row !== null ? (level ? [0, series.row] : [series.row, 0]) : level ? [0, Math.min(...spots.map(q => q.v)) - 1.6 * gap] : [Math.max(...spots.map(q => q.u)) + 1.6 * gap, 0];
      const made = lineStep(current, { ...series, row, last: series.slanted ? series.last : series.lastLine ? { line: series.lastLine } : { point: series.last } }, mode, { point: at.point, edge: shape, shift: at.shift, world: at.world }, { step: gap, spots, write: shownLength });
      if (made.problem) { setProblem(made.problem); return; }
      commit(made.model); setProblem(''); setInferred(`${shownLength(made.length)}. Click the next one, or Esc to end the run.`);
      setDraft({ series: series.slanted ? { ...made.run, row: series.row } : { ...series, last: made.run.last.point || series.last, lastLine: made.run.last.line || null, count: made.run.count } });
      return;
    }
    if (shape) {
      const picked = runPick(current, shape, draft?.series?.along);
      if (picked.problem) { setProblem(picked.problem); return; }
      at = { ...at, point: picked.point };
      if (!draft?.series) { setProblem(''); setDraft({ series: { zero: at.point.name, last: at.point.name, along: picked.along, row: null, count: 0, ...(shape.t === 'line' || shape.t === 'axis' ? { line: shape.name, lastLine: shape.name } : {}) } }); setInferred('Now click where the row of values goes, or the next point or line.'); return; }
    }
    if (!draft?.series && !at.point) { setProblem('Click the point or line the run starts from (its zero), then where its row goes, then each point to measure. Esc ends the run.'); return; }
    if (!draft?.series) { setProblem(''); setDraft({ series: { zero: at.point.name, last: at.point.name, along: null, row: null, count: 0 } }); setInferred('Now click where the row of values goes: below or above for a horizontal run, to a side for a vertical one (or click the next point straight away).'); return; }
    const run = draft.series;
    if (!at.point) {     // the placement click, as in SolidWorks: where it lands says which way the run goes and where its values sit
      if (run.count) { setProblem('Click a point to measure, or Esc to end the run.'); return; }
      const zero = pointAt(current, run.zero), du = at.world[0] - zero.u, dv = at.world[1] - zero.v, along = run.along || (Math.abs(dv) >= Math.abs(du) ? 'dx' : 'dy');
      setDraft({ series: { ...run, along, row: along === 'dx' ? at.world[1] : at.world[0] } }); setProblem('');
      setInferred(`A ${along === 'dx' ? 'horizontal' : 'vertical'} run. Now click each point to measure${mode === 'chain' ? ', each from the one before' : ''}.`);
      return;
    }
    if (at.point.name === run.last || at.point.name === run.zero) return;
    const zero = pointAt(current, run.zero), from = pointAt(current, mode === 'chain' ? run.last : run.zero), p = at.point;
    const along = run.along || (Math.abs(p.u - zero.u) >= Math.abs(p.v - zero.v) ? 'dx' : 'dy');     // no row placed: the first step says which way the run goes
    const measured = along === 'dx' ? p.u - from.u : p.v - from.v;
    if (Math.abs(measured) < 1e-9) { setProblem(`That point is ${along === 'dx' ? 'straight above or below' : 'level with'} the ${mode === 'chain' ? 'last' : 'first'} one: nothing to measure along the run.`); return; }
    let a = mode === 'chain' ? run.last : run.zero, b = p.name;
    if (measured < 0 && mode !== 'ordinate') [a, b] = [b, a];     // written so the value is positive; an ordinate keeps its sign (a coordinate from the zero)
    const text = shownLength(mode === 'ordinate' ? measured : Math.abs(measured));
    // the values sit in a row clear of the shape (where the row was placed, else under it or to its right); each baseline step one row further out
    const spots = allPoints.slice(1).filter(Boolean), step = 24 / v.scale, shift = mode === 'baseline' ? run.count * step : 0;
    const pa = pointAt(current, a), pb = pointAt(current, b), mid = [(pa.u + pb.u) / 2, (pa.v + pb.v) / 2];
    const away = along === 'dx' ? (run.row !== null && run.row > zero.v ? 1 : -1) : (run.row !== null && run.row < zero.u ? -1 : 1);
    const base = run.row !== null ? run.row : along === 'dx' ? Math.min(...spots.map(q => q.v)) - 1.6 * step : Math.max(...spots.map(q => q.u)) + 1.6 * step;
    const row = base + away * shift, spot = along === 'dx' ? [mode === 'ordinate' ? p.u : mid[0], row] : [row, mode === 'ordinate' ? p.v : mid[1]];
    const added = addDimension(current, { kind: along, a, b }, text), last = added.items.length - 1;
    commit({ ...added, items: added.items.map((item, index) => index === last ? { ...item, at: [spot[0] - mid[0], spot[1] - mid[1]], ...(mode === 'ordinate' ? { ordinate: true } : {}) } : item) });
    setProblem(''); setDraft({ series: { ...run, last: p.name, lastLine: shape?.t === 'line' || shape?.t === 'axis' ? shape.name : null, along, count: run.count + 1 } });
    setInferred(`${text} ${mode === 'ordinate' ? 'from the zero' : mode === 'chain' ? 'from the last point' : 'from the first point'}. Click the next point, or Esc to end the run.`);
    return;
  }
  if (tool === 'dimension') {
    if (at.shift && !at.point && !draft?.placeAngle && !draft?.placeApart) {     // Shift on a line: its midpoint (a point held at the middle of it) is the pick
      const onLine = nearestEdge(at.x, at.y), [withMid, mid] = onLine && (onLine.t === 'line' || onLine.t === 'axis') ? midpointOf(current, onLine.name) : [current, null];
      if (mid) {
        if (withMid !== current) commit(withMid);
        if (draft?.a && draft.a !== mid && !draft.place) setDraft({ a: draft.a, b: mid, place: true }); else if (!draft?.a) setDraft({ a: mid });
        setInferred('Midpoint picked. Click the other point to measure to it.');
        return;
      }
    }
    if (draft?.placeAngle) {     // the click after two lines: the side of the crossing it lands on chooses which of the four angles is measured
      const { first: one, second: two } = draft.placeAngle, edges = edgesOf(current), lineOne = edges.find(row => row.name === one), lineTwo = edges.find(row => row.name === two);
      const ends = line => { const a = pointAt(current, line.a), b = pointAt(current, line.b); return a && b ? { a: [a.u, a.v], b: [b.u, b.v] } : null; };
      const picked = lineOne && lineTwo && ends(lineOne) && ends(lineTwo) ? angleSideChoice(ends(lineOne), ends(lineTwo), at.world) : null;
      const turned = picked?.flip;
      if (picked) { setProblem(''); setPrompt({ angleOf: turned ? { edge: one, from: two } : { edge: two, from: one }, x: at.x, y: at.y, text: shownAngle(picked.degrees) }); }
      setDraft(null); return;
    }
    if (draft?.placeApart) {     // a point and a sloping line, or two parallel lines: this click places the value (saved as `at`)
      const placed = placedTarget(current, draft.placeApart, at.world), { kind, a, b } = draft.placeApart;
      const found = kind === 'gap' ? pointLine(current, a, b) : lineGap(current, a, b);
      setDraft(null);
      if (placed && found) { setProblem(''); setPrompt({ ...(kind === 'gap' ? { gapOf: { point: a, line: b } } : { betweenOf: { line: a, other: b } }), at: placed.at, x: at.x, y: at.y, text: shownLength(found.distance) }); }
      return;
    }
    // a point (or a circle's centre) to a line, square to it; one more click places it. False when the point is an end of the line.
    const measureToLine = (model, point, line) => {
      if (line.a === point || line.b === point) return false;
      const kind = pointToLineKind(pointAt(model, line.a), pointAt(model, line.b));
      if (kind) { startPlacing({ a: point, b: line.a, kind, toLine: line.name }); return true; }
      if (!pointLine(model, point, line.name)) return false;      // a sloping line
      setProblem(''); setPrompt(null); setDraft({ placeApart: { kind: 'gap', a: point, b: line.name } });
      return true;
    };
    if (draft?.placeBetween) {     // a line and a centre line: beyond the centre line measures to the line's mirror image (the full width), as SolidWorks does
      const { line, axis } = draft.placeBetween, edge = edgesOf(current).find(row => row.name === line), p = edge && pointAt(current, edge.a), q = edge && pointAt(current, edge.b);
      const side = p && q ? axisSide(current, axis, [(p.u + q.u) / 2, (p.v + q.v) / 2]) : 0, beyond = side !== 0 && axisSide(current, axis, at.world) === -side;
      const partner = beyond ? partnerLine(current, line, axis) : null, other = partner || axis, apart = lineGap(current, line, other);
      setDraft(null);
      const halfOnly = beyond && !partner;      // no mirror image (a revolved profile): the whole width, held as half of it (the Doubled box)
      const placed = apart && placedTarget(current, { kind: 'between', a: line, b: other }, at.world);
      if (apart) { setProblem(''); setPrompt({ betweenOf: { line, other }, ...(halfOnly ? { doubled: true } : {}), ...(placed ? { at: placed.at } : {}), x: at.x, y: at.y, text: shownLength(apart.distance * (halfOnly ? 2 : 1)) }); }
      return;
    }
    if (draft?.placing) {     // a pick made: this click places its value (as in SolidWorks), unless it is a second line (an angle) or a third point (an angle at a point)
      const target = draft.placing, near = !at.point && nearestEdge(at.x, at.y);
      const anotherLine = target.line && near && (near.t === 'line' || near.t === 'axis') && near.name !== target.line;
      const thirdPoint = target.a && target.b && !target.line && !target.toLine && at.point && ![target.a, target.b].includes(at.point.name);
      // a circle or arc, then a point or another circle or arc: the distance between them, centre or (Shift) rim, as SolidWorks (audit SK-010)
      const rims = target.edge && rimPairTarget(current, target, { pointName: at.point?.name, other: near && near.name !== target.edge ? near.name : null, shift: at.shift, world: at.world });
      if (rims) { startPlacing(rims); return; }
      // a circle or arc and a straight line, in either order: from its centre square to the line, as SolidWorks, Fusion and Onshape do. It gave the
      // circle's diameter, or the line's length, over-defining the sketch (hand trial 2026-12-13)
      const round = row => row?.t === 'circle' || row?.t === 'arc', straight = row => row?.t === 'line' || row?.t === 'axis';
      const firstEdge = near && edgesOf(current).find(row => row.name === (target.edge || target.line)), pairOf = [firstEdge, near], ring = pairOf.find(round), side = pairOf.find(straight);
      if (ring && side && measureToLine(current, ring.c, side)) return;
      // a line, then a point: the distance between them, as the point first gives. It placed the line's own length (found by hand, 2026-12-14). Ctrl places.
      if (target.line && at.point && !at.noAuto && measureToLine(current, at.point.name, edgesOf(current).find(row => row.name === target.line))) return;
      if (!anotherLine && !thirdPoint) { setDraft(null); const placed = placedTarget(current, target, at.world); if (placed) askDimension(placed, at); return; }
    }
    if (draft?.place && at.point && ![draft.a, draft.b].includes(at.point.name)) {     // a third point: the angle at the second one between the rays to the first and the third (as before the placement click existed)
      const turn = pointsAngle(current, draft.a, draft.b, at.point.name), inside = turn <= 180;
      if (Number.isFinite(turn) && turn > 1e-6 && turn < 360 - 1e-6) {
        setProblem(''); setPrompt({ anglePts: inside ? { a: draft.a, vertex: draft.b, c: at.point.name } : { a: at.point.name, vertex: draft.b, c: draft.a }, x: at.x, y: at.y, text: shownAngle(inside ? turn : 360 - turn) });
        setDraft(null); return;
      }
    }
    if (draft?.place) {     // the third click of a distance between two points: where it lands says horizontal, vertical or straight (or, for the two ends of an arc, on its bulge, its length)
      const a = pointAt(current, draft.a), b = pointAt(current, draft.b), alongArc = arcEndsDimension(current, draft.a, draft.b, at.world);
      if (alongArc) setPrompt(arcPrompt(current, alongArc.arclength, 'length', { x: at.x, y: at.y }, shownRef.current));
      else if (a && b) askDimension(placedTarget(current, { a: draft.a, b: draft.b, kind: placementKind([a.u, a.v], [b.u, b.v], at.world) }, at.world), at);
      setDraft(null); return;
    }
    at = curveOverPoint(at, current, draft?.a);
    // a third point while the box for the distance between two is open: the angle at the second one (the vertex) between the rays to the first and the third
    const pair = prompt?.a && prompt.b && prompt.index === undefined && !prompt.edge && !prompt.line && !prompt.toLine ? prompt : draft?.placing?.a && draft.placing.b && !draft.placing.line && !draft.placing.toLine ? draft.placing : null;
    if (pair && at.point && ![pair.a, pair.b].includes(at.point.name)) {
      const turn = pointsAngle(current, pair.a, pair.b, at.point.name), inside = turn <= 180;     // named so the angle counts counter-clockwise from the first ray to the third: the one inside the corner when it can
      if (Number.isFinite(turn) && turn > 1e-6 && turn < 360 - 1e-6) { setProblem(''); setDraft(null); setPrompt({ anglePts: inside ? { a: pair.a, vertex: pair.b, c: at.point.name } : { a: at.point.name, vertex: pair.b, c: pair.a }, x: at.x, y: at.y, text: shownAngle(inside ? turn : 360 - turn) }); return; }
    }
    if (draft?.a && at.point && at.point.name !== draft.a) {
      const a = pointAt(current, draft.a), b = at.point, level = Math.abs(a.v - b.v) < 1e-9 || Math.abs(a.u - b.u) < 1e-9;
      if (level && !arcBetween(current, draft.a, at.point.name)) startPlacing({ a: draft.a, b: at.point.name }); else setDraft({ a: draft.a, b: at.point.name, place: true });     // slanted: one more click places it
      return;
    }
    if (at.point) { setDraft({ a: at.point.name }); return; }
    const edge = nearestEdge(at.x, at.y);
    if (draft?.a && (edge?.t === 'circle' || edge?.t === 'arc') && edge.c !== draft.a) {     // a point, then a circle or arc: the distance to its centre, or with Shift to its near or far side (SK-010)
      startPlacing(rimTarget(current, draft.a, edge.name, at.shift, at.world)); return;
    }
    if (draft?.a && (edge?.t === 'line' || edge?.t === 'axis')) {      // a point, then a line: its distance to the line, square to it
      if (!measureToLine(current, draft.a, edge)) setProblem('A point cannot be measured to a line that it is an end of.');
      return;
    }
    // a line while the box for another line's length is still open: the angle between the two (hand build item 9), unless they are parallel
    const firstName = prompt?.line && prompt.index === undefined ? prompt.line : draft?.placing?.line, first = firstName && edgesOf(current).find(row => row.name === firstName);
    if (first && (edge?.t === 'line' || edge?.t === 'axis') && edge.name !== first.name) {
      const between = angleOf(current, edge, first);
      if (Number.isFinite(between) && Math.abs(Math.sin(between * Math.PI / 180)) > 1e-6) {
        setPrompt(null); setDraft({ placeAngle: { first: first.name, second: edge.name } });     // one more click places it
        return;
      }
      const apart = Number.isFinite(between) && lineGap(current, first.name, edge.name);     // parallel lines: the distance between them
      const axisPick = [first, edge].find(row => row.t === 'axis') || [first, edge].find(row => isCentreLine(current, row)), linePick = [first, edge].find(row => row !== axisPick && row.t === 'line');
      if (apart && axisPick && linePick) {     // a line and a centre line: one more click, on its side (to the centre line) or beyond (the full width)
        setProblem(''); setPrompt(null); setDraft({ placeBetween: { line: linePick.name, axis: axisPick.name } }); return;
      }
      if (apart) { setProblem(''); setPrompt(null); setDraft({ placeApart: { kind: 'between', a: first.name, b: edge.name } }); return; }     // one more click places it
    }
    if (edge?.t === 'spline') askPathLength([edge.name], [at.x, at.y]);      // DM-019: its length
    else if (edge?.t === 'line' || edge?.t === 'axis') startPlacing({ a: edge.a, b: edge.b, line: edge.name });
    else if (edge?.t === 'arc' || edge?.t === 'circle') startPlacing({ edge: edge.name, ...(at.shift ? { rim: at.world } : {}) });     // Shift: a distance from it goes to its side (SK-010)
    else if (edge?.t === 'ellipse') {     // an ellipse: the half-axis the click is nearer to (the long one near an end of it, the short one near a side)
      const c = pointAt(current, edge.c), turn = edge.turn || 0;
      const du = at.world[0] - c.u, dv = at.world[1] - c.v, along = du * Math.cos(turn) + dv * Math.sin(turn), across = -du * Math.sin(turn) + dv * Math.cos(turn);
      const axis = Math.abs(along) / (edge.rx || 1) >= Math.abs(across) / (edge.ry || 1) ? 'major' : 'minor';
      setProblem(''); setPrompt({ ellipseAxis: edge.name, axis, x: at.x, y: at.y, text: shownLength(axis === 'major' ? edge.rx : edge.ry) });
    }
    return;
  }
  if (tool === 'line' && draft?.arcMode && draft.tangent) {     // the tangent arc: from the last point, leaving along the last edge, to this click
    const from = (p => p && [p.u, p.v])(pointAt(current, draft.start.name)), to = at.point ? [at.point.u, at.point.v] : at.world, shape = from && tangentArcFrom(from, draft.tangent, to);
    if (!shape) { setProblem('That is straight ahead of the last edge, so there is no arc. Click to one side of it.'); return; }
    let [m, a] = resolveStart(current, draft.start), b, c;
    [m, b] = ensure(m, at);
    [m, c] = addPoint(m, shape.centre[0], shape.centre[1]);
    const [withArc, arcName] = addEdge(m, 'arc', { c, a, b, cw: shape.cw }); m = withArc;
    if (draft.tangentEdge) m = addRule(m, 'tangent', [draft.tangentEdge, arcName]);
    commit(m); setInferred('The arc leaves the last edge tangent to it (a Tangent relation holds that). Press A to go back to a line.');
    setDraft(at.point && draft.first?.name === at.point.name ? null : { start: { name: b }, first: draft.first });   // onto the first point: the outline is closed
    return;
  }
  if (tool === 'line' || tool === 'axis') {
    if (!draft) { setDraft({ start: startValue(at), first: startValue(at) }); return; }
    let [m, a] = resolveStart(current, draft.start); let b;
    if (!draft.start.name && draft.start.onEdges) m = relateOn(m, a, draft.start.onEdges);
    [m, b] = ensure(m, at);
    if (!at.point && at.onEdges) m = relateOn(m, b, at.onEdges);
    if (a === b) return;
    if (noLength(pointAt(m, a), pointAt(m, b))) { setInferred(SECOND_PLACE); return; }
    const [next, name] = addEdge(m, tool, { a, b }); m = next;
    const p = pointAt(m, a), q = pointAt(m, b), wide = Math.abs(q.u - p.u), tall = Math.abs(q.v - p.v);
    const held = value => value.onEdges?.some(edge => edge.startsWith('mid:'));
    const auto = getValues()['sketch.autoConstrain'] !== false && !at.noAuto && !(held(draft.start) && !at.point && held(at));      // from middle to middle: both ends are held, so level would say it again
    const level = auto && tool === 'line' && tall <= wide * 0.05, upright = auto && !level && wide <= tall * 0.05;
    // A line snapped square or parallel to one that is already held level or upright gets only its own H or V, as in SolidWorks: the
    // Perpendicular or Parallel rule would say the same again, and the two together made a plain L of six lines Over-defined.
    const direction = at.direction && !((level || upright) && heldSquare(m, at.direction.edge)) ? at.direction : null;
    if (direction) m = addRule(m, direction.kind, [name, direction.edge]);
    if (level) { m = addRule(m, 'horizontal', [name]); setInferred('Made the line horizontal because it is nearly level. Select the H relation and press Delete to undo that.'); }
    else if (upright) { m = addRule(m, 'vertical', [name]); setInferred('Made the line vertical because it is nearly upright. Select the V relation and press Delete to undo that.'); }
    const rule = m.items.find(item => (item.t === 'horizontal' || item.t === 'vertical') && item.refs?.length === 1 && item.refs[0] === name);
    if (direction) setInferred(`Made the line ${at.direction.kind} to ${at.direction.edge}. Select its relation and press Delete to undo that.`);      // said after the automatic level or upright rule's note, so this one is the one read
    if (!at.point && held(at)) setInferred(`The new point is at the middle of ${at.onEdges[0].slice(4)}, held there by a relation. Select it and press Delete to undo that.`);
    else if (!at.point && at.onEdges?.length) setInferred(`The new point is on ${at.onEdges.join(' and ')}${at.onEdges.length > 1 ? ' (their crossing)' : ''}, held there by a relation. Select it and press Delete to undo that.`);
    commit(m);
    if (rule) autoRule.current = [...autoRule.current, { t: rule.t, line: name, text: `${rule.t} ${name}` }];
    const closed = at.point && draft.first?.name === at.point.name;
    setDraft(tool === 'line' && !closed ? { start: { name: b }, first: draft.first?.name ? draft.first : { name: a } } : null);
    return;
  }
  if (tool === 'rect') {
    if (!draft) { setDraft({ corner: at.world, name: at.point?.name, ...(at.onEdges && !at.point ? { onEdges: at.onEdges } : {}) }); return; }
    // A second click that leaves no width or height (both clicks snapped onto one grid line) keeps the first corner and says so: before, the
    // rectangle was silently dropped (B30).
    if (variants.rect === 'centre') {
      const [cu, cv] = draft.corner, du = Math.abs(at.world[0] - cu), dv = Math.abs(at.world[1] - cv);
      if (du > 1e-9 && dv > 1e-9) { const [held, centreName] = holdCorner(current, draft.name, draft.corner, draft.onEdges); commit(addCentreRectangle(held, [cu, cv], [du, dv], centreName)); setDraft(null); }
      else setProblem(ZERO_SIZE.rect);
      return;
    }
    if (Math.abs(draft.corner[0] - at.world[0]) > 1e-9 && Math.abs(draft.corner[1] - at.world[1]) > 1e-9) {
      const [first, nameOne] = holdCorner(current, draft.name, draft.corner, draft.onEdges), [both, nameTwo] = holdCorner(first, at.point?.name, at.world, at.onEdges);      // a corner snapped onto an edge is held there
      commit(addRectangle(both, draft.corner, at.world, [nameOne, nameTwo])); setDraft(null);
    }
    else setProblem(ZERO_SIZE.rect);
    return;
  }
  if (tool === 'polygon') {      // centre, then a corner (size and turn); the number of sides is the tool option (hand build item 24)
    if (!draft) { setDraft({ center: startValue(at) }); return; }
    const [held, centreName] = resolveStart(current, draft.center);      // a centre snapped onto an edge is held there
    const next = addPolygon(held, draft.center.at, sizePoint(at.world, toWorld(at.x, at.y), draft.center.at), Number(variants.polygon || 6), centreName);
    if (next !== held) { commit(next); setDraft(null); } else setProblem(ZERO_SIZE.circle);
    return;
  }
  if (tool === 'slot') {         // the two end centres, then the width
    if (!draft) { setDraft({ first: startValue(at) }); return; }
    if (!draft.second) {
      if (Math.hypot(at.world[0] - draft.first.at[0], at.world[1] - draft.first.at[1]) > 1e-6) setDraft({ ...draft, second: startValue(at) }); else setProblem(ZERO_SIZE.circle);
      return;
    }
    const half = slotHalf(draft.first.at, draft.second.at, at.world);
    const [heldOne, nameOne] = resolveStart(current, draft.first), [heldBoth, nameTwo] = resolveStart(heldOne, draft.second);      // centres snapped onto edges are held there
    let next = addSlot(heldBoth, draft.first.at, draft.second.at, half, [nameOne, nameTwo]);
    if (next !== heldBoth && draft.lengthText) { const arcs = edgesOf(next).filter(row => row.t === 'arc').slice(-2); if (arcs.length === 2) next = addDimension(next, { kind: 'distance', a: arcs[0].c, b: arcs[1].c }, draft.lengthText); }      // a length typed for the centres drives them
    if (next !== heldBoth && getValues()['sketch.autoConstrain'] !== false && !at.noAuto) {      // drawn nearly level or upright: held so, as the Line tool does (sketch pass 6)
      const [du, dv] = [Math.abs(draft.second.at[0] - draft.first.at[0]), Math.abs(draft.second.at[1] - draft.first.at[1])];
      const side = edgesOf(next).filter(row => row.t === 'line').slice(-2)[0], kind = dv <= du * 0.05 ? 'horizontal' : du <= dv * 0.05 ? 'vertical' : null;
      if (side && kind) { next = addRule(next, kind, [side.name]); setInferred(`Made the slot ${kind} because it is nearly ${kind === 'horizontal' ? 'level' : 'upright'}. Select its ${kind === 'horizontal' ? 'H' : 'V'} relation and press Delete to undo that.`); }
    }
    if (next !== heldBoth) { commit(next); setDraft(null); } else setProblem(ZERO_SIZE.circle);
    return;
  }
  if (tool === 'ellipse') {      // centre, end of the long axis (length and turn), then the width across it
    if (!draft) { setDraft({ center: startValue(at) }); return; }
    if (!draft.major) {
      if (Math.hypot(at.world[0] - draft.center.at[0], at.world[1] - draft.center.at[1]) > 1e-6) setDraft({ ...draft, major: at.world }); else setProblem(ZERO_SIZE.circle);
      return;
    }
    const shape = ellipseFrom(draft.center.at, draft.major, at.world);
    if (!shape) { setProblem('Click away from the long axis to give the ellipse its width.'); return; }
    const [m, c] = resolveStart(current, draft.center);
    commit(addEdge(m, 'ellipse', { c, ...shape })[0]); setDraft(null);
    return;
  }
  if (tool === 'circle' && variants.circle === 'three') {
    const taken = [...(draft?.through || []), at.world];
    if (taken.length < 3) { setDraft({ through: taken }); return; }
    const shape = arcThrough(taken[0], taken[1], taken[2]);
    if (shape) { const [m, c] = addPoint(current, shape.center[0], shape.center[1]); commit(addEdge(m, 'circle', { c, r: Math.hypot(taken[0][0] - shape.center[0], taken[0][1] - shape.center[1]) })[0]); }
    else setProblem('Three points on one straight line do not make a circle.');
    setDraft(null); return;
  }
  if (tool === 'circle') {
    if (!draft) { setDraft({ center: startValue(at) }); return; }
    const rim = sizePoint(at.world, toWorld(at.x, at.y), draft.center.at), radius = Math.hypot(rim[0] - draft.center.at[0], rim[1] - draft.center.at[1]);
    if (radius > 1e-6) { const [m, c] = resolveStart(current, draft.center); commit(addEdge(m, 'circle', { c, r: radius })[0]); setDraft(null); }
    else setProblem(ZERO_SIZE.circle);     // the radius click snapped onto the centre: keep the centre (B30)
    return;
  }
  if (tool === 'arc' && variants.arc === 'centre') {
    // The start and the end join the points they land on (hand build item 38: the arc made its own two ends on top of the line ends and
    // the outline stayed open). A free end click is put on the circle through the start; an end on a point is that point, and the
    // solver evens out the two radii.
    if (!draft) { setDraft({ centre: startValue(at) }); return; }
    if (!draft.start) { setDraft({ ...draft, start: startValue(at) }); return; }
    const [cu, cv] = draft.centre.at, [su, sv] = draft.start.at, radius = Math.hypot(su - cu, sv - cv), reach = Math.hypot(at.world[0] - cu, at.world[1] - cv);
    const along = ((su - cu) * (at.world[0] - cu) + (sv - cv) * (at.world[1] - cv)) / (radius * reach), across = ((su - cu) * (at.world[1] - cv) - (sv - cv) * (at.world[0] - cu)) / (radius * reach);
    const sameSpot = at.point && at.point.name === draft.start.name;
    if (radius > 1e-6 && reach > 1e-6 && !sameSpot && (along < 0.9999 || Math.abs(across) > 1e-4) && !(at.point && at.point.name === draft.centre.name)) {     // a free centre has no name: undefined === undefined refused every end on empty paper (item 43)
      let [m, c] = resolveStart(current, draft.centre), a, b;
      [m, a] = resolveStart(m, draft.start);
      if (at.point) b = at.point.name;
      else [m, b] = addPoint(m, cu + (at.world[0] - cu) * radius / reach, cv + (at.world[1] - cv) * radius / reach);
      const [withArc, arcName] = addEdge(m, 'arc', { c, a, b, cw: false });
      commit(draft.radiusText ? addDimension(withArc, { kind: 'radius', edge: arcName }, draft.radiusText) : withArc);      // a radius typed first drives it
      setDraft(null);
    } else setProblem('The end must be in a different direction from the start, and not on the centre. Click somewhere else; Esc starts again.');
    return;
  }
  if (tool === 'arc') {
    if (!draft) { setDraft({ a: startValue(at) }); return; }
    if (!draft.b) { setDraft({ ...draft, b: startValue(at) }); return; }
    const shape = arcThrough(draft.a.at, draft.b.at, at.world);
    if (shape) {
      let [m, a] = resolveStart(current, draft.a), b, c;
      [m, b] = resolveStart(m, draft.b);
      [m, c] = addPoint(m, shape.center[0], shape.center[1]);
      const [withArc] = addEdge(m, 'arc', { c, a, b, cw: shape.cw });
      commit(draft.chordText ? addDimension(withArc, { kind: 'distance', a, b }, draft.chordText) : withArc);      // a chord typed first drives the two ends
      setDraft(null); return;
    }
    setProblem(ARC_IN_LINE); return;      // the three clicks are in a line: keep the two ends and say so, rather than drop the arc
  }
  if (tool === 'spline') {
    const points = draft?.points || [];
    // Clicking the first point closes the spline. A first point that was a free click is no point yet (it has no name), so the click is matched
    // to it by place, within the snap distance (sketch pass 9: the loop looked closed but its first and last points were two, a loose end)
    const first = points[0], firstAt = first && (first.name ? (p => p ? [p.u, p.v] : null)(pointAt(live.current.model, first.name)) : first.at);
    const onFirst = Boolean(firstAt) && (at.point && first.name === at.point.name || Math.hypot(...toScreen(firstAt).map((value, i) => value - [at.x, at.y][i])) <= SNAP_PX);
    if (points.length >= 2 && onFirst) { finishSpline(true, { points }); return; }
    setDraft({ points: [...points, startValue(at)] });
    return;
  }
  if (tool === 'offset-pick') { offsetPick(at); return; }
  if (tool === 'select') {
    const key = pickKey(at);
    setSelection(previous => toggleSelection(previous, key, live.current.shift));
  }
}
