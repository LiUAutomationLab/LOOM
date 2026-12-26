// How a module class shows in the Browser. Since 2026-12-06 the server works the facts out from each class itself
// (mtstudio/studio/class_presentation.py): section, colour kind and step come from its outputs, inputs and knowledge file, with the
// exceptions in the class's own knowledge file (`shows { kind pattern; }`). They arrive on each catalogue row and on each module of a
// class the catalogue does not hold (`shows`); setClassShows keeps the catalogue's for the helpers that only know a class name (the
// ribbon's colours). The rules further down are only the fallback for the moment before the catalogue is in (or an older Studio).
// What stays the app's own: the label (the ribbon's name), the icon and the groups.
//
// Earlier: the label, icon, colour kind, section, group and step-only of a class were decided here in one place. Before 2026-12-06 these were six tables keyed by class name in six files (moduleIcons.js, the kind rules
// of browserColours.js, REFERENCE_CLASSES of moduleCommands.js, the component and mate rules of assemblyTree.js, the categories of
// browserGroups.js and the ribbon labels of commandMap.js); they had drifted (the Holes group missed HoleAtPoints, a Collections helper
// was an assembly component). Those helpers now read from here. Tested in test-class-presentation.mjs against every catalogue class.
//
// Classes the catalogue does not hold (a project's own library, a Collections helper) are described by the server on each module
// (studio_commands._class_facts): `part` (a User Library class that makes its own solid), `summary` and `builds_on` (the standard class
// that makes its body, which gives the colour).
import { COMMAND_TABS } from './commandMap.js';
import { iconFor } from './moduleIcons.js';

const SHOWN = new Map();   // class -> { section, kind, step } as the server worked them out
export function setClassShows(catalog = []) {
  for (const row of catalog || []) if (row?.class && row.shows) SHOWN.set(row.class, row.shows);
}
const showsOf = (cls, module = null, entry = null) => module?.shows || entry?.shows || SHOWN.get(cls) || null;

// ------------------------------------------------------------------ colour kind
// Grids, lists and moved points are not geometry themselves but what other features are placed by: their own hue.
const LAYOUT = /^Collections\.|\.Lists\.|(^|\.)Flatten\b|RectangularGrid|MovePoints|CircularLayout|Parameterization/;
const KIND_RULES = [
  ['material', /AssignMaterial|AssignPlasticRule|\.Decals\.|BodyAppearance|FaceAppearance|SurfaceFinish|DatumFeature|GeometricTolerance|PlasticDefaults|SetProperty/],
  ['output', /StockSize|MeasuredValue/],
  ['reference', /\.Points\.|\.Planes\.|JointOrigin|Joints\.OriginPoint|Operations\.CoordinateSystem/],   // CoordinateSystem: audit PF-038
  ['sketch', /\.Sketches\.|\.Profiles\.|\.Curves\.|\.Surfaces\.|Surface$|TubeCentreLine|ProfileProjector/],
  ['cut', /BooleanDifference|HoleSolid|HoleAtPoints|Engrave|Groove|DeleteFaces|VolumeSplitter|Split|Trim|Cut(?!om)|HoleWizard|TappedHole|HoleSeries|ThreadOnFace|RemoveBody|CoreCavity|ShutOffMould|SideCore|AnglePin|MouldLifter|WallVent|Knurl|Indent|TopologyOptimise|RemoveSmallSolids|SolidSweep/],
  ['layout', /\.Pipes\.(Port|Cursor|RouteStation|PipeRoute)|CableTravel/],
  ['pattern', /Pattern|Repeat|PlaceOnPath|AlongLines|AtPoints|PlaceSolids/],
  ['modify', /FaceDistance|SkinTexture|Fillet|Chamfer|Draft|Shell|PressPull|Mirror|Rotate|Move|Mate|Lip|Snap|PlaceSolid|PlaceByMatrix|LayOnFace|WrapOnFace|FlexSolid|JunctionBlend|DivideFaces|FaceFrame|RepairSolid|RestrictGeometry|Thicken|Offset|\.Joints\.|ReplaceFace|ReshapeFace|Scale|TranslateSolid|AlignSolid|Explode|CaseHalves|SkinBand/],
  ['add', /\.SheetMetal\.|\.Solids\.|BooleanUnion|BooleanIntersection|\.Boss$|Emboss|\.Rib$|\.Assembly\.|\.Hardware\.|\.Import\.|\.Weldments\.|\.Pipes\.|\.Cables\.|Feature(Extrude|Revolve|Sweep)|\.Web$|\.Rest$|RevolvedRib|Glue|BossPair|LivingHinge|PlyStack|PlyDrape/],
];

