// What the status bar says while the code on screen is not the model on screen. It must never claim a model that is not there:
// "last valid model shown" only when a 3D view is on screen and holds a build (2026-12-13).
export const hasSolids = build => Boolean(build?.wireframe && ['meshes', 'curves', 'edges', 'points'].some(kind => build.wireframe[kind]?.length));

export function pendingWords({ error = false, seen = true, built = false }) {
  const state = error ? 'The code has an error' : 'Edit not built yet';
  return seen && built ? `${state}: last valid model shown` : error && seen ? `${state}: nothing to show yet` : state;
}
