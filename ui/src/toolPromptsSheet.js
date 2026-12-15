// Row hints (PROMPTS) and row names (LABELS) for the sheet-metal tools, merged into toolPrompts.js. Keyed by the class's own name (the last part of its
// qualified name), then the input. See toolPrompts.js for the form a hint takes.
//
// Audit SM-004 (2026-12-08): the flange, hem, jog and corner panels had only the general hints ("Type a value in mm.", "Click edges"), so rows such as
// lengthFrom, position or relief said nothing of what they do. The words follow the classes' own descriptions in 12SheetMetal. The forms placed by a
// click on the sheet (Dimple, Louver, Slot, Vent, Tab, Sketched bend) have their hints in toolPromptsHints.js.

const SHEET = 'Click the sheet-metal part (the base flange, or the latest sheet feature on it).';
const EDGE = what => `Click near each sheet edge that gets a ${what}. It bends toward the face the edge is clicked on: an edge of the top face bends up.`;
const BEND_RADIUS = 'Inside bend radius. 0 takes the sheet\'s own radius (set on the base flange).';
const START_INSET = 'Shortens it from the start of the edge, to clear a corner or make a tab. 0 runs from the edge\'s end.';
const END_INSET = 'Shortens it from the other end of the edge. 0 runs to the edge\'s end.';
const RELIEF = 'The notch cut beside it where an inset leaves it short of the edge, so the bend does not tear: rectangular, round (obround is the same) or none.';
const RELIEF_WIDTH = 'Width of that notch. 0 takes the sheet thickness.';
const RELIEF_DEPTH = 'How deep the notch goes into the sheet. 0 takes bend radius + thickness.';
const CORNER_POINTS = 'Click at or near each corner to treat.';
const INSETS = { startInset: START_INSET, endInset: END_INSET };
// Audit SM-017/SM-018 (2026-12-08): a feature's own K-factor; a relief sized by a ratio of the thickness
const RELIEF_RATIO = 'Optional: sizes the notch from the thickness, as SolidWorks: ratio x thickness wide, running that far past the bend (0.05 to 2). A width or depth typed above still wins.';
const OWN_K = "Optional: this feature's own K-factor (0 to 1) for its bends, in place of the sheet's bend method. Empty keeps the sheet's.";
// Audit SM-001 round 3 (2026-12-09): a bend table may be a CSV or an Excel file; one example ships with LOOM
const BEND_TABLE_FILES = 'A CSV or Excel file (.xlsx, .xls) in Specs/bend_tables, User Library first, named without its extension: thickness, radius, angle and allowance (or deduction) per row. Try "Mild steel DIN 6935 example", the one that ships, and copy it for your own.';
const OWN_TABLE = `Optional: a shop bend table for this feature's bends only. ${BEND_TABLE_FILES}`;
const RELIEFS = { relief: RELIEF, reliefWidth: RELIEF_WIDTH, reliefDepth: RELIEF_DEPTH, reliefRatio: RELIEF_RATIO };

