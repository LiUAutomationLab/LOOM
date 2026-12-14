// Opening a saved study in its workspace (StudiesDialog -> App -> the workspace). The dialog sends `mt-study-open`; App opens the
// model and the panel; a workspace that loads later (Optimise) takes what it should show from here once, by model path.
const pending = new Map();

export function setPendingStudy(path, detail) {
  if (!path) return;
  pending.set(path, detail);
  window.dispatchEvent(new CustomEvent('mt-study-pending', { detail: { path } }));   // a workspace already showing this model picks it up now
}
export function takePendingStudy(path) { const detail = pending.get(path); pending.delete(path); return detail; }

// The settings a workspace starts from, read from a study record (mtstudio/studio/studio_studies.py builds them).
export function flightLaunch(record) {
  const v = record?.values || {}, number = value => (value && typeof value === 'object' ? value.value : value);
  const launch = { speed: number(v.velocity), angle: number(v.angle), height: number(v.height), elevator: number(v.elevator), duration: number(v.duration) };
  return Object.fromEntries(Object.entries(launch).filter(([, value]) => typeof value === 'number'));
}

export function openStudy(record) {
  window.dispatchEvent(new CustomEvent('mt-study-open', { detail: { record } }));
}
