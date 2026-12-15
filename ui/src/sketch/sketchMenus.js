// Right-click menus and the context toolbar of the sketch editor: which relations fit what is selected, the chain a line belongs to, and the items of a menu.
// Pure: the editor runs an item by name (`run.type` is 'relation' or 'action'), so these are tested without a browser (ui/test-sketch-menus.mjs).
import { constraintFromSelection, pointToLineKind } from './sketchInput.js';
import { angleOf, lineGap, pointAt, pointLine } from './sketchModel.js';
import { EXTRA_RELATIONS, arcBetween, extraRelations } from './sketchDimKinds.js';

// The relations offered beside a selection, in the order a person reaches for them. `mark` is the letter drawn on a shape that has the rule.
export const RELATIONS = [
  { name: 'horizontal', label: 'Horizontal', mark: 'H' }, { name: 'vertical', label: 'Vertical', mark: 'V' },
  { name: 'coincident', label: 'Coincident', mark: '■' }, { name: 'midpoint', label: 'Midpoint', mark: 'M' },
  { name: 'parallel', label: 'Parallel', mark: '∥' }, { name: 'perpendicular', label: 'Perpendicular', mark: '⊥' },
  { name: 'equal', label: 'Equal', mark: '=' }, { name: 'tangent', label: 'Tangent', mark: 'T' },
];
const LINES = ['line', 'axis'];

// The relation names that fit the selection (point names, and edge rows { name, t, a, b }). Horizontal and vertical also fit any number of lines with no points
// (each line is made level or upright), which is how the Horizontal and Vertical buttons already act on a selection.
export function applicableRelations(points = [], edges = []) {
  if (!points.length && !edges.length) return [];
  const out = [];
  for (const { name } of RELATIONS) {
    const lines = !points.length && edges.length >= 1 && edges.every(edge => LINES.includes(edge.t));
    if ((name === 'horizontal' || name === 'vertical') && lines) { out.push(name); continue; }
    if (constraintFromSelection(name, points, edges)) out.push(name);
  }
  return out;
}

// Audit SK-018 (2026-12-08): the context toolbar's Dimension button. What the Dimension tool would have after the same picks, so one click more
// (where the value goes) finishes it, as SolidWorks' Smart Dimension does from a selection. `points`: names, `edges`: edge rows { name, t, a, b, c }.
// Returns the tool's draft ({ placing }, { a, b, place }, { placeAngle }, { placeApart }, { placeBetween }) or null when the selection has no one dimension.
export function dimensionStart(model, points = [], edges = []) {
  const line = edge => edge && LINES.includes(edge.t), round = edge => edge && (edge.t === 'circle' || edge.t === 'arc');
  if (points.length === 2 && !edges.length) {      // two points: level or upright places at once; slanted asks where (across, up or straight)
    const [a, b] = points, p = pointAt(model, a), q = pointAt(model, b);
    if (!p || !q) return null;
    const level = Math.abs(p.v - q.v) < 1e-9 || Math.abs(p.u - q.u) < 1e-9;
    return level && !arcBetween(model, a, b) ? { placing: { a, b } } : { a, b, place: true };
  }
  if (!points.length && edges.length === 1) {      // one line: its length; one circle or arc: its radius
    const [edge] = edges;
    return line(edge) ? { placing: { a: edge.a, b: edge.b, line: edge.name } } : round(edge) ? { placing: { edge: edge.name } } : null;
  }
  if (points.length === 1 && edges.length === 1) {      // a point and a circle: to its centre; a point and a line: square to the line
    const [a] = points, [edge] = edges;
    if (round(edge)) return edge.c && edge.c !== a ? { placing: { a, b: edge.c } } : null;
    if (!line(edge) || edge.a === a || edge.b === a) return null;
    const kind = pointToLineKind(pointAt(model, edge.a), pointAt(model, edge.b));
    if (kind) return { placing: { a, b: edge.a, kind, toLine: edge.name } };
    return pointLine(model, a, edge.name) ? { placeApart: { kind: 'gap', a, b: edge.name } } : null;
  }
  if (!points.length && edges.length === 2 && edges.every(line)) {      // two lines: the angle between them, or the distance when parallel
    const [one, two] = edges, between = angleOf(model, two, one);
    if (Number.isFinite(between) && Math.abs(Math.sin(between * Math.PI / 180)) > 1e-6) return { placeAngle: { first: one.name, second: two.name } };
    const axis = edges.find(edge => edge.t === 'axis'), plain = edges.find(edge => edge.t === 'line');
    if (!Number.isFinite(between) || !lineGap(model, one.name, two.name)) return null;
    return axis && plain ? { placeBetween: { line: plain.name, axis: axis.name } } : { placeApart: { kind: 'between', a: one.name, b: two.name } };
  }
  return null;
}

