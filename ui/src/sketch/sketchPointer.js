// The sketch's pointer: press, move, release and right-click on the drawing (grab, drag, pan, box select, rubber band of the shape being
// drawn), and the right-click menu's actions. Moved out of SketchEditor.jsx unchanged (audit SK-046, 2026-12-09).
import { TOOL_TITLES } from './sketchToolPanel.js';
import { contextItems, dimensionStart } from './sketchMenus.js';
import { patternOf } from './sketchPatternItem.js';
import { shapeEdit } from './sketchShapeEdit.js';
import { markMenuItems } from './sketchDimKinds.js';
import { dragZoomView, sketchMouseAction } from './sketchInput.js';
import { isMarquee, marqueeHits, selectionAfterBox, boxModes } from './sketchSelect.js';
import { QUICK_SNAPS } from './sketchSnaps.js';
import { getValues } from '../settings.js';
import { ORIGIN, ANGLE_DIMS, angleEditText, drivingAngle, addDriven, addDimension, edgesOf, dragExtend, mergePoints, offsetRef, chamferRef, movePoint, pointAt, removeSelected, trimPathHits, isConstruction } from './sketchModel.js';
import { setConstruction, setFixed } from './sketchModel.js';
import { copyHeld } from './blockText.js';
import { trimPathWith, trimNote, restoreDims, startsBox, pickedReference } from './sketchGaps.js';
import { LEFT_DRAWING } from './sketchHints.js';
import { dimFields, dragPlaced, hiddenDims, lockPlacing, lockablePlacing, setDimFlag, showAllDims } from './sketchDimBox.js';
import { removeRule, rulesOf, atOfAnchor } from './sketchModel.js';
import { shiftPans, fitView, PICKING_TOOLS } from './sketchInput.js';
import { reveal } from '../reveal.js';

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runOnDown(ctx, raw) {
  const { viewed, typedIntoNothing, live, host, panMoved, setMenu, setHover, pan, v, zoomDrag, tool, curveOverPoint, locate, prompt, nearestEdge, selectedEdges, setProblem, setPrompt, setInferred, promptBox, submitPrompt, palette, overGeo, drag, zoomArea, marquee, variants, trimPath, pickKey, canGrab, draft, grabTarget, pending, rapid, click } = ctx;
  const event = viewed(raw);
  // Only a press on the drawing itself is a canvas press. Overlays (Cancel/Finish, the Discard box, tool options, the dimension box,
  // messages, an undocked properties panel) are HTML next to the <svg>: capturing the pointer for them stole their clicks and
  // passed the press to the active tool, so Finish and Discard never worked.
  if (!event.target.closest('svg.sk-canvas')) return;      // not just any svg: the buttons' icons are svgs too
  typedIntoNothing.current = 0;                              // a click on the drawing ends the hold on a value typed into nothing (B34)
  live.current.shift = event.shiftKey || event.ctrlKey || event.metaKey;     // Shift, Ctrl or Cmd adds to the selection
  try { host.current.setPointerCapture?.(event.pointerId); } catch { /* a synthetic pointer has nothing to capture */ }
  panMoved.current = false; setMenu(null);
  setHover(null);
  // The view buttons follow Preferences > Navigation (a preset of another CAD program, and the gesture table): middle and right drags, and Alt + left where the mapping says so.
  // The sketch is flat, so orbiting pans it; a zoom gesture zooms about where the drag began; a button with no job does nothing (the right one opens the menu).
  const nav = live.current.space ? 'pan' : sketchMouseAction(event, getValues()['nav.mapping'], getValues()['nav.gestures']);
  if (nav === 'pan') { pan.current = { x: event.clientX, y: event.clientY, ox: v.ox, oy: v.oy }; return; }
  if (nav === 'zoom') { const box = host.current.getBoundingClientRect(); zoomDrag.current = { x: event.clientX - box.left, y: event.clientY - box.top, scale: v.scale, ox: v.ox, oy: v.oy }; panMoved.current = false; return; }
  if (nav === 'none') return;
  const at = PICKING_TOOLS.includes(tool) ? curveOverPoint(locate(event), live.current.model, live.current.draft?.a) : locate(event);
  if (event.button === 0 && prompt?.pattern && prompt.pick) {      // the pattern box asked for a pick: a point or line to copy up to (a dimension is picked on its value)
    if (prompt.pick === 'ref') {
      const edge = at.point ? null : nearestEdge(at.x, at.y), ref = at.point?.name || (edge && ['line', 'axis'].includes(edge.t) ? edge.name : null);
      const done = ref ? pickedReference(live.current.model, selectedEdges(), prompt.text, ref) : { text: prompt.text, problem: 'Click a point, or a line, to copy up to. Esc goes back.' };
      if (ref && selectedEdges().includes(ref)) { setProblem('That line is being copied: click another point or line.'); return; }
      setProblem(done.problem); setPrompt(row => ({ ...row, text: done.text, pick: done.problem && !ref ? 'ref' : null })); setInferred(ref ? `Copies run up to ${ref}.` : '');
    } else setProblem('Click the value of a named dimension (like w = 20 mm). Esc goes back.');
    setTimeout(() => promptBox.current?.focus(), 0);
    return;
  }
  // Audit SK-005 (2026-12-08): a click on the drawing while a value box is open accepts it, as SolidWorks' Modify box does (it did nothing:
  // only Enter accepted). The click does nothing else; a value that cannot be used leaves the box open with the problem said.
  if (event.button === 0 && prompt && !prompt.pick) { submitPrompt(); return; }
  // Select reserves Shift for additive selection. Drawing tools keep their Shift-pan gesture.
  const lengthSnap = (tool === 'line' || tool === 'axis') && Boolean(live.current.draft?.start);   // Shift while a line is drawn snaps its length: the click must place the point
  if (event.shiftKey && event.button === 0 && !lengthSnap && shiftPans(tool, Boolean(at.point || nearestEdge(at.x, at.y)))) { pan.current = { x: event.clientX, y: event.clientY, ox: v.ox, oy: v.oy }; return; }
  if (tool === 'select' && palette.selPoints !== false && at.point && at.point.name !== ORIGIN && !overGeo) {
    drag.current = { name: at.point.name, moved: false, before: live.current.model, at, x: event.clientX, y: event.clientY };     // let go without moving: a click, which selects it
    return;
  }
  if (zoomArea.current && event.button === 0) { marquee.current = { x0: at.x, y0: at.y, x1: at.x, y1: at.y, additive: false, at, zoom: true }; return; }      // Shift+Z, then drag a box: the view fills with it
  if (tool === 'trim' && event.button === 0 && !['corner', 'inside', 'outside'].includes(variants.trim)) { trimPath.current = { at, mode: variants.trim, edge: nearestEdge(at.x, at.y)?.name || null, path: [at.world], x: event.clientX, y: event.clientY, sx: event.clientX, sy: event.clientY }; return; }   // a click, or a drag along a path (P15)
  if (event.button === 0 && startsBox({ tool, overGeometry: overGeo, onPick: Boolean(pickKey(at)) })) {      // empty paper under Select: a drag draws a box, a plain click clears (onUp)
    marquee.current = { x0: at.x, y0: at.y, x1: at.x, y1: at.y, ...boxModes(event), at };
    return;
  }
  if (canGrab && !draft) {      // a press on a point or line that is already drawn: a drag moves it, a plain click does what the tool always did
    const target = grabTarget(at);
    if (target) { pending.current = { at, target, x: event.clientX, y: event.clientY }; return; }
  }
  // Rapid sketch (S3): a press that starts a line or a rectangle and a drag before the button is let go draws the whole shape in one move (a plain click still starts it, and the next click ends it)
  rapid.current = (tool === 'line' || tool === 'rect') && !draft && event.button === 0 ? { x: event.clientX, y: event.clientY, tool } : null;
  click(at);
}

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runOnMove(ctx, raw) {
  const { viewed, host, noteHigh, setNoteHigh, inferred, setInferred, labelDrag, v, setModel, shownLength, setSpacing, zoomDrag, panMoved, setView, pan, locate, setCursor, lastPointer, tool, live, toScreen, awayFrom, awayFromStart, toggleTangentArc, marquee, setBox, trimPath, setTrimShow, pending, typedHolds, drag, overrideStart, solve, panel, canGrab, draft, grabTarget, grabStore, pickKey, setHover } = ctx;
  const event = viewed(raw);
  if (host.current) {      // the note keeps clear of where the pointer works; the 'left the drawing' note goes once the pointer is back on it
    const box = host.current.getBoundingClientRect(), low = event.clientY - box.top > box.height - 110;
    if (low !== noteHigh) setNoteHigh(low);
    if (inferred === LEFT_DRAWING) setInferred('');
  }
  if (labelDrag.current?.place) {
    const row = labelDrag.current, at = [row.at0[0] + (event.clientX - row.x) / v.scale, row.at0[1] - (event.clientY - row.y) / v.scale];
    if (!row.moved && Math.hypot(event.clientX - row.x, event.clientY - row.y) < 3) return;      // a click on the value is a pick, not a move
    row.moved = true; const turn = event.shiftKey; setModel(old => dragPlaced(old, row.index, at, shownLength, turn)); return;      // DM-087: the text goes anywhere and the kind stays; with Shift it takes the kind its place says (SK-027)
  }
  if (labelDrag.current) { const row = labelDrag.current; setSpacing(old => ({ ...old, [row.value]: Math.max(8, row.gap + row.project(event.clientX - row.x, event.clientY - row.y)) })); return; }
  if (zoomDrag.current && event.buttons) {
    const box = host.current.getBoundingClientRect(), row = zoomDrag.current;
    if (Math.hypot(event.clientX - box.left - row.x, event.clientY - box.top - row.y) > 4) panMoved.current = true;
    setView(dragZoomView(row, event.clientY - box.top, Number(getValues()['nav.wheelSpeed']) || 1) );
    return;
  }
  if (pan.current) { const row = pan.current; if (Math.hypot(event.clientX - row.x, event.clientY - row.y) > 4) panMoved.current = true; setView(old => ({ ...old, ox: row.ox + event.clientX - row.x, oy: row.oy + event.clientY - row.y })); return; }
  const at = locate(event);
  setCursor(at);
  lastPointer.current = { clientX: event.clientX, clientY: event.clientY, altKey: event.altKey, shiftKey: event.shiftKey, ctrlKey: event.ctrlKey, metaKey: event.metaKey, isPrimary: event.isPrimary };
  if (tool === 'line' && live.current.draft?.start?.name && !event.buttons) {      // moving away from the last point and back onto it switches line and tangent arc
    const here = pointAt(live.current.model, live.current.draft.start.name), [sx, sy] = here ? toScreen([here.u, here.v]) : [NaN, NaN], gap = Math.hypot(sx - at.x, sy - at.y);
    // a new start point (each click of a chain) has not been moved away from yet: without this the first small move after a click switched to an arc
    if (awayFrom.current !== live.current.draft.start.name) { awayFrom.current = live.current.draft.start.name; awayFromStart.current = false; }
    if (gap > 45) awayFromStart.current = true; else if (gap < 9 && awayFromStart.current) toggleTangentArc();
  }
  if (marquee.current && (event.buttons & 1)) {      // the box follows the pointer; left of where it began it is a crossing, right a window
    marquee.current.x1 = at.x; marquee.current.y1 = at.y;
    setBox(isMarquee(marquee.current) ? { ...marquee.current } : null);
    return;
  }
  if (trimPath.current && (event.buttons & 1)) {      // Trim along a path: every piece the path crosses is marked (the dry run), and cut on letting go
    const row = trimPath.current;
    if (Math.hypot(event.clientX - row.sx, event.clientY - row.sy) > 3) { row.path.push(at.world); row.sx = event.clientX; row.sy = event.clientY; }
    if (row.mode !== 'power') return;      // Trim to closest keeps only the press and the drop: a click trims, a drag from an end extends
    if (Math.hypot(event.clientX - row.x, event.clientY - row.y) > 4) setTrimShow({ path: [...row.path], hits: trimPathHits(live.current.model, row.path, live.current.solved?.samples || {}) });
    return;
  }
  if (pending.current && (event.buttons & 1) && Math.hypot(event.clientX - pending.current.x, event.clientY - pending.current.y) > 4) {   // the press became a drag
    const { at: first, target } = pending.current, now = live.current.model;
    pending.current = null;
    for (const name of target.points) delete typedHolds.current[name];     // moved by hand: no longer held where it was typed
    drag.current = { points: target.points, edge: target.edge, start: first.world, before: now, moved: false,
      orig: Object.fromEntries(target.points.map(name => { const p = pointAt(now, name); return [name, [p.u, p.v]]; })) };
  }
  if (drag.current?.points && (event.buttons & 1)) {         // a whole line, arc, circle or spline, or a point under a drawing tool: every point moves by the same step
    drag.current.moved = true; overrideStart();
    const step =[at.world[0] - drag.current.start[0], at.world[1] - drag.current.start[1]];
    const targets = Object.fromEntries(Object.entries(drag.current.orig).map(([name, [pu, pv]]) => [name, [pu + step[0], pv + step[1]]]));
    const moved = Object.entries(targets).reduce((model, [name, [u, w]]) => movePoint(model, name, u, w), live.current.model);
    setModel(present => Object.entries(targets).reduce((model, [name, [u, w]]) => movePoint(model, name, u, w), present));
    drag.current.last = [moved, targets]; solve(moved, targets, panel !== 'inspect');
    return;
  }
  if (drag.current && (event.buttons & 1)) {
    // a point under Select is dragged only once the pointer has really moved: a pointer move of a pixel or none during a click turned
    // the click into a drag, so the point was never selected and Inspect kept the line chosen before (hand build item 46)
    if (!drag.current.moved && drag.current.x !== undefined && Math.hypot(event.clientX - drag.current.x, event.clientY - drag.current.y) <= 3) return;
    drag.current.moved = true; overrideStart();
    const name = drag.current.name, [u, w] = at.world;
    delete typedHolds.current[name];
    setModel(present => movePoint(present, name, u, w));
    const moved = movePoint(live.current.model, name, u, w);
    drag.current.last = [moved, { [name]: [u, w] }]; solve(moved, { [name]: [u, w] }, panel !== 'inspect');
    return;
  }
  const over = Boolean(canGrab && !draft && !pending.current && grabTarget(at));
  grabStore.set(over);
  const under = !event.isPrimary || drag.current || pan.current ? null : pickKey(at);
  setHover(under);
}

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runOnUp(ctx, raw) {
  const { viewed, loupeControl, labelDrag, history, future, zoomDrag, rapid, tool, live, click, locate, setDraft, marquee, setBox, pan, zoomArea, setInferred, toWorld, goTo, size, palette, allPoints, edgeLine, toScreen, setSelection, selection, trimPath, setTrimShow, setProblem, commit, paletteNow, pending, drag, solve, setModel, host, nearestPoint, setKeep, shownLength } = ctx;
  const event = viewed(raw);
  if (loupeControl.current?.pressed) setTimeout(() => loupeControl.current?.release?.(), 0);      // the press that began in the magnifier is over
  if (labelDrag.current?.place && labelDrag.current.moved) { history.current.push(labelDrag.current.before); future.current = []; }      // one Ctrl+Z puts the value back
  labelDrag.current = null; zoomDrag.current = null;
  if (rapid.current) {
    const press = rapid.current; rapid.current = null;
    if (event && press.tool === tool && live.current.draft && Math.hypot(event.clientX - press.x, event.clientY - press.y) >= 12) {
      click(locate(event));
      if (tool === 'line') setDraft(null);       // one line per drag; a rectangle ends itself
      return;
    }
  }
  if (marquee.current) {
    const row = marquee.current; marquee.current = null; setBox(null); pan.current = null;
    if (row.zoom) {
      zoomArea.current = false; setInferred('');
      if (isMarquee(row)) { const a = toWorld(row.x0, row.y0), b = toWorld(row.x1, row.y1); goTo(fitView([a, b], size, 12, false)); }
      return;
    }
    if (!isMarquee(row)) { click(row.at); return; }      // it never moved: a click on empty paper, as before
    const hits = marqueeHits(row, { points: palette.selPoints === false ? [] : allPoints, edges: palette.selCurves === false ? [] : edgesOf(live.current.model), lineOf: edgeLine, toScreen });
    setSelection(selectionAfterBox(selection, hits, row.additive, row.invert));
    setInferred(`${hits.points.length + hits.edges.length ? `Selected ${hits.edges.length} line${hits.edges.length === 1 ? '' : 's'} and ${hits.points.length} point${hits.points.length === 1 ? '' : 's'}` : 'Nothing in the box'} (${hits.mode === 'window' ? 'window: only what is wholly inside' : 'crossing: everything the box touches'}).`);
    return;
  }
  if (trimPath.current) {
    const row = trimPath.current; trimPath.current = null; setTrimShow(null); pan.current = null;
    if (!(event && Math.hypot(event.clientX - row.x, event.clientY - row.y) > 4 && row.path.length >= 2)) { click(row.at); return; }     // it never moved: a click trims one piece
    if (row.mode !== 'power') {      // Trim to closest, dragged: the end nearest the press is extended to the next shape
      const before = live.current.model, next = row.edge ? dragExtend(before, row.edge, row.path[0], row.path[row.path.length - 1], live.current.solved?.samples) : before;
      if (next === before) setProblem('Drag from near an end of a line or arc, outward, to extend it to the next shape. Click to trim.'); else { setProblem(''); commit(next); setInferred('Extended to the next shape. Undo (Ctrl+Z) takes it back.'); }
      return;
    }
    const before = live.current.model, cut = trimPathHits(before, row.path, live.current.solved?.samples || {}).length;
    const next = trimPathWith(before, row.path, live.current.solved?.samples || {}, { keepConstruction: !!paletteNow.current.trimKeep, ignoreConstruction: !!paletteNow.current.trimIgnore });
    if (next === before) setProblem('The path crosses nothing to trim.'); else { setProblem(''); commit(next); setInferred(`Trimmed the ${cut} piece${cut === 1 ? '' : 's'} the path crossed. Undo (Ctrl+Z) brings them back. ${trimNote(before, next, live.current.solved?.samples)}`.trim()); }
    return;
  }
  if (pending.current) { const { at } = pending.current; pending.current = null; click(at); }    // it never moved: it was a click
  if (drag.current && !drag.current.moved && drag.current.at) { const { at } = drag.current; drag.current = null; click(at); return; }   // a point pressed and let go under Select
  if (drag.current?.moved) {
    history.current.push(drag.current.before); future.current = [];
    if (drag.current.last && !drag.current.held?.length) solve(...drag.current.last);      // SK-052: the full answer for where the drag ended (its steps were quick)
    if (drag.current.held?.length) {      // Override dimensions on drag: the set-aside dimensions drive again, with the value the drag made
      const out = restoreDims(live.current.model, drag.current.held); drag.current.held = null;
      live.current.model = out.model; setModel(out.model); solve(out.model);
      setInferred(out.changed.length ? `Override on drag: ${out.changed.map(row => `${row.from} ${row.unit === 'deg' ? 'deg' : 'mm'} became ${row.to} ${row.unit === 'deg' ? 'deg' : 'mm'}`).join(', ')}. Ctrl+Z puts it back.` : 'Override on drag: the dimensions still hold.');
    }
    // A single point let go on another point (or the origin) joins it, as the Coincident tool does; not a neighbour on the same line,
    // which would collapse that line.
    const single = drag.current.name || (drag.current.points?.length === 1 && !drag.current.edge ? drag.current.points[0] : null);
    const box = host.current.getBoundingClientRect(), onto = single && event && nearestPoint(event.clientX - box.left, event.clientY - box.top, single);
    const sharesEdge = onto && edgesOf(live.current.model).some(edge => { const ends = edge.t === 'spline' ? edge.points : (edge.t === 'circle' || edge.t === 'ellipse') ? [edge.c] : edge.t === 'arc' ? [edge.c, edge.a, edge.b] : [edge.a, edge.b]; return ends.includes(single) && ends.includes(onto.name); });
    if (onto && !sharesEdge) {
      const merged = mergePoints(live.current.model, onto.name, single);
      setModel(merged); solve(merged); setInferred(`Joined the point to ${onto.name === ORIGIN ? 'the origin' : onto.name}. Undo (Ctrl+Z) separates them.`);
      drag.current = null; pan.current = null; return;
    }
    const now = live.current.model, line = edgesOf(now).find(row => row.t === 'line' && (row.a === drag.current.name || row.b === drag.current.name));
    const dimmed = line && now.items.some(item => item.t === 'dim' && item.kind !== 'radius' && item.kind !== 'angle' && [item.a, item.b].sort().join() === [line.a, line.b].sort().join());
    const p = line && pointAt(now, line.a), q = line && pointAt(now, line.b);
    if (line && !dimmed && p && q && !drag.current.points && getValues()['sketch.keepLength'] !== false) setKeep({ a: line.a, b: line.b, text: shownLength(Math.hypot(q.u - p.u, q.v - p.v)) });
  }
  drag.current = null; pan.current = null;
}

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runOnContext(ctx, event) {
  const { panMoved, tool, draft, locate, setDraft, live, setSelection, setMenu, nearestEdge, selection, snapsOff, history, future, snapGrid, recentTools } = ctx;
  event.preventDefault();
  if (!event.target.closest('svg.sk-canvas')) return;
  if (panMoved.current) { panMoved.current = false; return; }
  if (tool === 'dimension' && lockablePlacing(draft?.placing)) { const world = locate(event).world; setDraft(old => old?.placing ? { ...old, placing: lockPlacing(live.current.model, old.placing, world) } : old); return; }      // audit SK-056: hold the kind
  const markEl = event.target.closest?.('[data-mark]');      // a dimension value or a relation mark: its own menu
  if (markEl && !locate(event).point) {
    const index = Number(markEl.getAttribute('data-mark')), items = markMenuItems(live.current.model, index);
    if (items.length) { setSelection(new Set([`r:${index}`])); setMenu({ x: Math.min(event.clientX, window.innerWidth - 240), y: Math.min(event.clientY, window.innerHeight - 40), items }); return; }
  }
  const now = live.current.model, at = locate(event), words = ctx.wordsAt?.(at), edge = words ? { name: words, t: 'text' } : at.point ? null : nearestEdge(at.x, at.y);
  const key = at.point ? `p:${at.point.name}` : edge ? `e:${edge.name}` : null;
  let keys = selection;
  if (key && !selection.has(key)) { keys = new Set([key]); setSelection(keys); }
  const points = [...keys].filter(item => item.startsWith('p:')).map(item => item.slice(2)), edges = [...keys].filter(item => item.startsWith('e:')).map(item => edgesOf(now).find(row => row.name === item.slice(2))).filter(Boolean);
  const target = at.point ? { kind: 'point', name: at.point.name } : edge ? { kind: 'edge', name: edge.name, t: edge.t } : null;
  const place = { x: Math.min(event.clientX, window.innerWidth - 240), y: Math.min(event.clientY, window.innerHeight - 40) };
  const quick = { id: 'quick-snaps', label: 'Quick snaps', icon: 'Crosshair', children: [
    ...QUICK_SNAPS.map(([id, label]) => ({ id: `qs:${id}`, label: `${label}: ${snapsOff.current.has(id) ? 'off' : 'on'}`, run: { type: 'action', name: 'quicksnap', arg: id } })),
    { rule: true },
    ...QUICK_SNAPS.map(([id, label]) => ({ id: `qso:${id}`, label: `Only ${label.charAt(0).toLowerCase()}${label.slice(1)}`, run: { type: 'action', name: 'quicksnaponly', arg: id } })),     // SolidWorks' Quick Snap: that snap alone, the others hidden
    { id: 'qs-all', label: 'All snaps on', run: { type: 'action', name: 'quicksnapall' } }] };
  const menuItems = contextItems({ target, points, edges, tool, words: Boolean(words), block: ctx.blockMenu?.(now, target, edges), pattern: target?.kind === 'edge' ? patternOf(now, target.name) : null, edit: target?.kind === 'edge' ? shapeEdit(now, target.name) : null, origin: target?.name === ORIGIN,
    ...(row => ({ linked: Boolean(row?.linkedStatement), lost: Boolean(row?.lost) }))(target?.kind === 'edge' && now.items.find(item => item.name === target.name)),
    construction: target?.kind === 'edge' && isConstruction(now, target.name), fixed: target?.kind === 'point' && Boolean(copyHeld(now, target.name) ?? now.items.find(item => item.t === 'point' && item.name === target.name)?.fixed),
    rules: target ? rulesOf(now, target.kind === 'point' ? 'p' : 'e', target.name) : [], canUndo: history.current.length > 0, canRedo: future.current.length > 0, snap: snapGrid,
    dimension: Boolean(dimensionStart(now, points, edges)), recent: recentTools.current.map(name => ({ name, label: TOOL_TITLES[name] || name.replace(/^./, c => c.toUpperCase()) })) });      // audit SK-042
  const snapAt = menuItems.findIndex(item => item.id === 'snap');
  const hiddenCount = hiddenDims(now).length, showHidden = hiddenCount ? [{ id: 'show-hidden-dims', label: `Show hidden dimensions (${hiddenCount})`, run: { type: 'action', name: 'showHiddenDims' } }] : [];      // SK-060
  setMenu({ ...place, items: [...(snapAt < 0 ? [...menuItems, quick] : [...menuItems.slice(0, snapAt), quick, ...menuItems.slice(snapAt)]), ...showHidden] });
}

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runMenuItem(ctx, item) {
  const { menuNow, setMenu, live, commit, setSelection, setPalette, setInferred, dimensionGeometry, toWorld, setProblem, host, setPrompt, readings, applyRelation, chainOf, selectedEdges, selection, setTool, setDraft, slot, undo, redo, fit, setSnapGrid, snapGrid, snapsOff, saveSnaps, finish, requestCancel } = ctx;
  const menuAt = menuNow.current;
  setMenu(null);
  const run = item.run; if (!run) return;
  const now = live.current.model;
  if (run.name === 'markDelete') { commit(removeRule(now, run.arg)); setSelection(new Set()); return; }
  if (run.name === 'markHide') { setPalette({ [run.arg]: false }); setInferred(`${run.arg === 'dims' ? 'Dimension values' : 'Relations'} are hidden. Sketch > View (or the ribbon) shows them again.`); return; }
  if (run.name === 'markHideOne' || run.name === 'markFlip') {      // audit SK-060 / SK-058: this one dimension hidden, or its arrowheads flipped
    const row = now.items[run.arg], shape = row?.t === 'dim' && dimensionGeometry(row), flag = run.name === 'markHideOne' ? 'hidden' : 'flip';
    const next = setDimFlag(now, run.arg, flag, !row?.[flag], row?.at || (shape ? atOfAnchor(now, row, shape.anchor, toWorld) : null));
    if (next === now) { setProblem('That dimension has no place on the drawing yet. Drag its value once, then try again.'); return; }
    commit(next); if (flag === 'hidden') { setSelection(new Set()); setInferred('Hid that dimension. Right-click the drawing > Show hidden dimensions brings it back (Ctrl+Z too).'); }
    return;
  }
  if (run.name === 'markNote') { const box = host.current.getBoundingClientRect(); ctx.setNoteBox({ index: run.arg, x: (menuAt?.x ?? box.left + 40) - box.left, y: (menuAt?.y ?? box.top + 40) - box.top }); return; }
  if (run.name === 'showHiddenDims') { commit(showAllDims(now)); setInferred('Every dimension is shown again.'); return; }
  if (run.name === 'markEdit') {
    const row = now.items[run.arg], number = Number(String(row?.value).slice(1)), box = host.current.getBoundingClientRect();
    if (row?.t === 'dim' && ANGLE_DIMS.includes(row.kind)) { setPrompt({ angleEdit: run.arg, x: (menuAt?.x ?? box.left + 40) - box.left, y: (menuAt?.y ?? box.top + 40) - box.top, text: angleEditText(now, row) }); return; }
    if (row && Number.isFinite(number)) setPrompt({ index: number, x: (menuAt?.x ?? box.left + 40) - box.left, y: (menuAt?.y ?? box.top + 40) - box.top, kind: row.t === 'fillet' ? 'radius' : chamferRef(row) ? 'chamfer' : offsetRef(row) ? 'offset' : row.kind, text: now.dims[number] });
    return;
  }
  if (run.name === 'markDriven' || run.name === 'markDriving') {
    const row = now.items[run.arg];
    if (!row || row.t !== 'dim') return;
    const fields = dimFields(row);      // its arc conditions and drawing words too (batch 7)
    if (run.name === 'markDriven') { commit(addDriven(removeRule(now, run.arg), fields)); setInferred('Made it a reference dimension: it shows the measurement and holds nothing.'); return; }
    const reading = readings.get(row), mm = Number.isFinite(reading) ? Number((reading * (ANGLE_DIMS.includes(row.kind) ? 1 : 1000)).toFixed(3)) : NaN;
    if (!Number.isFinite(mm)) { setProblem('This reference dimension has no measurement yet. Wait for the sketch to solve.'); return; }
    if (ANGLE_DIMS.includes(row.kind)) { commit(drivingAngle(now, run.arg, mm)); setInferred('Made it a driving angle: it holds the angle it measured.'); return; }
    commit(addDimension(removeRule(now, run.arg), fields, `${mm} mm`)); setInferred('Made it a driving dimension: it holds the value it measured.');
    return;
  }
  if (run.type === 'relation') { applyRelation(run.name); return; }
  if (run.name === 'selectChain') { const chain = chainOf(edgesOf(now), run.arg, now.made?.parts); setSelection(new Set([...chain.edges.map(name => `e:${name}`), ...chain.points.map(name => `p:${name}`)])); setInferred(`Selected the chain: ${chain.edges.length} shape${chain.edges.length === 1 ? '' : 's'} joined end to end.`); }
  else if (run.name === 'construction') { const names = new Set([run.arg, ...selectedEdges()]), on = !isConstruction(now, run.arg); commit([...names].reduce((current, name) => setConstruction(current, name, on), now)); }
  else if (run.name === 'editPattern') { const box = host.current?.getBoundingClientRect(); ctx.editPattern(run.arg, box && menuAt ? { x: menuAt.x - box.left, y: menuAt.y - box.top } : undefined); }
  else if (run.name === 'editShape') { const box = host.current?.getBoundingClientRect(); ctx.editShape(run.arg, box && menuAt ? { x: menuAt.x - box.left, y: menuAt.y - box.top } : undefined); }
  else if (run.name === 'pickNewEdge') ctx.pickNewEdge(run.arg);
  else if (run.name === 'breakLink') ctx.breakLink(run.arg);
  else if (run.name === 'block') ctx.blocks.act(run.arg.name, run.arg.copy);      // SK-114
  else if (run.name === 'fix') commit(setFixed(now, run.arg, !(copyHeld(now, run.arg) ?? now.items.find(row => row.t === 'point' && row.name === run.arg)?.fixed)));
  else if (run.name === 'removeRule') commit(removeRule(now, run.arg));
  else if (run.name === 'delete') { if (selection.size) { commit(removeSelected(now, selection)); setSelection(new Set()); } }
  else if (run.name === 'selectTool') setTool('select');
  else if (run.name === 'tool') setTool(run.arg);      // audit SK-042: Recent commands
  else if (run.name === 'dimension') { const pts = [...selection].filter(key => key.startsWith('p:')).map(key => key.slice(2)), rows = selectedEdges().map(name => edgesOf(now).find(edge => edge.name === name)).filter(Boolean), start = dimensionStart(now, pts, rows); if (start) { setTool('dimension'); setSelection(new Set()); setDraft(start); setInferred('Click where the dimension goes. Esc cancels.'); } }
  else if (run.name === 'properties') { const panel = (slot || host.current)?.querySelector('.sk-props'); reveal(panel, { block: 'nearest' }); panel?.querySelector('input:not([type="checkbox"])')?.focus(); }
  else if (run.name === 'undo') undo();
  else if (run.name === 'redo') redo();
  else if (run.name === 'fit') fit();
  else if (run.name === 'snap') setSnapGrid(!snapGrid);
  else if (run.name === 'quicksnaponly' || run.name === 'quicksnapall') {
    const off = snapsOff.current; off.clear();
    if (run.name === 'quicksnaponly') QUICK_SNAPS.forEach(([id]) => { if (id !== run.arg) off.add(id); });
    saveSnaps(off);
    setInferred(run.name === 'quicksnapall' ? 'Every snap is on again.' : `Only the ${QUICK_SNAPS.find(row => row[0] === run.arg)?.[1]} snap is on. Right-click > Quick snaps > All snaps on brings the rest back.`);
  }
  else if (run.name === 'quicksnap') { const off = snapsOff.current; if (off.has(run.arg)) off.delete(run.arg); else off.add(run.arg); saveSnaps(off); setInferred(`${QUICK_SNAPS.find(row => row[0] === run.arg)?.[1]} snap ${off.has(run.arg) ? 'off' : 'on'} (also the snap strip in the view bar, and Preferences > Sketch snaps).`); }
  else if (run.name === 'finish') finish();
  else if (run.name === 'cancel') requestCancel();
}
