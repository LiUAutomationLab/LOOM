// Row hints (PROMPTS) and row names (LABELS) for the construction-data tools of the tool guide audit, batch I (2026-12-09): what each row is
// clicked or sketched from now that it is not a typed list (constructionInputs.js). Merged row by row into toolPrompts.js, over the area files,
// so a row named here replaces only that row's hint.

const SKETCH_LINES = 'Click a sketch in the 3D view or the Browser: each line drawn in it is one member. No sketch yet? Sketch it now draws the frame and comes back.';
const SCALE_ABOUT = 'Optional: click the point to scale about (a corner snaps). Empty scales about the middle of the body.';
const SCALE_FACTOR = 'How much bigger, e.g. 2 doubles every size, 0.5 halves it. For a different factor along X, Y and Z tick Non-uniform.';

export const PROMPTS = {
  // TG-060
  BoundaryFill: { at: 'Click a face of each region to keep: the region that face closes is kept. A face between two regions keeps the smaller.' },
  // TG-232
  RemoveBody: { solid: 'The multi-body result to take bodies out of. Clicking a body fills it.', at: 'Click each body to leave out (anywhere on it). mode keep turns it round: only the bodies clicked stay.' },
  // TG-253
  SurfaceFiller: { surface: 'Click the surface with the hole.', near: 'Click the edge of the hole to fill.', curves: 'Or the curves round the hole, one closed loop (sketch curves, or edges as curves).',
    through: 'Optional: click points the patch must pass through.' },
  // TG-174, TG-175
  NormalProjectProfile: { profile: 'Click the sketch to project.', face: 'Click the face to project onto: it also names the solid.', solid: 'The body with the face. Clicking the face fills it.' },
  NormalProjectCurve: { curve: 'Click the sketch curve to project (or Sketch it now).', face: 'Click the face to project onto: it also names the solid.', solid: 'The body with the face. Clicking the face fills it.' },
  // TG-233
  ReplaceFace: { at: 'Click the faces to replace.', targetAt: 'Click the face to go to, on this part or another: the solid is run on or cut back to it.',
    plane: 'Or choose a plane to go to instead of a face.', target: 'The body with the face to go to. Clicking that face fills it.' },
  // TG-270
  IsoFastenerSeries: { at: 'Click the face round each hole: the fastener goes on the middle of the hole. Or Bolt circle first places points round a circle.' },
  // TG-280
  TrimExtendMember: { faceAt: 'Click a flat face to take the end to (its plane is used): a plate, a wall, another member\'s side.', faceSolid: 'The body with the clicked face. Clicking the face fills it.',
    plane: 'Or choose a plane to take the end to.' },
  // TG-090
  FastenerInHole: { at: 'Click the wall inside the hole, just inside the end the head goes in: that click also names the end (flip turns it round).',
    opening: 'The end of the hole the head goes in: the wall click fills it. Click the hole opening to set it yourself.' },
  // TG-105
  MateSet: { fromPoints: 'Click a face on the part that moves. The panel then asks for the face it goes onto: one mate is two clicks.',
    toPoints: 'Click the face it goes onto, on the fixed part or another part. The first click on a part with no fixed part yet makes it the fixed part.',
    kinds: 'Each mate is coincident when clicked: change its type here (distance, concentric, parallel ...).',
    fromParts: 'Filled by the clicks: the number of the moving part of each mate.', toParts: 'Filled by the clicks: the number of the part each mate goes onto (0 is the fixed part).' },
  // TG-098
  OriginJoint: { solid: 'Click the part that moves. It needs a joint origin (Add joint origin makes one and comes back).',
    parent: 'Click the part it goes onto. It needs a joint origin too (Add joint origin).',
    origin: 'The name of the part\'s joint origin, as given in Joint origin (origin unless renamed).', parentOrigin: 'The name of the parent\'s joint origin.' },
  // TG-144, TG-275
  BentTube: { path: 'Click a sketch or 3D sketch of straight lines: each corner is a bend. No sketch yet? Sketch it now.',
    points: 'Or the corner points, in order: click corners in the 3D view.', radius: 'The bend radius at every corner, at least the tube radius, e.g. 50 mm.' },
  // TG-040
  RevolvedRib: { path: 'Click a sketch of the rib edge, drawn on a plane through the axis from the part out to the part (hub out to flange). Or Sketch it now.' },
  // TG-068
  EvolvedSweep: { outline: 'Click a closed sketch: its outer outline is the path the section runs round. Or Sketch it now.',
    section: 'Click a closed sketch on the Front plane (XZ): x is how far out from the outline (negative is inward), z how far up. Or Sketch it now.' },
  // TG-158
  Web: { paths: 'Click a sketch of the web\'s free edge, drawn across the corner or from wall to wall: its plane comes with it. Or Sketch it now.',
    plane: 'The web\'s mid-plane: the sketch\'s own plane, filled when the sketch is clicked.' },
  // TG-183
  Bead: { path: 'The line the bead runs along: Sketch it now draws it on the sheet (its first line is used), or choose a line.' },
  // TG-276, TG-279
  StructuralMember: { paths: SKETCH_LINES, curves: 'Optional: curves (arcs, splines, sketch paths) to run members along too.' },
  CustomStructuralMember: { paths: SKETCH_LINES, section: 'Click the closed sketch of the section (drawn on any plane, centred on its origin). No sketch yet? Sketch it now.' },
  // TG-228
  PatternOnPath: { path: 'Click the sketch or edge curve the copies follow. Or Sketch it now.', count: 'How many copies, spread evenly along the path when spacing is 0.',
    spacing: 'Optional: the gap between copies, e.g. 20 mm. 0 spreads count copies over the whole path.' },
  // TG-241
  SplitBySurface: { surfaces: 'Click the surfaces to cut with.', paths: 'Or click a sketch of lines: they are swept through the solid along the sketch plane\'s normal. Sketch it now draws one.',
    keepAt: 'Optional: click the pieces to keep. Empty keeps every piece.' },
  // TG-251
  ExtrudeSurface: { curve: 'Click the sketch curve to sweep into a surface. Or Sketch it now.', points: 'Or the points a spline runs through, in order.' },
  // TG-252
  FillSurface: { curves: 'Click the curves round the opening, one closed loop: a closed sketch, or edges taken as curves. Or Sketch it now.', boundary: 'Or the corner points of the boundary, in order.',
    through: 'Optional: click points the surface must pass through.' },
  // TG-254
  FitCurve: { points: 'Click the measured points in order (corners of the model snap; off the model a point lands on the plane facing you through the last one), or choose a list of points (Sketch points, Points on a curve).',
    tolerance: 'How far the curve may stray from the points, e.g. 0.01 mm.' },
  // TG-265
  PointCloudSurface: { points: 'Click the measured points (off the model a point lands on the plane facing you through the last one), or choose a list of points. Points in a file? From a points file reads it and fits the surface.' },
  // TG-215
  GuidedLoft: { profiles: 'Click the section sketches in order, from one end to the other.', guides: 'Click the guide curves (sketches) the loft follows between the sections, each touching every section.',
    fit: 'How the sections follow the guides: stretch keeps their shape, other choices let them turn.', continuity: 'How smooth the loft is: C2 is smoothest. Leave it unless the loft fails.' },
  // TG-224
  MirrorFeatures: { features: 'Click each feature in the Browser (or its body in the 3D view): each click adds it, a second click takes it out.', plane: 'Click the plane or flat face to mirror about.' },
  // TG-237, TG-238
  ScaleSolid: { factor: SCALE_FACTOR, about: SCALE_ABOUT },
  ScaleSolids: { factor: SCALE_FACTOR, about: 'Optional: click the point to scale about. Empty scales about the middle of all the bodies together.', solids: 'Click the bodies to scale together.' },
  // TG-226
  MoveCopy: { dx: 'How far to move along X, e.g. 50 mm (Y and Z below).', about: 'Turn about the X, Y or Z axis through the pivot, or about a clicked face or edge (Turn about a click).',
    aboutAt: 'Click a round face or an edge to turn about its axis, or a flat face to turn about its normal.', angle: 'How far to turn, e.g. 90 deg. 0 only moves.',
    copy: 'On: keep the original and add the copies.', count: 'How many copies, each moved again from the last (a row, or a ring when turned).' },
  // Partly-fixed rows (2026-12-09): TG-073, TG-184
  SheetMetalFlange: { origin: 'Click where its corner goes (a corner snaps), or click a face below to stand it on that face.',
    at: 'Optional: click a face to stand the bracket on: its corner goes at the click, the base leg on the face and the flange rises along the outward normal of the face.',
    onSolid: 'The body with the clicked face. Clicking the face fills it.', spin: 'Turns the bracket about the face normal, e.g. 90 deg points the base leg the other way along the face.',
    kFactor: 'Where the neutral line lies, as a fraction of the thickness from the inside: 0.44 for steel, 0.5 for soft aluminium. Sets the flat length.',
    rule: 'Optional: a shop rule (material, thickness, bend radius and K-factor together), as a Base flange takes. Empty: the values typed here.' },
  // TG-242
  SplitFace: { planeAt: 'Click a flat face whose plane cuts the faces (on this part or another): no plane has to be made first.',
    planeOffset: 'Optional: move that plane along the outward normal of the clicked face, e.g. 10 mm for a split line 10 mm off the face (negative goes into it).',
    planeSolid: 'The body with the clicked face. Empty: the part being split.', plane: 'Or choose a plane that cuts the faces (an origin plane or one of your own).' },
  // TG-246
  TrimByPlane: { keepAt: 'Click the part on the side to keep: that side of the plane stays, whichever way the plane faces.',
    keep: 'Without a click: above keeps the side the plane faces (its normal), below the other side.' },
};

