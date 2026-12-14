// What motion a mate leaves its part, in degrees of freedom and plain words (Audit AS-013, 2026-12-08): "1 DOF left: turns about Z".
// The Browser's part tags said fixed / mated / placed / free; the class's knowledge `leaves` line said the motion in prose but was never
// shown. Now a mated part's tag and a mate's row say how many motions are left and which, as SolidWorks' (-) and Onshape's DOF readout do.
// The count is the motion the mate's type allows (a revolute joint turns, whatever its angle input is now); a MateSet works its own out
// (its freedom output), so it is named, not counted here.

const AXES = { '1,0,0': 'X', '-1,0,0': 'X', '0,1,0': 'Y', '0,-1,0': 'Y', '0,0,1': 'Z', '0,0,-1': 'Z' };

// The axis a mate's frame is along, when its parent axis is typed as plain numbers (toNx, toNy, toNz = 0, 0, 1 is Z); else ''.
export function axisWord(bindings = {}) {
  const parts = ['toNx', 'toNy', 'toNz'].map(port => String(bindings[port] ?? '').trim());
  if (!parts.every(text => /^-?\d+(\.\d+)?$/.test(text))) return '';
  return AXES[parts.map(Number).join(',')] || '';
}

const KINDS = {
  RigidJoint: [0, 'fixed to its parent'], Ground: [0, 'fixed where it is drawn'], GroundSolid: [0, 'fixed where it is drawn'],
  RevoluteJoint: [1, 'turns about {axis}'], SliderJoint: [1, 'slides along {axis}'], ScrewJoint: [1, 'turns and advances along its axis'],
  CylindricalJoint: [2, 'turns about and slides along {axis}'], PinSlotJoint: [2, 'turns about the pin and slides along the slot'],
  BallJoint: [3, 'tilts and spins about the ball centre'], PlanarJoint: [3, 'slides over the plane and turns about its normal'],
  MateSolid: [2, 'turns about and slides along {axis}'], MateSolids: [2, 'turns about and slides along {axis}'], MateFaces: [3, 'slides over the face and turns about its normal'],
  GearCoupling: [1, 'turns with its driver'], RackPinion: [1, 'moves with its driver'], CamFollower: [1, 'slides with the cam'],
  UniversalJoint: [2, 'turns about two crossed axes'], PathMate: [1, 'runs along its path'],   // AS-009 round 3
};
const CONSTRAIN = { coincident: [3, 'slides over the face and turns about its normal'], distance: [3, 'slides over the face and turns about its normal, at the gap'],
  angle: [4, 'slides freely and turns about one axis'], parallel: [4, 'slides freely and turns about the face normal'], perpendicular: [4, 'slides freely and turns about one axis'],
  tangent: [4, 'rolls and slides on the round face'], concentric: [2, 'turns about and slides along the shared axis'],
  symmetric: [3, 'slides over the mirrored face and turns about its normal'], width: [3, 'slides along the slot and turns about its normal'],
  profileCentre: [1, 'turns about the face normal'], limitDistance: [3, 'slides over the face and turns, the gap within its range'],
  limitAngle: [4, 'slides freely and turns within its angle range'], insert: [1, 'turns about the shared axis'], flush: [3, 'slides over the face and turns about its normal'] };
const AS_BUILT = { revolute: [1, 'turns about its axis line'], slider: [1, 'slides along its axis line'] };
const ORIGIN = { rigid: [0, 'fixed to its parent'], revolute: [1, 'turns about {axis}'], slider: [1, 'slides along {axis}'], cylindrical: [2, 'turns about and slides along {axis}'],
  ball: [3, 'tilts and spins about the origin'], planar: [3, 'slides over the plane and turns about its normal'], pinSlot: [2, 'turns about the pin and slides along the slot'] };

const word = text => String(text ?? '').trim().replace(/^"|"$/g, '');

// { dof, text } for a mate module ({ class, bindings }), or null when its class is not a mate with a fixed count (MateSet, Motion link ...).
export function mateFreedom(module) {
  const short = String(module?.class || '').split('.').pop(), bindings = module?.bindings || {};
  let found = KINDS[short];
  if (short === 'Constrain') found = CONSTRAIN[word(bindings.kind) || 'coincident'];
  if (short === 'AsBuiltJoint') found = AS_BUILT[word(bindings.kind) || 'revolute'];
  if (short === 'OriginJoint') found = ORIGIN[word(bindings.kind) || 'rigid'];
  if (!found) return null;
  const [dof, motion] = found, axis = axisWord(bindings);
  const words = motion.replace('{axis}', axis || 'its axis');
  return { dof, text: dof === 0 ? `0 DOF: ${words}` : `${dof} DOF left: ${words}` };
}

// { name: text } for the Browser: each mate row by its module, and each mated part by the mates that move it ("1 DOF left: turns about Z (hinge)").
// `mates` are the assembly's mate rows ({ module, label }), `parts` maps a mate's name to the part it moves.
export function freedomTips(mates = [], partOf = () => '') {
  const tips = new Map(), byPart = new Map();
  for (const row of mates) {
    const free = mateFreedom(row.module);
    if (!free) continue;
    tips.set(row.module.name, free.text);
    const part = partOf(row);
    if (part) byPart.set(part, [...(byPart.get(part) || []), `${free.text} (${row.module.name})`]);
  }
  for (const [part, lines] of byPart) tips.set(part, lines.length === 1 ? lines[0] : `moved by ${lines.length} mates: ${lines.join('; ')}`);
  return tips;
}
