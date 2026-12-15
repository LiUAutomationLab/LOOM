// One click on the part in the 3D view, for a command that has no panel open: `options` as in mt-pick-points (only, snap). `taken` gets the pick;
// `over` is called when it ends, taken or left with Esc. Returns a function that ends it.
export function pickOnce(options, taken, over = () => {}) {
  const aim = on => window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: on ? { active: true, ...options } : { active: false } }));
  let open = true;
  const end = () => {
    if (!open) return;
    open = false;
    window.removeEventListener('mt-point-picked', got); window.removeEventListener('keydown', key);
    aim(false); over();
  };
  const got = event => { const detail = event.detail || {}; end(); taken(detail); };
  const key = event => { if (event.key === 'Escape') end(); };
  window.addEventListener('mt-point-picked', got); window.addEventListener('keydown', key);
  aim(true);
  return end;
}