// The edges joined to `start` end to end, and the points between them: a click-and-a-half for what SolidWorks calls Select Chain. An edge joins another when
// they share an end point (`a`, `b`; a circle has none, so it is its own chain). `parts` (model.made.parts) gives the ends as drawn, so the chain runs through a
// fillet or chamfer that cut the corner (gap audit SK-054: it was left out, and a chain started on it held nothing else). Returns { edges: [name], points: [name] }.
export function chainOf(edges, start, parts = null) {
  const byName = new Map(edges.map(edge => [edge.name, edge])), seen = new Set(), points = new Set();
  const drawn = parts && edges.filter(edge => edge.t === 'line' || edge.t === 'arc').every(edge => parts[edge.name]?.points?.length === 2);
  const ends = edge => (drawn && (edge.t === 'line' || edge.t === 'arc') ? parts[edge.name].points : edge.t === 'circle' || edge.t === 'ellipse' ? [] : edge.t === 'spline' ? [edge.points?.[0], edge.points?.[edge.points.length - 1]] : [edge.a, edge.b]).filter(Boolean);
  const queue = byName.has(start) ? [start] : [];
  while (queue.length) {
    const name = queue.shift();
    if (seen.has(name)) continue;
    seen.add(name);
    const own = byName.get(name);
    if (!own.made) [own.a, own.b].filter(Boolean).forEach(end => points.add(end));      // the corner a fillet cut off goes along when the chain is moved
    for (const end of ends(own)) {
      points.add(end);
      for (const other of edges) if (!seen.has(other.name) && ends(other).includes(end)) queue.push(other.name);
    }
  }
  return { edges: [...seen], points: [...points] };
}

// Audit SK-042/SK-084 (2026-12-08): the tools used lately, newest first, without Select and without repeats (`max` kept).
export function pushRecent(list = [], name, max = 5) {
  if (!name || name === 'select') return list;
  return [name, ...list.filter(item => item !== name)].slice(0, max);
}

// relation: the icon the menu draws beside the row (audit SK-013, the same icons as the marks and the context bar)
// Audit SK-065 (2026-12-08): the extra relations (concentric, coradial, collinear, symmetric, intersection, equal curve length) too, not only the context bar
const relationItems = names => names.map(name => ({ id: `rel:${name}`, label: [...RELATIONS, ...EXTRA_RELATIONS].find(row => row.name === name).label, relation: name, run: { type: 'relation', name } }));

