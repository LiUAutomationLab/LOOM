// What a new insert panel may guess from the model, and what it leaves to a click (tool guide re-check 2026-12-09, batches A, B, C and E).
// commandMap.prefillBindings and preselect.js read these rules; ModuleForm.jsx reads the click rules (which body a pick fills, which rows the
// picks make). Pure and without imports, so node tests read it directly (ui/test-insert-guesses.mjs).
//
// The rule of thumb: a value is guessed from the model's newest output of its type only where the newest one is nearly always right (the
// plane of the sketch the profile came from, the plane an offset plane starts from, the body a Fillet rounds). An input whose value carries
// a meaning the model cannot tell (the neutral plane of a draft, the parting plane, the plane a circle lies on, the two surfaces a blend
// bridges, the feature to mirror) starts empty and asks for a click: a plausible wrong guess with a "check it" mark looked finished.

const short = cls => String(cls || '').split('.').pop();
const text = value => String(value ?? '').trim();

// Batch B: one point that places the thing on geometry (a fitting on a pipe end, a port on a connector face, a plane through a point of the
// part): it is clicked, never started at Origin.O. A Box corner or a Sphere centre still starts at the origin, where a new part starts.
export const PICK_ONLY_POINTS = new Set(['HoleWizard', 'PipeCap', 'PipeFlange', 'PipeReducer', 'PipeTee', 'Port', 'PlaneThroughPoint', 'PlaneThroughAxisPoint',
  'SheetMetalFlange', 'CircleProfile']);
export const pointPickedOnly = cls => PICK_ONLY_POINTS.has(short(cls));

// Batch C: the body (or surface) a click lands on fills the body row of that click, so a tool of two bodies and two clicks is two clicks:
// { class: { pickRow: bodyRow } }. These body rows are never guessed and wait under More (the click fills them).
export const PICK_BODIES = {
  AlignSolid: { at: 'solid', targetAt: 'target' },
  SurfaceFilletSolids: { atA: 'solidA', atB: 'solidB' },
  SurfaceIntersection: { atA: 'solidA', atB: 'solidB' },
  BlendSurface: { nearA: 'surfaceA', nearB: 'surfaceB' },
};
export const bodyRowsOfPicks = cls => Object.values(PICK_BODIES[short(cls)] || {});
export const bodyFilledByPick = (cls, port) => bodyRowsOfPicks(cls).includes(port);
// What a pick row of these classes names: a face of each body (Align: the face or edge, as clicked, so no kind is forced on it).
export const PICK_KINDS = { SurfaceIntersection: { atA: 'face', atB: 'face' }, BlendSurface: { nearA: 'face', nearB: 'face' } };
// pick rows that keep the clicked face's direction and do not snap to a corner (Align's second click, as its first: `at` already does)
const KEEPS_DIRECTION = { AlignSolid: ['targetAt'] };
export const pickKeepsDirectionOf = (cls, port) => (KEEPS_DIRECTION[short(cls)] || []).includes(port);

// Inputs that carry a meaning the model cannot guess: never filled from the newest output of their type.
const NO_GUESS = {
  DiagridOnSurface: ['surface'], SolidSpaceFrame: ['upperSurface', 'lowerSurface'],   // which surface the lattice goes on (TG-023, TG-025, TG-077)
  MultiSectionSurface: ['startProfile', 'endProfile', 'guideA', 'guideB'],             // first and last section, the two guides: an order (TG-086)
  SketchedBend: ['path'], Bead: ['path'],                                               // the bend line: a click on the sketch line (TG-053)
  MirrorFeature: ['feature'],                                                           // the feature to mirror: a click in the Browser (TG-223)
  ExplodeTrail: ['solid', 'exploded'],                                                  // one click on the exploded part fills both (TG-102)
  // which half or part is which: a guess took the new screw for a half of the case (2026-12-14)
  LipGroovePair: ['lipPart', 'groovePart'], BossPair: ['threadPart', 'headPart'], SideCore: ['half', 'part'], AnglePin: ['slider', 'half', 'other'], MouldLifter: ['half', 'part'],
  SpliceJoint: ['member', 'other'], EndPlateJoint: ['support'], ClipAngleJoint: ['support'],   // which beam, which column: clicked (audit TR-029)
  WeldStrength: ['joint'], BoltStrength: ['joint'], RivetStrength: ['joint'], BondStrength: ['joint'], PointStrength: ['joint'],   // which bolts or beads carry the load: a guess took a stair for bolts
  ContactSet: ['solid'],                                                                // the parts are one clicked list; solid is the older first-part row (TG-107)
};

