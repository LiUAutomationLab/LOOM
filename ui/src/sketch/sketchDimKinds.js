import { lengthValue } from '../format.js';
import { sizeBody } from './sizeName.js';
import { angleSideChoice } from './sketchInput.js';
import { ORIGIN, ANGLE_DIMS, addDimension, dimensionText, addMidpoint, addPoint, addRule, appendItems, arcGeometry, edgesOf, mergePoints, pointAt, readSketch, setFixed } from './sketchModel.js';

// Pure helpers for the kinds of dimension the Dimension tool offers by where the click lands (ui/test-sketch-dimkinds.mjs).

// The arc whose two end points are `a` and `b` (either order), or null.
export function arcBetween(model, a, b) {
  return edgesOf(model).find(row => row.t === 'arc' && ((row.a === a && row.b === b) || (row.a === b && row.b === a))) || null;
}

// A click that places the dimension of an arc's two end points: on the side of the chord the arc bulges to it measures the length along the arc;
// on the other side it is the chord (the usual horizontal, vertical or straight distance). `arc` is { c, mid } from arcGeometry, `a` and `b` are [u, v].
export function arcLengthPlacement(arc, a, b, click) {
  if (!arc?.mid) return false;
  const chord = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], bulge = [arc.mid[0] - chord[0], arc.mid[1] - chord[1]];
  if (Math.hypot(...bulge) < 1e-12) {       // a half circle: the bulge is straight away from the chord's middle
    return (click[0] - chord[0]) * (arc.mid[0] - arc.c[0]) + (click[1] - chord[1]) * (arc.mid[1] - arc.c[1]) > 0;
  }
  return (click[0] - chord[0]) * bulge[0] + (click[1] - chord[1]) * bulge[1] > 0;
}

// What two clicked points measure when they are the ends of an arc: { arclength: arcName } or null (the chord).
export function arcEndsDimension(model, a, b, click) {
  const arc = arcBetween(model, a, b), geometry = arc && arcGeometry(model, arc);
  const p = pointAt(model, a), q = pointAt(model, b);
  return geometry && p && q && arcLengthPlacement(geometry, [p.u, p.v], [q.u, q.v], click) ? { arclength: arc.name } : null;
}

// The text of an angle while it is placed: the angle the click would measure between two lines, as "65.5°" (null for parallel lines or a click on the crossing).
export function liveAngleText(first, second, click) {
  const picked = angleSideChoice(first, second, click);
  return picked ? `${Number(picked.degrees.toFixed(1))}°` : null;
}

// What an arc being drawn measures at the pointer: { radius, degrees } (degrees null until the arc has a start). `draft` is the arc tool's draft:
// { centre: { at }, start?: { at } } for the centre variant, { a: { at }, b?: { at } } for three points; `arcThrough(a, b, c)` gives { center, cw } or null.
export function arcReadout(draft, cursor, arcThrough) {
  if (!draft || !cursor) return null;
  const tau = 2 * Math.PI, hypot = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
  if (draft.centre && !draft.start) return { radius: hypot(draft.centre.at, cursor), degrees: null };
  if (draft.centre && draft.start) {
    const c = draft.centre.at, s = draft.start.at, from = Math.atan2(s[1] - c[1], s[0] - c[0]), to = Math.atan2(cursor[1] - c[1], cursor[0] - c[0]);
    return { radius: hypot(c, s), degrees: ((((to - from) % tau) + tau) % tau) * 180 / Math.PI };
  }
  if (draft.a && draft.b && arcThrough) {
    const shape = arcThrough(draft.a.at, draft.b.at, cursor);
    if (!shape) return null;
    const c = shape.center, from = Math.atan2(draft.a.at[1] - c[1], draft.a.at[0] - c[0]), to = Math.atan2(draft.b.at[1] - c[1], draft.b.at[0] - c[0]);
    const sweep = shape.cw ? ((((from - to) % tau) + tau) % tau) : ((((to - from) % tau) + tau) % tau);
    return { radius: hypot(draft.a.at, c), degrees: sweep * 180 / Math.PI };
  }
  return null;
}
// `display`: the document's units and decimals (format.js, audit SK-007); without it millimetres to 2 decimals, as before.
export const arcReadoutText = (readout, display = { units: 'mm', decimals: 2 }) => !readout ? null : `R ${lengthValue(readout.radius, display)}${readout.degrees == null ? '' : `  ${Number(readout.degrees.toFixed(1))}°`}`;

