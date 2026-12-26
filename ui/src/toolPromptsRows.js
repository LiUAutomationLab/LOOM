// Row hints (PROMPTS) and row names (LABELS) for the rows the tool guide re-check of 2026-12-09 (batch G) found without a hint, or with one in
// jargon: coupling ratios, explode factor, continuity, setback, side and direction words. Keyed by the class's own name, then the input. They are
// merged row by row into the hints the other toolPrompts files give (toolPrompts.js), so a class listed here keeps the rows it had.
// A hint says what to click or type, in plain words, what it does and an example with its unit.

const NEW_BODY = 'new makes a separate body; join adds it to the bodies in Targets; cut takes it out of them; intersect keeps only what they share.';
const DETAIL = 'cosmetic shows a plain face and records the thread (fast); modeled cuts the real thread (slower, heavier: use it for the final model).';
const THREAD_PITCH = 'coarse (the usual pitch), fine, or the pitch in mm, e.g. 1.25.';
const THREAD_FORM = 'standard is the usual V thread (ISO metric or inch); trapezoidal, acme and buttress are power-screw threads for lead screws and jacks.';
const STARTS = 'How many threads wind side by side: 1 for a normal screw; 2 or more advance faster per turn (the lead is starts times pitch).';
const HOLE_AT = 'Click the face at each spot a hole goes: each click is one hole, on whichever face you click. Or choose the points of a Bolt circle or of Sketch points.';
const HOLE_DEPTH = 'Hole depth, e.g. 12 mm. 0 goes right through.';
const SPOT = 'none, or a spot drill of 90 or 120 deg first, so the drill does not wander.';
const POINT = 'The bottom of a blind hole: flat, or a drill point of 118 or 135 deg.';
const STITCH_TOL = 'Edges closer than this count as shared, e.g. 0.01 mm. Raise it a little when surfaces from another program do not join.';
const SECTION_PLANE = 'Choose the plane to cut with: a standard plane, or an Offset plane moved to where you want the section.';
const PITCH_RADIUS = 'Pitch radius of the pinion, e.g. 20 mm: the rack slides this far for each radian the pinion turns (about 126 mm a turn).';

