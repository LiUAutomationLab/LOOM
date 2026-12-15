import { api } from './model.js';

// A drawing of the model as it stood after one step: prepared, welded, machined (gap audit TR-043; mtstudio/studio/drawing_stage.py).
export const stageRequest = (path, step) => ({ subject_path: path, after: step });

/** The menu row of a feature that is built; a file that is not saved in the library, and a suppressed feature, have none. */
export const stageItems = (module, path) => (path && module && !module.suppressed ? [{ id: 'drawStage', label: 'New drawing at this step' }] : []);

export async function drawStage(path, step) {
  const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
  try {
    const made = await api('/api/drawings/new', { method: 'POST', body: JSON.stringify(stageRequest(path, step)) });
    fire('mt-hint', { text: `Made ${made.source_path}: the model after ${step}.` });
    try { localStorage.setItem('mt-drawing.selected', made.source_path); } catch { /* the list still shows it */ }
    try { localStorage.setItem('mt-docs.page', 'drawing'); localStorage.setItem('mt-docs.path', made.source_path); } catch { /* the event below still shows it */ }
    fire('mt-workspace-change', { space: 'documents' });   // opened for the first time it reads the two names kept above; open before, it hears the events
    window.setTimeout(() => { fire('mt-docs', { page: 'drawing' }); fire('mt-drawing-open', { path: made.source_path }); }, 150);
  } catch (error) { fire('mt-hint', { text: `No drawing made: ${error.message}` }); }
}
