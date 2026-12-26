// "Get started" on the Start page: a short checklist that ticks itself off as you do each thing (VS Code's walkthroughs).
// The steps and the saved state live here, pure; useWalkthrough.js feeds it the events and Walkthrough.jsx draws it.

export const STEPS = [
  { id: 'ask', title: 'Ask the Chat to build a part', hint: 'Make a new file. The Chat opens beside it: say what you need, with the sizes.', tutorial: null },
  { id: 'open', title: 'Open a model', hint: 'Click one under Featured, or press Ctrl+K and type its name.', tutorial: 't0' },
  { id: 'change', title: 'Change something', hint: 'Edit a value in the Inspect panel or a parameter in the code: the whole model follows.', tutorial: 't0' },
  { id: 'sketch', title: 'Draw a sketch', hint: 'Sketch > New sketch, pick a plane, draw a closed shape and press Finish.', tutorial: 't7' },
  { id: 'feature', title: 'Make it solid', hint: 'Select the sketch and use Extrude (E). Every feature is one line of MT.', tutorial: 't7' },
  { id: 'code', title: 'Read the line it wrote', hint: 'Switch to Code or Split and click a feature: the statement that made it is selected.', tutorial: 't7' },
  { id: 'save', title: 'Save your model', hint: 'Ctrl+S. Once its history is started (Agentic > Versions), each save also keeps a version of the project.', tutorial: null },
];

const KEY = 'mt-walkthrough.v1';
const IDS = new Set(STEPS.map(step => step.id));

export function readWalkthrough(storage) {
  try {
    const data = JSON.parse(storage?.getItem(KEY) || '{}');
    const done = {};
    for (const [id, at] of Object.entries(data.done || {})) if (IDS.has(id) && Number.isFinite(at)) done[id] = at;
    return { done, dismissed: Boolean(data.dismissed) };
  } catch { return { done: {}, dismissed: false }; }
}

export function saveWalkthrough(storage, state) {
  try { storage?.setItem(KEY, JSON.stringify(state)); } catch { /* storage blocked: the list starts again next visit */ }
}

// A step is done once; doing it again changes nothing (so the same state object comes back and nothing re-renders).
export function markStep(state, id, now = Date.now()) {
  if (!IDS.has(id) || state.done[id]) return state;
  return { ...state, done: { ...state.done, [id]: now } };
}

export const dismissWalkthrough = (state, dismissed = true) => state.dismissed === dismissed ? state : { ...state, dismissed };
export const resetWalkthrough = () => ({ done: {}, dismissed: false });

export function progress(state) {
  const done = STEPS.filter(step => state.done[step.id]).length;
  return { done, total: STEPS.length, finished: done === STEPS.length, next: STEPS.find(step => !state.done[step.id]) || null };
}
