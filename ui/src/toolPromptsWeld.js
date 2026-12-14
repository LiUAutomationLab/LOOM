// Row hints (PROMPTS) and row names (LABELS) for this area's tools, merged into toolPrompts.js. Keyed by the class's own name
// (the last part of its qualified name), then the input. See toolPrompts.js for the form a hint takes.

// Weld bead and Intermittent weld placed by the two faces they join (tool audit 2026-11-21): the rows both share
const WELD_FACES = {
  faceA: 'Click the first face the weld joins: the side of the column (or member), near the corner.',
  faceB: 'Click the second face: the plate or member it stands on (the top of the base plate), on the same side. The weld runs along the corner where the two meet.',
  solid: 'The body with the first face. Clicking the face fills it.',
  other: 'Only when the second face is on another body: click that body (or its face).',
  seam: 'Or click the seam edge itself: the corner line where the two parts meet. The weld then runs only that edge\'s length, its legs on the faces either side. With the two faces clicked as well, it takes their legs.',
  avoid: 'Bodies the weld stops at where they stand in the corner, like a welder at a gusset: filled with the model\'s other bodies. A gusset whose clip leaves room for the weld does not stop it, unless Always stop is on.',
  alwaysStop: 'On: any body in the Stop at list that stands in the corner (within 20 mm of the seam) stops the weld, even where its clip leaves room for it. Off: only a body that would cut into the weld does.',
  size:'The leg of the fillet weld: how far it runs up each face (5 mm by default).',
  process: 'The welding process, shown in the weld table.',
};

const CORNERS_EACH = 'One treatment per corner where two member ends meet, in path order (corner 1 is where the first path starts): miter, butt, butt2 or none. Leave an entry empty, or the list short, for Corner.';

export const PROMPTS = {
  WeldBeadAtFaces: WELD_FACES,
  IntermittentWeldAtFaces: {
    ...WELD_FACES,
    segment: 'How long each weld is (50 mm in a 50-100 weld).',
    pitch: 'From the start of one weld to the start of the next (100 mm in a 50-100 weld).',
    count: 'How many welds. 0 fits as many as the seam takes, centred on it.',
  },
  // Audit WD-001 (2026-12-08): each corner of a frame its own treatment
  StructuralMember: { corners: CORNERS_EACH },
  CustomStructuralMember: { corners: CORNERS_EACH },
  // Audit WD-002 (2026-12-08): groove and plug welds besides fillets
  GrooveWeld: {
    path: "Pick the seam: a line along the plates' top face where the two butt.",
    solid: 'One of the two plates. Clicking its face fills it.',
    face: "Click the plates' top face beside the seam: the side the groove opens to.",
    depth: 'How deep the groove runs. Empty or 0: the whole plate, measured from the clicked face.',
    angle: 'The included angle of the V (60 degrees by default). 0 makes a square groove, which needs a root gap.',
    rootGap: 'The gap between the plates at the root of the groove.',
    reinforcement: 'The cap: how high the weld stands above the face.',
  },
  PlugWeld: {
    solid: 'The top plate the plug goes through. Clicking its face fills it.',
    at: "Click the hole's centre on the top plate's face.",
    diameter: 'The plug (hole) diameter: 12 mm by default.',
    depth: "How deep the plug runs. Empty or 0: the plate's thickness at the click.",
  },
  // Audit WD-003 (2026-12-08): a member end taken to another body as well as to a plane
  TrimExtendMember: {
    member: 'Click the structural member whose end to trim or extend.',
    plane: 'The plane to take the end to. Leave it empty when a body is chosen.',
    body: 'Or click the body (another member, a plate) to take the end to: it runs on into it and is cut where it meets it, so it ends on its face.',
    end: 'Which end: start, end, or nearest (the end nearer the plane or body).',
  },
};

const WELD_FACE_LABELS = { faceA: 'First face (column side)', faceB: 'Second face (plate)', solid: 'Body', other: 'Other body', seam: 'Seam edge', avoid: 'Stop at', alwaysStop: 'Always stop', size: 'Leg size' };

export const LABELS = {
  WeldBeadAtFaces: WELD_FACE_LABELS,
  IntermittentWeldAtFaces: { ...WELD_FACE_LABELS, segment: 'Weld length', pitch: 'Pitch', count: 'Number of welds' },
  TrimExtendMember: { body: 'Up to body' },
};