// What a class does, for its colour. A class of a project's own library takes the kind of the standard class that makes its body
// (`buildsOn`); without one it is 'other', since it can do anything.
export function kindOf(cls, buildsOn = null) {
  const shown = SHOWN.get(cls);
  if (shown?.kind) return shown.kind;
  if (cls && LAYOUT.test(cls)) return 'layout';
  if (!cls || !/^(Geometry|Engineering)\./.test(cls)) return buildsOn && /^(Geometry|Engineering)\./.test(buildsOn) ? kindOf(buildsOn) : 'other';
  return KIND_RULES.find(([, pattern]) => pattern.test(cls))?.[0] || 'other';
}

// ------------------------------------------------------------------ section
// Reference geometry: every plane, every single point (a point set or grid places other features, so it stays in Features), the joint
// origins and the axes made from the built-in origin. The roll-back bar steps over the same modules (featureReplay.js).
const SINGLE_POINTS = /^Geometry\.Points\.(AutoPoint|DirectedPoint|IndexToPoint|LineEndpoint|OffsetAlongNormal|PointAt\w+|PointFromEdges|PointOn\w+|PointThrough\w+|PointXYZ|PointOffset)$/;
const REFERENCE = /^Geometry\.(Planes\.\w+|Joints\.(JointOrigin|OriginPoint)|Operations\.CoordinateSystem)$/;
export const isReferenceModule = module => {
  const shown = showsOf(module?.class, module);
  if (/^[xyz]_axis(_end)?$/.test(module?.name || '') && /^Geometry\.(Curves|Points)\./.test(module?.class || '')) return true;   // the origin axes
  if (shown?.section) return shown.section === 'reference';
  return SINGLE_POINTS.test(module?.class || '') || REFERENCE.test(module?.class || '');
};

// Holes and fasteners (the groups below); hole and thread tools are features of the body they cut, never assembly components.
const HOLES = /\.(HoleSolid|HoleWizard|HoleAtPoints|DishedHole|FlangedHole|IsoTappedHole|IsoHoleSeries|IsoTappedHoleSeries|HoleThroughParts)$/;
const FASTENERS = /^Geometry\.Hardware\.(FastenerPart|FastenerInHole|FastenersInHoles|IsoScrew|IsoHexBolt|IsoNut|IsoWasher|IsoFastenerStack|IsoFastenerSeries|IsoThreadedRod|StandardPart|TurnedFastener|TurnedFasteners|TurnedFastenersAt)$/;
const WELDS = /Weld(?!ment|ed)|WeldAtContact|Bead/;

// A component of an assembly: a standard component, a fastener, or a part of the project (the server's `part`: a User Library class that
// makes its own solid, takes none and is not a weld). Without the server's word (an older Studio) a class outside Geometry counts, but not
// a Collections helper.
export function isComponentModule(module) {
  const cls = module?.class || '';
  if (!cls) return false;
  const shown = showsOf(cls, module);
  if (shown?.section === 'component') return true;
  if (/^Geometry\.Assembly\.(Component|ComponentsFromBodies)$/.test(cls) || FASTENERS.test(cls)) return !shown;
  if (cls.startsWith('Geometry.')) return false;
  if (typeof module.part === 'boolean') return module.part;
  return !/^Collections\./.test(cls) && !WELDS.test(cls.split('.').pop());
}

