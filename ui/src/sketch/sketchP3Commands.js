// The sketch's P3 commands: the tools that take clicks, act on the selection, read the body under the sketch, open files, or switch the
// palette. Moved out of SketchEditor.jsx unchanged (audit SK-046, 2026-12-09).
import { VARIANTS } from './sketchToolPanel.js';
import { displayUnit } from '../format.js';
import { pointsOfEdges } from './sketchFullDefine.js';
import { pathSegments, silhouettePath, underlayPath } from './sketchUnderlay.js';
import { MOST_PROJECTED, ORIGIN, addConverted, cleanProjection, edgesOf, pointAt, removeSelected, isConstruction } from './sketchModel.js';
import { copyHeld } from './blockText.js';
import { curveFixed, linesToSpline, setConstruction, setCurveFixed, setFixed } from './sketchModel.js';
import { CLICK_TOOLS, addStatements, applySuggestions, chainFrom, chainOrder, clipboardOf, editCanvas, freshName, meshSpun, offsetDistance, offsetStatement, pasteClipboard, rememberClip, sharedClipboard, removeSplinePoint, setSplineHandle, splineOfPoint } from './sketchTools.js';
import { handleSize, setHandleSize } from './sketchHandles.js';
import { planeAxes } from './sketchUnderlay.js';
import { promptSpot } from './sketchInput.js';
import { linkable } from './sketchLinkTool.js';

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
// An equation curve as a statement (audit SK-023): x(t) and y(t), or with x left empty y from x. Lengths are in `unit`.
export function angleNumber(text) {
  const typed = String(text ?? '').replace(/\s/g, ''), turn = /^(-?)(\d*\.?\d*)\*?pi(?:\/(\d+\.?\d*))?$/i.exec(typed);
  return turn ? (turn[1] ? -1 : 1) * Number(turn[2] || 1) * Math.PI / Number(turn[3] || 1) : typed ? Number(typed) : NaN;
}
export function equationText(name, answers, unit = 'm') {
  const scale = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 }[unit] || 1, clean = text => String(text ?? '').replace(/"/g, '').trim(), metres = text => (scale === 1 ? clean(text) : `(${clean(text)})*${scale}`);
  const start = `equation ${name} ${angleNumber(answers.t0)} ${angleNumber(answers.t1)} ${Math.round(Number(answers.n)) || 48}`;
  return clean(answers.x) ? `${start} "${metres(answers.x)}" "${metres(answers.y)}"` : `${start} "${clean(answers.y)}" unit ${unit}`;
}
export function runP3Command(ctx, name, picked = null, model = null) {
  const { live, selectedEdges, selection, toScreen, size, covers, setProblem, palette, commit, setInferred, session, SELECTION_TOOLS, setTool, setPalette, setAsk, toolResult, setSelection, parameters, shownLength, previewOffset, shownRef, displayUnits, setPanel, clipboard, v, underlay, silhouette, setBodyReference, solidOutputs, setReferenceTool, meshes, setImportKind, fileKind, fileInput, setOrbit, fit, orbitNow, dynMirror, setDynMirror, setDynamicPick, dynSeen, runFullDefine, projectLinked = () => false, modelSource = '' } = ctx;
  const current = model || live.current.model, chosenEdges = picked || selectedEdges(), chosenPoints = [...selection].filter(key => key.startsWith('p:')).map(key => key.slice(2));
  // the box opens beside the shapes it works on, not over them (the Offset box covered half the outline it was offsetting, sketch pass 7)
  const centre = (() => {
    const spots = [];
    for (const row of edgesOf(current).filter(edge => chosenEdges.includes(edge.name))) {
      const c = row.c && pointAt(current, row.c), r = row.t === 'circle' ? row.r : row.t === 'arc' && c ? Math.hypot(pointAt(current, row.a).u - c.u, pointAt(current, row.a).v - c.v) : 0;
      if (c && r) spots.push(toScreen([c.u - r, c.v - r]), toScreen([c.u + r, c.v + r]));
      for (const end of [row.a, row.b]) { const p = end && pointAt(current, end); if (p) spots.push(toScreen([p.u, p.v])); }
    }
    if (!spots.length) {      // in the middle, or beside a panel that stands there (the Browser lay over the box in a small window, 2026-12-14)
      const x = Math.max(20, size.w / 2 - 130), over = (covers || []).filter(c => c.left < x + 250 && c.right > x && c.top < 460 && c.bottom > 120), right = Math.max(x, ...over.map(c => c.right + 10));
      return { x: right + 250 <= size.w ? right : x, y: 120 };
    }
    const avoid = { x0: Math.min(...spots.map(q => q[0])) - 8, y0: Math.min(...spots.map(q => q[1])) - 8, x1: Math.max(...spots.map(q => q[0])) + 8, y1: Math.max(...spots.map(q => q[1])) + 8 };
    const [x, y] = promptSpot([avoid.x1, avoid.y0], size.w ? size : null, avoid, { w: 250, h: 300 }, 10, covers);
    return { x, y };
  })();
  const bring = (segments, what, bodies = false) => {
    if (!segments.length) { setProblem(`There is nothing of the body ${what} on this sketch plane. Start the sketch on or through a solid.`); return; }
    const before = edgesOf(current).length, old = new Set(edgesOf(current).map(edge => edge.name));
    let next = addConverted(current, segments, true, bodies);
    const many = edgesOf(next).length - before;
    if (many > MOST_PROJECTED) { setProblem(`That would bring in ${many} edges, too many for a sketch to work with. Start the sketch on the face you need and use Face edges, or hide the parts you do not need.`); return; }
    if (palette.projectProfile) next = edgesOf(next).filter(edge => !old.has(edge.name)).reduce((m, edge) => setConstruction(m, edge.name, false), next);      // P15: as profile edges
    commit(next); setInferred(palette.projectProfile ? `Brought in ${edgesOf(next).length - before} edges ${what} as fixed profile edges (Project as: profile).`
      : `Brought in ${edgesOf(next).length - before} edges ${what} as fixed construction. Untick Construction on one to use it in the profile.`);
  };
  const perBody = segmentsOf => (meshes || []).map(mesh => cleanProjection(segmentsOf(mesh))).filter(list => list.length);
  const axes = () => { const n = session.plane.normal, l = Math.hypot(...n) || 1; return { origin: session.plane.origin || [0, 0, 0], ...planeAxes(session.plane), n: n.map(c => c / l) }; };
  if (SELECTION_TOOLS.includes(name)) {
    if (!chosenEdges.length && !chosenPoints.length) { setProblem('Select the shapes first: choose Select, click a line or Shift-click several.'); return true; }
    setProblem(''); setTool(name); return true;
  }
  if (CLICK_TOOLS[name] || VARIANTS[name]) { setProblem(''); setTool(name); return true; }
  if (name === 'fix') {
    const points = chosenPoints.filter(p => p !== ORIGIN && (copyHeld(current, p) !== null || !pointAt(current, p)?.derived));
    if (!points.length && !chosenEdges.length) { setProblem('Select a point or curve to fix or free.'); return true; }
    const fixNow = points.some(p => !(copyHeld(current, p) ?? pointAt(current, p)?.fixed)) || chosenEdges.some(edge => !(copyHeld(current, edge) ?? curveFixed(current, edge)));
    const next = points.reduce((m, p) => setFixed(m, p, fixNow), current);
    commit(chosenEdges.reduce((m, edge) => (copyHeld(m, edge) === null ? setCurveFixed(m, edge, fixNow) : setFixed(m, edge, fixNow)), next));
    setInferred(fixNow ? 'Fixed the selection in place.' : 'Released the selection.');
    return true;
  }
  if (name === 'construction-toggle') {
    if (!chosenEdges.length) { setProblem('Select the lines or curves to switch between profile and construction first.'); return true; }
    const on = chosenEdges.some(edge => !isConstruction(current, edge));
    commit(chosenEdges.reduce((m, edge) => setConstruction(m, edge, on), current)); return true;
  }
  if (name === 'auto') {
    const offered = live.current.solved?.suggest || [];
    if (!offered.length) { setInferred('AutoConstrain found nothing to add: no line is nearly level or upright, no joint nearly smooth.'); return true; }
    commit(applySuggestions(current, offered)); setInferred(`AutoConstrain added ${offered.length}: ${offered.slice(0, 4).join('; ')}`); return true;
  }
  if (name === 'comb') { setPalette({ curvatureComb: !palette.curvatureComb }); setInferred(palette.curvatureComb ? 'Curvature comb off.' : 'Curvature comb on: the teeth stand out from each spline by how sharply it bends there.'); return true; }      // audit SK-069
  if (name === 'project-profile') { setPalette({ projectProfile: !palette.projectProfile }); setInferred(palette.projectProfile ? 'Project, Silhouette, Intersect and Include bring edges in as construction.' : 'Project, Silhouette, Intersect and Include bring edges in as profile edges.'); return true; }
  if (name === 'scale-first') { setPalette({ scaleFirst: !palette.scaleFirst }); setInferred(palette.scaleFirst ? 'The first dimension moves only what it measures.' : 'The first dimension scales the whole drawing so it holds at once (Scale on first dimension).'); return true; }
  if (name === 'auto-options') {
    const now = palette.autoOptions || {};
    setAsk({ ...centre, title: 'AutoConstrain', fields: [{ key: 'angle', label: 'Angle tolerance (deg)', value: String(now.angle ?? 1) }, { key: 'length', label: 'Length tolerance (mm)', value: String((now.length ?? 1e-7) * 1000) },
      { key: 'dims', label: 'Add dimensions too (yes / no)', value: now.dimensions ? 'yes' : 'no' }],
    finish: (m, a) => {
      const angle = Number(a.angle), length = Number(a.length) / 1000;
      if (!(angle > 0 && angle <= 45) || !(length > 0 && length <= 1)) return { error: 'The angle tolerance is more than 0 and at most 45 degrees; the length tolerance more than 0 mm.' };
      setPalette({ autoOptions: { angle, length, dimensions: /^y/i.test(String(a.dims || '')) } }); setInferred('AutoConstrain uses the new tolerances from the next solve.'); return m;
    } });
    return true;
  }
  if (name === 'spline-handle-pull') {      // audit SK-069 and DM-020: the angle and the length of the handles (a plain number is the pull)
    const points = picked || chosenPoints;
    if (!points.length) { setProblem('Select fit points of a spline that have tangent handles first.'); return true; }
    const had = points.map(point => handleSize(current, point)).find(Boolean);
    if (!had) { setProblem(`${points[0]} has no tangent handle: give it one with Spline handle first.`); return true; }
    const spot = pointAt(current, points[0]), [x, y] = spot ? toScreen([spot.u, spot.v]) : [];
    toolResult({ title: 'Handle size', ask: [...(points.length === 1 ? [{ key: 'angle', label: 'Angle', value: had.angle }] : []), { key: 'length', label: 'Length (12 mm), or pull (1 plain)', value: had.length }],
      finish: (m, answers) => points.reduce((row, point) => row.error ? row : setHandleSize(row, point, { angle: answers.angle ?? handleSize(row, point)?.angle, length: answers.length }, parameters), m) }, spot ? { x, y } : undefined);
    return true;
  }
  if (name === 'spline-handle-reset' || name === 'spline-point-remove') {
    if (!chosenPoints.length) { setProblem('Select fit points of a spline first.'); return true; }
    let m = current, error = null;
    for (const point of chosenPoints) {
      const spline = splineOfPoint(m, point);
      const next = !spline ? { error: `${point} is not a fit point of a spline.` } : name === 'spline-handle-reset' ? setSplineHandle(m, spline.name, point, null) : removeSplinePoint(m, spline.name, point);
      if (next.error) error = next.error; else m = next;
    }
    if (error) setProblem(error); else setProblem('');
    if (m !== current) { commit(m); setSelection(new Set()); }
    return true;
  }
  if (name === 'auto-finish') { setPalette({ autoFinish: !palette.autoFinish }); setInferred(palette.autoFinish ? 'Finish leaves the relations as drawn.' : 'Finish first adds the relations the drawing nearly keeps (AutoConstrain).'); return true; }
  if (name === 'offset') {
    if (!chosenEdges.length) { setProblem(''); setSelection(new Set()); setTool('offset-pick'); return true; }
    const edgesFor = answers => answers.chain ? chainFrom(live.current.model, chosenEdges) : chosenEdges;
    const optionsOf = answers => ({ both: !!answers.both, cap: answers.cap === 'none' ? null : answers.cap, baseConstruction: !!answers.base, copiesConstruction: !!answers.copies, free: !!answers.free });
    setAsk({ ...centre, fields: [{ key: 'd', label: 'Distance (negative: the other side)', value: shownLength(0.002) }, { key: 'both', label: 'Bi-directional (both sides)', type: 'check', value: false },
      { key: 'cap', label: 'Cap ends (open chains, both sides)', type: 'select', value: 'none', options: [['none', 'None'], ['line', 'Line'], ['arc', 'Arc']] }, { key: 'chain', label: 'Select chain', type: 'check', value: false },
      { key: 'base', label: 'Base geometry becomes construction', type: 'check', value: false }, { key: 'copies', label: 'Offset copies are construction', type: 'check', value: false },      // audit SK-071
      { key: 'free', label: 'Break the link (copies do not follow)', type: 'check', value: false }],
    preview: answers => previewOffset(live.current.model, edgesFor(answers), answers.d, optionsOf(answers)), finish: (m, answers) => {
      const distance = offsetDistance(answers.d, displayUnit(shownRef.current), parameters);
      return distance ? offsetStatement(m, edgesFor(answers), distance, { ...optionsOf(answers), parameters }) : { error: 'Type the distance, such as 2 mm, or an expression with your parameters, such as wall/2.' };      // a bare number in the document's unit (audit X-002)
    } });
    return true;
  }
  if (name === 'to-spline') {   // Lines to spline: the selected chain of lines and splines becomes one spline (sketchModel.linesToSpline)
    if (!chosenEdges.length) { setProblem('Select the connected lines and splines to join first (Shift adds more), then Lines to spline.'); return true; }
    toolResult({ ask: [{ key: 'tol', label: 'Drop points closer than (0 keeps every point)', value: '0.05 mm' }], finish: (m, answers) => {
      const match = /^\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|in)?\s*$/i.exec(answers.tol || '0');
      if (!match) return { error: 'Type a distance, such as 0.05 mm, or 0 to keep every point.' };
      const made = linesToSpline(m, chosenEdges, Number(match[1]) * ({ mm: 0.001, cm: 0.01, m: 1, in: 0.0254 }[(match[2] || 'mm').toLowerCase()]));
      if (made.error) return made;
      setInferred(`One spline through ${made.kept} points${made.dropped ? ` (${made.dropped} that did not shape it dropped)` : ''}.`); setSelection(new Set());
      return made.model;
    } }, centre);
    return true;
  }
  if (name === 'regular') {
    const lines = chosenEdges.filter(edge => edgesOf(current).find(row => row.name === edge)?.t === 'line');
    if (lines.length < 3) { setProblem('Select three or more lines that close a loop first.'); return true; }
    commit(addStatements(current, [`regular ${freshName(current, 'rg')} ${chainOrder(current, lines).join(' ')}`])); return true;
  }
  if (name === 'equation') {
    // x and y in the document's units (the statement itself works in metres, so the typed expression is scaled): a model in mm had to be
    // given 0.02*cos(t) for a 20 mm curve (sketch pass 10)
    const unit = displayUnits.units || 'm', scale = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 }[unit] || 1;
    setAsk({ ...centre, title: `Equation curve (${unit})`, fields: [{ key: 'x', label: 'x(t), or empty: y from x', value: `${Number((0.02 / scale).toPrecision(6))}*cos(t)` }, { key: 'y', label: 'y(t)', value: `${Number((0.01 / scale).toPrecision(6))}*sin(t)` },
      { key: 't0', label: 'Start', value: '0' }, { key: 't1', label: 'End', value: '2*pi' }, { key: 'n', label: 'Steps', value: '48' }],
    finish: (m, a) => (Number.isFinite(angleNumber(a.t0)) && Number.isFinite(angleNumber(a.t1)) ? addStatements(m, [equationText(freshName(m, 'eq'), a, unit)]) : { error: 'Start and End are numbers; pi works too (2*pi).' }) });
    return true;
  }
  if (name === 'constrainer' || name === 'inspect') { setPanel(old => old === name ? null : name); return true; }
  if (name === 'copy' || name === 'cut') {
    const clip = clipboardOf(current, selection);
    if (!clip) { setProblem('Select the lines or curves to copy first.'); return true; }
    clipboard.current = rememberClip(clip);      // P15: one clipboard for the session: it pastes into another sketch too
    if (name === 'cut') { commit(removeSelected(current, selection)); setSelection(new Set()); }
    setInferred(`${name === 'cut' ? 'Cut' : 'Copied'} ${clip.edges.length} shape${clip.edges.length === 1 ? '' : 's'}. Ctrl+V pastes a copy.`); return true;
  }
  if (name === 'paste') {
    const clip = clipboard.current || sharedClipboard();
    if (!clip) { setProblem('Copy or cut some shapes first.'); return true; }
    const step = 10 / (live.current.view?.scale ?? v.scale);   // the zoom now, not when this callback was made
    commit(pasteClipboard(current, clip, step, -step)); return true;
  }
  if (name === 'paste-at') {
    if (!(clipboard.current || sharedClipboard())) { setProblem('Copy or cut some shapes first (in this sketch or another).'); return true; }
    setProblem(''); setTool('paste-at'); return true;
  }
  if (name === 'keep-link' || name === 'link-snaps') {      // SK-074 / SK-082: both on until switched off
    const key = name === 'keep-link' ? 'keepLink' : 'linkSnaps', on = palette[key] === false;
    setPalette({ [key]: on });
    setInferred(name === 'keep-link' ? (on ? 'Project, Silhouette and Spun profile keep their edges linked to the part: they follow it when it changes.' : 'Project, Silhouette and Spun profile copy the edges: they stay where they are when the part changes.')
      : (on ? 'A point drawn on a corner or an edge of the part is held to it.' : 'A point drawn on the part takes the place only, and is not held to it.')); return true;
  }
  if (name === 'convert-edge') { setProblem(''); setTool('convert-edge'); return true; }
  if (name === 'project' && palette.keepLink !== false && projectLinked()) return true;
  if (name === 'project') { bring(perBody(mesh => pathSegments(underlayPath([mesh], session.plane).path, silhouettePath([mesh], session.plane))), 'seen through the plane (folds and outline)', true); return true; }
  if (name === 'silhouette' && palette.keepLink !== false && projectLinked('silhouette')) return true;      // SK-075
  if (name === 'silhouette') { bring(perBody(mesh => pathSegments(silhouettePath([mesh], session.plane))), 'outline', true); return true; }
  if (name === 'include' || name === 'intersect') { setBodyReference(solidOutputs[0] || ''); setReferenceTool(name); return true; }
  if (ctx.blocks?.command(name)) return true;      // Insert shape, Make block ... (SK-114, SketchBlocks.jsx)
  if (name === 'derived') { ctx.askDerived(); return true; }      // SK-115
  if (['pierce', 'curve', 'datum', 'spot'].includes(name)) { const found = linkable(modelSource, name, session.name); setBodyReference(found[0] || ''); setReferenceTool(name); return true; }      // SK-080 / SK-081
  if (name === 'spun') {
    const line = chosenEdges.map(edge => edgesOf(current).find(row => row.name === edge)).find(row => row && (row.t === 'line' || row.t === 'axis'));
    if (!line) { setProblem('Select the line to spin the body about (a centre line) first.'); return true; }
    if (palette.keepLink !== false && projectLinked('spun', line.name)) return true;      // SK-075
    const a = pointAt(current, line.a), b = pointAt(current, line.b);
    bring(meshSpun(meshes, axes(), [a.u, a.v], [b.u, b.v]), 'swept spinning about the line');
    return true;
  }
  if (name === 'insert-dxf' || name === 'insert-svg') { setImportKind(name); return true; }
  if (['insert-aerofoil', 'canvas'].includes(name)) {
    fileKind.current = name;
    if (fileInput.current) { fileInput.current.accept = { 'insert-aerofoil': '.dat,.txt,.csv', canvas: 'image/*' }[name]; fileInput.current.value = ''; fileInput.current.click(); }
    return true;
  }
  if (name === 'insert-naca') { setTool('aerofoil'); return true; }
  if (name === 'edit-canvas') {
    const row = (live.current.solved?.canvases || []).at(-1);
    if (!row) { setProblem('There is no canvas in this sketch yet: use Canvas to lay a picture under it.'); return true; }
    setAsk({ ...centre, title: `Canvas ${row.name} (mm)`, fields: [['u', row.at[0]], ['v', row.at[1]], ['w', row.size[0]], ['h', row.size[1]]].map(([key, value]) => ({ key, label: { u: 'Left', v: 'Bottom', w: 'Width', h: 'Height' }[key], value: String(Number((value * 1000).toFixed(3))) }))
      .concat([{ key: 'opacity', label: 'Opacity (0 to 1)', value: String(row.opacity) }, { key: 'angle', label: 'Angle (deg)', value: String(row.angle || 0) }]),
    finish: (m, a) => editCanvas(m, row.name, { u: Number(a.u) / 1000, v: Number(a.v) / 1000, w: Number(a.w) / 1000, h: Number(a.h) / 1000, opacity: Math.min(1, Math.max(0, Number(a.opacity))), angle: Number(a.angle) || 0 }) });
    return true;
  }
  if (name === 'look') { setOrbit(false); fit(); setInferred('The sketch is seen straight on, square to its plane; the view fits the drawing.'); return true; }
  if (name === 'orbit') { const was = orbitNow.current; setOrbit(!was); setInferred(was ? 'Normal to the sketch again: draw on.' : 'Orbit: drag in the view to turn it. Normal to (Ctrl+8 or Esc) brings the sketch back to draw on.'); return true; }   // SK-019
  if (name === 'toggle-shaded') { setPalette({ shaded: palette.shaded === false }); setInferred(palette.shaded === false ? 'The part is shown shaded behind the sketch.' : 'The part is hidden behind the sketch: only its outlines are drawn.'); return true; }   // SK-019
  if (name === 'dynamic-mirror') {      // Dynamic Mirror: choose a line, then each shape drawn gets its linked mirror image; the same button again stops it
    if (dynMirror) { setDynMirror(null); setInferred('Dynamic mirror is off.'); return true; }
    const lines = chosenEdges.filter(edge => ['line', 'axis'].includes(edgesOf(current).find(row => row.name === edge)?.t));
    if (lines.length === 0) { setDynamicPick(true); setSelection(new Set()); setTool('mirror'); setProblem(''); setInferred('Click the line to mirror in (a line, a centre line or the origin axis): what you draw next is mirrored in it.'); return true; }
    if (lines.length !== 1) { setProblem('Select just one line (or centre line) to mirror in, then use Dynamic mirror.'); return true; }
    dynSeen.current = new Set(edgesOf(current).map(edge => edge.name)); setDynMirror(lines[0]); setSelection(new Set()); setProblem('');
    setInferred(`Dynamic mirror is on about ${lines[0]}: what you draw now is mirrored. Click Dynamic mirror again to stop.`); return true;
  }
  if (name === 'fully-define') { runFullDefine.current?.(pointsOfEdges(live.current.model, chosenEdges), true); return true; }
  if (['toggle-dims', 'toggle-rules', 'toggle-points', 'toggle-grid', 'toggle-dimnew', 'toggle-freedom'].includes(name)) { const key = name.slice(7); setPalette({ [key]: !palette[key] }); return true; }
  if (['select-points', 'select-curves', 'select-dims', 'select-rules'].includes(name)) {   // the selection filter: what a click in the sketch can select
    const key = { 'select-points': 'selPoints', 'select-curves': 'selCurves', 'select-dims': 'selDims', 'select-rules': 'selRules' }[name], on = palette[key] === false;
    setPalette({ [key]: on }); setInferred(`${name.slice(7).replace(/^./, c => c.toUpperCase())} can ${on ? 'now' : 'no longer'} be selected.`); return true;
  }
  if (name === 'slice') { setPalette({ slice: !palette.slice }); setInferred(palette.slice ? 'The body is drawn whole under the sketch again.' : 'Slice: the body is cut at the sketch plane; only the cut is drawn under the sketch.'); return true; }
  return false;
}
