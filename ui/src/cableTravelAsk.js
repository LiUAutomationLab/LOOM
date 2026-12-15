// Cable travel from one cable (tool guide TG-014, 2026-12-09): select the Cable run (or its route) in the Browser, choose Cable travel from
// cable, and type the joint and its two values. The engine command cable.travel (mtstudio/studio/cable_travel.py) copies the route at each pose
// and adds the Cable travel. Pure, so node tests read it.

const JOINT = /\.(RevoluteJoint|SliderJoint|CylindricalJoint|RotateJoint|PinSlotJoint|ScrewJoint|UniversalJoint|GeneralJoint|BallJoint|PlanarJoint)$/;

/** The joint a cable most likely crosses: the last joint step of the model (its name), or ''. */
export const guessJoint = modules => [...(modules || [])].reverse().find(row => JOINT.test(String(row?.class || '')))?.name || '';

/** The box's first text: the guessed joint, then a closed and an open pose. */
export const cableTravelStart = (modules, slider = false) => `${guessJoint(modules) || 'joint'}, 0, ${slider ? 50 : 90}`;

/** `hinge, 0, 90` (a bare number is deg for an angle, mm for an offset; units may be typed), optionally a fourth: the allowance in mm. */
export function cableTravelParams(text, cable) {
  const parts = String(text || '').split(',').map(part => part.trim()).filter(Boolean);
  if (parts.length < 3 || !/^[A-Za-z_]\w*$/.test(parts[0]) || !cable) return null;
  const value = /^[-+]?(\d+\.?\d*|\.\d+)\s*(deg|rad|mm|cm|m)?$/i;
  if (!value.test(parts[1]) || !value.test(parts[2]) || (parts[3] && !value.test(parts[3]))) return null;
  return { cable, joint: parts[0], valueA: parts[1], valueB: parts[2], ...(parts[3] ? { slack: parts[3] } : {}) };
}
