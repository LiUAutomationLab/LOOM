// A plain picture of the 3D view exactly as it is (nothing reframed, nothing hidden) for a bug report, so a session reviewing it sees what the
// student saw. Resolves to a small JPEG data URL, or '' when there is no 3D view on screen (Code or Sketch view, or no model open) or it takes
// too long. The capture itself is read straight off the canvas already on screen (ThreeWireframe's own 'mt-view-command' handler); nothing is
// sent anywhere by this call — that only happens if the report is saved and shared.
export function captureViewSnapshot(timeoutMs = 700) {
  return new Promise(resolve => {
    let settled = false;
    const done = url => { if (settled) return; settled = true; resolve(url || ''); };
    window.setTimeout(() => done(''), timeoutMs);
    try { window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'snapshot', done } })); }
    catch { done(''); }
  });
}