export const LABELS = {
  RemoveBody: { at: 'Bodies to remove' },
  SurfaceFiller: { near: 'Hole edge' },
  NormalProjectProfile: { face: 'Face to project onto' }, NormalProjectCurve: { face: 'Face to project onto' },
  ReplaceFace: { targetAt: 'Face to go to', target: 'Body of that face' },
  IsoFastenerSeries: { at: 'Holes' },
  TrimExtendMember: { faceAt: 'Up to face', faceSolid: 'Body of that face' },
  FastenerInHole: { at: 'Hole wall (head end)' },
  MateSet: { fromPoints: 'Face that moves', toPoints: 'Face it goes onto' },
  OriginJoint: { solid: 'Part (with joint origin)', parent: 'Parent (with joint origin)' },
  BentTube: { path: 'Path sketch', points: 'Corner points' },
  RevolvedRib: { path: 'Rib edge sketch' },
  EvolvedSweep: { outline: 'Outline sketch', section: 'Section sketch' },
  Web: { paths: 'Free edge sketch' },
  StructuralMember: { paths: 'Sketch lines' }, CustomStructuralMember: { paths: 'Sketch lines', section: 'Section sketch' },
  SplitBySurface: { paths: 'Sketch lines' },
  FillSurface: { curves: 'Boundary curves' },
  FitCurve: { points: 'Measured points' }, PointCloudSurface: { points: 'Measured points' },
  GuidedLoft: { guides: 'Guide curves' },
  MirrorFeatures: { features: 'Features to mirror' },
  ScaleSolid: { factor: 'Scale factor', about: 'About point' }, ScaleSolids: { factor: 'Scale factor', about: 'About point' },
  SheetMetalFlange: { at: 'Face to stand on', onSolid: 'Body of that face', spin: 'Turn on the face', kFactor: 'K-factor', rule: 'Sheet rule' },
  SplitFace: { planeAt: 'Face for the plane', planeOffset: 'Offset from that face', planeSolid: 'Body of that face' },
  TrimByPlane: { keepAt: 'Side to keep (click)', keep: 'Side to keep' },
};
