// Pure helpers for the feature panel's guidance: the "1 of 3: Select profile" line, what each selection took, clicking a selected object to remove it,
// a short prompt for the status bar, and the Direction / Merge / End condition controls. ModuleForm.jsx wires them in.

const PICK_TYPE = /^(Solid|Plane|Point|Curve|Line|ClosedProfile|Profile|Surface|List<)/;
const words = name => (name === 'at' ? 'place' : String(name || '')).replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase();

// Does a row ask for a click (something to select) rather than a typed value?
export const isSelectRow = (row, picks) => Boolean(picks) || PICK_TYPE.test(row?.type || '');

// "1 of 3: Select profile": the position of the open row among the panel's steps and what to do there. null when the open row is not a step.
export function guideStep(steps = [], activeName = '', picksOf = () => null, labelOf = null) {
  const index = steps.findIndex(row => row.name === activeName);
  if (index < 0) return null;
  const row = steps[index], picks = picksOf(row);
  // the row's own name when the panel gives it: "2 of 8: Direction of extrusion", not "Select along at" (GAP-016)
  if (labelOf) return { index: index + 1, total: steps.length, select: isSelectRow(row, picks), text: `${index + 1} of ${steps.length}: ${labelOf(row)}` };
  const what = picks ? `${picks === 'vertex' ? 'corner' : picks}s` : words(row.name);
  return { index: index + 1, total: steps.length, select: isSelectRow(row, picks), text: `${index + 1} of ${steps.length}: ${isSelectRow(row, picks) ? 'Select' : 'Set'} ${what}` };
}

// What the selection steps already hold: [{ name, text }] for each filled row that is a selection, so the panel can say "profile: sketch1.profile" and a chip click can remove it.
export function takenSelections(steps = [], values = {}, picksOf = () => null) {
  return steps.filter(row => isSelectRow(row, picksOf(row)) && String(values[row.name] ?? '').trim())
    .map(row => ({ name: row.name, text: String(values[row.name]).trim().replace(/Pick\([^)]*\)/g, 'pick').replace(/\s+/g, ' ') }));
}

// A click on a module the field already holds takes it out again; any other module is added (or, in a one-value field, replaces). `found` is the reference
// the click means (pickedValue's answer). Returns { value, removed }.
export function toggleReference(found, type, current = '') {
  const text = String(current ?? '').trim(), item = /^List<(.+)>$/.exec(type || '')?.[1];
  if (!found) return { value: text, removed: false };
  if (!item) return text === found ? { value: '', removed: true } : { value: found, removed: false };
  if (!text.startsWith('[') || !text.endsWith(']')) return { value: `[${found}]`, removed: false };
  const listed = text.slice(1, -1).split(',').map(part => part.trim()).filter(Boolean);
  if (listed.includes(found)) { const rest = listed.filter(part => part !== found); return { value: rest.length ? `[${rest.join(', ')}]` : '', removed: true }; }
  return { value: `[${[...listed, found].join(', ')}]`, removed: false };
}

// The first step that still needs a selection, for "Select <input> first" when the 3D view is right-clicked too early.
export function firstMissingSelection(steps = [], values = {}, picksOf = () => null) {
  const row = steps.find(item => isSelectRow(item, picksOf(item)) && item.required && !String(values[item.name] ?? '').trim());
  return row ? { name: row.name, text: `Select ${picksOf(row) ? `${picksOf(row) === 'vertex' ? 'corner' : picksOf(row)}s` : words(row.name)} first` } : null;
}

// One short line for the status bar: what to pick or type next.
export function statusPrompt(row, picks, heading = '', labelOf = null) {
  const name = () => { const label = row && labelOf?.(row); return label ? label.replace(/^[A-Z](?=[a-z])/, char => char.toLowerCase()) : words(row.name); };
  if (!row) return '';
  const lead = heading ? `${heading}: ` : '';
  if (picks) return `${lead}Select ${picks === 'edge' ? 'edges' : picks === 'vertex' ? 'corners' : 'faces'} in the 3D view`;
  const type = row.type || '';
  if (type === 'Plane') return `${lead}Select a face or a plane`;
  if (type === 'Solid') return `${lead}Select a solid`;
  if (/Profile|Curve/.test(type)) return `${lead}Select a sketch profile`;
  if (type === 'Point') return `${lead}Select a point, a face or an edge`;
  if (type === 'List<Point>') return `${lead}Select faces or edges to place points`;
  if (type === 'Line') return `${lead}Select an axis or an edge`;
  if (/^List</.test(type)) return `${lead}Select ${(/^List<(.+)>$/.exec(type)?.[1] || 'item').replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase()}s`;
  if (type === 'Length') return `${lead}Type a ${name()} or drag the handle`;
  if (type === 'Angle') return `${lead}Type an angle`;
  if (type === 'Integer') return `${lead}Type a count`;
  return `${lead}Set ${name()}`;
}

