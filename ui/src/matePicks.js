// Mate and joint picking (hands-on pass, 2026-12-08): where a click in the 3D view goes while a Mate, Constrain or joint panel is open, what the
// panel starts with, and which typed rows a click makes stale. Pure functions; ModuleForm.jsx and commandMap.js call them.
//
// The part side and the parent side of these mates are each one click: a face, hole or edge on the part that moves (fromPoint, which also fills
// `solid`), then one on the part that stays (toPoint, which also fills `parent`). The body rows are filled by those clicks, not typed.
//
// No imports: commandMap.js reads this file, and moduleCommands.js leads back to commandMap.js through classPresentation.js.
const countPicks = text => (String(text ?? '').match(/Pick\(/g) || []).length;      // as moduleCommands.countPicks

// the frame mates and joints, whose typed axis rows (fromNx ... toNz) a click makes stale (moduleCommands.FRAME_MATE_CLASSES)
const FRAME_MATES = new Set(['MateSolid', 'MateSolids', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint', 'PinSlotJoint', 'UniversalJoint', 'GeneralJoint']);
const CLICK_MATES = new Set(['MateSolid', 'MateFaces', 'Constrain', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint', 'PinSlotJoint', 'UniversalJoint', 'GeneralJoint']);
const short = cls => String(cls || '').split('.').pop();
export const isClickMate = cls => CLICK_MATES.has(short(cls));

// Each side: the body row and the pick row that fills it.
const SIDES = [{ body: 'solid', pick: 'fromPoint' }, { body: 'parent', pick: 'toPoint' }];
const sideOf = port => SIDES.find(side => side.body === port || side.pick === port) || null;

// Hands-on HA-12: the click on a face is what fills the part. With the Part (or Parent) row open, the 3D view takes a face click for that side's
// pick row, so one click fills both rows; the first click used to fill only Part, and the same face had to be clicked again for its face.
export function bodyPickRow(cls, port) {
  if (!isClickMate(cls)) return null;
  const side = SIDES.find(item => item.body === port);
  return side ? side.pick : null;
}

// Hands-on HA-13 and HA-17: the pick row a click goes into, from the row that is open and the body the click landed on (`body`, as the panel writes
// it: cup_1.solid). null: not a click mate, the click goes where it would anyway.
//   - a body row open: its side's pick row (HA-12); a second click there moves that pick (it no longer takes the part out and puts it back, which
//     read as "the click did nothing")
//   - the part's face already picked and a click on another part: it goes on to the parent's face (the user's part picks were replaced before, and
//     the parent became the moving part)
//   - the parent's row open and a click on the part: it moves the part's face (the part cannot be its own parent)
export function mateClickRow(cls, active, values = {}, body = null) {
  if (!isClickMate(cls)) return null;
  const side = sideOf(active);
  if (!side) return null;
  const text = name => String(values?.[name] ?? '').trim(), part = text('solid'), parent = text('parent');
  if (side.pick === 'fromPoint' && body && part && body !== part && countPicks(values.fromPoint) > 0) return 'toPoint';
  if (side.pick === 'toPoint' && body && part && body === part && body !== parent) return 'fromPoint';
  return side.pick;
}

// Hands-on HA-11: a new Mate does not start with its Part or Parent guessed from the newest body or filled from a body left selected by the last
// command: the click on a face fills them, and a filled Part sent the first click to the wrong side. What the command was opened with on purpose
// (`carried`: Quick mates' two picks, a right-click's face) stays.
export function withoutGuessedMateBodies(cls, values = {}, carried = {}) {
  if (!isClickMate(cls)) return values;
  const out = { ...values };
  for (const { body } of SIDES) if (!(body in (carried || {}))) delete out[body];
  return out;
}

// Hands-on HA-19 and HA-15: once a side's point is a clicked face or edge, the kernel takes the frame's axis from what was clicked (a round face
// its axis, a flat face its normal), so the typed axis rows (fromNx ... toNz) say nothing. A new feature does not write their class defaults
// (`fromNz = 1; toNz = 1` sat beside the pick and read as the axis used), and an edit that clicks a face takes the old typed rows out.
export const TYPED_AXIS_ROWS = ['fromNx', 'fromNy', 'fromNz', 'toNx', 'toNy', 'toNz'];
// the same test as moduleCommands.typedAxisUnused, which takes the rows out of the form
const clickedSide = (values, side) => countPicks(values?.[`${side}Point`]) > 0 && /^"?(face|edge)"?$/.test(String(values?.[`${side}Entity`] ?? '').trim());
export function frameChanges(cls, changes = {}, values = {}, inserting = true, bindings = {}) {
  if (!FRAME_MATES.has(short(cls))) return changes;
  const stale = TYPED_AXIS_ROWS.filter(port => clickedSide(values, port.startsWith('from') ? 'from' : 'to'));
  if (!stale.length) return changes;
  const out = { ...changes };
  for (const port of stale) {
    const side = port.startsWith('from') ? 'from' : 'to', clicked = `${side}Point` in out || `${side}Entity` in out;
    if (inserting) delete out[port];
    else if (clicked && String(bindings?.[port] ?? '').trim()) out[port] = null;     // null takes the line out of the file; only when this edit clicked that side
    else if (clicked) delete out[port];
  }
  return out;
}

// Hands-on HA-21: a mate panel reads part, its face, parent, its face (the order the clicks fill them), not part, face, face, parent as the class
// lists its inputs. The rank sorts the panel's steps; any other row, and any other class, ranks alike (0), so their order is left as it was.
const STEP_RANK = { solid: 1, fromPoint: 2, parent: 3, toPoint: 4 };
export const mateStepRank = (cls, port) => (isClickMate(cls) ? STEP_RANK[port] || 0 : 0);

// Constrain's rows that only some mate types read (gap audit 2026-12-13): the others are left out of the panel, unless the file already gives one.
const KIND_ROWS = { distance: ['distance', 'limitDistance'], maxDistance: ['limitDistance'], angle: ['angle', 'limitAngle'], maxAngle: ['limitAngle'],
  about: ['angle'], lockTurn: ['concentric'], more: ['symmetric', 'width'] };
export function mateRowUnused(cls, port, values = {}) {
  if (port === 'solids' && isClickMate(cls)) return !/Pick\(|\w/.test(String(values.solids ?? '').replace(/\s/g, ''));      // the bodies that move along: the app fills it for a part of a group
  if (short(cls) !== 'Constrain' || !KIND_ROWS[port] || String(values[port] ?? '').trim()) return false;
  const kind = String(values.kind ?? '').trim().replace(/^"|"$/g, '') || 'coincident';
  return !(/^\w+$/.test(kind) && KIND_ROWS[port].includes(kind)) && /^\w+$/.test(kind);
}

// Constrain goes onto a part (parent, its face), a plane (toPlane) or an axis (toLine). The class can say none is required; the panel asks for the part's
// face, the usual target, until a plane or an axis is chosen instead (AS-069, AS-070).
const INSTEAD = ['toPlane', 'toLine'];
export function withMateTarget(cls, info) {
  if (short(cls) !== 'Constrain' || !info?.parameters?.some(row => INSTEAD.includes(row.name))) return info;
  return { ...info, parameters: info.parameters.map(row => (row.name === 'parent' || row.name === 'toPoint' ? { ...row, required: true, unless: INSTEAD } : row)) };
}
// Whether a row still has to be filled: `unless` names the inputs that answer it in its place.
export const instead = (row, values = {}) => [].concat(row?.unless || []).some(name => String(values[name] ?? '').trim() !== '');
