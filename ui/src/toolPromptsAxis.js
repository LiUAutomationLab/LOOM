// Row hints (PROMPTS) and row names (LABELS) for this area's tools, merged into toolPrompts.js. Keyed by the class's own name
// (the last part of its qualified name), then the input. See toolPrompts.js for the form a hint takes.
import * as hints from './toolPromptsHints.js';

// The axis tools (tool guide audit 2026-11-21): the axis is a click on what the user sees (axisAt), not a Line object they seldom have.
const AXIS_CLICK = 'Click a round face (its axis), a circular edge such as a hole rim (the line through its centre) or a straight edge (along it).';
const AXIS_LINE = 'Only if you have an axis line (Reference > Axis, or a sketch line): it is used when nothing is clicked for the axis.';
const AXIS_BODY = 'The body the axis is on. Clicking its face or edge fills it.';
const OWN_BODY = 'The body the axis is on, when it is not the one worked on. Clicking its face or edge fills it.';
const INTO_HOLE = 'Click the rim of the hole it goes in: it starts on the rim and goes into the hole. Or a round face or a straight edge (from the end nearest the click, along it).';
// Second round (2026-11-23): every other tool with an axis Line. The rows the tool already had hints for keep them (hints.PROMPTS).
const withAxis = (name, axisAt, extra = {}, body = AXIS_BODY) => ({ ...(hints.PROMPTS[name] || {}), axisAt, axis: AXIS_LINE, axisSolid: body, ...extra });
const SECOND = {
  RectBeam: withAxis('RectBeam', `The line it runs along. ${AXIS_CLICK} An edge of a part gives a beam along that edge.`),
  Coil: withAxis('Coil', `${AXIS_CLICK} A shaft or bore face gives a spring along it, from the end nearest the click; a rim, one standing out of it. Click nothing to stand it on the origin along Z.`),
  RevolveCut: withAxis('RevolveCut', `What to turn the profile about. ${AXIS_CLICK} Usually the part's own round face.`, {}, OWN_BODY),
  FeatureRevolve: withAxis('FeatureRevolve', `What to turn the profile about. ${AXIS_CLICK} Usually the part's own round face.`, {}, OWN_BODY),
  RevolvedRib: withAxis('RevolvedRib', `The axis of the round part. ${AXIS_CLICK} Click its hub.`, {}, OWN_BODY),
  RevolveSurface: withAxis('RevolveSurface', `What to turn the curve about. ${AXIS_CLICK}`),
  AsBuiltJoint: withAxis('AsBuiltJoint', `What it turns about or slides along. ${AXIS_CLICK} A hinge: its pin or hole.`, {}, OWN_BODY),
  GearCoupling: withAxis('GearCoupling', `What the follower gear turns about. ${AXIS_CLICK} Its bore or shaft.`, {}, OWN_BODY),
  ScrewJoint: withAxis('ScrewJoint', `What it turns about and advances along. ${AXIS_CLICK} The screw's face or the nut's bore.`, {}, OWN_BODY),
  RackPinion: withAxis('RackPinion', `Drive pinion: what the rack slides along (an edge of it along its teeth). Drive rack: what the pinion turns about (its bore). ${AXIS_CLICK}`, {}, OWN_BODY),
  CamFollower: { ...(hints.PROMPTS.CamFollower || {}), axisAt: `What the cam turns about. ${AXIS_CLICK} The cam's bore or its shaft.`,
    followerAt: "Click the follower (the rod or pusher): its own axis is the line it slides along, out from the cam. A round face of it or a straight edge along it.", follower: 'Or a line for the follower, drawn from inside the cam outward through the point it touches.', camAxis: AXIS_LINE, axisSolid: 'The body the cam axis is on, when it is not the cam. Clicking its face or edge fills it.' },
  StandardPart: withAxis('StandardPart', `${INTO_HOLE} A bearing: its bore's rim or the shaft end. Click nothing to stand it on the origin along Z.`),
  IsoFastenerStack: withAxis('IsoFastenerStack', `Click the top rim of the hole through the stack: the bolt goes in from there. Or a round face or a straight edge (from the end nearest the click).`),
  IsoScrew: withAxis('IsoScrew', INTO_HOLE), IsoHexBolt: withAxis('IsoHexBolt', INTO_HOLE),
  IsoNut: withAxis('IsoNut', INTO_HOLE), IsoWasher: withAxis('IsoWasher', INTO_HOLE),
  IsoThreadedRod: withAxis('IsoThreadedRod', `${INTO_HOLE} Click nothing to stand it on the origin along Z.`),
  // third round (2026-11-23)
  PerpendicularPlane: withAxis('PerpendicularPlane', `The axis the plane is built on. ${AXIS_CLICK} A shaft's round face gives the plane square to it, through the point (or the axis start).`),
  SpunProfile: withAxis('SpunProfile', `What the solid spins about. ${AXIS_CLICK} Usually the part's own round face.`, {}, OWN_BODY),
  PlaceSolid: withAxis('PlaceSolid', `What to turn it about before it moves. ${AXIS_CLICK} A hinge: its pin or hole. Click nothing to turn about the vertical axis through the origin.`,
    { angle: 'How far to turn it about the hinge, in degrees. Or drag the ring round the arc in the 3D view: it turns in steps of 5 degrees (hold Alt for single degrees).' }, OWN_BODY),   // TG-109 (2026-12-09)
  RotateJoint: withAxis('RotateJoint', `The joint axis, where it stands with all joints at zero. ${AXIS_CLICK} Click the hinge pin or its hole.`, {}, 'The body the axis is on (a pin or a bore). Clicking its face or edge fills it.'),
};