const PROFILE_TYPES = /^(ClosedProfile|Profile|Curve|List<ClosedProfile>|List<Profile>)$/;
// The Plane input that pairs with the class's profile (or path): the plane its sketch lies on. Only one: Extrude to plane's toPlane is the end,
// not the sketch's plane (TG-208), and Axis through two planes has no profile at all (TG-160).
export function pairedPlaneInput(inputs = []) {
  if (!inputs.some(input => input.required && PROFILE_TYPES.test(input.type || ''))) return null;
  const planes = inputs.filter(input => input.type === 'Plane');
  return planes.find(input => input.name === 'plane') || (planes.length === 1 ? planes[0] : null);
}

// The module whose plane goes with the profile (Sketch1.profile -> Sketch1): read from the profile or path inputs only. It was read from any other
// input before, so a second Plane input took the first one's module and every plane row held the same plane (TG-160, TG-171, TG-208).
export function profilePlaneOwner(inputs = [], values = {}, suggestions = []) {
  for (const input of inputs) {
    if (!PROFILE_TYPES.test(input.type || '')) continue;
    const module = /^\[?\s*([A-Za-z_]\w*)\.\w+/.exec(text(values[input.name]))?.[1];
    if (module && suggestions.some(item => item.type === 'Plane' && item.text === `${module}.plane`)) return module;
  }
  return null;
}

// Whether a required input may be filled from the model's newest output of its type.
export function mayGuess(entry, input) {
  const cls = short(entry?.class), inputs = entry?.inputs || [];
  if ((NO_GUESS[cls] || []).includes(input.name) || bodyFilledByPick(cls, input.name)) return false;
  if (input.type !== 'Plane') return true;
  if (/Mirror/.test(cls)) return true;                           // a mirror starts on the YZ plane (commandMap: the Mirror rule)
  if (pairedPlaneInput(inputs) === input) return true;            // the profile's own sketch plane
  // the plane a new plane starts from (Offset plane, Angle plane): the newest plane, often the one just sketched on (hand build item 17)
  return inputs.filter(row => row.required).every(row => row === input);
}

// What a new feature starts with where the class's own default only keeps older files as they are (audit TR-011, TR-017, 2026-12-13): a cap or base plate
// is a body of its own with its line in the lists, and a standard section has its corner radii.
export const NEW_STARTS_WITH = { EndCap: { separate: 'true' }, BasePlate: { separate: 'true' }, StructuralMember: { radii: 'true' }, GrooveWeld: { cut: 'true' }, PlugWeld: { cut: 'true' }, StairFlight: { treadThickness: '12 mm' } };      // an 8 mm tread bends too far across 800 mm (strength check)
export const startsWith = entry => Object.fromEntries(Object.entries(NEW_STARTS_WITH[short(entry?.class)] || {}).filter(([name]) => (entry.inputs || []).some(input => input.name === name)));

// Batch C (TG-204, TG-210 and their kin): a feature that works a profile into a solid (Extrude cut, Extrude up to next, Cut up to next, Emboss ...)
// takes the model's one body when there is only one: then no other body could be meant. With two or more it is a click, not the newest.
export function soleBodyInput(entry) {
  const inputs = entry?.inputs || [];
  if (!inputs.some(input => input.required && PROFILE_TYPES.test(input.type || ''))) return null;
  return inputs.find(input => input.required && input.type === 'Solid' && input.name === 'solid') || null;
}
export function soleBody(suggestions = []) {
  const bodies = suggestions.filter(item => item.type === 'Solid' && !item.consumed && !text(item.text).startsWith('inputs.') && !text(item.text).startsWith('Origin.'));
  return bodies.length === 1 ? bodies[0].text : null;
}

// The parts a new Fastener stack clamps (audit TR-064, 2026-12-13): the bodies of the model that are not fasteners themselves. The grip is measured from
// those that lie round its axis, so nut and washer stay on the faces when a plate gets thicker. Emptied, the typed grip counts as before.
const FASTENER = /Hardware\.(Fastener\w*|Iso(Screw|HexBolt|Nut|Washer|FastenerSeries|FastenerStack|ThreadedRod)|StandardPart|TurnedFastener\w*)$/;
export function clampedBodies(entry, suggestions = []) {
  if (short(entry?.class) !== 'IsoFastenerStack' || !(entry.inputs || []).some(input => input.name === 'clamped')) return null;
  const bodies = suggestions.filter(item => item.type === 'Solid' && !item.consumed && !/^(inputs|Origin)\./.test(text(item.text)) && !FASTENER.test(item.from || ''));
  return bodies.length ? `[${bodies.map(item => item.text).join(', ')}]` : null;
}

// A tool that works on a pipe line reads its route from Line class or Slope when there is one: size, wall and flange come with it. The plain curve it was made
// from has the same shape and no class, so a valve on it took the default pipe standard (seen in the app 2026-12-14).
export function lineRoute(entry, input, suggestions = []) {
  if (input.name !== 'route' || input.type !== 'Curve' || !/\.Pipes\./.test(entry?.class || '')) return null;
  return suggestions.filter(item => item.type === 'Route' && /\.Pipe(Spec|Slope)$/.test(item.from || '')).at(-1)?.text || null;
}

// Guard (batch A): no two Plane inputs start with the same plane. The later one is left to a click.
export function withoutDuplicatePlanes(inputs = [], values = {}) {
  const seen = new Set();
  for (const input of inputs) {
    if (input.type !== 'Plane' || !text(values[input.name])) continue;
    if (seen.has(text(values[input.name]))) delete values[input.name]; else seen.add(text(values[input.name]));
  }
  return values;
}

// A Line row named path (Sketched bend, Bead): a click on a sketch takes the line drawn in it (sketch.lines[0]), not the sketch's centre-line axis,
// which the kernel refuses as a bend line. Only a sketch with a lines output; anything else is taken as it comes.
export function lineOfClick(row, moduleName, suggestions = []) {
  if (row?.type !== 'Line' || row.name !== 'path') return null;
  return suggestions.some(item => item.text === `${moduleName}.lines` && item.type === 'List<Line>') ? `${moduleName}.lines[0]` : null;
}

// Explode trail (TG-102): one click on the exploded part. An Explode (one part) result knows the part it moved (`explodes`, from suggestionsFor),
// so the click fills exploded with the result and solid with the part as designed.
export function explodeTrailClick(cls, moduleName, suggestions = []) {
  if (short(cls) !== 'ExplodeTrail') return null;
  const result = suggestions.find(item => item.type === 'Solid' && item.text.startsWith(`${moduleName}.`) && item.explodes);
  return result ? { exploded: result.text, solid: result.explodes } : null;
}
export const explodeTrailBodyRow = (cls, port) => short(cls) === 'ExplodeTrail' && port === 'solid';

// Batch E (TG-240): a new Shell asks which faces open. With no face clicked and Open not chosen, it is not ready: the class default (open the top)
// took a face away without a click. Choosing Open (top, bottom or both) in its list is the other answer.
export function shellNeedsOpening(cls, values = {}, inserting = true) {
  return inserting && short(cls) === 'ShellSolid' && !/Pick\(|\[\s*[^\]\s]/.test(text(values.at)) && !text(values.open);
}

// Rows of a fixed set of words the class writes as free text: the panel offers them as a list (TG-058: Align's axes).
const EXTRA_CHOICES = { AlignSolid: { axes: ['xyz', 'xy', 'xz', 'yz', 'x', 'y', 'z'] } };
export function withExtraChoices(cls, info) {
  const extra = EXTRA_CHOICES[short(cls)];
  if (!extra || !info?.parameters) return info;
  return { ...info, parameters: info.parameters.map(row => (extra[row.name] && !row.domain?.options ? { ...row, domain: { ...(row.domain || {}), options: extra[row.name] } } : row)) };
}

// Batch H (TG-020): a decal's artwork typed as plain words is the text to print. It is written text:WORDS, as the class reads it; an image path
// (from Browse) or text that already says text: stays as it is, and so does a parameter (inputs.logo) or another module's output.
const IMAGE = /\.(png|jpe?g|webp|gif|svg)$/i;
const ARTWORK_CLASSES = new Set(['SurfaceDecal', 'FaceCanvas']);
export function artworkExpression(cls, port, value) {
  if (port !== 'artwork' || !ARTWORK_CLASSES.has(short(cls))) return value;
  const typed = text(value);
  if (!typed || /^(inputs\.)?[A-Za-z_]\w*\.[A-Za-z_]\w*$|^inputs\.[A-Za-z_]\w*$/.test(typed)) return value;
  const inner = /^"(.*)"$/s.exec(typed)?.[1] ?? typed;
  if (/^text:/.test(inner) || IMAGE.test(inner)) return JSON.stringify(inner);
  return JSON.stringify(`text:${inner}`);
}

// Batch B: the pipe-end fittings and a port are placed by a click on the end face (TG-027, TG-031, TG-036, TG-114, TG-141). The click lands on
// the middle of the round face it is in, as a hole's does: a pipe end is a ring, and a click on the ring put the cap off the pipe's axis.
const CENTRE_AT = new Set(['PipeCap', 'PipeFlange', 'PipeReducer', 'Port']);
export const FACE_AT_POINTS = [...CENTRE_AT];
export const centreSnapAt = (cls, port) => port === 'at' && CENTRE_AT.has(short(cls));

// Batch H (TG-135, TG-145): Assign plastic rule chooses the rule from a list of the rules there are (Plastic > Rules: built in and the user's own),
// each said in what it sets, instead of a name typed from memory. The value written is the rule's name, as before.
export function plasticRuleOptions(rows = []) {
  const said = values => [values?.wall_min != null && values?.wall_max != null ? `wall ${values.wall_min} to ${values.wall_max} mm` : '',
    values?.draft_min != null ? `draft at least ${values.draft_min}°` : ''].filter(Boolean).join(', ');
  return rows.filter(row => row?.name).map(row => ({ value: JSON.stringify(row.name), label: said(row.values) ? `${row.name}: ${said(row.values)}` : row.name }));
}

// Batch H (TG-177): Reference sketch's entities were sketch statements typed by hand ("project r 0": the outline of reference body 0). The panel
// now asks for the bodies (a click each, the References row) and, for each, what it brings in, from a list; the statements are written from that.
// Other statements (points, lines, dimensions typed as a Sketch writes them) are kept as they are.
export const REFERENCE_KINDS = [['project', 'its outline seen square on'], ['silhouette', 'its outline, hidden edges too'], ['intersect', 'where the plane cuts it'],
  ['include', 'all its edges, flattened'], ['face', 'the edges of the face the sketch is on']];
const REFERENCE_STATEMENT = /^(project|silhouette|intersect|include|face)\s+\S+\s+(\d+)(\s+profile)?(?:\s+was\s.*)?\s*$/;
export const referenceStepRow = (cls, port) => short(cls) === 'ReferenceSketch' && port === 'references';
// the items of a list written in MT ([a.solid, b.solid] or ["line l1 a b", ...]); null when it is not a plain list
export function listItems(textValue) {
  const typed = text(textValue);
  if (!typed) return [];
  if (!/^\[.*\]$/s.test(typed)) return null;
  try { const parsed = JSON.parse(typed); if (Array.isArray(parsed)) return parsed.map(String); } catch { /* references, not strings */ }
  const inner = typed.slice(1, -1).trim();
  return inner ? inner.split(',').map(item => item.trim()) : [];
}
// One row per reference body: { index, body, kind (or '' when it brings nothing in yet), profile }
export function referenceRows(entities, references) {
  const bodies = listItems(references) || [], statements = listItems(entities) || [];
  return bodies.map((body, index) => {
    const found = statements.map(line => REFERENCE_STATEMENT.exec(line)).find(match => match && Number(match[2]) === index);
    return { index, body, kind: found ? found[1] : '', profile: Boolean(found?.[3]) };
  });
}
// The entities with the reference statements written from the rows (one per body that brings something in), the other statements kept first.
export function referenceEntities(entities, rows) {
  const kept = (listItems(entities) || []).filter(line => !REFERENCE_STATEMENT.test(line));
  const asIs = row => (listItems(entities) || []).find(line => (([, kind, index, profile] = []) => kind === row.kind && Number(index) === row.index && Boolean(profile) === Boolean(row.profile) && /\swas\s/.test(line))(REFERENCE_STATEMENT.exec(line) || []));      // with where its edges lie (`was`): kept word for word
  const made = rows.filter(row => row.kind).map(row => asIs(row) || `${row.kind} ref${row.index} ${row.index}${row.profile ? ' profile' : ''}`);
  return JSON.stringify([...kept, ...made]).replaceAll('","', '", "');
}
