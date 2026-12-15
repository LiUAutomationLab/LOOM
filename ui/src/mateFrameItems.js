// "Save pick as a frame" on a mate's row (Audit AS-010 round 3, 2026-12-09). A mate picked on a face keeps a point, Pick(x, y, z, ...) (now with
// the name of the step that made the face); a frame (JointOrigin) on the part names that place on the part itself, so other mates can snap to it
// and the mate reads it. The server's joint.pick_frame writes the JointOrigin and points the mate at it (mtstudio/studio/pick_names.py).
const picked = text => /^\s*Pick\(/.test(String(text ?? ''));
const reads = text => /^\s*[A-Za-z_]\w*\.[A-Za-z_]\w*\s*$/.test(String(text ?? ''));

// The menu rows for a module: one per side whose point is a pick on a part (its target on the parent, its own point on the part it moves).
export function mateFrameItems(module = {}) {
  const own = module.bindings || {}, items = [];
  if (picked(own.toPoint) && reads(own.parent))     // on a part that joints move the server says why not (pick_names.pick_frame)
    items.push({ id: 'frame-to', label: `Save target pick as a frame on ${String(own.parent).split('.')[0]}`, icon: 'Crosshair', run: { type: 'command', command: 'joint.pick_frame', params: { name: module.name, side: 'to' } } });
  if (picked(own.fromPoint) && reads(own.solid))
    items.push({ id: 'frame-from', label: `Save part pick as a frame on ${String(own.solid).split('.')[0]}`, icon: 'Crosshair', run: { type: 'command', command: 'joint.pick_frame', params: { name: module.name, side: 'from' } } });
  return items.length ? [...items, { rule: true }] : [];
}
