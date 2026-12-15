// Data for the 3D view's Browser tree: what the model contains, in the order a CAD browser lists it.
// A pure projection of the evaluated preview; it never edits the MT source.
import { VIEW_PRESETS } from './namedViews.js';

// groups: preview output groups; hidden: Set of manually hidden output keys; steps: timeline steps;
// position: timeline position (steps.length means the whole model); parameters: configuration parameters.
export function browserSections({ groups = [], hidden = new Set(), steps = [], position = steps.length, parameters = [], savedViews = [] } = {}) {
  const rows = groups.map(group => ({ key: group.key, label: group.label, count: group.count, visible: !hidden.has(group.key),
    colours: group.colours || [], material: group.material || '', solids: group.solids || 0 }));
  // Bodies are solids and surfaces, as the status bar counts them. An output that is a point, a plane, a profile or a curve is no body: it has
  // its row, with the eye, under Reference (the user, 2026-12-12: "why does plane appear in bodies?").
  const bodies = rows.filter(row => row.solids > 0), shapes = rows.filter(row => !row.solids);
  const features = steps.map(step => ({
    key: step.key, label: step.label, index: step.index, count: step.count,
    state: step.index < position ? 'built' : 'pending',
  }));
  return {
    bodyCount: bodies.reduce((sum, body) => sum + body.solids, 0),
    bodies,
    shapes,
    features,
    parameters: parameters.filter(row => row?.name).map(row => ({ name: row.name, type: row.type || '' })),
    views: { presets: VIEW_PRESETS.map(row => ({ id: row.id, label: row.label })), saved: savedViews.map(row => row.name) },
  };
}

export function bodiesLabel(count) {
  return `${count} ${count === 1 ? 'body' : 'bodies'}`;
}
