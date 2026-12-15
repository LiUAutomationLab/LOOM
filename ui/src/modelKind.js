// What kind of model this is: a Part, an Assembly or a Document, for the label in the Browser and the notes under it.
// A `role` in the descriptor wins (it is what the person, or the template, declared). Without one the kind is read from the
// modules: joints, mates, a ground and components make an assembly, anything else is a part.
const ROLE = /descriptor\s*\{[^}]*\brole\s+(\w+)\s*;/;
const NOT_A_JOINT = /^Geometry\.Joints\.(?:Ground|GroundSolid|ContactSet|JointOrigin|JointPosition|OriginPoint|OriginJoint|RotateJoint|MotionTrace)$/;
// Classes among the joints that are none: mates (two faces put together) and the couplings that tie the motion of two joints
const MATE_AMONG_JOINTS = /^Geometry\.Joints\.(?:Constrain|MateFaces|MateSet|PathMate|CamFollower)$/;
const COUPLING = /^Geometry\.Joints\.(?:GearCoupling|GearRatio|RackPinion|MotionLink)$/;
export const BODIES_FOR_NUDGE = 3;   // a part with this many bodies and no connections is asked whether it is an assembly
// Models built from these make many bodies on purpose (a welded frame is posts, plates and gussets; a pipe run is its pieces): they are one part, so no question
const MANY_BODIES_ON_PURPOSE = /^Geometry\.(?:Weldments|SheetMetal|Pipes|Cables)\./;

/** What the view of the model itself is called: what the open file is (Part, Assembly, Document), and 3D when no file is open or it is none of them. */
export const modelViewName = kind => (['Part', 'Assembly', 'Document'].includes(kind) ? kind : '3D');

export const declaredRole = source => ROLE.exec(String(source ?? ''))?.[1] || '';

const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;

export function modelKind({ source, classes = [], bodies = 0 }) {
  const declared = declaredRole(source);
  const joints = classes.filter(name => /^Geometry\.Joints\./.test(name) && !NOT_A_JOINT.test(name) && !MATE_AMONG_JOINTS.test(name) && !COUPLING.test(name)).length;
  const couplings = classes.filter(name => COUPLING.test(name)).length;
  const grounds = classes.filter(name => /^Geometry\.Joints\.Ground(?:Solid)?$/.test(name)).length;
  const components = classes.filter(name => /^Geometry\.Assembly\.(?:Component|ComponentsFromBodies)$/.test(name)).length;
  // Mate (MateSolid) and Mate many live with the assembly classes, not the joints, but they connect parts all the same: an assembly whose parts
  // were mated was still told "nothing connects the parts yet"
  const mates = classes.filter(name => /^Geometry\.Assembly\.MateSolids?$/.test(name) || MATE_AMONG_JOINTS.test(name)).length;
  const connected = joints + grounds + components + mates + couplings > 0;
  const kind = declared === 'Document' ? 'Document' : ['Part', 'Assembly'].includes(declared) ? declared : declared ? declared : connected ? 'Assembly' : 'Part';
  const detail = kind === 'Assembly' ? (joints || mates ? [joints && plural(joints, 'joint'), mates && plural(mates, 'mate')].filter(Boolean).join(', ') : components ? plural(components, 'component') : '') : kind === 'Part' && bodies > 1 ? plural(bodies, 'body').replace('bodys', 'bodies') : '';
  return {
    kind, declared, connected, joints, mates, components,
    label: detail ? `${kind} · ${detail}` : kind,
    shown: ['Part', 'Assembly', 'Document'].includes(kind),
    nudge: kind === 'Part' && declared !== 'Part' && !connected && bodies >= BODIES_FOR_NUDGE && !classes.some(name => MANY_BODIES_ON_PURPOSE.test(name)),                  // looks like an assembly in a part's clothes
    mismatch: declared === 'Assembly' && !connected,                                                              // says assembly, has nothing connecting yet
  };
}
