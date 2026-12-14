// The helper's "Do it with me": a checklist from a ribbon button's own record (mtstudio/studio/help_guide.py), ticked off as the person works.
// Pure rules, so they are tested without a browser; HelpBot.jsx shows the list and feeds it the page's events.
//
// A guide is { title, steps: [{ text, done_when?: { event, label? }, show? }] }. Its state is the guide plus `done` (one true/false per step).

/** A fresh checklist: nothing done yet. */
export function startGuide(guide) {
  return { ...guide, done: guide.steps.map(() => false), finished: false };
}

/** The checklist after a page event: 'mt-ribbon-run' with the button's label ticks the step waiting for it; 'mt-feature-added' finishes the list
 *  (the feature is in, so every step before it was done). Any other event, or a label of another button, changes nothing. */
export function onEvent(state, type, detail = {}) {
  if (!state || state.finished) return state;
  const done = [...state.done];
  let changed = false;
  state.steps.forEach((step, index) => {
    const wanted = step.done_when;
    if (done[index] || !wanted || wanted.event !== type) return;
    if (wanted.label && String(wanted.label).toLowerCase() !== String(detail.label || '').toLowerCase()) return;
    done[index] = true; changed = true;
  });
  if (type === 'mt-feature-added' && changed) done.fill(true);
  if (!changed) return state;
  return { ...state, done, finished: done.every(Boolean) };
}

/** The person ticks (or unticks) a step by hand; ticking the last one finishes the list. */
export function toggle(state, index) {
  if (!state || index < 0 || index >= state.steps.length) return state;
  const done = [...state.done];
  done[index] = !done[index];
  return { ...state, done, finished: done.every(Boolean) };
}

/** The step to do now: the first not done (-1 when all are). */
export const current = state => (state ? state.done.indexOf(false) : -1);
