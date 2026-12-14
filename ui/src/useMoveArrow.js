// The arrow of a move or a step (tool guide audit batch F, 2026-12-09; PlacementRows.jsx sends `mt-move-arrow` { module, direction, length }): it
// starts at the middle of the body being moved or patterned, so the 3D view's growth arrow (`mt-direction-arrow`, dragged as an Extrude's is)
// stands on the body. The workspace on screen answers; a body with no mesh of its own starts the arrow at the origin.
import { useEffect, useRef } from 'react';

// The middle of the bounds of the mesh made by module `name`, or null. `links`: sourceLinks.byKey (key -> object id); `meshes`: wireframe meshes.
export function bodyMiddle(name, links, meshes = []) {
  const id = name && links?.get?.(`body:algorithm.${name}`);
  const mesh = id !== undefined && id !== null ? meshes.find(row => row.id === id) : null;
  const box = mesh?.bounds;
  return Array.isArray(box) && box.length === 6 ? [0, 1, 2].map(axis => (box[axis] + box[axis + 3]) / 2) : null;
}

export function useMoveArrow({ active, meshes, links }) {
  const now = useRef({ meshes, links }); now.current = { meshes, links };
  useEffect(() => {
    if (!active) return undefined;
    const onArrow = event => {
      const detail = event.detail;
      if (!detail?.direction) { window.dispatchEvent(new CustomEvent('mt-direction-arrow', { detail: null })); return; }
      const origin = bodyMiddle(detail.module, now.current.links, now.current.meshes) || [0, 0, 0];
      const size = Math.hypot(...detail.direction), way = detail.direction.map(value => value / (size || 1));
      window.dispatchEvent(new CustomEvent('mt-direction-arrow', { detail: { origin, direction: way, normal: way, length: Number(detail.length) > 0 ? Number(detail.length) : null, signed: false } }));
    };
    window.addEventListener('mt-move-arrow', onArrow);
    return () => window.removeEventListener('mt-move-arrow', onArrow);
  }, [active]);
}
