import { removedMaterial, newFaces } from './previewDiff.js';
import { differenceNote, volumeText } from './previewDifference.js';
import { placeNote } from './viewFreeArea.js';

// Draws what previewDiff.js finds while a feature panel previews a change: the material taken away as red translucent columns, new or changed surfaces as a green tint over the
// new mesh, and a one-line note that says it is an estimate. `apply(before, after)` takes the mesh rows from before the panel opened and the rows now drawn; `clear()` takes it all away.
const BIG = 250000;   // above this many triangles the comparison is skipped: it would stall the view

export function createPreviewTint({ THREE, scene, container, meshes, units = () => 'mm' }) {   // units: the document's length unit, for the volumes in the note
  const removedMaterialGl = new THREE.MeshBasicMaterial({ color: 0xff3347, transparent: true, opacity: 0.4, depthWrite: false });
  const freshMaterial = new THREE.MeshBasicMaterial({ color: 0x2fe0a5, transparent: true, opacity: 0.42, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, depthWrite: false, side: THREE.DoubleSide });
  const addedMaterialGl = new THREE.MeshBasicMaterial({ color: 0x2fe0a5, transparent: true, opacity: 0.45, depthWrite: false, side: THREE.DoubleSide });
  removedMaterialGl.side = THREE.DoubleSide;
  const box = new THREE.BoxGeometry(1, 1, 1);
  let columns = null;
  const tinted = [];   // overlay meshes on the new bodies
  const note = document.createElement('div');
  note.className = 'preview-tint-note'; note.style.display = 'none'; note.setAttribute('role', 'status');
  container.appendChild(note);

  // HA-14 (2026-12-08): the note is centred in the part of the view the Browser and the command panel leave free, not behind them
  const show = () => { note.style.display = ''; placeNote(note, container); };

  const exact = [];   // the server's removed and added solids (applyDifference), drawn in place of the estimate
  const clearEstimate = () => {
    if (columns) { columns.removeFromParent(); columns.dispose?.(); columns = null; }
    // the tint shares the body's position buffer: detach it first, or dispose() frees it on the GPU under the body (drawn black or stale on some drivers)
    while (tinted.length) { const item = tinted.pop(); item.removeFromParent(); item.geometry.deleteAttribute('position'); item.geometry.dispose(); }
  };
  const clear = () => {
    clearEstimate();
    while (exact.length) { const item = exact.pop(); item.removeFromParent(); item.geometry.dispose(); }
    note.style.display = 'none';
  };

  // The exact answer (previewDifference.js readDifference) replaces the estimate: the material the change takes away as a red solid, the material it adds as a green one, and the surfaces that are new (a hole's wall) as a green tint over the body.
  const applyDifference = difference => {
    if (!difference) return;
    clearEstimate();
    while (exact.length) { const item = exact.pop(); item.removeFromParent(); item.geometry.dispose(); }
    for (const [mesh, material, order] of [[difference.removed, removedMaterialGl, 27], [difference.added, addedMaterialGl, 27], [difference.faces, freshMaterial, 28]]) {
      if (!mesh) continue;
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.BufferAttribute(mesh.positions, 3));
      geometry.setIndex(new THREE.BufferAttribute(mesh.index, 1));
      const solid = new THREE.Mesh(geometry, material);
      solid.renderOrder = order; solid.raycast = () => {}; solid.frustumCulled = false;
      scene.add(solid); exact.push(solid);
    }
    const text = exact.length || difference.moves?.length ? differenceNote(difference, units()) : null;   // a move has no material to draw, only its note (HA-14)
    if (!text) { note.style.display = 'none'; return; }
    note.textContent = text;
    note.title = 'Red: material the change takes away. Green: material it adds, and the faces it makes new. All are the exact difference of the solids before and after, worked out by the kernel.';
    show();
  };

  const apply = (before, after) => {
    clear();   // the estimate: shown at once, and replaced by applyDifference when the kernel's exact answer arrives
    const count = rows => rows.reduce((sum, row) => sum + (row.triangles?.length || 0), 0);
    if (!before?.length || !after?.length || count(before) + count(after) > BIG) return;
    const removed = removedMaterial(before, after, { count: 72 }), fresh = newFaces(before, after);
    const parts = [];
    if (removed?.columns.length) {
      const { grid } = removed, list = removed.columns.slice(0, 40000);
      columns = new THREE.InstancedMesh(box, removedMaterialGl, list.length);
      const m = new THREE.Matrix4(), position = new THREE.Vector3(), size = new THREE.Vector3(), q = new THREE.Quaternion();
      list.forEach((c, k) => {
        const model = [0, 0, 0], extent = [0, 0, 0];
        model[grid.u] = grid.origin[0] + (c.i + 0.5) * grid.cell; extent[grid.u] = grid.cell;
        model[grid.v] = grid.origin[1] + (c.j + 0.5) * grid.cell; extent[grid.v] = grid.cell;
        model[grid.axis] = (c.t0 + c.t1) / 2; extent[grid.axis] = c.t1 - c.t0;
        position.set(model[0], model[2], -model[1]); size.set(extent[0], extent[2], extent[1]);   // the scene's axes are (x, z, -y) of the model's
        columns.setMatrixAt(k, m.compose(position, q, size));
      });
      columns.instanceMatrix.needsUpdate = true; columns.renderOrder = 27; columns.frustumCulled = false; columns.raycast = () => {};
      scene.add(columns);
      parts.push(`takes away about ${volumeText(removed.volume, units())}`);
    }
    let faces = 0;
    for (const [id, ranges] of fresh) {
      const mesh = meshes().get(id), index = mesh?.geometry.index;
      if (!index) continue;
      const total = ranges.reduce((sum, r) => sum + (r.end - r.start), 0), subset = new Uint32Array(total * 3);
      let at = 0;
      for (const r of ranges) { subset.set(index.array.subarray(r.start * 3, r.end * 3), at); at += (r.end - r.start) * 3; }
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', mesh.geometry.attributes.position);
      geometry.setIndex(new THREE.BufferAttribute(subset, 1));
      const overlay = new THREE.Mesh(geometry, freshMaterial);
      overlay.renderOrder = 26; overlay.raycast = () => {}; overlay.frustumCulled = false;
      mesh.add(overlay); tinted.push(overlay); faces += ranges.length;
    }
    if (faces) parts.push(`${faces} new or changed ${faces === 1 ? 'face' : 'faces'}`);
    if (!parts.length) return;
    note.textContent = `Preview: ${parts.join(' · ')} (estimate)`;
    note.title = 'Red: material the change takes away (columns, one grid cell wide). Green: surfaces that are new or were changed. Worked out in the browser by sampling, not by a Boolean.';
    show();
  };

  return { apply, applyDifference, clear, dispose: () => { clear(); note.remove(); box.dispose(); removedMaterialGl.dispose(); addedMaterialGl.dispose(); freshMaterial.dispose(); } };
}