const MATE = /^Geometry\.(?:Assembly\.MateSolids?|Joints\.(?!JointOrigin$|JointPosition$|OriginPoint$|ContactSet$|MotionTrace$|RotateJoint$)\w+)$/;
export const isMateModule = module => { const shown = showsOf(module?.class, module); return shown?.section ? shown.section === 'mate' : MATE.test(module?.class || ''); };

// ------------------------------------------------------------------ groups
// Four or more of these fold into one row of the Features list (browserGroups.js), whatever their names.
export const CATEGORIES = [
  { id: 'holes', label: 'Holes', test: cls => HOLES.test(cls) },
  { id: 'fasteners', label: 'Fasteners', test: cls => FASTENERS.test(cls) },
  { id: 'welds', label: 'Welds', test: cls => WELDS.test(String(cls).split('.').pop()) },
  { id: 'placements', label: 'Placements', test: cls => /\.(PlaceByMatrix|TranslateSolid|PlaceSolid|AlignSolid)$/.test(cls) },
];
export const categoryOf = cls => CATEGORIES.find(row => row.test(cls || '')) || null;

// ------------------------------------------------------------------ label
// The ribbon's name for a class ("Extrude" for ExtrudeClosedProfile), else the class name in words ("Annular sector profile"). A class of
// the project keeps its own name: it is the user's.
const RIBBON_LABELS = new Map();
(function walk(value) {
  if (Array.isArray(value)) { value.forEach(walk); return; }
  if (!value || typeof value !== 'object') return;
  if (typeof value.class === 'string' && typeof value.label === 'string' && !RIBBON_LABELS.has(value.class)) RIBBON_LABELS.set(value.class, value.label);
  for (const child of Object.values(value)) if (child && typeof child === 'object') walk(child);
})(COMMAND_TABS);

export const wordsOf = name => String(name || '').replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/([A-Z]+)([A-Z][a-z])/g, '$1 $2')
  .replace(/^(\w)(.*)$/, (all, first, rest) => first + rest.replace(/\b([A-Z])([a-z])/g, (_, a, b) => a.toLowerCase() + b));

export function labelOf(cls) {
  const text = String(cls || ''), last = text.split('.').pop();
  if (RIBBON_LABELS.has(text)) return RIBBON_LABELS.get(text);
  if (/^Variant_/.test(last)) return null;   // a configured variant: moduleCommands.shortClass says it
  return /^(Geometry|Engineering)\./.test(text) ? wordsOf(last) : last;
}

// ------------------------------------------------------------------ steps
// A module whose outputs are all values (text, numbers, a pipe cursor or port) makes nothing to see: the tree marks it as a step.
const GEOMETRY = /Solid|Surface|Curve|Profile|Point|Plane|Mesh|Line|Shape|Wire|Sketch|Body|Assembly|Group|Frame|Polygon|Spline|Arc|Circle/;
export const isStepOnly = (outputs = []) => outputs.length > 0 && !outputs.some(row => GEOMETRY.test(row?.type || ''));

// ------------------------------------------------------------------ all of it
// `entry`: the class's catalogue row ({ summary, outputs }) when it has one; `module`: the module (its server facts for other classes).
export function classView(cls, { entry = null, module = null } = {}) {
  const outputs = entry?.outputs || module?.outputs || [];
  const probe = module || { name: '', class: cls, ...(entry?.shows ? { shows: entry.shows } : {}) };
  const shown = showsOf(cls, module, entry);
  return {
    label: shown?.label || labelOf(cls), icon: iconFor(cls), kind: shown?.kind || kindOf(cls, module?.builds_on || null),
    section: isReferenceModule(probe) ? 'reference' : isComponentModule(probe) ? 'component' : isMateModule(probe) ? 'mate' : 'feature',
    category: categoryOf(cls)?.id || null, step: typeof shown?.step === 'boolean' ? shown.step : isStepOnly(outputs), summary: entry?.summary || module?.summary || '',
  };
}