export const PROMPTS = {
  // Assemble (TG-099, 100, 104, 106, 107, 110, 111)
  CamFollower: {
    followerType: 'How the follower touches the cam: knife on one point of its line (the default), roller on a wheel of Follower radius, flat on a face square to its line.',
    followerRadius: 'With roller: the wheel radius, e.g. 5 mm. With flat: half the width of its face (the cam must touch inside it). Not used for knife.',
    camAngle: 'How far the cam is turned from where it is drawn, e.g. 45 deg. Bind it to the angle of the cam\'s own joint, so both move together.',
    flip: 'On: the follower comes from the other end of its line.',
  },
  ExplodeSolid: {
    centre: 'Click the point the part moves away from, e.g. a corner or the middle of the base part. The part moves along the line from this point through its middle.',
    factor: 'How far it moves, as a share of its distance from the centre: 0 leaves it in place, 0.5 adds half that distance, 1 doubles it. Drive it in Drive joints to open and close the view.',
    direction: 'radial: straight away from the centre; x, y or z: only along that axis (a layered explosion); vector: along Dx, Dy, Dz by Distance.',
    distance: 'With direction vector: how far it moves, e.g. 50 mm.',
    step: 'Its turn in a step-by-step explosion: 1 moves first, then 2. 0 always moves in full.',
    progress: 'How far a step-by-step explosion has run: parts whose step is up to this number are moved.',
  },
  GearCoupling: {
    ratio: 'Driver teeth over follower teeth: 20 teeth driving 40 is 0.5, so the follower turns half as far. 1 turns it as far as the driver. Not used when both pitch radii are given.',
    driverRadius: 'Optional: the driving gear\'s pitch radius, e.g. 20 mm. With Follower pitch radius it sets the ratio from the gears themselves; 0 uses Ratio.',
    followerRadius: 'Optional: this gear\'s pitch radius, e.g. 40 mm. 0 uses Ratio.',
    driverAngle: 'Bind it to the angle of the driving gear\'s joint: the follower turns from it.',
    kind: 'external: two gears in mesh turn opposite ways; internal (a ring gear) or belt (a belt or chain): the same way.',
    phase: 'A fixed turn added so the teeth mesh, e.g. 9 deg (half a tooth of a 20-tooth gear).',
  },
  MotionLink: {
    driverAngle: 'Bind it to the angle of the joint that drives, e.g. crank.angle. Leave 0 when the driver slides.',
    driverLength: 'Bind it to the offset of the joint that drives, when it slides.',
    ratio: 'Times the driver: 1 follows it, 2 moves twice as far, -1 the other way. The angle out is ratio times the driver angle, plus Angle offset.',
    perRadian: 'Ties a slide to a turn: how far the length out moves for each radian the driver turns, e.g. 20 mm (about 126 mm a turn, a pinion of 20 mm pitch radius). 0 for none.',
    offsetAngle: 'Added to the angle out, e.g. 90 deg to start a quarter turn on.',
    offsetLength: 'Added to the length out, e.g. 10 mm.',
  },
  ContactSet: {
    // TG-107 (2026-12-09): the parts are one list (the older solid row was retired on 2026-12-22)
    solids: 'Click the parts that may not pass through each other (Ctrl+A in the Browser picks every part). The first comes out unchanged: carry on from it, so the set is checked on every build.',
    enabled: 'On: every build checks the set, and a joint driven into an overlap stops there. Off: the set is kept but checks nothing.',
    clearance: 'Parts closer than this count as touching, e.g. 0.5 mm. 0: only a real overlap counts.',
    name: 'The name the set shows in the Browser and in the message when parts meet.',
  },
  RackPinion: {
    drive: 'pinion: you turn the pinion and the rack slides; rack: you slide the rack and the pinion turns.',
    radius: `${PITCH_RADIUS} Pitch circle, when given, sets it instead.`,
    pitchCircle: 'Optional: the pinion\'s pitch circle (a circle of a sketch): its radius is used instead of typing Radius.',
    driverAngle: 'With drive pinion: bind it to the angle of the pinion\'s joint.',
    driverOffset: 'With drive rack: bind it to the offset of the rack\'s joint.',
  },
  ScrewJoint: {
    pitch: 'How far it advances in one full turn, e.g. 2 mm (an M12 screw has 1.75 mm).',
    hand: 'right: a normal screw, a positive turn (anticlockwise seen from the axis end) advances toward that end; left backs off instead.',
    angle: 'How far it is turned from where it is drawn, e.g. 720 deg for two turns. Offset tells how far that advanced it.',
    angleMin: 'Stop: the least it may turn, e.g. -3600 deg (ten turns back).',
    angleMax: 'Stop: the most it may turn, e.g. 3600 deg (ten turns on).',
  },
  // Drilling (TG-118, 120)
  IsoHoleSeries: { at: HOLE_AT, depth: HOLE_DEPTH, spot: SPOT, point: POINT,
    kind: 'simple (a clearance hole), counterbore, countersink, tapped, or counterdrill (a counterbore made by a bigger drill).', size: 'The screw size the hole is for, e.g. M6.' },
  IsoTappedHoleSeries: { at: HOLE_AT, depth: HOLE_DEPTH, spot: SPOT, point: POINT, detail: DETAIL, pitch: THREAD_PITCH,
    size: 'Thread size, e.g. M6.', tolerance: 'Thread class: 6H is the usual nut thread.', hand: 'right for a normal thread, left for a left-hand one.' },
  // Make (TG-134)
  StockSize: {
    solid: 'Click the part whose stock to record.',
    kind: 'oriented: the smallest box round the part, turned with it (for a part that sits at an angle); axis: the box along X, Y and Z.',
    margin: 'Extra stock added on every side, for sawing and facing, e.g. 2 mm.',
  },
  // Reference (TG-162, 165)
  FitSectionCurve: { solid: 'Click the scanned or triangulated body (a mesh made into a solid with Convert mesh).', plane: SECTION_PLANE },
  FitMeshFileSection: { plane: SECTION_PLANE },
  // Sketch (TG-193)
  AnglePlane: { angle: 'How far to tilt, e.g. 45 deg (the start value): a negative angle tilts the other way, 90 deg stands it square to the first plane.' },
  // Solid (TG-199, 201, 205, 206, 209, 212, 221, 229, 230, 236, 239, 244, 245, 246)
  Coil: {
    height: 'With drive height and turns or height and pitch: the coil length along its axis, e.g. 40 mm.',
    diameter: 'Above 0: size the coil by its diameter (measured as Place says) instead of Radius, e.g. 20 mm.',
    section: 'round or square wire.', hand: 'Which way it winds: right as a normal thread, left the other way.',
  },
  CutUpToNext: { flip: 'On: cut the other way from the sketch.' },
  ExtrudeDrafted: {
    distance: 'Height of the solid, e.g. 20 mm; a negative value grows the other way.',
    angle: 'Draft angle of the side walls, e.g. 3 deg: positive narrows the solid as it grows, negative widens it.',
    distance2: 'Optional: also grow it the other way from the sketch, e.g. 10 mm: a part drafted to both halves of a mould. 0 for none.',
    angle2: 'Draft on that other side; 0 uses the same angle as the first side.',
    corners: 'Only where the walls grow apart (a negative angle): round rounds the corners; natural runs the faces on to sharp corners; tangent extends the edges straight until they meet.',
    operation: NEW_BODY,
  },
  ExtrudeThin: {
    distance: 'Depth, e.g. 30 mm; a negative value goes the other way.',
    wall: 'Wall thickness, e.g. 2 mm.',
    side: 'Where the wall goes from the outline: inside (the outline is the outside face), centre (half each side), outside (the outline is the inside face), or both (Wall inside and Outside wall outside).',
    wall2: 'With side both: the wall outside the outline, e.g. 1 mm.',
    operation: NEW_BODY,
  },
  ExtrudeTwoSides: {
    distance: 'Depth on side 1, the way the sketch faces (its arrow), e.g. 10 mm.',
    distance2: 'Depth on side 2, the other way. It starts equal to side 1 and follows it (a mid-plane extrude) until you set it; 0 extrudes on side 1 only.',
    operation: NEW_BODY,
  },
  FeatureExtrude: {
    operation: 'add builds a boss on the solid; cut makes a pocket in it.',
    distance: 'With extent distance: how far, e.g. 10 mm.',
    draft: 'Lean the side walls by this angle, e.g. 2 deg; positive narrows the boss as it grows. 0 for straight walls.',
  },
  LoftOptions: {
    ruled: 'On: flat faces straight from one section to the next; off: one smooth skin through them all.',
    smoothing: 'On: smooths the skin more where the sections differ a lot.',
    continuity: 'How smooth the skin runs through the middle sections: C0 may show a crease there, C1 no crease, C2 also no sudden change in bend (the smoothest).',
    compatible: 'On: lines up where each section starts, so the skin does not twist. Turn it off only when a loft fails.',
    startPoint: 'Optional: click a point the loft closes to before the first section: a nose or the tip of a spire.',
    endPoint: 'Optional: click a point the loft closes to after the last section.',
    startTangent: 'How far the skin leaves the first section straight before it bends toward the next, e.g. 20 mm (a fuller end). 0 for none.',
    endTangent: 'The same at the last section, e.g. 20 mm. 0 for none.',
    startDirection: 'Which way that straight start goes: normal (square to the section), vector (along Start vector) or none.',
    endDirection: 'Which way the straight end goes: normal, vector (along End vector) or none.',
    startVector: 'With start direction vector: the direction as a point x, y, z, e.g. 0, 0, 1.',
    endVector: 'With end direction vector: the direction as a point x, y, z, e.g. 0, 0, 1.',
    operation: NEW_BODY,
  },
  PipeAlongCurve: {
    path: 'Click the path: a 3D sketch, a polyline or a curve. Its corners are rounded.',
    diameter: 'Outside diameter of the pipe, e.g. 20 mm. 0 uses the radius under Radius instead of diameter (10 mm to start).',
    radius: 'Pipe radius, used only while Diameter is 0, e.g. 10 mm.',
    wall: '0 gives a solid rod; above 0 a hollow tube with that wall, e.g. 2 mm.',
    operation: NEW_BODY,
  },
  PressPullFaces: {
    at: 'Click each flat face to move.',
    distance: 'How far the faces move: positive pulls them out (adds material), negative pushes them in (removes it), e.g. 5 mm or -2 mm.',
    selector: 'Optional, instead of clicks: words that name faces, e.g. top or normal:+z. With clicks as well, a click only takes a face the words name.',
    edgeAt: 'Optional: click edges to press into a face: the edge is taken off by Distance, rounded or flat as Edge shape says.',
    edgeShape: 'fillet rounds a pressed edge; chamfer cuts it flat.',
  },
  Rib: {
    direction: 'Which way the rib grows from the path by Depth: normal stands it up out of the sketch plane; in plane grows it sideways in the sketch plane, toward the walls.',
    thickness: 'Rib thickness, e.g. 2 mm.',
    depth: 'How far the rib grows from the path, e.g. 10 mm; a negative value grows the other way.',
    side: 'both centres the thickness on the path; first puts it all on the left of the path (seen from above the sketch), second on the right.',
    flip: 'On: the rib grows the other way.',
    draft: 'Lean the rib walls so it narrows away from the sketch, e.g. 1 deg. 0 for straight walls.',
    operation: NEW_BODY,
  },
  FilletSetback: {
    at: 'Click the corner point where three or more edges meet.',
    radius: 'Fillet radius of the edges, e.g. 5 mm.',
    setback: 'How far back along each edge, from the corner, the corner patch starts, e.g. 10 mm. It must be more than Radius: 1.5 to 3 times it works best. More gives a softer corner.',
  },
  SweepSections: {
    path: 'Click the path the sections run along.',
    profiles: 'Click the sections in order along the path, each drawn square to it: the first at the start, the last at the end. One section alone: open Size along the path to grow or shrink it.',
    scales: 'With one section only: its size at points spread along the path, e.g. [1, 0.5] shrinks it to half by the end.',
    law: 'How the size changes between those sizes: linear evenly; s-curve evenly but flat at both ends (a smooth neck); smooth passes through every size.',
    orientation: 'follow turns the sections with the path; fixed keeps them facing one way.',
  },
  ThreadOnFace: {
    size: 'auto finds the standard size that fits the face; or type one, e.g. M10, 1/4 or Tr20.',
    length: 'Thread length from the end of the face, e.g. 15 mm. 0 threads the whole face.',
    detail: DETAIL, pitch: THREAD_PITCH, form: THREAD_FORM, starts: STARTS,
    hand: 'right for a normal thread, left for a left-hand one; both cuts the two crossing grooves (modeled only).',
    offset: 'How far in from the end of the face the thread starts, e.g. 2 mm.',
    upToAt: 'Optional: click a flat face, such as a shoulder, the thread runs up to instead of Length.',
    easeOut: 'Modeled threads: the last turns fade into the face over this length, e.g. 2 mm. 0 ends square.',
    flip: 'On: start the thread from the other end of the face.',
  },
  TrimByPlane: {
    plane: 'Click the plane or flat face to cut with.',
    keep: 'above keeps the side the plane faces (the way its normal points: +Z for the XY plane), below the other side. The wrong half left? Choose the other.',
  },
  // Surface (TG-248, 262, 264)
  BoundarySurface: {
    curves: 'Click the curves or edges round the opening, meeting end to end.',
    method: 'filling: a patch across any number of curves, smooth into the surfaces next to it; coons: a simpler patch made from two to four curves alone.',
    continuity: 'How the patch meets the surfaces next to it: C0 touching (a crease may show), G1 tangent (no crease), G2 smooth (no crease and no jump in reflections); G3 and G4 smoother still.',
    adjacent: 'Optional: click the surfaces round the opening the patch should run smoothly into.',
    continuities: 'Optional: one word per curve, in order, to set each edge on its own, e.g. ["G1", "C0", "G1"].',
    through: 'Optional: click points the patch must pass through.',
    crown: 'Filling only: raises the middle of the patch by this height, e.g. 3 mm; negative lowers it.',
    join: 'Optional: click surfaces to sew the patch to, giving one surface.',
  },
  NetSurface: {
    along: 'Click the curves that run one way, side by side.',
    across: 'Click the curves that cross them; each must cross every curve of the first set.',
    adjacent: 'Optional: click the surfaces the outer curves lie on, to run smoothly into them.',
    continuity: 'How the outer edges meet those surfaces: C0 sharp, G1 tangent (no crease), G2 smooth (no jump in reflections), G3 smoother still.',
    continuities: 'Optional: one word per outer edge: first along, last along, first across, last across, e.g. ["G2", "C0", "G1", "G1"].',
  },
  SewSurfaces: { surfaces: 'Click the surfaces to join; they must share edges. The result is one surface and may stay open.', tolerance: STITCH_TOL },
  StitchSurfaces: { surfaces: 'Click every surface round the volume (top, bottom and sides); together they must close it with no gap.', tolerance: STITCH_TOL },
  // Threads (TG-272)
  IsoThreadedRod: {
    size: 'Rod size, e.g. M10, 1/4 (inch), G1/4 (pipe) or Tr20 (trapezoidal).',
    detail: DETAIL, pitch: THREAD_PITCH, form: THREAD_FORM, starts: STARTS,
    hand: 'right for a normal thread, left for a left-hand one.',
    tolerance: 'Thread class: 6g is the usual bolt thread (2A for inch).',
    chamfer: 'Which ends get a 45 deg lead-in on a modeled thread: both, start, end or none.',
  },
};

