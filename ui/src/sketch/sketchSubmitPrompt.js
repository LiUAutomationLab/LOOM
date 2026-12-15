// Enter (or the tick) in the dimension box: the value typed is written as a dimension, fillet, pattern or angle. Moved out of SketchEditor.jsx
// unchanged (audit SK-046, 2026-12-09).
import { filletBetween } from './sketchCurveFillet.js';
import { withPrefix } from '../expressionHints.js';
import { displayUnit } from '../format.js';
import { cornerHolds, filletCorners, rememberValue } from './sketchCorners.js';
import { halfText } from './sketchDimKinds.js';
import { editAngle, addDriven, anglePointsDimension, arcAngleDimension, setAngle, readDegrees, evalAngle, addDimension, edgesOf, evalDimension, patternEdges, pointAt, setAcross, setDimension } from './sketchModel.js';
import { scaleToFirstDimension } from './sketchTools.js';
import { patternWithSkip, patternRule } from './sketchGaps.js';
import { oneStatement, putPattern, ruleAnswers } from './sketchPatternItem.js';
import { setArcConditions } from './sketchArcCondition.js';
import { PATTERN_UNREAD } from './sketchHints.js';
import { setNote, typedTolerance, writtenDimension } from './sketchDimText.js';
import { flipSide, startsNegative, vanishing } from './sketchFlip.js';
import { editedIndex, nameProblem, rekind, settleBox } from './sketchDimBox.js';

