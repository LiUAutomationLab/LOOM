// Audit SK-016 (2026-12-08): ways out of a conflict, as SolidWorks' SketchXpert offers them. When the relations cannot all be met the solver
// names the ones whose removal lets the rest be met (editor state `culprits`), but the change that caused it stayed and nothing was offered.
// Here: the choices (undo the last change; make a culprit dimension driven; remove a culprit relation), each tried by the solver, and only
// those that solve are offered. Pure apart from the `solve` passed in, so ui/test-sketch-repair.mjs runs it with a stand-in solver.
import { addDriven, removeRule } from './sketchModel.js';
import { describeRelation, sameStatement } from './sketchRelationList.js';

// The choices, not yet tried: [{ id, kind: 'undo' | 'driven' | 'remove', label, model }]. `previous`: the sketch before the last change (the
// undo history's top), or null. `culprits`: the solver's statements, the likeliest first.
export function repairChoices(model, previous, culprits = [], { writeItem, parameters = [], limit = 3 } = {}) {
  const out = [];
  if (previous) out.push({ id: 'undo', kind: 'undo', label: 'Undo the last change', model: previous });
  const seen = new Set();
  for (const text of culprits) {
    if (out.length >= limit + (previous ? 1 : 0)) break;
    const index = model.items.findIndex(item => sameStatement(writeItem(item), text));
    if (index < 0 || seen.has(index)) continue;
    seen.add(index);
    const item = model.items[index], said = describeRelation(model, item, parameters).text;
    if (item.t === 'dim' && !item.driven) {      // driven: it still shows the measurement, as Make reference does, and holds nothing
      const fields = Object.fromEntries(['kind', 'a', 'b', 'c', 'edge', 'at', 'ordinate'].filter(key => item[key] !== undefined).map(key => [key, item[key]]));
      out.push({ id: `driven:${index}`, kind: 'driven', label: `Make driven: ${said}`, index, model: addDriven(removeRule(model, index), fields) });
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