export const PROMPTS = {
  Cylinder: {
    axisAt: `${AXIS_CLICK} A hole or shaft face gives a pin or sleeve along it; a rim gives a boss standing out of it. Click nothing to stand it on the origin along Z.`,
    axis: AXIS_LINE, axisSolid: AXIS_BODY,
    height: 'How long it is. 0 takes the length of the face, edge or line clicked (a rim: its diameter). Negative runs the other way.',
    radius: 'The radius of the cylinder (or give its diameter). 0 takes the radius of the round face or hole rim clicked: a pin that fits the hole. Clicking one sets it to 0 unless you typed a radius.',
  },
  Cone: {
    axisAt: `${AXIS_CLICK} The cone starts (start radius) at the end nearest the click, or on a rim going out of the part. Click nothing to stand it on the origin along Z.`,
    axis: AXIS_LINE, axisSolid: AXIS_BODY,
    height: 'How long it is. 0 takes the length of the face, edge or line clicked (a rim: its diameter). Negative runs the other way.',
    radiusStart: 'The radius at the start: at the click end, or at the rim.', radiusEnd: 'The radius at the far end; 0 comes to a point.',
  },
  RotateSolid: {
    solid: 'Click the body to turn.',
    axisAt: `What to turn it about. ${AXIS_CLICK} It may be on this body or on another one (a hinge pin, a shaft).`,
    axis: AXIS_LINE, axisSolid: 'The body the axis is on, when it is not the one being turned. Clicking its face or edge fills it.',
    angle: 'How far to turn it, right-handed about the axis (negative: the other way).',
  },
  CircularPattern: {
    solid: 'Click the body to copy round the axis (a spoke, a fin, a tooth).',
    axisAt: `The centre of the circle. ${AXIS_CLICK} Usually the hub or shaft the copies go round.`,
    axis: AXIS_LINE, axisSolid: AXIS_BODY,
    count: 'How many in all, the original included.',
    angle: 'The arc they are spread over: 360 deg for all round.',
  },
  CircularFeaturePattern: {
    feature: 'Click the hole, cut or boss to copy (the feature, as listed in the Browser).',
    axisAt: `The centre of the bolt circle. ${AXIS_CLICK} On a flange: its bore or its outer rim.`,
    axis: AXIS_LINE, axisSolid: 'The body the axis is on, when it is not the feature\'s own. Clicking its face or edge fills it.',
    count: 'How many in all, the feature included.',
    angle: 'The arc they are spread over: 360 deg for all round.',
  },
  ...SECOND,
};

const AXIS_LABELS = { axisAt: 'Axis', axis: 'Axis line', axisSolid: 'Axis body' };
export const LABELS = {
  Cylinder: { ...AXIS_LABELS }, Cone: { ...AXIS_LABELS, radiusStart: 'Start radius', radiusEnd: 'End radius' },
  RotateSolid: { ...AXIS_LABELS, solid: 'Body to turn' }, CircularPattern: { ...AXIS_LABELS, solid: 'Body to copy' },
  CircularFeaturePattern: { ...AXIS_LABELS, feature: 'Feature to copy' },
  ...Object.fromEntries(Object.keys(SECOND).map(name => [name, { ...(hints.LABELS[name] || {}), ...AXIS_LABELS }])),
  CamFollower: { ...(hints.LABELS.CamFollower || {}), axisAt: 'Cam axis', camAxis: 'Cam axis line', followerAt: 'Follower (click it)', follower: 'Follower line', axisSolid: 'Cam axis body' },
};