// What a run of dimensions measures on a line or a round shape: { point, along } or { problem }. `along`: the way the run goes already ('dx' or 'dy'), or nothing.
export function runPick(model, edge, along = null) {
  if (edge.c) return { point: pointAt(model, edge.c), along };
  const a = pointAt(model, edge.a), b = pointAt(model, edge.b);
  if (!a || !b || (edge.t !== 'line' && edge.t !== 'axis')) return { problem: 'Click a point, a straight line, a circle or an arc.' };
  const du = Math.abs(b.u - a.u), dv = Math.abs(b.v - a.v), square = du < dv * 1.7e-4 ? 'dx' : dv < du * 1.7e-4 ? 'dy' : null;
  if (!square) return { problem: 'That line is slanted, so it has no one distance along the run. Click a point on it.' };
  if (along && along !== square) return { problem: 'That line runs the same way as the run. Click a line square to it, or a point.' };
  return { point: a, along: square };
}

// A dimension that holds the doubled distance (to a centreline): the value typed is the whole width, the dimension written holds half of it. Null for a named
// value ("w = 40 mm"), which would name the half.
// The whole width a doubled dimension was typed as (halfText's inverse): "(60 mm)/2" -> "60 mm"; null for any other text. The sketch shows the
// whole, as Ø60 mm across the centre line, not the half it holds (pass 4: a revolved shaft's diameter read 30 mm).
export function wholeOfHalf(text) {
  const match = /^\((.+)\)\/2$/.exec(sizeBody(text).trim());
  return match ? match[1] : null;
}
export function halfText(text) {
  const source = String(text ?? '').trim();
  if (!source || /^#?[A-Za-z_]\w*\s*=(?!=)/.test(source)) return null;
  return `(${dimensionText(source)})/2`;
}

// A point held at the middle of a line, so a dimension can measure to it: the one already there, or a new point with a Midpoint rule.
// Returns [model, pointName].
export function midpointOf(model, lineName) {
  const held = model.items.find(item => item.t === 'midpoint' && item.b === lineName && pointAt(model, item.a));
  if (held) return [model, held.a];
  const line = edgesOf(model).find(row => row.name === lineName && (row.t === 'line' || row.t === 'axis')), p = line && pointAt(model, line.a), q = line && pointAt(model, line.b);
  if (!p || !q) return [model, null];
  const [withPoint, name] = addPoint(model, (p.u + q.u) / 2, (p.v + q.v) / 2);
  return [addMidpoint(withPoint, name, lineName), name];
}

// ---- Esc in the Dimension tool takes back one pick (S-n). `box` is the open value box (the prompt) or null; `draft` the picks so far. Returns
// { draft, reopenLine } : the picks that are left (null: none), and `reopenLine` the name of a line whose own length box should open again (the angle between two
// lines, whose first pick was that line).
export function dimensionBack(box, draft) {
  if (box) {
    if (box.index !== undefined || box.pattern || box.fillet) return { draft: null };
    if (box.anglePts) return { draft: { a: box.anglePts.a, b: box.anglePts.vertex, place: true } };
    if (box.gapOf) return { draft: { a: box.gapOf.point } };
    if (box.toLine && box.a) return { draft: { a: box.a } };
    if (box.a && box.b && !box.edge && !box.line) return { draft: { a: box.a } };
    return { draft: null };
  }
  if (draft?.place) return { draft: { a: draft.a } };
  if (draft?.placeAngle) return { draft: null, reopenLine: draft.placeAngle.first };
  return { draft: null };
}

// ---- live previews (S-j): the edges a copy tool would add, drawn dashed before the click or OK. `before` and `after` are models (after = the tool's result).
// The outline of one edge row as [u, v] points, in the model it belongs to; null for what has no simple outline (it is solved server-side).
export function outlineOf(model, edge, steps = 40) {
  const at = name => { const p = pointAt(model, name); return p ? [p.u, p.v] : null; };
  if (edge.t === 'line' || edge.t === 'axis') { const a = at(edge.a), b = at(edge.b); return a && b ? [a, b] : null; }
  if (edge.t === 'spline') { const points = (edge.points || []).map(at); return points.every(Boolean) && points.length > 1 ? points : null; }
  if (edge.t === 'circle') { const c = at(edge.c); return c && edge.r > 0 ? Array.from({ length: steps + 1 }, (_, i) => [c[0] + edge.r * Math.cos(i / steps * 2 * Math.PI), c[1] + edge.r * Math.sin(i / steps * 2 * Math.PI)]) : null; }
  if (edge.t === 'arc') {
    const geometry = arcGeometry(model, edge); if (!geometry) return null;
    const signed = edge.cw ? -geometry.sweep : geometry.sweep;
    return Array.from({ length: steps + 1 }, (_, i) => [geometry.c[0] + geometry.r * Math.cos(geometry.start + signed * i / steps), geometry.c[1] + geometry.r * Math.sin(geometry.start + signed * i / steps)]);
  }
  return null;
}
// The outlines of the edges that `after` has and `before` does not (by name): what a mirror or pattern would draw.
export function newOutlines(before, after) {
  if (!after || after === before) return [];
  const had = new Set(edgesOf(before).map(edge => edge.name));
  return edgesOf(after).filter(edge => !had.has(edge.name)).map(edge => outlineOf(after, edge)).filter(Boolean);
}

// ---- the relation bar's extras: relations the editor can make from what is selected beyond the ones in sketchMenus.RELATIONS (collinear and symmetric are solver rules too, added here)
// Concentric (two circles or arcs: their centres become one point) and Fix (the selected points stay where they are). `points` are names, `edges` rows { name, t, c }.
export const EXTRA_RELATIONS = [{ name: 'concentric', label: 'Concentric', mark: '◎' }, { name: 'fix', label: 'Fix', mark: '⚓' },
  { name: 'collinear', label: 'Collinear', mark: '⫽' }, { name: 'symmetric', label: 'Symmetric', mark: '⇋' },
  // Audit SK-065 / SK-064 (2026-12-08): Coradial (one centre and one radius), Intersection (a point where two shapes cross, held on both) and
  // Equal curve length (a line as long as an arc, across unlike kinds; Equal holds lines to lines and radii to radii)
  { name: 'coradial', label: 'Coradial', mark: '◎=' }, { name: 'intersection', label: 'Intersection', mark: '✕' }, { name: 'equallength', label: 'Equal curve length', mark: '≐' },
  // Audit SK-057 (round 3): Path length (the lengths along several lines and arcs, as one dimension) and Doubled angle (a line and its mirror
  // in a centre line: the included angle of a cone, drawn as a half section). Both hold what the drawing has now; double-click to change.
  { name: 'pathlength', label: 'Path length', mark: '⤳' }, { name: 'doubleangle', label: 'Doubled angle about the centre line', mark: '2∠' }];
// Two shapes of one kind and the line between them (SK-042): { pair: [a, b], line } or null. The line is the axis or construction line of the three, else the last picked.
function mirrorTrio(edges) {
  if (edges.length !== 3 || new Set(edges.map(row => row.name)).size !== 3) return null;
  const straight = edges.filter(STRAIGHT_EDGE), line = straight.length === 1 ? straight[0] : straight.filter(row => row.t === 'axis' || row.construction).length === 1 ? straight.find(row => row.t === 'axis' || row.construction) : straight.length === 3 ? edges[2] : null;
  const pair = edges.filter(row => row !== line);
  const same = pair.length === 2 && (pair.every(STRAIGHT_EDGE) || pair[0].t === pair[1].t && ['arc', 'circle', 'spline'].includes(pair[0].t)) && (pair[0].points?.length ?? 0) === (pair[1].points?.length ?? 0);
  return line && same ? { pair, line } : null;
}
const ROUND_EDGE = row => row?.t === 'circle' || row?.t === 'arc', STRAIGHT_EDGE = row => row?.t === 'line' || row?.t === 'axis';
const endsOf = row => [row?.a, row?.b].filter(Boolean);
export function extraRelations(points = [], edges = []) {
  const out = [], round = row => row.t === 'circle' || row.t === 'arc';
  if (!points.length && edges.length === 2 && edges.every(round) && edges[0].c && edges[1].c && edges[0].c !== edges[1].c) out.push('concentric');
  if (points.length && !edges.length && points.some(name => name !== ORIGIN)) out.push('fix');
  if (!points.length && edges.length === 2 && edges.every(row => row.t === 'line' || row.t === 'axis') && edges[0].name !== edges[1].name) out.push('collinear');
  if (points.length === 2 && edges.length === 1 && points[0] !== points[1] && (edges[0].t === 'line' || edges[0].t === 'axis') && !points.includes(edges[0].a) && !points.includes(edges[0].b)) out.push('symmetric');
  if (!points.length && mirrorTrio(edges)) out.push('symmetric');
  if (!points.length && edges.length === 2 && edges.every(ROUND_EDGE) && edges[0].c && edges[1].c && edges[0].name !== edges[1].name) out.push('coradial');
  if (points.length === 1 && points[0] !== ORIGIN && edges.length === 2 && edges[0].name !== edges[1].name && edges.every(row => ROUND_EDGE(row) || STRAIGHT_EDGE(row)) && !edges.every(row => endsOf(row).includes(points[0]))) out.push('intersection');
  if (!points.length && edges.length === 2 && edges[0].name !== edges[1].name && edges.every(row => ROUND_EDGE(row) || STRAIGHT_EDGE(row) || row.t === 'spline') && !edges.every(STRAIGHT_EDGE)) out.push('equallength');
  if (!points.length && (edges.length >= 2 || edges[0]?.t === 'spline') && new Set(edges.map(row => row.name)).size === edges.length && edges.every(row => ROUND_EDGE(row) || STRAIGHT_EDGE(row) || row.t === 'spline')) out.push('pathlength');
  if (!points.length && edges.length === 2 && edges[0].name !== edges[1].name && edges.every(STRAIGHT_EDGE)) out.push('doubleangle');
  return out;
}
export function applyExtraRelation(model, name, points = [], edges = []) {
  if (name === 'concentric') return edges.length === 2 ? mergePoints(model, edges[0].c, edges[1].c) : model;
  if (name === 'fix') return points.filter(point => point !== ORIGIN).reduce((current, point) => setFixed(current, point, true), model);
  if (name === 'collinear' && edges.length === 2) return appendItems(model, readSketch([`collinear ${edges[0].name} ${edges[1].name}`]).items);
  if (name === 'symmetric' && points.length === 2 && edges.length === 1) return appendItems(model, [{ t: 'symmetric', a: points[0], b: points[1], line: edges[0].name }]);
  if (name === 'symmetric' && !points.length) { const trio = mirrorTrio(edges); return trio ? appendItems(model, [{ t: 'symmetric', a: trio.pair[0].name, b: trio.pair[1].name, line: trio.line.name }]) : model; }
  if (name === 'coradial' && edges.length === 2) {      // the centres made one (unless they are already), then the radii held equal
    const merged = edges[0].c !== edges[1].c ? mergePoints(model, edges[0].c, edges[1].c) : model;
    return addRule(merged, 'equal', [edges[0].name, edges[1].name]);
  }
  if (name === 'intersection' && points.length === 1 && edges.length === 2) return edges.filter(row => !endsOf(row).includes(points[0])).reduce((current, row) => addMidpoint(current, points[0], row.name, 'online'), model);
  if (name === 'equallength' && edges.length === 2) return appendItems(model, readSketch([`equallength ${edges[0].name} ${edges[1].name}`]).items);
  if (name === 'pathlength') { const length = pathLength(model, edges.map(row => row.name)); return length > 0 ? addDimension(model, { kind: 'pathlength', edges: edges.map(row => row.name) }, `${Number((length * 1000).toFixed(3))}mm`) : model; }
  if (name === 'doubleangle' && edges.length === 2) {      // the centre line is the axis (or construction line) of the two, else the second picked
    const centreFirst = (edges[0].t === 'axis' || edges[0].construction) && !(edges[1].t === 'axis' || edges[1].construction), [line, centre] = centreFirst ? [edges[1], edges[0]] : edges;
    const degrees = doubledAngle(model, line.name, centre.name);
    return degrees > 0 ? appendItems(model, [{ t: 'dim', kind: 'doubleangle', a: line.name, b: centre.name, value: String(Number(degrees.toFixed(4))) }]) : model;
  }
  return model;
}

// SK-057: the length along lines, arcs and circles (metres), and twice the angle between a line and a centre line (degrees, 0 to 180).
export function pathLength(model, names) {
  return names.reduce((sum, name) => {
    const row = edgesOf(model).find(edge => edge.name === name), p = row && pointAt(model, row.a), q = row && pointAt(model, row.b);
    if (row?.t === 'arc') return sum + (arcGeometry(model, row)?.length || 0);
    if (row?.t === 'circle') return sum + 2 * Math.PI * (row.r || 0);
    return sum + (p && q ? Math.hypot(q.u - p.u, q.v - p.v) : 0);
  }, 0);
}
export function doubledAngle(model, lineName, centreName) {
  const direction = name => { const row = edgesOf(model).find(edge => edge.name === name), p = row && pointAt(model, row.a), q = row && pointAt(model, row.b); return p && q ? [q.u - p.u, q.v - p.v] : null; };
  const l = direction(lineName), c = direction(centreName); if (!l || !c) return NaN;
  const turn = Math.abs(Math.atan2(l[0] * c[1] - l[1] * c[0], l[0] * c[0] + l[1] * c[1]));      // 0 to pi; a line has no direction: the half is at most 90
  return 2 * Math.min(turn, Math.PI - turn) * 180 / Math.PI;
}

// ---- the menu of a dimension value or a rule mark (right-click on it). `index` is the item's place in model.items. Items run through SketchEditor.runMenu as actions named mark*.
export function markMenuItems(model, index) {
  const item = model.items[index], action = (id, label, name, arg = index) => ({ id, label, run: { type: 'action', name, arg } });
  if (!item) return [];
  const hidden = model.items.filter(row => row.t === 'dim' && row.hidden).length;
  if (item.t === 'dim') {
    return [
      ...(!item.driven && (String(item.value).startsWith('#') || ANGLE_DIMS.includes(item.kind)) ? [action('mark-edit', 'Edit value', 'markEdit')] : []),
      item.driven ? action('mark-driving', 'Make driving', 'markDriving') : action('mark-driven', 'Make reference (driven)', 'markDriven'),
      action('mark-delete', item.driven ? 'Delete reference dimension' : 'Delete dimension', 'markDelete'),
      // audit SK-060 / SK-058 (2026-12-08): this one hidden (written `... at DU DV hidden`), its arrowheads turned; hiding all of them is the last
      action('mark-note', 'Tolerance and text…', 'markNote'),      // DM-089, 093, 095
      action('mark-hide-one', 'Hide this dimension', 'markHideOne'),      // angles too (round 3)
      ...(['dx', 'dy', 'distance', 'gap', 'between'].includes(item.kind) ? [action('mark-flip', 'Flip arrows', 'markFlip')] : []),
      ...(hidden ? [action('mark-show-hidden', `Show hidden dimensions (${hidden})`, 'showHiddenDims')] : []),
      action('mark-hide', 'Hide all dimension values', 'markHide', 'dims'),
    ];
  }
  if (item.t === 'fillet' && String(item.value).startsWith('#')) return [action('mark-edit', 'Edit radius', 'markEdit'), action('mark-delete', 'Delete fillet', 'markDelete'), action('mark-hide', 'Hide relations', 'markHide', 'rules')];
  return [action('mark-delete', 'Delete relation', 'markDelete'), action('mark-hide', 'Hide relations', 'markHide', 'rules')];
}

// The sign shown before a dimension's value on the drawing: Ø for a diameter (the solver holds it as a diameter kind, so no radius times two is needed), R for a radius or fillet.
export function dimSign(kind) { return kind === 'diameter' ? 'Ø' : kind === 'radius' ? 'R' : ''; }      // as drawings and SolidWorks write them: Ø12 mm, R6 mm
export function signedLabel(kind, text) {      // a reference value keeps the sign inside its brackets: (R6 mm), (Ø12 mm)
  const sign = dimSign(kind), plain = String(text);
  if (!sign || plain.startsWith(sign) || plain.startsWith(`(${sign}`)) return text;
  return plain.startsWith('(') ? `(${sign}${plain.slice(1)}` : `${sign}${plain}`;
}
// The value box's words (audit SK-003, 2026-12-08). It used to show 3 to 6 lines of grey text at all times, joined from pieces that each
// began with '. ' (so a line dimension read 'parallel).. A minus'). Now: one short line on what is being measured or what the next click
// does, and the typing help (what can be typed) behind the box's '?' button. Sentences are joined with a space, each ending in its own stop.
export function promptHelp(prompt) {
  if (!prompt) return { line: '', syntax: '' };
  if (prompt.pattern) return { line: 'Copies, step across, step up (mm): 3, 20, 0',
    syntax: 'Add 2, 0, 15 for a second direction. End with centre or right to place the original, reversed to turn round. Up to a reference: to p3, 20 (a point or line name; the copies stop at it). Vary: vary 2 makes each copy 2 mm larger across; vary w 4 changes only the dimension named w, by 4 mm a copy. Click a dot on the sketch to skip that copy (skipped and varied copies are not linked).' };
  if (prompt.fixed) return { line: prompt.driven ? 'Other sizes already fix this one, so it is added as a reference.' : 'Other sizes already fix this one. Driven adds it as a reference.', syntax: 'A size the sketch already fixes cannot be changed here. Change or delete one of the others first.' };
  const half = prompt.axis === 'major' ? 'long' : 'short';
  const [context, syntax] = prompt.angleLine ? ["The line's angle to the horizontal.", 'Type 30 deg, or tilt = 30 deg to name it.']      // audit SK-057
    : prompt.angleOf ? ['The angle between the lines.', 'Type 65 deg, or tilt = 65 deg to name it. Other side measures the rest of the half turn.']
    : prompt.anglePts ? [`Angle at ${prompt.anglePts.vertex} between ${prompt.anglePts.a} and ${prompt.anglePts.c}.`, 'Type 65 deg, or tilt = 65 deg to name it.']
    : prompt.arcAngle ? ['How far the arc sweeps.', 'Type 90 deg, or sweep = 90 deg to name it.']
    : prompt.gapOf ? [`From ${prompt.gapOf.point} to line ${prompt.gapOf.line}, square to it.`, 'Type 45 mm, or a parameter such as inputs.height.']
    : prompt.betweenOf ? [`Between lines ${prompt.betweenOf.line} and ${prompt.betweenOf.other}.`, 'Type 45 mm, or a parameter such as inputs.gap.']
    : prompt.pathOf ? ['Length along the curve.', 'Type 45 mm, or a parameter such as inputs.length.']
    : prompt.arcLength ? ['Length along the arc.', 'Type 45 mm, or a parameter such as inputs.length.']
    : prompt.ellipseAxis ? [prompt.doubled ? `The whole ellipse across its ${half} axis.` : `The ${half} half-axis of the ellipse.`, 'Type 45 mm, or a parameter such as inputs.reach.']
    : ['', 'Type 45 mm, a parameter such as inputs.height, or height = 120 mm to make a new parameter.'];
  const fresh = prompt.index === undefined;
  const next = !fresh ? '' : prompt.line ? 'Click another line for the angle between them (or the distance, if parallel).'
    : prompt.a && prompt.b && !prompt.toLine && !prompt.edge ? 'Click a third point for the angle at the second.' : '';
  const minus = fresh && !prompt.edge && ['dx', 'dy'].includes(prompt.kind) ? 'A minus sign puts it on the other side.' : '';
  return { line: [context, next].filter(Boolean).join(' '), syntax: [syntax, minus].filter(Boolean).join(' ') };
}