export const PROMPTS = {
  BaseFlange: {
    profile: 'Choose the closed sketch (or polygon) that is the outline of the flat plate.',
    material: 'What the sheet is made of, such as Steel or Aluminium. Empty: the part has no mass yet.',
    plane: 'The plane the outline is drawn on; the plate is thickened along its normal.',
    thickness: 'Sheet thickness, e.g. 2 mm. Every later feature on this sheet shares it.',
    bendRadius: 'Inside bend radius the flanges, hems and jogs on this sheet use unless they set their own.',
    kFactor: 'Where the neutral line lies across the thickness, from the inside: 0.44 is typical for steel, 0.5 for soft aluminium. Sets the flat length of each bend.',
    rule: 'A named shop rule (material, thickness, radius and K-factor together, e.g. Mild steel 2.0 mm). It overrides those rows; leave it empty to give them yourself.',
    bendMethod: 'How a bend\'s flat length is worked out: k-factor from the neutral radius; allowance or deduction from the bend value below (for a 90 deg bend); table from the bend table below.',
    bendTable: `With the bend method table: the shop bend table every bend of the part reads. ${BEND_TABLE_FILES}`,
    bendValue: 'The 90 deg bend allowance (or deduction) when the bend method is allowance or deduction; scaled for other angles.',
  },
  EdgeFlange: {
    sheet: SHEET, at: EDGE('flange'),
    length: 'How long the flange is, measured from where Length from says (from the end of the bend by default).',
    angle: 'How far it is bent: 90 deg stands upright, up to 180 deg.',
    bendRadius: BEND_RADIUS, ...INSETS, ...RELIEFS,
    relief: 'The notch cut beside it where an inset leaves it short of the edge, so the bend does not tear: rectangular, round (obround is the same), tear (a slit) or none.',
    kFactor: OWN_K, bendTable: OWN_TABLE,
    lengths: 'Optional: a length for each clicked edge, in the order you clicked them, in place of Length (e.g. [20 mm, 10 mm]).',
    upTo: 'Optional: click a vertex; each flange runs up to where it lies along the flange, in place of Length. Straight edges only.',
    upToFace: 'Optional: click a flat face of another part. The flange stops where it first touches it.',
    merge: 'With Up to face on the edge of a flat sheet in line with the flange: the two become one sheet.',
    corner: 'Where flanges on two edges picked together meet at a corner: open leaves them apart; closed runs each into the corner and mitres them, leaving the corner gap; welded closes the gap.',
    cornerGap: 'The gap left between two mitred flanges at a closed corner.',
    lengthFrom: 'Where the length is measured from: bend end (the flat flange alone), outer or inner (the virtual sharp outside or inside the bend), or tangent (the bend\'s outer tangent).',
    position: 'Where the flange stands against the edge: bend outside (the bend starts at the edge), material inside (its outside flush with the edge) or material outside (its inside flush). The sheet is cut back to make room.',
    flip: 'Bends the flange toward the other face.',
    setBack: 'Moves the bend this far inside the clicked edge, the sheet cut back to it: for an edge drawn short of where the bend starts.',
    startTaper: 'Leans the start side of the flange in by this angle, for a tapered flange (straight edges only).',
    endTaper: 'Leans the end side in by this angle.',
    outline: 'Optional: points round the outline of the flange\'s flat part (x along the edge, y up the flange), one side on y = 0. It sets the width, insets and length.',
  },
  MiterFlange: {
    sheet: SHEET, at: 'Click one point on each edge of the chain (the sides of a tray): each gets a flange, mitred where two meet at a corner.',
    length: 'How long each flange is, from the end of its bend.', angle: 'How far they are bent: 90 deg stands upright.',
    bendRadius: BEND_RADIUS, cornerGap: 'The gap left between two flanges where they meet at a corner, ready to weld or to leave as a seam.', ...INSETS,
    kFactor: OWN_K, bendTable: OWN_TABLE,
  },
  Hem: {
    sheet: SHEET, at: 'Click near each sheet edge to fold back. It folds over the face the edge is clicked on.',
    length: 'How long the folded-back return is.',
    gap: 'The space between the two layers (open hem), or the round opening\'s diameter (teardrop, at least 1.5 x the thickness). Empty takes the hem gap of the sheet rule, else 0.5 mm.',
    style: 'open leaves the gap between the layers; closed crushes them flat; teardrop folds on to 200 deg round a round opening; rolled rolls the edge round; double folds the return back once more (three layers in a Z).',
    radius: 'Inside radius of the curl, for teardrop and rolled. 0 takes it from the gap.', rollAngle: 'How far a rolled hem turns, 90 to 330 deg.',
    ...INSETS, ...RELIEFS, kFactor: OWN_K, bendTable: OWN_TABLE,
    // Audit SM-019 (2026-12-08): reverse, position and a miter gap, as SolidWorks' hem
    flip: 'Folds the hem toward the other face.',
    position: 'Where the hem sits against the edge: bend outside (the fold starts at the edge), material inside (its outside flush with the edge, the sheet cut back) or material outside.',
    cornerGap: 'Optional: hems on edges that meet at a corner are mitred, leaving this gap. Empty leaves the corner open.',
  },
  Jog: {
    sheet: SHEET, at: EDGE('jog (a step out of the sheet\'s plane)'),
    height: 'The flat between the two bends: the step is about height + 2 x (bend radius + thickness).',
    length: 'The flat that runs on after the second bend.', bendRadius: BEND_RADIUS, ...INSETS, kFactor: OWN_K, bendTable: OWN_TABLE,
    angle: 'How far each of the two bends turns: 90 deg steps square, less makes a sloping step.',
    position: 'Where the first bend sits against the edge: bend outside, material inside (flush outside) or material outside (flush inside).',
    // Audit SM-019 round 3 (2026-12-09): a jog at a sketch line, as SolidWorks' Jog
    path: 'Optional, in place of edges: a line drawn square across a plain base sheet. The side away from Stays flat steps; the blank keeps its size.',
    hold: 'With a sketch line: click the side of the sheet that stays flat; the other side steps.',
    direction: 'With a sketch line: the step goes up (toward the normal of the sheet) or down.',
  },
  // Hands-on HS-13 (2026-12-08): the first step is the edge, as SolidWorks' Rip asks for it
  Rip: {
    sheet: SHEET, at: 'Click the corner edge to rip: a straight edge of the base or of a flat flange. Each click rips one more edge.',
    path: 'Optional: a line to rip along instead of a clicked edge; it is laid onto the base flange.', width: 'How wide the slit is, e.g. 0.5 mm.',
  },
  CornerRelief: {
    sheet: SHEET, at: 'Click at or near each corner where the bends of two flanges meet (or tick All corners).',
    // Audit SM-020 (2026-12-08): more relief shapes and every corner at once
    shape: 'rectangular takes out the corner up to where the flange walls start; obround the same with its inside end rounded; round cuts a hole round the corner; tear is a slit on the corner\'s bisector; constant width is that slit as wide as the size.',
    allCorners: 'Relieves every corner of the base where two bends meet, as well as any you click.',
    size: 'How far the relief goes beyond the bends (round: added to bend radius + thickness).',
  },
  CornerTrim: {
    sheet: SHEET, at: 'Optional: click where each trim goes, as it lies on the flat pattern. Empty trims both ends of every bend line.',
    kind: 'circular or square cut a relief at each point; round or chamfer break the flat outline\'s corner nearest it. The folded part is left as it is.',
    size: 'The relief\'s radius (or half side), or the round\'s radius or chamfer setback.',
  },
  // Audit SM-009 (2026-12-09): a corner closed between flanges made by separate features
  ClosedCorner: {
    sheet: SHEET, at: 'Click the flat face of the flange to extend, then the flange it meets at the corner. Click more pairs to close more corners.',
    kind: 'butt mitres the two flanges; overlap runs the first over the end of the second; underlap runs the second over the end of the first.',
    gap: 'The gap left between the flanges. Empty: the flange gap of the sheet rule (0.1 mm).',
    ratio: 'Overlap and underlap: how far the covering flange runs across the thickness of the other (1: to its outside face).',
  },
  BreakCorner: {
    sheet: SHEET, at: CORNER_POINTS + ' Corners of the base flange, in the sheet plane.',
    kind: 'round rounds the corner; chamfer cuts it straight.', size: 'The round\'s radius, or the chamfer\'s setback along each edge.',
  },
  ContourFlange: {
    // audit SM-010 round 3 (2026-12-09): several edges make a chain, mitred where they meet (SolidWorks' Miter flange)
    sheet: SHEET, at: 'Click near the sheet edge the profile runs off; the flange runs the whole edge long. Click more edges, end to end, to run it round a chain, mitred at the corners.',
    profile: 'Choose the profile drawn square to that edge (lines only: the flange\'s centre line). Each corner becomes a bend.',
    bendRadius: BEND_RADIUS, flip: 'Runs the profile from its other end.',
    startOffset: 'Optional: how far short of the start of the edges the flange stops. Empty runs it from the start.',
    endOffset: 'Optional: how far short of the end of the edges the flange stops. Empty runs it to the end.',
  },
  SweptFlange: {
    sheet: SHEET, at: 'Click near each sheet edge the flange is swept along, end to end: curved or straight.',
    profile: 'Choose the profile of the flange, drawn square to the edge.', bendRadius: BEND_RADIUS,
    // audit SM-010 (2026-12-08): the flange stopped short of the chain's ends
    startOffset: 'How far short of the start of the edges the flange stops (on a straight end edge). 0 runs it from the start.',
    endOffset: 'How far short of the end of the edges the flange stops (on a straight end edge). 0 runs it to the end.',
  },
  FlangedCutout: {
    sheet: SHEET, profile: 'Choose the closed outline of the opening, drawn on a plane over the sheet.', plane: 'The plane the outline is drawn on; it is cut through along its normal.',
    height: 'How tall the flange round the rim of the opening stands.', angle: 'How far that flange is bent: 90 deg stands upright.',
    bendRadius: BEND_RADIUS, flip: 'Stands the flange toward the other side of the sheet.',
  },
  WallBend: {
    sheet: SHEET, wall: 'Choose the flat plate (one sheet thickness) that stands on an edge of the sheet.',
    at: 'Click the sheet edge the wall stands on, on the face it stands toward.', bendRadius: BEND_RADIUS, relief: RELIEF,
  },
  SheetGusset: {
    sheet: SHEET, at: 'Click the round part of a bend, where the gusset goes along it.',
    width: 'How wide the gusset is, along the bend.', depth: 'How far back along the panel it runs, from the inside sharp.', height: 'How far up the flange it runs. 0 makes it the same as the depth.',
  },
  // Audit SM-011 (2026-12-08): a Path flange follows an open sketch, in place of typed corner points
  PathFlange: {
    path: 'Optional: choose an open sketch (or polyline) of straight lines; its corners become the bends. Leave the points empty then.',
    points: "The corners of the sheet's centre line, three or more in one plane. Empty when a path is chosen.",
  },
  ConvertToSheet: {
    solid: 'Click the solid to make into sheet metal: a flat plate, a bent part or a shelled box.',
    bendRadius: 'Inside radius of the flanges added to it later (its own bends keep theirs).', kFactor: 'Where the neutral line lies across the thickness, from the inside (0.44 is typical for steel).',
    // Audit SM-024 (2026-12-08): the thickness was inferred and never shown or set
    thickness: 'Optional: the thickness the part should have. Empty takes what the solid measures (the row shows it once the solid is picked); a value the solid does not measure (within 2 %) is refused with what it does measure.',
    fixed: 'Optional: click the panel that stays put; empty takes the biggest panel.', bends: 'Optional: click the sharp corners that are bends; empty takes all of them.',
  },
  FlatPattern: {
    sheet: 'Click the folded sheet-metal part to lay flat, as it is cut before bending.',
    // Audit SM-005 round 3 (2026-12-09): the fixed face and the grain direction of SolidWorks' Flat-Pattern
    fixed: 'Optional: click the panel that stays put; the flat is laid in its plane, where it is on the part. Empty keeps the base.',
    grain: 'Optional: click a straight edge the grain runs along; the flat is turned so it runs along X (the x of the DXF) and the cut list gives the blank along and across the grain.',
  },
  // audit SM-022 (2026-12-08): the punch placed at points, as a forming tool is
  Stamp: {
    sheet: SHEET, tool: 'Click the punch solid: the shape to press, standing up from the bottom face of the sheet.',
    at: 'Optional: click the points on the sheet to press the punch at, one form each. Empty presses it where it is drawn. While clicking, Tab turns the punch over and the left and right arrow keys turn it by 90 deg (Shift: 15 deg).',
    insertionPoint: "Optional: the punch's point that goes on each point in At. Empty uses the middle of the punch.",
    rotation: "Turns the punch about the sheet's normal before it is placed.",
    // Audit SM-022 round 3 (2026-12-09): a SolidWorks forming tool's stopping face and faces to remove, and Tab to flip
    stopAt: "Optional: click the punch's stopping face, a flat face that lies on the sheet: the punch is moved so that face sits on the bottom face of the sheet.",
    remove: 'Optional: click flat faces of the punch to leave open: the wall over each is cut away, as a louver mouth or an open-topped boss.',
    flip: 'Turns the punch over: it presses from the top face down (Tab while clicking At).',
  },
  Unfold: {
    sheet: 'Click the folded sheet-metal part to lay flat in place (Refold folds it back with the cuts made meanwhile).',
    bends: 'Optional: click the bends to unfold; the rest stay bent. Empty unfolds every bend.', fixed: 'Optional: click the panel that stays where it is; empty keeps the base.',
  },
  Refold: { sheet: 'Click the unfolded sheet to fold back.', bends: 'Optional: click the flat bend zones to fold back; the rest stay flat. Empty folds every bend.' },
};

