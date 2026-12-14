// The 3D camera of each open file, kept while the file is open (hands-on HS-11, HS-02, 2026-12-08).
// The 3D view (ThreeScene) is made again whenever its model is briefly empty or reloading (a preview build that failed, a reload, a changed
// antialias setting), and a new view fitted the whole model: with a command open, the camera jumped between two edge picks and the next clicks
// missed. The view now takes the camera it had from here, and fits only when the file has none: when it is opened. The workspace forgets a file's
// camera when the file is closed.

const kept = new Map();

// pose: { position, target } (scene metres, arrays), and for the orthographic camera its zoom and half height
export function keepCamera(key, pose) {
  if (key && pose?.position && pose?.target) kept.set(key, pose);
}
export function keptCamera(key) {
  return (key && kept.get(key)) || null;
}
export function forgetCamera(key) {
  kept.delete(key);
}

// HS-11, HS-02: the view a finished feature asks for (Preferences > When a feature is added) waits for the build; it is dropped when a command
// panel is open by then (Apply keeps it open, or the next command was started): the camera stays still while picking.
export function featureViewHeld(view, panelOpen) {
  return Boolean(view?.feature && panelOpen);
}