// The items of the menu. `ctx`: { target: { kind: 'point' | 'edge', name, t? } | null, points: [names], edges: [edge rows] (the selection), construction: boolean (the target
// edge is construction), fixed: boolean (the target point is fixed), rules: [{ index, label }] (rules on the target), canUndo, canRedo, snap, tool, origin: the target is the origin }.
export function contextItems(ctx = {}) {
  const { target = null, points = [], edges = [], rules = [] } = ctx;
  const items = [], count = points.length + edges.length;
  const relations = [...applicableRelations(points, edges), ...extraRelations(points, edges).filter(name => name !== 'fix')];      // Fix has its own item
  // Audit SK-042 (2026-12-08): a row of icons on top for the selection, as SolidWorks' context toolbar sits atop its right-click menu: the
  // relations that fit, Smart dimension (ctx.dimension: the selection has one dimension) and Construction for a line
  const quick = [...relationItems(relations),
    ...(ctx.dimension ? [{ id: 'q-dimension', label: 'Smart dimension', icon: 'Ruler', run: { type: 'action', name: 'dimension' } }] : []),
    ...(target?.kind === 'edge' && !ctx.words ? [{ id: 'q-construction', label: ctx.construction ? 'Make normal geometry' : 'Make construction', icon: 'SquareDashed', run: { type: 'action', name: 'construction', arg: target.name } }] : [])];
  if (quick.length) items.push({ id: 'quick-row', label: 'For the selection', row: quick });
  if (target?.kind === 'edge') {
    if (!ctx.words) items.push({ id: 'chain', label: 'Select chain', icon: 'Link', run: { type: 'action', name: 'selectChain', arg: target.name } });
    if (ctx.pattern) items.push({ id: 'edit-pattern', label: 'Edit pattern', icon: 'Grid3x3', run: { type: 'action', name: 'editPattern', arg: ctx.pattern } });      // SK-044: on a copy, or on what is copied
    if (ctx.edit) items.push({ id: 'edit-shape', label: ctx.edit, icon: 'Pencil', run: { type: 'action', name: 'editShape', arg: target.name } });      // a text's words, a polygon's sides
    if (ctx.lost) items.push({ id: 'pick-new-edge', label: 'Pick the new edge', icon: 'Link2', run: { type: 'action', name: 'pickNewEdge', arg: target.name } });      // SK-079
    if (ctx.linked) items.push({ id: 'break-link', label: 'Break link', icon: 'Unlink', run: { type: 'action', name: 'breakLink', arg: target.name } });      // SK-083
    if (!ctx.words) items.push({ id: 'construction', label: ctx.construction ? 'Make normal geometry' : 'Make construction', icon: 'SquareDashed', run: { type: 'action', name: 'construction', arg: target.name } });
  } else if (target?.kind === 'point' && !ctx.origin) {
    items.push({ id: 'fix', label: ctx.fixed ? 'Unfix' : 'Fix', icon: 'Anchor', run: { type: 'action', name: 'fix', arg: target.name } });
  }
  if (ctx.block?.length) items.push(...ctx.block);      // SK-114: a block's copy, or what can be one (SketchBlocks.jsx blockMenu)
  if (relations.length) items.push({ id: 'add-relation', label: count > 1 ? `Add relation (${count} selected)` : 'Add relation', icon: 'Link2', children: relationItems(relations) });
  if (rules.length) items.push({ id: 'relations', label: `Relations (${rules.length})`, icon: 'ListTree', children: rules.map(rule => ({ id: `drop:${rule.index}`, label: `Delete: ${rule.label}`, ...(rule.relation ? { relation: rule.relation } : {}), run: { type: 'action', name: 'removeRule', arg: rule.index } })) });
  if (target && !ctx.origin) { if (items.length) items.push({ rule: true }); items.push({ id: 'delete', label: count > 1 ? `Delete ${count} items` : 'Delete', icon: 'Trash2', key: 'Del', danger: true, run: { type: 'action', name: 'delete' } }); }
  // Recent commands (ctx.recent: [{ name, label }], newest first) and Properties (the panel with the target's numbers)
  if (ctx.recent?.length) items.push({ id: 'recent', label: 'Recent commands', icon: 'History', children: ctx.recent.map(row => ({ id: `recent:${row.name}`, label: row.label, run: { type: 'action', name: 'tool', arg: row.name } })) });
  if (target) items.push({ id: 'properties', label: 'Properties', icon: 'Info', run: { type: 'action', name: 'properties' } });
  if (items.length) items.push({ rule: true });
  items.push({ id: 'select', label: 'Select tool', icon: 'MousePointer2', key: 'Esc', disabled: ctx.tool === 'select', run: { type: 'action', name: 'selectTool' } },
    { id: 'undo', label: 'Undo', icon: 'Undo2', key: 'Ctrl+Z', disabled: !ctx.canUndo, run: { type: 'action', name: 'undo' } },
    { id: 'redo', label: 'Redo', icon: 'Redo2', key: 'Ctrl+Y', disabled: !ctx.canRedo, run: { type: 'action', name: 'redo' } },
    { id: 'fit', label: 'Zoom to fit', icon: 'Expand', key: 'F', run: { type: 'action', name: 'fit' } },
    { id: 'snap', label: ctx.snap ? 'Snap to grid: on' : 'Snap to grid: off', icon: 'Grid3x3', run: { type: 'action', name: 'snap' } },
    { rule: true },
    { id: 'finish', label: 'Finish sketch', icon: 'Check', key: 'Ctrl+Enter', run: { type: 'action', name: 'finish' } },
    { id: 'cancel', label: 'Cancel sketch', icon: 'X', run: { type: 'action', name: 'cancel' } });
  return items;
}
