// Groups of rows in a feature panel (Audit PF-010, 2026-12-08): as SolidWorks' PropertyManager has Direction 2, Draft, Thin feature and Feature scope,
// the rows that belong together sit under one title, and an optional group has a tick in its title: ticked, its rows open and apply; unticked, they are
// folded away and cleared, so the class defaults apply. Pure functions; ModuleForm.jsx draws the groups.
//
// A group: { id, title, rows: [input names], optional, switch, classes }
//   rows      the inputs it holds, in order; a class with none of them has no such group, so one entry serves every class with those inputs
//   optional  a tick in the title turns the group on and off
//   switch    (optional groups) a Boolean input the tick sets: true when ticked, cleared when not (a class with `thin` and `thickness`, say)
//   classes   short class names the group is kept to; without it, any class with one of the rows has the group
// A new class (the unified Extrude, say) gets its groups by naming its inputs here, or with an entry kept to its class name.
export const PANEL_GROUPS = [
  { id: 'direction2', title: 'Direction 2', rows: ['count2', 'spacing2', 'nx2', 'ny2', 'nz2'], optional: true },
  { id: 'from', title: 'From', rows: ['fromPlane', 'startOffset'], optional: true },
  { id: 'limits', title: 'Limits', rows: ['angleMin', 'angleMax', 'offsetMin', 'offsetMax'], optional: true },
  { id: 'scope', title: 'Feature scope', rows: ['keepFeatures', 'keepCuts'], optional: true },
  { id: 'fillet-options', title: 'Fillet options', rows: ['continuity', 'corner', 'tangentChain'], classes: ['FilletEdges'] },
  // Hands-on HS-01 (2026-12-08): Edge flange showed 19 rows open and Hem 12; the common case needs the edges and a length (and the angle, the
  // bend radius, the hem's gap and style). The rest folds away. Names shared with unrelated classes (corner, position, flip, radius) are kept to
  // the sheet-metal classes that mean them.
  { id: 'insets', title: 'Insets', rows: ['startInset', 'endInset'] },
  // 2026-12-09 (AS-014 follow-up): where a part is placed, its own bindings (placeBindings.js withPlaceRows adds the rows on a part's panel)
  { id: 'place', title: 'Place', rows: ['placeDx', 'placeDy', 'placeDz', 'placeAngle'], optional: true },
  { id: 'relief', title: 'Relief', rows: ['relief', 'reliefWidth', 'reliefDepth', 'reliefRatio'] },
  { id: 'corners', title: 'Corners', rows: ['corner', 'cornerGap'], classes: ['EdgeFlange', 'MiterFlange', 'Hem'] },
  { id: 'position', title: 'Position', rows: ['lengthFrom', 'position', 'setBack', 'flip'], classes: ['EdgeFlange', 'Hem', 'Jog'] },      // Hem, Jog: audit SM-019
  { id: 'flange-shape', title: 'Taper and outline', rows: ['startTaper', 'endTaper', 'outline'], classes: ['EdgeFlange'] },
  { id: 'rolled-hem', title: 'Rolled hem', rows: ['radius', 'rollAngle'], classes: ['Hem'] },
  // Audit SM-008/SM-017 (2026-12-08): a length per edge or up to a vertex, and a feature's own K-factor, wait folded with the rows they go with
  { id: 'edge-lengths', title: 'Length per edge', rows: ['lengths', 'upTo', 'upToFace', 'upToSolid', 'merge'], classes: ['EdgeFlange'] },
  { id: 'bend-allowance', title: 'Bend allowance', rows: ['kFactor', 'bendTable'], classes: ['EdgeFlange', 'MiterFlange', 'Hem', 'Jog'] },
  { id: 'bend-table', title: 'Bend table', rows: ['bendTable'] },
  // Hands-on HS-13 (2026-12-08): Rip's edges are clicked; a line to rip along instead waits folded here (it guessed the Z axis as a step)
  { id: 'rip-line', title: 'Line instead of edges', rows: ['path'], classes: ['Rip'] },
  // Hands-on HS-15 (2026-12-08): Vent opened with 13 rows in one list; the common case is the sheet, the centre, the opening and the grid's size
  { id: 'vent-spacing', title: 'Spacing and direction', rows: ['pitchU', 'pitchV', 'angle'], classes: ['Vent'] },
  { id: 'vent-area', title: 'Fill an area', rows: ['outline', 'margin', 'fill'], classes: ['Vent'] },
  // Hands-on HA-21 (2026-12-08): a Mate or joint panel is part, face, parent, face and the joint's own value; what the clicks set for you (what each
  // click landed on, faces against each other, which end goes in) and the relation rarely change, so they wait folded under one title
  { id: 'mate-options', title: 'Pick options', rows: ['relation', 'flip', 'axisEnds', 'fromEntity', 'toEntity'],
    classes: ['MateSolid', 'MateSolids', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint', 'PinSlotJoint', 'UniversalJoint', 'GeneralJoint'] },
  // Constrain keeps its Flip in sight: turning a mate to the other side is part of choosing the mate there
  { id: 'constrain-fixed', title: 'Onto a plane or an axis', rows: ['toPlane', 'toLine'], optional: true, classes: ['Constrain'] },
  { id: 'constrain-picks', title: 'Pick options', rows: ['axisEnds', 'fromEntity', 'toEntity'], classes: ['Constrain'] },
  // Tool guide re-check batch G (2026-12-09): panels that opened with every option as a step. The common case stays in sight (Extrude drafted:
  // depth and angle; Feature extrude: add or cut and how far; Loft: the sections; Thread and Threaded rod: size, length and detail); the rest
  // waits folded under a title that says what it is for. Kept to their classes: these names (side, hand, form, offset) mean other things elsewhere.
  { id: 'drafted-side2', title: 'Direction 2', rows: ['distance2', 'angle2'], optional: true, classes: ['ExtrudeDrafted'] },     // TG-205
  { id: 'drafted-corners', title: 'Corners when widening', rows: ['corners'], classes: ['ExtrudeDrafted'] },
  { id: 'feature-draft', title: 'Draft', rows: ['draft'], optional: true, classes: ['FeatureExtrude'] },                         // TG-212
  { id: 'feature-stop-body', title: 'Stop face on another body', rows: ['target'], classes: ['FeatureExtrude'] },
  { id: 'loft-regions', title: 'Selected contours', rows: ['contours'], optional: true, classes: ['LoftSketches', 'LoftOptions', 'GuidedLoft'] },      // gap audit SK-106
  { id: 'loft-skin', title: 'Skin', rows: ['ruled', 'smoothing', 'continuity', 'compatible'], classes: ['LoftOptions'] },       // TG-221
  { id: 'loft-ends', title: 'Ends', rows: ['startPoint', 'startDirection', 'startTangent', 'startVector', 'endPoint', 'endDirection', 'endTangent', 'endVector'], classes: ['LoftOptions'] },
  // Loft's Thin feature (Audit PF-025): ticked on as Extrude's is, the switch `thin` set by the tick
  { id: 'loft-thin', title: 'Thin feature', rows: ['wall', 'wallSide'], optional: true, switch: 'thin', classes: ['LoftOptions'] },
  { id: 'thread-form', title: 'Thread form', rows: ['pitch', 'form', 'starts', 'hand', 'tolerance'], classes: ['ThreadOnFace', 'IsoThreadedRod'] },   // TG-245, TG-272
  { id: 'thread-ends', title: 'Start and end', rows: ['offset', 'upToAt', 'easeOut', 'flip'], classes: ['ThreadOnFace'] },
  { id: 'rod-finish', title: 'Ends and look', rows: ['chamfer', 'material', 'colour'], classes: ['IsoThreadedRod'] },
  { id: 'pipe-radius', title: 'Radius instead of diameter', rows: ['radius'], classes: ['PipeAlongCurve'] },                     // TG-229: one size row
  { id: 'coil-sizing', title: 'Sizing and winding', rows: ['drive', 'height', 'place', 'diameter', 'section', 'hand'], classes: ['Coil'] },   // TG-199
  { id: 'sweep-scale', title: 'Size along the path', rows: ['scales', 'law'], classes: ['SweepSections'] },                      // TG-244: one section scaled
  { id: 'sheet-rule', title: 'Sheet rules', rows: ['rule', 'bendMethod', 'bendValue'], classes: ['BaseFlange'] },                // TG-182
  { id: 'flange-rule', title: 'Sheet rules', rows: ['rule', 'kFactor'], classes: ['SheetMetalFlange'] },                          // TG-184: a sheet part's rules, folded
  { id: 'boundary-more', title: 'Shape the patch', rows: ['through', 'continuities', 'crown', 'join'], classes: ['BoundarySurface'] },   // TG-248
  { id: 'net-more', title: 'Each edge on its own', rows: ['continuities'], classes: ['NetSurface'] },
  // Tool guide batch I (2026-12-09), constructionInputs.js: what a click or a sketch replaces waits folded, so the panel asks for the click.
  // TG-237/238 Scale: one factor; a factor per axis is ticked on (unticked, the class's 1 applies)
  { id: 'non-uniform', title: 'Non-uniform', rows: ['factorX', 'factorY', 'factorZ'], optional: true, classes: ['ScaleSolid', 'ScaleSolids'] },
  // TG-226 Move/Copy: the move (dx, dy, dz) in sight; the turn, the copies and the written forms (axis line, matrix, more bodies) under titles
  { id: 'move-turn', title: 'Turn', rows: ['angle', 'about', 'aboutAt', 'pivot', 'aboutSolid'], classes: ['MoveCopy'] },
  { id: 'move-copies', title: 'Copies', rows: ['copy', 'count'], classes: ['MoveCopy'] },
  { id: 'move-written', title: 'Axis line, matrix, more bodies', rows: ['axis', 'matrix', 'solids'], optional: true, classes: ['MoveCopy'] },
  // TG-191, TG-144/275, TG-040, TG-068, TG-158, TG-252: a sketch is the input; typed points are the other way, folded (Extrude surface's points
  // stay under More: no group here names an Extrude class)
  { id: 'points-instead', title: 'Points instead of a sketch', rows: ['points'], optional: true, classes: ['PathFlange', 'BentTube', 'RevolvedRib', 'Web'] },
  { id: 'evolved-points', title: 'Points instead of sketches', rows: ['points', 'profile'], optional: true, classes: ['EvolvedSweep'] },
  { id: 'fill-points', title: 'Points instead of curves', rows: ['boundary'], optional: true, classes: ['FillSurface'] },
];

const short = cls => String(cls || '').split('.').pop();
const filled = (values, name) => Boolean(String(values?.[name] ?? '').trim());

// The groups of a class's panel: each with the row objects it holds (from `rows`, the panel's rows in class order). A required input with no
// default is never put in a group: it is a step the panel asks for.
export function groupsFor(cls, rows = [], table = PANEL_GROUPS) {
  const byName = new Map(rows.map(row => [row.name, row]));
  const taken = new Set(), out = [];
  for (const group of table) {
    if (group.classes && !group.classes.includes(short(cls))) continue;
    const members = group.rows.map(name => byName.get(name)).filter(row => row && !(row.required && !row.default) && !taken.has(row.name) && row.name !== group.switch);
    if (!members.length) continue;
    if (group.switch && !byName.has(group.switch)) continue;
    members.forEach(row => taken.add(row.name));
    out.push({ id: group.id, title: group.title, optional: Boolean(group.optional), switch: group.switch || null, rows: members });
  }
  return out;
}

// The names of every input a group holds, its switch too: the panel leaves them out of its steps and its More list.
export const groupedNames = groups => new Set(groups.flatMap(group => [...group.rows.map(row => row.name), ...(group.switch ? [group.switch] : [])]));

// Whether an optional group starts ticked: its switch is on, or one of its rows has a value (the file states one, or the last one used).
export function groupOn(group, values = {}) {
  if (group.switch) return /^\s*true\s*$/.test(String(values[group.switch] ?? ''));
  return group.rows.some(row => filled(values, row.name));
}

// The values a tick or untick writes: unticked, the group's rows are cleared (the class defaults apply, and an edit removes the lines from the
// file) and its switch is cleared; ticked, its switch is set true.
export function groupValues(group, on) {
  const out = on ? {} : Object.fromEntries(group.rows.map(row => [row.name, '']));
  if (group.switch) out[group.switch] = on ? 'true' : '';
  return out;
}