// The classes whose `flip` turns the feature itself the other way: they get the Reverse button. A mate, a joint or a hem also has a `flip`, in a place of its own.
const TURNED = new Set(['PlaneOnFace', 'Extrude', 'ExtrudeClosedProfile', 'ExtrudeToBody', 'ExtrudeUpToNext', 'Torus', 'CircularLayout', 'CircularPattern', 'CutUpToNext',
  'ExtrudeCut', 'FeatureExtrude', 'LinearFeaturePattern', 'RectangularPattern', 'AssemblyCut', 'ExtrudeSurface', 'ContourFlange', 'GearCoupling', 'RackPinion', 'ThreadOnFace',
  'PipeInline', 'PipeValve']);
export const turnsWithFlip = (flip, className) => flip?.type === 'Boolean' && (!className || TURNED.has(String(className).split('.').pop()));
// The direction, merge and end controls a class offers, read from its inputs: flip (a Boolean), operation (new, join, cut, intersect: "merge result"), direction
// (one way / both ways, forward / backward / both), and the length that starts the feature away from its plane.
export function endControls(rows = [], className = '') {
  const by = Object.fromEntries(rows.map(row => [row.name, row]));
  const options = name => by[name]?.domain?.options || [];
  const operation = options('operation');
  return {
    reverse: turnsWithFlip(by.flip, className) ? 'flip' : null,
    merge: operation.includes('new') && operation.includes('join') ? 'operation' : null,
    direction: options('direction').length > 1 ? 'direction' : null,
    from: by.startOffset?.type === 'Length' ? 'startOffset' : null,
  };
}
export const hasEndControls = controls => Object.values(controls).some(Boolean);
export const isMerged = text => /^"?join"?$/.test(String(text ?? '').trim());
export const mergeValue = (merge, was) => (merge ? '"join"' : (/^"?(cut|intersect)"?$/.test(String(was ?? '').trim()) ? was : '"new"'));
export const isReversed = text => /^\s*true\s*$/.test(String(text ?? ''));
export const reverseValue = text => (isReversed(text) ? 'false' : 'true');
// The Extrude's operation as a choice of the panel (Audit PF-001, 2026-12-09): a class whose operation also offers cut or intersect gets New / Join /
// Cut / Intersect beside Reverse, as SolidWorks' one Extrude does, so a cut no longer needs the Cut button. [] for a class with only new and join
// (its Merge result tick stays).
const OPERATION_WORDS = { new: 'New body', join: 'Join', cut: 'Cut', intersect: 'Intersect' };
export function operationChoices(rows = []) {
  const options = rows.find(row => row.name === 'operation')?.domain?.options || [];
  if (!options.includes('new') || !options.includes('join') || !options.some(word => word === 'cut' || word === 'intersect')) return [];
  return options.map(word => ({ value: `"${word}"`, label: OPERATION_WORDS[word] || word }));
}
export const operationWord = text => String(text ?? '').trim().replace(/^"|"$/g, '') || 'new';
// The values after the operation is chosen: a join, cut or intersect takes the body (`target`) when none is given; new lets go of the bodies.
export function operationValues(previous, word, target, hasTargets = true) {
  const next = { ...previous, operation: `"${word}"` };
  if (!hasTargets) return next;
  if (word === 'new') { if (operationWord(previous.operation) !== 'new') next.targets = ''; }
  else if (!String(previous.targets ?? '').trim() && target) next.targets = `[${target}]`;
  return next;
}

// The module reference a click on `moduleName` means for a field of `type`: its output of that type (or of the list's item type).
// What an input of a type takes: the type itself and the ones that are a kind of it (a closed profile is a profile, a line a curve).
export const SATISFIED_BY = { Solid: ['Solid'], Point: ['Point'], Line: ['Line'], Plane: ['Plane'], Curve: ['Curve', 'Line'], Profile: ['Profile', 'ClosedProfile'], ClosedProfile: ['ClosedProfile'] };
// `output`: the very output clicked (`slide.slider`), taken when it fits: the first one of its type is right only for a step with one body.
export function referenceFor(moduleName, type, suggestions = [], output = null) {
  const item = /^List<(.+)>$/.exec(type || '')?.[1], want = item || type, takes = SATISFIED_BY[want] || [want];
  // the exact type first, then a kind of it: Loft's List<Profile> takes a sketch's ClosedProfile (pass 5: "sketch1 has no List<Profile> output")
  const mine = suggestions.filter(row => row.text.startsWith(`${moduleName}.`));
  const clicked = output && type && mine.find(row => row.text === output && (row.type === want || takes.includes(row.type)));
  return (clicked || (!type ? mine[0] : mine.find(row => row.type === want) || mine.find(row => takes.includes(row.type))))?.text || null;
}
// ---- Plain words on the panel's rows (Audit PF-005, 2026-12-08) ----------------------------------------------------------------------------------------
// The rows read 'sketch_1.profile', 'sketch_1.plane' and 'default []'. What is shown is said in words; the values written to the MT stay as they are.

