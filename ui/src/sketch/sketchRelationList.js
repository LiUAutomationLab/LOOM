// Audit SK-015 (2026-12-08): the Relations list in words. It showed the raw MT statements ('dim dx p1 p2 #0') with a Remove button; SolidWorks'
// Display/Delete Relations names each relation and what it holds, says whether it is met, over-defining or dangling, and filters the list.
// Each row here: { index, kind: 'rule' | 'dimension', relation (icon name, or null for a dimension), label ('Horizontal'), entities
// (['L1']), value ('40 mm', or ''), text ('Horizontal: L1'), statement (the MT line, for the tooltip), status }.
// Status: 'conflict' (the solver cannot meet it with the rest), 'redundant' (it repeats what the others already hold), 'dangling' (it names
// a point or shape that is not in the sketch), else 'ok'. Pure, so ui/test-sketch-relation-list.mjs reads it without a browser.
import { ANGLE_DIMS, ORIGIN, ORIGIN_AXES, TOUCH_SIDES, angleLabel, dimensionLabel, edgesOf, pointsOf } from './sketchModel.js';
import { RELATION_LABELS, hasRelationIcon } from './sketchRelationIcons.js';
import { lengthShown } from '../format.js';

// The solver's text of a statement and the file's: the solver leaves out where a value is drawn (`at U V`, `ordinate`) and adds its reason in
// brackets ('... (without it the rest can be met)'). The same statement gives the same key.
export function statementKey(text) {
  return String(text ?? '').replace(/\s*\([^()]*\)\s*$/, '').replace(/\s+at\s+\S+\s+\S+(\s+ordinate)?\s*$/, '').trim().split(/\s+/).join(' ');
}
export const sameStatement = (ours, solver) => statementKey(ours) === statementKey(solver);

const DIM_LABELS = { dx: 'Horizontal distance', dy: 'Vertical distance', distance: 'Distance', gap: 'Gap', between: 'Distance between', radius: 'Radius', diameter: 'Diameter',
  arclength: 'Arc length', arcangle: 'Arc angle', major: 'Major half-axis', minor: 'Minor half-axis', angle: 'Angle', corner: 'Corner angle', anglepts: 'Angle' };
const capital = word => word ? word[0].toUpperCase() + word.slice(1) : word;

// The names a statement holds, in order.
export function relationEntities(item) {
  if (!item) return [];
  if (item.refs) return item.refs.filter((ref, i) => !(item.t === 'tangent' && i > 1 && TOUCH_SIDES.includes(ref)));
  if (item.t === 'raw') return item.text.trim().split(/\s+/).slice(1).filter(word => /^[A-Za-z_][\w.]*$/.test(word) && !['at', 'ordinate', 'cw', 'handle', 'fixed'].includes(word));
  if (item.t === 'symmetric') return [item.a, item.b, item.line];
  return [item.a, item.b, item.c, item.edge].filter(Boolean);
}

// One statement in words: { relation, label, entities, value, text }.
export function describeRelation(model, item, parameters = []) {
  const entities = relationEntities(item);
  if (item.t === 'dim') {
    const label = DIM_LABELS[item.kind] || capital(item.kind);
    const value = item.driven ? 'driven' : ANGLE_DIMS.includes(item.kind) ? angleLabel(model, item, parameters)
      : String(item.value).startsWith('#') ? dimensionLabel(model.dims[Number(String(item.value).slice(1))], parameters) : lengthShown(Number(item.value));     // the one formatter (audit X-001)
    return { relation: null, label, entities, value, text: `${label}: ${entities.join(', ')}${item.driven ? ' (driven)' : ` = ${value}`}` };
  }
  const word = item.t === 'raw' ? item.text.trim().split(/\s+/)[0] : item.t;
  const relation = hasRelationIcon(word) ? word : null, label = RELATION_LABELS[word] || capital(word);
  const text = item.t === 'midpoint' ? `${label}: ${item.a} of ${item.b}${item.c ? ` and ${item.c}` : ''}`
    : item.t === 'online' ? `${label}: ${item.a} on ${item.b}`
      : item.t === 'symmetric' ? `${label}: ${item.a}, ${item.b} about ${item.line}`
        : `${label}: ${entities.join(', ')}`;
  return { relation, label, entities, value: '', text };
}

// The names in the sketch: points, edges, the origin and its axes, and points the solver works out (a fillet's ends, R.p1 of a rectangle).
function knownNames(model) {
  const names = new Set([ORIGIN, ...Object.keys(ORIGIN_AXES), ...pointsOf(model).map(row => row.name), ...edgesOf(model).map(row => row.name), ...Object.keys(model.derived || {})]);
  for (const item of model.items) if (item.name) names.add(item.name);      // fillets, offsets and shorthands own the names under them (f1.t1)
  for (const item of model.items) if (item.t === 'raw') { const words = item.text.trim().split(/\s+/); if (words[1]) names.add(words[1]); }
  return names;
}
const isKnown = (names, name) => names.has(name) || (name.includes('.') && names.has(name.split('.')[0]));

// The rows of the Relations list. `constraints`: the editor's { index, text, kind } rows (sketchTools.constraintRows); `solved`: the
// solver's answer (failed, redundant, culprits).
export function relationRows(model, constraints, solved = null, parameters = []) {
  const failed = solved?.failed || [], redundant = solved?.redundant || [], names = knownNames(model);
  return constraints.map(row => {
    const item = model.items[row.index], said = describeRelation(model, item, parameters);
    const conflict = !solved?.solved && failed.some(text => sameStatement(row.text, text));
    const status = conflict ? 'conflict' : redundant.some(text => sameStatement(row.text, text)) ? 'redundant'
      : item.t !== 'raw' && said.entities.some(name => !isKnown(names, name)) ? 'dangling' : 'ok';
    return { index: row.index, kind: row.kind, ...said, statement: row.text, status };
  });
}

// The list's filters, as SolidWorks has them: All, Dangling, Over-defining (cannot be met, or repeats the others), Selected (holds what is selected).
export const RELATION_FILTERS = [['all', 'All'], ['dangling', 'Dangling'], ['over', 'Over-defining'], ['selected', 'Selected']];
export function filterRelations(rows, filter, selectedNames = []) {
  const chosen = new Set(selectedNames);
  if (filter === 'dangling') return rows.filter(row => row.status === 'dangling');
  if (filter === 'over') return rows.filter(row => row.status === 'conflict' || row.status === 'redundant');
  if (filter === 'selected') return rows.filter(row => row.entities.some(name => chosen.has(name)));
  return rows;
}
export const STATUS_WORDS = { ok: 'Satisfied', conflict: 'Cannot be met with the rest', redundant: 'Over-defining: repeats what the others already hold', dangling: 'Dangling: names a point or shape that is not in the sketch' };

// A solver complaint in words: the statement it names, read as the list reads it ('Vertical distance: p1, p2 = 10 mm'), keeping the
// solver's reason in brackets. Text that matches no statement stays as it came.
export function readableStatement(model, text, writeItem, parameters = []) {
  const index = model.items.findIndex(item => sameStatement(writeItem(item), text));
  if (index < 0) return String(text);
  const reason = /\(([^()]*)\)\s*$/.exec(String(text))?.[1];
  return describeRelation(model, model.items[index], parameters).text + (reason ? ` (${reason})` : '');
}
