// Audit SK-017 (2026-12-08): the sketch tool's options in one compact panel docked at the left of the sketch view, as SolidWorks'
// PropertyManager: the tool's name, its ways as small icon buttons, its options, and a Construction switch. The ways had long labels in a
// chip at the top right that wrapped onto two or three rows ("Trim to closest (drag an end to extend)"); now each has a short label (or an
// icon) and the long text is its tooltip and its name for screen readers. Pure, so it is tested without a browser (ui/test-sketch-tool-panel.mjs).
import { edgesOf, setConstruction } from './sketchModel.js';

// The panel's title for each tool.
export const TOOL_TITLES = { line: 'Line', axis: 'Centre line', rect: 'Rectangle', circle: 'Circle', arc: 'Arc', polygon: 'Polygon', slot: 'Slot', ellipse: 'Ellipse',
  spline: 'Spline', mirror: 'Mirror', cline: 'Construction line', chamfer: 'Chamfer', blend: 'Blend curve', extend: 'Extend', dimension: 'Dimension', trim: 'Trim', text: 'Text' };

// Tools that draw new lines or curves: these can draw them as construction (the switch in the panel).
export const CONSTRUCTION_TOOLS = ['line', 'rect', 'circle', 'arc', 'polygon', 'slot', 'ellipse', 'spline'];

// The short label of each way, by tool and id. A way with an icon (sketchToolIcons) shows the icon; the short label is then its fallback.
const SHORT = {
  rect: { corner: 'Corner', centre: 'Centre', three: '3 pt', round: 'Round' },
  circle: { centre: 'Centre', three: '3 pt', two: '2 pt', tan2: '2 tan', tan3: '3 tan' },
  arc: { three: '3 pt', centre: 'Centre', tangent: 'Tangent' },
  polygon: { 6: '6', 3: '3', 4: '4', 5: '5', 8: '8' },
  slot: { straight: 'Straight', centre: 'Centre', overall: 'Overall', arc: 'Arc', three: '3 pt arc', along: 'Along' },
  line: { line: 'Line', midpoint: 'Mid' },
  spline: { through: 'Through', control: 'Control', control5: 'Deg 5' },
  mirror: { linked: 'Linked', copy: 'Copy' },
  cline: { free: 'Free', horizontal: 'H', vertical: 'V', angle: '∠', parallel: '∥', perpendicular: '⊥', tangent: 'Tan pt', tangentat: 'Tan at', common: 'Tan 2', bisector: 'Bisect' },
  chamfer: { equal: 'Equal', two: '2 dist', angle: 'Dist ∠' },
  blend: { g1: 'G1', g2: 'G2', g3: 'G3', g4: 'G4' },
  extend: { next: 'Next', surface: 'Surface' },
  dimension: { smart: 'Smart', chain: 'Chain', baseline: 'Baseline', ordinate: 'Ordinate' },
  trim: { closest: 'Closest', power: 'Power', corner: 'Corner', inside: 'Inside', outside: 'Outside' },
  text: { line: 'Straight', path: 'On curve' },
  polygonMode: { inscribed: 'In', circumscribed: 'Out', edge: 'Edge' },
};
// At most this many characters on a button: the panel is narrow, the long text is the tooltip.
export const SHORT_MAX = 8;

// The short label of a way. An unknown way (a new one added to the editor's list) falls back to its first word, cut to fit.
export function shortLabel(tool, id, long = '') {
  const known = SHORT[tool]?.[id];
  if (known) return known;
  const word = String(long || id).split(/[\s(,]/)[0];
  return word.length > SHORT_MAX ? `${word.slice(0, SHORT_MAX - 1)}…` : word;
}

// Audit SK-031 (2026-12-08): the Construction switch also has a key, and while it is on the pointer, the preview and the badge take the
// construction colour, so the person sees before the click that the next shapes will be construction. Q is the Pattern tool's key here, so
// Shift+Q (as Shift+G and Shift+T stand in for SolidWorks' G and T).
export const CONSTRUCTION_KEY = 'Shift+Q';
export const constructionNote = on => on ? `Construction on (${CONSTRUCTION_KEY}): the next lines and curves are construction, dashed and left out of the profile.` : `Construction off (${CONSTRUCTION_KEY}): the next shapes are normal geometry.`;

// Whether the panel shows for this tool: it has ways to pick, or it draws shapes (the Construction switch).
export const showsPanel = (tool, variantTable = {}) => Boolean(variantTable[tool]) || CONSTRUCTION_TOOLS.includes(tool);

// New lines and curves of `after` (not in `before`) made construction: the switch is on while a shape is drawn. Edges already there keep
// what they are (dimensions and relations added at the same time change nothing).
export function asConstruction(before, after) {
  const old = new Set(edgesOf(before).map(edge => edge.name));
  return edgesOf(after).filter(edge => !old.has(edge.name)).reduce((model, edge) => setConstruction(model, edge.name, true), after);
}

// The ways of each tool ([id, long label]), the way each starts on, and the polygon's modes. Moved from SketchEditor.jsx (audit SK-046).
export const VARIANTS = { mirror: [['linked', 'Linked'], ['copy', 'Copy only']], rect: [['corner', 'Corner'], ['centre', 'Centre'], ['three', '3 points'], ['round', 'Rounded']],
  circle: [['centre', 'Centre'], ['three', '3 points'], ['two', '2 points'], ['tan2', '2 tangents'], ['tan3', '3 tangents']], arc: [['three', '3 points'], ['centre', 'Centre'], ['tangent', 'Tangent']],
  polygon: [['6', '6 sides'], ['3', '3'], ['4', '4'], ['5', '5'], ['8', '8']], slot: [['straight', 'Two centres'], ['centre', 'Centre'], ['overall', 'Overall'], ['arc', 'Centre arc'], ['three', '3-point arc'], ['along', 'Along a shape']],
  line: [['line', 'Line'], ['midpoint', 'Midpoint']], spline: [['through', 'Through points'], ['control', 'Control points'], ['control5', 'Control, degree 5']],
  cline: [['free', 'Free'], ['horizontal', 'Horizontal'], ['vertical', 'Vertical'], ['angle', 'At angle'], ['parallel', 'Parallel'], ['perpendicular', 'Perpendicular'], ['tangent', 'Tangent through point'], ['tangentat', 'Tangent at point'], ['common', 'Common tangent'], ['bisector', 'Bisector']],
  chamfer: [['equal', 'Equal'], ['two', 'Two distances'], ['angle', 'Distance and angle']], blend: [['g1', 'Smooth (G1)'], ['g2', 'Curvature (G2)'], ['g3', 'G3'], ['g4', 'G4']],
  extend: [['next', 'To next shape'], ['surface', 'To a surface']],
  text: [['line', 'Straight'], ['path', 'Along a curve']],
  dimension: [['smart', 'Smart'], ['chain', 'Chain'], ['baseline', 'Baseline'], ['ordinate', 'Ordinate']],
  trim: [['closest', 'Trim to closest (drag an end to extend)'], ['power', 'Power trim (drag across)'], ['corner', 'Corner'], ['inside', 'Inside'], ['outside', 'Outside']] };
export const DEFAULT_VARIANT = { rect: 'corner', circle: 'centre', arc: 'three', mirror: 'linked', polygon: '6', slot: 'straight', line: 'line', spline: 'through', cline: 'free', chamfer: 'equal', blend: 'g1', extend: 'next', trim: 'closest', dimension: 'smart', text: 'line' };
export const POLYGON_MODES = [['inscribed', 'Inscribed'], ['circumscribed', 'Circumscribed'], ['edge', 'Edge']];