export const LABELS = {
  CamFollower: { followerType: 'Follower tip', followerRadius: 'Roller or face radius', camAngle: 'Cam angle' },
  ExplodeSolid: { centre: 'Explode from', factor: 'Distance factor', step: 'Explode step' },
  GearCoupling: { driverRadius: 'Driver pitch radius', followerRadius: 'Follower pitch radius', driverAngle: 'Driver angle' },
  MotionLink: { perRadian: 'Length per radian turned', offsetAngle: 'Angle offset', offsetLength: 'Length offset' },
  ContactSet: { solids: 'Parts', enabled: 'Check while moving' },
  RackPinion: { radius: 'Pinion pitch radius', pitchCircle: 'Pitch circle', drive: 'Part you move' },
  ScrewJoint: { pitch: 'Advance per turn', angleMin: 'Least turn', angleMax: 'Most turn' },
  IsoHoleSeries: { at: 'Hole spots' },
  IsoTappedHoleSeries: { at: 'Hole spots' },
  StockSize: { kind: 'Box', margin: 'Extra on every side' },
  FitSectionCurve: { plane: 'Cutting plane' },
  FitMeshFileSection: { plane: 'Cutting plane' },
  ExtrudeDrafted: { distance: 'Depth', angle: 'Draft angle', distance2: 'Depth other side', angle2: 'Draft other side', corners: 'Corners when widening' },
  ExtrudeThin: { side: 'Wall side', wall2: 'Outside wall' },
  ExtrudeTwoSides: { distance: 'Depth side 1', distance2: 'Depth side 2' },
  FeatureExtrude: { operation: 'Add or cut', extent: 'How far', draft: 'Draft angle' },
  LoftOptions: { ruled: 'Flat faces', startPoint: 'Close to point at start', endPoint: 'Close to point at end', startTangent: 'Straight start', endTangent: 'Straight end' },
  PressPullFaces: { at: 'Faces to move', selector: 'Faces by words', edgeAt: 'Edges to press' },
  Rib: { direction: 'Grows', side: 'Thickness side' },
  FilletSetback: { at: 'Corner', setback: 'Setback along each edge' },
  SweepSections: { profiles: 'Sections', scales: 'Sizes along the path', law: 'Size change' },
  BoundarySurface: { curves: 'Edge curves', adjacent: 'Surfaces round it', continuity: 'Meets them', continuities: 'Per curve' },
  NetSurface: { along: 'Curves one way', across: 'Curves across', adjacent: 'Surfaces round it', continuity: 'Meets them', continuities: 'Per edge' },
  SewSurfaces: { surfaces: 'Surfaces to join' },
  StitchSurfaces: { surfaces: 'Surfaces round the volume' },
  ThreadOnFace: { upToAt: 'Up to face', easeOut: 'Fade-out length' },
  IsoThreadedRod: { chamfer: 'Lead-in chamfer' },
};