// `ctx`: the editor's state, setters and helpers this reads (SketchEditor.jsx makes it when the handler runs).
export function runSubmitPrompt(ctx) {
  const { prompt: entered, commit: keepModel, live, parameters, setProblem, shownRef, setPrompt, drivenFields, dimText, FILLET_KEY, setSelection, setInferred, refitAfterSolve, spotsOf, selectedEdges, skipped, setSkipped, paletteNow, woken } = ctx;
  if (!entered) return;
  // audit DM-095: a tolerance typed after the size, "60 ±0.1" or "25 H7": the size goes on as before, the tolerance stands on the dimension it writes
  const split = entered.pattern || entered.fillet ? { text: entered.text, tolerance: '' } : typedTolerance(entered.text), typed = split.tolerance ? { ...entered, text: split.text } : entered;
  const commit = next => {
    const at = split.tolerance ? writtenDimension(live.current.model, next, typed) : -1;
    keepModel(at < 0 ? next : setNote(next, at, { ...(next.items[at].note || {}), tol: split.tolerance }, displayUnit(shownRef.current)));
  };
  const prompt = typed.pattern ? typed : { ...typed, text: withPrefix(typed.text, parameters) };
  const badName = nameProblem(live.current.model, prompt, parameters);      // audit SK-024: the name field
  if (badName) { setProblem(badName); return; }
  const settled = settleBox(live.current.model, prompt, parameters, displayUnit(shownRef.current));      // SK-022 / SK-027 driven in edit, SK-057 a line's angle
  if (settled) { if (settled.problem) { setProblem(settled.problem); return; } setProblem(''); commit(settled.model); setPrompt(null); return; }
  if (prompt.driven && prompt.index === undefined && !prompt.pattern && !prompt.fillet) {      // reference only: measured, not held
    setProblem(''); commit(addDriven(live.current.model, drivenFields(prompt))); setPrompt(null);
    return;
  }
  if (prompt.fillet) {
    const radius = evalDimension(dimText(prompt.text), parameters);
    if (!(radius > 0)) { setProblem('A fillet radius must be more than zero.'); return; }
    if (prompt.curves) {      // SK-039
      const made = filletBetween(live.current.model, ...prompt.curves, radius, dimText(prompt.text), live.current.solved?.samples);
      if (made.error) { setProblem(made.error); return; }
      rememberValue(window.localStorage, FILLET_KEY, prompt.text);
      setProblem(''); commit(made.model); setPrompt(null); setSelection(new Set()); setInferred(`Rounded with ${prompt.text.trim()}: the arc is tangent to both.`);
      return;
    }
    const names = Array.isArray(prompt.fillet) ? prompt.fillet : [prompt.fillet];
    const { model: next, done, failed } = filletCorners(live.current.model, names, radius, dimText(prompt.text), { each: Boolean(prompt.each) });
    const held = names.reduce((sum, name) => sum + cornerHolds(live.current.model, name), 0);      // SK-070: the corner stays as a virtual sharp, so what holds it still does
    if (!done.length) { setProblem(names.length > 1 ? 'That radius does not fit any of the corners (their lines are too short for it, or they are rounded already).' : 'That radius does not fit (the lines at the corner are too short for it), or the corner is rounded already.'); return; }
    rememberValue(window.localStorage, FILLET_KEY, prompt.text);
    setProblem(''); commit(next); setPrompt(null); setSelection(new Set());
    setInferred((failed.length ? `Rounded ${done.length} of ${names.length} corners with ${prompt.text.trim()}; ${failed.length === 1 ? 'one' : failed.length} did not fit (${failed.join(', ')}).` : names.length > 1 ? (prompt.each ? `Rounded ${names.length} corners, each with a dimension of its own.` : `Rounded ${names.length} corners with one radius: change it once and they all follow.`) : `Rounded the corner with ${prompt.text.trim()}. Click the next corner: it starts from this radius.`)
      + (held ? ` The corner point stays as a virtual sharp, so its ${held} dimension${held === 1 ? '' : 's'} and relation${held === 1 ? '' : 's'} still hold.` : ''));
    return;
  }
  if (prompt.angleEdit !== undefined) {      // an angle dimension that is there, edited (audit SK-011): degrees, or a parameter; shared steps all follow
    const row = live.current.model.items[prompt.angleEdit];
    if (!row) { setPrompt(null); return; }
    if (!Number.isFinite(readDegrees(prompt.text)) && !Number.isFinite(evalAngle(prompt.text, parameters))) { setProblem('An angle is like 65, 65 deg, 0.5 rad, tilt = 65 deg (makes a parameter) or inputs.tilt.'); return; }
    const degrees = readDegrees(prompt.text);
    if ((row.kind === 'anglepts' || row.kind === 'arcangle') && Number.isFinite(degrees) && !(degrees > 0 && degrees < 360)) { setProblem('This angle is more than 0 and less than 360 degrees.'); return; }
    setProblem(''); commit(editAngle(live.current.model, prompt.angleEdit, prompt.text)); setPrompt(null);
    return;
  }
  if (prompt.angleOf) {      // the angle from one line to another: an angle dimension (degrees, or a parameter as the Properties panel takes it)
    const edges = edgesOf(live.current.model), edge = edges.find(row => row.name === prompt.angleOf.edge), from = edges.find(row => row.name === prompt.angleOf.from);
    if (!edge || !from) { setPrompt(null); return; }
    if (!Number.isFinite(readDegrees(prompt.text)) && !Number.isFinite(evalAngle(prompt.text, parameters))) { setProblem('An angle is like 65, 65 deg, 0.5 rad, tilt = 65 deg (makes a parameter) or inputs.tilt.'); return; }
    setProblem(''); commit(setAngle(live.current.model, edge, from, prompt.text)); setPrompt(null);
    return;
  }
  if (prompt.anglePts || prompt.arcAngle) {      // the angle at three points, or the sweep of an arc (degrees, or a parameter)
    if (!Number.isFinite(readDegrees(prompt.text)) && !Number.isFinite(evalAngle(prompt.text, parameters))) { setProblem('An angle is like 65, 65 deg, 0.5 rad, tilt = 65 deg (makes a parameter) or inputs.tilt.'); return; }
    const degrees = readDegrees(prompt.text);
    if (prompt.arcAngle && Number.isFinite(degrees) && !(degrees > 0 && degrees < 360)) { setProblem('An arc sweeps more than 0 and less than 360 degrees.'); return; }
    if (prompt.anglePts && Number.isFinite(degrees) && !(degrees > 0 && degrees < 360)) { setProblem('The angle at a point is more than 0 and less than 360 degrees (above 180 is the reflex side).'); return; }
    setProblem('');
    commit(prompt.anglePts ? anglePointsDimension(live.current.model, prompt.anglePts.a, prompt.anglePts.vertex, prompt.anglePts.c, prompt.text) : arcAngleDimension(live.current.model, prompt.arcAngle, prompt.text));
    setPrompt(null);
    return;
  }
  if (prompt.gapOf || prompt.betweenOf) {      // a point to a sloping line, or two lines apart: a length, written `dim gap P L V` / `dim between L M V`
    const text = dimText(prompt.text), whole = Boolean(prompt.doubled && prompt.betweenOf && prompt.index === undefined);      // the whole width across a centre line (DM-013)
    if (!(evalDimension(text, parameters) >= 0)) { setProblem('Use a value like 45 mm, inputs.height, or height = 120 mm to make a new parameter.'); return; }
    const fields = { ...(prompt.gapOf ? { kind: 'gap', a: prompt.gapOf.point, b: prompt.gapOf.line, ...(prompt.arcs?.some(row => row.condition !== 'centre') ? { arcs: prompt.arcs } : {}) } : { kind: 'between', a: prompt.betweenOf.line, b: prompt.betweenOf.other }), ...(prompt.at ? { at: prompt.at } : {}), ...(whole ? { across: true } : {}) };
    const same = row => row.t === 'dim' && row.kind === fields.kind && row.a === fields.a && row.b === fields.b && Boolean(row.across) === whole, found = live.current.model.items.find(same);
    refitAfterSolve.current = spotsOf(live.current.model);
    commit(found && String(found.value).startsWith('#') ? setArcConditions(setDimension(live.current.model, Number(String(found.value).slice(1)), text), Number(String(found.value).slice(1)), prompt.gapOf ? prompt.arcs : undefined) : addDimension(live.current.model, fields, text));
    setPrompt(null);
    return;
  }
  if (prompt.ellipseAxis) {      // a half-axis of an ellipse (`dim major` / `dim minor`)
    const text = dimText(prompt.text), whole = Boolean(prompt.doubled);      // DM-023: the whole width
    if (!(evalDimension(text, parameters) > 0)) { setProblem('A half-axis must be more than zero.'); return; }
    const found = live.current.model.items.find(row => row.t === 'dim' && row.kind === prompt.axis && row.edge === prompt.ellipseAxis && Boolean(row.across) === whole);
    refitAfterSolve.current = spotsOf(live.current.model);
    commit(found && String(found.value).startsWith('#') ? setDimension(live.current.model, Number(String(found.value).slice(1)), text) : addDimension(live.current.model, { kind: prompt.axis, edge: prompt.ellipseAxis, ...(whole ? { across: true } : {}) }, text));
    setPrompt(null);
    return;
  }
  if (prompt.pathOf) {      // the length along a path or a spline (DM-018, DM-019)
    const text = dimText(prompt.text), names = [...prompt.pathOf].sort().join();
    if (!(evalDimension(text, parameters) > 0)) { setProblem('A length must be more than zero.'); return; }
    const found = live.current.model.items.find(row => row.t === 'dim' && !row.driven && row.kind === 'pathlength' && [...row.edges].sort().join() === names);
    refitAfterSolve.current = spotsOf(live.current.model);
    commit(found && String(found.value).startsWith('#') ? setDimension(live.current.model, Number(String(found.value).slice(1)), text) : addDimension(live.current.model, { kind: 'pathlength', edges: prompt.pathOf }, text));
    setPrompt(null);
    return;
  }
  if (prompt.arcLength) {      // the length along an arc
    const text = dimText(prompt.text);
    if (!(evalDimension(text, parameters) > 0)) { setProblem('An arc length must be more than zero.'); return; }
    const found = live.current.model.items.find(row => row.t === 'dim' && row.kind === 'arclength' && row.edge === prompt.arcLength);
    refitAfterSolve.current = spotsOf(live.current.model);
    commit(found && String(found.value).startsWith('#') ? setDimension(live.current.model, Number(String(found.value).slice(1)), text) : addDimension(live.current.model, { kind: 'arclength', edge: prompt.arcLength }, text));
    setPrompt(null);
    return;
  }
  if (prompt.pattern) {
    const rule = patternRule(live.current.model, selectedEdges(), prompt.text, parameters);
    if (!rule) { setProblem(PATTERN_UNREAD); return; }
    if (prompt.linked !== false && oneStatement(rule)) {      // one statement, opened again with Edit pattern (SK-044)
      const out = putPattern(live.current.model, { kind: 'linear', names: selectedEdges() }, ruleAnswers(rule), skipped, parameters);
      if (out.error) { setProblem(out.error); return; }
      setProblem(''); commit(out.model); setSkipped([]); setSelection(new Set()); setPrompt(null); setInferred('Right-click any copy to edit the pattern.');
      return;
    }
    setProblem(''); commit(skipped.length || rule.vary || rule.varyDim ? patternWithSkip(live.current.model, selectedEdges(), rule, skipped) : patternEdges(live.current.model, selectedEdges(), rule.count, rule.du, rule.dv, prompt.linked !== false, rule)); setSkipped([]); setSelection(new Set()); setPrompt(null);
    return;
  }
  // A horizontal or vertical distance keeps the side the point is on (the value is written positive); a leading minus puts it on the other
  // side (B32: typing 330 mm for a point left of the origin left it at -330 and only a drag could move it across).
  const across = !prompt.edge && prompt.index === undefined && ['dx', 'dy'].includes(prompt.kind) && /^\s*-/.test(prompt.text);
  // DM-046: the same for a straight distance, also when one is edited; the side is where the solver starts from
  const sized = prompt.index !== undefined ? live.current.model.items[editedIndex(live.current.model, prompt)] : prompt, turnedOver = !prompt.edge && !prompt.doubled && ['gap', 'between', 'distance'].includes(prompt.kind || sized?.kind) && startsNegative(prompt.text);
  let text = dimText(across || turnedOver ? prompt.text.replace(/-\s*/, '') : prompt.text);
  const whole = Boolean(prompt.doubled && (prompt.toLine || prompt.index !== undefined));      // the whole width across a centre line: it has the name, and the statement holds half of it (DM-013)
  let held = live.current.model;
  if (whole && prompt.index !== undefined && !sized?.across) {      // one of an older file, written as (60 mm)/2: from now on the whole, unless something else reads that entry
    held = setAcross(held, prompt.index) || held;
    if (held === live.current.model) { text = halfText(text); if (!text) { setProblem('Another size reads this one, so it cannot take a name here.'); return; } }
  }
  if (!Number.isFinite(evalDimension(text, parameters))) { setProblem('Use a value like 45 mm, inputs.height, or height = 120 mm to make a new parameter.'); return; }
  if ((prompt.edge || prompt.kind === 'radius') && !(evalDimension(text, parameters) > 0)) { setProblem('A radius must be more than zero.'); return; }
  if (prompt.kind === 'chamfer' && !(evalDimension(text, parameters) > 0)) { setProblem('A chamfer distance must be more than zero.'); return; }      // audit SK-055: it said radius
  if (prompt.kind === 'offset' && evalDimension(text, parameters) === 0) { setProblem('An offset of zero would lie on the shape it copies.'); return; }      // the solver refuses it too, but then the bad dimension would be left in the sketch
  if (!prompt.edge && sized && evalDimension(text, parameters) === 0 && vanishing(live.current.model, { ...sized, kind: prompt.kind || sized.kind })) { setProblem('This length is zero, so the line would vanish. Delete the line if you do not need it.'); return; }      // DM-048
  let next;
  if (prompt.index !== undefined) { const at = editedIndex(live.current.model, prompt), turned = at >= 0 && prompt.kind ? rekind(held, at, prompt.kind) : held; next = setArcConditions(setDimension(turned, prompt.index, text), prompt.index, prompt.arcs); }      // SK-010: the condition chosen in the box; SK-027: the kind chosen in it
  else if (prompt.edge) {
    // A diameter is written as a diameter (dim diameter E #i), so a parameter or an expression works for it as well as a plain value.
    next = addDimension(live.current.model, { kind: prompt.diameter ? 'diameter' : 'radius', edge: prompt.edge, ...(prompt.at ? { at: prompt.at } : {}) }, text);
  }
  else {
    let { a, b } = prompt; const p = pointAt(live.current.model, a), q = pointAt(live.current.model, b);
    const behind = (prompt.kind === 'dx' && q.u < p.u) || (prompt.kind === 'dy' && q.v < p.v);
    if (behind !== across) [a, b] = [b, a];    // written so the value is positive: on the side the point is on, or the other side for a minus
    next = addDimension(live.current.model, { kind: prompt.kind, a, b, ...(whole ? { across: true } : {}), ...(prompt.at ? { at: prompt.at } : {}), ...(prompt.kind === 'distance' && prompt.arcs ? { arcs: prompt.arcs } : {}) }, text);
  }
  if (turnedOver) {
    const other = flipSide(next, { ...sized, kind: prompt.kind || sized.kind });
    if (!other) { setProblem('It is held in place, so it cannot go to the other side. Move the other one, or take the fix off.'); return; }
    next = other;
  }
  const unscaled = next;
  if (paletteNow.current.scaleFirst && prompt.index === undefined) next = scaleToFirstDimension(live.current.model, next, evalDimension(text, parameters) * (whole ? 0.5 : 1));     // P15
  refitAfterSolve.current = spotsOf(live.current.model);     // where the drawing was: refit only if this dimension sent it away
  commit(next); setPrompt(null);
  if (next !== unscaled && next.items) { if (woken) woken.current = []; setInferred(`Scaled the whole sketch so the first dimension is ${prompt.text.trim()} (Ctrl+Z undoes it; Scale on first dimension turns this off).`); }     // audit SK-009: say why everything changed size; the marks of the model points hovered before go with it
}