export const LABELS = {
  BaseFlange: { kFactor: 'K-factor', rule: 'Sheet rule', bendValue: 'Bend allowance or deduction' },
  EdgeFlange: { merge: 'Join to that sheet', at: 'Edges to flange', lengthFrom: 'Length measured from', position: 'Flange position', setBack: 'Bend set back', flip: 'Bend the other way', outline: 'Flange outline',
    lengths: 'Length of each edge', upTo: 'Up to vertex', upToFace: 'Up to face', kFactor: 'Own K-factor', reliefRatio: 'Relief ratio' },
  MiterFlange: { at: 'Edges of the chain' },
  Hem: { at: 'Edges to hem', length: 'Return length' },
  Jog: { at: 'Edges to jog', height: 'Step', length: 'Run after the step', path: 'Sketch line to jog at', hold: 'Stays flat', direction: 'Step direction' },
  CornerRelief: { at: 'Corners', shape: 'Relief shape', allCorners: 'All corners' },
  BreakCorner: { at: 'Corners' },
  CornerTrim: { at: 'Trim points' },
  ClosedCorner: { at: 'Flanges, in pairs', kind: 'Corner type', ratio: 'Overlap ratio' },
  Rip: { at: 'Edges to rip', path: 'Line to rip along' },
  FlangedCutout: { height: 'Flange height', flip: 'Flange the other way' },
  FlatPattern: { fixed: 'Fixed face', grain: 'Grain direction' },
  Stamp: { stopAt: 'Stopping face', remove: 'Faces to remove', flip: 'Turn over' },
};
