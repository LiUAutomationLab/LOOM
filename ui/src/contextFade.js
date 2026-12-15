// Edit in context (audit AS-025, 2026-12-08): while a component is edited in context the other parts are drawn see-through, as SolidWorks draws
// them, so the part being edited stands out and the others can still be picked for references.
//   mt-context-fade  detail: { keep: [mesh id] } | null   fade every mesh but these, or put them all back
// A rebuild replaces meshes, so while a fade is on it is put on again on new meshes (a light check twice a second).

export const FADED_OPACITY = 0.18;

/** Fade a mesh (its own material) or put it back; returns whether anything changed. */
export function fadeMesh(mesh, faded) {
  const material = mesh?.material;
  if (!material || Array.isArray(material)) return false;
  const was = mesh.userData.contextFade;
  if (faded && (!was || material.opacity !== FADED_OPACITY)) {      // again when a redraw gave it its own look back
    mesh.userData.contextFade = { transparent: material.transparent, opacity: material.opacity, depthWrite: material.depthWrite };
    Object.assign(material, { transparent: true, opacity: FADED_OPACITY, depthWrite: false });
    material.needsUpdate = true;
    return true;
  }
  if (!faded && was) {
    Object.assign(material, was);
    material.needsUpdate = true;
    delete mesh.userData.contextFade;
    return true;
  }
  return false;
}

/** Apply a fade to every mesh: those in `keep` solid, the rest faded (keep null: all solid). Returns how many changed. */
export function applyFade(meshes, keep) {
  const kept = keep ? new Set(keep) : null;
  let changed = 0;
  for (const [id, mesh] of meshes) if (fadeMesh(mesh, Boolean(kept) && !kept.has(id))) changed += 1;
  return changed;
}

export function attachContextFade({ meshes, wake = () => {} }) {
  let keep = null, timer = null;
  const refresh = () => { if (applyFade(meshes(), keep)) wake(); };
  const onFade = event => {
    keep = Array.isArray(event.detail?.keep) ? event.detail.keep.map(String) : null;
    refresh();
    if (keep && !timer) timer = window.setInterval(refresh, 500);
    if (!keep && timer) { window.clearInterval(timer); timer = null; }
  };
  window.addEventListener('mt-context-fade', onFade);
  return {
    dispose() {
      window.removeEventListener('mt-context-fade', onFade);
      if (timer) window.clearInterval(timer);
      keep = null; applyFade(meshes(), null);
    },
  };
}
