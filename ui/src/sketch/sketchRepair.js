// Audit SK-016 (2026-12-08): ways out of a conflict, as SolidWorks' SketchXpert offers them. When the relations cannot all be met the solver
// names the ones whose removal lets the rest be met (editor state `culprits`), but the change that caused it stayed and nothing was offered.
// Here: the choices (undo the last change; make a culprit dimension driven; remove a culprit relation), each tried by the solver, and only
// those that solve are offered. Pure apart from the `solve` passed in, so ui/test-sketch-repair.mjs runs it with a stand-in solver.
import { removeRule } from './sketchModel.js';
import { toDriven } from './sketchDimBox.js';      // with everything the size measured to: a 25 mm rim gap became a 40 mm centre distance (gap audit 2026-12-13)
import { describeRelation, sameStatement } from './sketchRelationList.js';

/** How the red bar says it; while the card with the ways out is open the bar is left out, so it is said once. */
export const CONFLICT = 'These relations cannot all be met:';

// The choices, not yet tried: [{ id, kind: 'undo' | 'driven' | 'remove', label, model }]. `previous`: the sketch before the last change (the
// undo history's top), or null. `culprits`: the solver's statements, the likeliest first.
export function repairChoices(model, previous, culprits = [], { writeItem, parameters = [], limit = 3, offers = [] } = {}) {
  const out = [];
  if (previous) out.push({ id: 'undo', kind: 'undo', label: 'Undo the last change', model: previous });
  // SK-071: two circles that cannot touch the way they are drawn can on the other side: [{ text: the rule, instead: the rule to write }]
  for (const { text, instead } of offers) {
    const index = model.items.findIndex(item => sameStatement(writeItem(item), text)), side = instead.trim().split(/\s+/).pop();
    if (index < 0 || !['inside', 'outside'].includes(side)) continue;
    out.push({ id: `side:${index}`, kind: 'side', label: `Let them touch ${side} each other`, index, model: { ...model, items: model.items.map((item, i) => i === index ? { ...item, refs: instead.trim().split(/\s+/).slice(1) } : item) } });
  }
  const seen = new Set();
  for (const text of culprits) {
    if (out.length >= limit + (previous ? 1 : 0) + offers.length) break;
    const index = model.items.findIndex(item => sameStatement(writeItem(item), text));
    if (index < 0 || seen.has(index)) continue;
    seen.add(index);
    const item = model.items[index], said = describeRelation(model, item, parameters).text;
    if (item.t === 'dim' && !item.driven) {      // driven: it still shows the measurement, as Make reference does, and holds nothing
      out.push({ id: `driven:${index}`, kind: 'driven', label: `Make driven: ${said}`, index, model: toDriven(model, index) });
    } else out.push({ id: `remove:${index}`, kind: 'remove', label: `Remove ${said}`, index, model: removeRule(model, index) });
  }
  return out;
}

// Each choice solved, one after another; those that come back solved, with the answer (its `samples` draw the preview). A choice whose
// solve fails or throws is left out.
export async function tryRepairs(choices, solve) {
  const out = [];
  for (const choice of choices) {
    let result = null;
    try { result = await solve(choice.model); } catch { result = null; }
    if (result?.solved) out.push({ ...choice, result });
  }
  return out;
}
