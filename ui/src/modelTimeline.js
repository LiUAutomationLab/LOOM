import { previewOutputGroups } from './previewOutputs.js';

// The history timeline replays a model in evaluation order. A step is one
// module output (producer instance + port). The wireframe lists rows in the order
// the evaluator produced them, so the first appearance of each output is its step.
// This is a view projection only: it never changes the MT source or evaluation.
export function timelineSteps(wire) {
  return previewOutputGroups(wire).map((group, index) => ({ ...group, index }));
}

// Output keys that a timeline positioned after `position` steps keeps hidden.
// position === steps.length (or null) means the whole model is shown.
export function timelineHiddenKeys(steps, position) {
  if (position === null || position === undefined || position >= steps.length) return new Set();
  return new Set(steps.filter(step => step.index >= Math.max(0, position)).map(step => step.key));
}

export function clampTimelinePosition(position, stepCount) {
  if (!Number.isFinite(position)) return stepCount;
  return Math.min(stepCount, Math.max(0, Math.trunc(position)));
}

// Combine the user's manual output visibility with the timeline cut-off.
export function mergeHiddenOutputs(manual, steps, position) {
  const cut = timelineHiddenKeys(steps, position);
  return cut.size ? new Set([...manual, ...cut]) : manual;
}