// The words themselves live in plainWords.js since Audit X-004 (2026-12-08): one reader for the panel, the inspector card, the Browser and Problems.
export { moduleWords, referenceWords, valueWords, defaultWords } from './plainWords.js';
// The Plane rows that only repeat the sketch the profile came from (profile sketch_1.profile, plane sketch_1.plane): they need no row of their own, so they
// go under More. A plane chosen by hand, or one from another sketch, keeps its row.
export function planeRowsWithSketch(rows = [], values = {}) {
  const owners = new Set(rows.filter(row => /Profile|Curve/.test(row.type || '')).map(row => /^([A-Za-z_]\w*)\.\w+$/.exec(String(values[row.name] ?? '').trim())?.[1]).filter(Boolean));
  return rows.filter(row => row.type === 'Plane' && owners.has(/^([A-Za-z_]\w*)\.plane$/.exec(String(values[row.name] ?? '').trim())?.[1])).map(row => row.name);
}

// The body a merged result joins by default: the newest solid nothing has consumed yet.
export const defaultTarget = (suggestions = []) => [...suggestions].reverse().find(row => row.type === 'Solid' && !row.consumed && !row.text.startsWith('Origin.'))?.text || null;

// Moving the tip of an extrude arrow: the axis is the line from `origin` along `axis` (model coordinates, metres). The tip sticks to a face of the model's box
// when it comes within `tolerance` metres, and Alt (free) lets it go anywhere. Returns the distance along the axis.
export function snapAxisDistance(origin, axis, distance, box, tolerance, free = false, stops = []) {
  if (free || !Number.isFinite(distance)) return distance;
  let best = distance, gap = tolerance;
  for (const at of stops) { const near = Math.abs(at - distance); if (near < gap && Math.abs(at) > 1e-6) { gap = near; best = at; } }   // the real faces of the bodies (axisFaceStops), nearest first
  if (!box) return best;
  for (let k = 0; k < 3; k++) {
    if (Math.abs(axis[k]) < 1e-6) continue;
    for (const plane of [box.low[k], box.high[k]]) {
      const at = (plane - origin[k]) / axis[k], near = Math.abs(at - distance);
      if (near < gap && Math.abs(at) > 1e-6) { gap = near; best = at; }
    }
  }
  return best;
}

// Where the faces of the bodies stand along an arrow's axis: the distances (from `origin`, along the unit `axis`) at which three or more vertices share one
// level, which is what a flat face square to the axis looks like (revised: a triangle with all three corners on one level), so an extrude arrow can stop on a real face and not only on the model's box.
// `meshes`: arrays of x, y, z numbers in the same frame as origin and axis. Levels are matched to `grain` metres (default 0.05 mm). Sorted, near levels merged.
export function axisFaceStops(meshes, origin, axis, grain = 5e-5) {
  const levelOf = (positions, i) => Math.round(((positions[i] - origin[0]) * axis[0] + (positions[i + 1] - origin[1]) * axis[1] + (positions[i + 2] - origin[2]) * axis[2]) / grain);
  const found = new Set();
  for (const positions of meshes) {      // `positions` lists triangles, three vertices (nine numbers) each
    for (let i = 0; i + 8 < positions.length; i += 9) {
      // a flat face is a triangle whose three corners share one level. The rings of latitude on a ball or a torus, and the ends of cylinder walls, have many vertices at one level
      // too, but no triangle lies flat there: counting vertices (as this first did) made the arrow stop on every ring of every ball (browser pass, 2026-11-20, the Bearing).
      const a = levelOf(positions, i);
      if (a === levelOf(positions, i + 3) && a === levelOf(positions, i + 6)) found.add(a);
    }
  }
  return [...found].map(level => level * grain).sort((a, b) => a - b);
}

// Hole Wizard: the panel keeps to the steps of the flow (face or point, kind, standard size, a typed diameter, depth) and the rest sits under More.
const WIZARD_STEPS = { HoleWizard: ['solid', 'at', 'positions', 'kind', 'size', 'diameter', 'depth'] };   // positions: more points for the same hole (PF-006)
export const wizardStepsFor = className => WIZARD_STEPS[String(className || '').split('.').pop()] || null;
const isZero = text => /^\s*0+(\.0*)?\s*(mm|cm|m|in|ft)?\s*$/.test(String(text ?? '')) || !String(text ?? '').trim();
// The line under an open Hole Wizard step.
export function wizardPrompt(name, values = {}) {
  const size = String(values.size ?? '').replace(/^"|"$/g, '') || 'M6';
  if (name === 'at') return 'Click the face where the hole goes: the point is where you click.';
  if (name === 'positions') return 'More places for the same hole: click each one, or give the points of a Sketch points.';
  if (name === 'kind') return 'Simple, counterbore, countersink or tapped.';
  if (name === 'size') return isZero(values.diameter) ? `The standard size ${size} sets the diameter. Type another diameter below to use it instead.` : `A typed diameter is used, so the size ${size} only names the hole.`;
  if (name === 'diameter') return isZero(values.diameter) ? 'Type another diameter to use it instead of the standard size.' : `Diameter ${String(values.diameter).trim()} is used instead of ${size}. Clear it to go back to the standard size.`;
  if (name === 'depth') return isZero(values.depth) ? 'Goes through. Type a depth to stop it inside.' : 'How deep. 0 goes through.';
  return '';
}
