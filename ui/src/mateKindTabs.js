// The Mate panel's Kind row as tabs (Audit AS-001 round 3, 2026-12-09): Standard, Advanced and Mechanical, as a CAD Mate command groups them.
// Each kind of the Mate split button says its tab (commandMap.js); a kind may be a class with an input written in (Symmetric is Constrain with
// kind "symmetric"), so the kind shown is found from the class and that input together.
export const TAB_ORDER = ['Standard', 'Advanced', 'Mechanical'];
const plain = text => String(text ?? '').trim().replace(/^"|"$/g, '');

// The tabs the kinds use, in their usual order.
export function kindTabs(kinds = []) {
  const used = new Set(kinds.map(kind => kind.tab).filter(Boolean));
  return TAB_ORDER.filter(tab => used.has(tab));
}

// The kind the panel is on: the one of this class whose written inputs the values have, else the first of this class.
export function currentKind(kinds = [], cls = '', values = {}) {
  const mine = kinds.filter(kind => kind.class === cls);
  return mine.find(kind => kind.bindings && Object.entries(kind.bindings).every(([port, text]) => plain(values[port]) === plain(text)))
    || mine.find(kind => !kind.bindings || Object.keys(kind.bindings).every(port => values[port] === undefined || values[port] === ''))
    || mine[0] || null;
}

// One relation between two faces is several mates to the person who makes it: Constrain is shown as the mates a CAD program lists, each with its kind
// written in, and the joint names drop the words after the colon (GAP-078). The classes and the MT stay as they are.
const CONSTRAIN = 'Geometry.Joints.Constrain';
export const CONSTRAIN_TYPES = [['Coincident', 'coincident', 'Two faces in one plane, or two edges on one line'], ['Concentric', 'concentric', 'Two round faces or holes on one axis'],
  ['Distance', 'distance', 'Two faces with a gap between them'], ['Angle', 'angle', 'Two faces at an angle'], ['Parallel', 'parallel', 'Two faces or edges the same way'],
  ['Perpendicular', 'perpendicular', 'Two faces or edges square to each other'], ['Tangent', 'tangent', 'A round face touching a face']];
export const mateTypes = (kinds = []) => kinds.flatMap(kind => (kind.class === CONSTRAIN && !kind.bindings
  ? CONSTRAIN_TYPES.map(([name, word, tip]) => ({ ...kind, name, tip, picture: word, bindings: { kind: `"${word}"` } }))
  : [{ ...kind, name: String(kind.label).split(':')[0], tip: String(kind.label).split(': ')[1] || kind.label, picture: PICTURE[String(kind.class).split('.').pop()] || 'mate' }]));
// What each type's small picture shows (mateTypePictures.jsx)
const PICTURE = { MateSolid: 'mate', MateSolids: 'many', RigidJoint: 'rigid', RevoluteJoint: 'turn', SliderJoint: 'slide', CylindricalJoint: 'cylindrical', BallJoint: 'ball', PlanarJoint: 'planar',
  PinSlotJoint: 'slot', MateFaces: 'coincident', MateSet: 'many', PathMate: 'path', UniversalJoint: 'turn', GeneralJoint: 'ball', Constrain: 'centre' };

// The kinds of a tab.
export const kindsIn = (kinds = [], tab) => kinds.filter(kind => kind.tab === tab);
