// Rows of a feature panel in named groups, as SolidWorks' PropertyManager boxes them: Extrude's From, Direction 1, Direction 2, Draft and Thin
// feature (Audit PF-001, 2026-12-08). A group with a toggle has a tick box in its header: Direction 2, Draft and Thin are off until ticked, and
// their rows show only then. Inside a group a row can depend on another row's word: the depth only for a blind end, the face pick only for up
// to face. Classes without groups here keep the plain list of steps.

const word = value => String(value ?? '').trim().replace(/^"|"$/g, '').toLowerCase();
const nonzero = value => { const match = /^\s*(-?\d+(?:\.\d+)?(?:e[-+]?\d+)?)/i.exec(String(value ?? '')); return match ? Number(match[1]) !== 0 : Boolean(String(value ?? '').trim()); };

const FACE_ENDS = ['up to face', 'offset from surface'];
const PAST_ENDS = ['up to vertex', 'up to face', 'offset from surface', 'up to plane', 'up to next', 'up to body'];   // up to next / body: Audit PF-020
const BODY_ENDS = ['through all', 'up to next', 'up to face', 'offset from surface', 'up to body'];

const SET = '<set>', EMPTY = new Set(['', '[]']);    // a WHEN word: the row has a value (a line or a body given)

const GROUPS = {
  Extrude: [
    { id: 'from', label: 'From', rows: ['from', 'fromOffset', 'fromPlane', 'depthFrom', 'fromVertex', 'fromAt', 'fromSolid'] },     // depthFrom: Audit PF-001 round 3
    { id: 'direction1', label: 'Direction 1', rows: ['end', 'distance', 'upTo', 'at', 'vertex', 'toPlane', 'offset', 'offsetMode', 'flipOffset', 'alongAt', 'alongAxis', 'alongSolid'] },
    { id: 'direction2', label: 'Direction 2', rows: ['end2', 'distance2', 'at2', 'vertex2', 'toPlane2', 'offset2'], toggle: { row: 'end2', on: '"blind"', off: 'none' } },
    { id: 'draft', label: 'Draft', rows: ['draft', 'draft2'], toggle: { rows: ['draft', 'draft2'] } },
    { id: 'thin', label: 'Thin feature', rows: ['wall', 'wallSide', 'wall2'], toggle: { row: 'thin', on: 'true', off: 'false' } },
    { id: 'contours', label: 'Selected contours', rows: ['contours'] },     // Audit PF-022: only the regions clicked
  ],
  // Revolve's Thin feature (Audit PF-023, 2026-12-08): ticked on as Extrude's is
  RevolveProfile: [
    { id: 'thin', label: 'Thin feature', rows: ['wall', 'wallSide', 'wall2'], toggle: { row: 'thin', on: 'true', off: 'false' } },
    { id: 'contours', label: 'Selected contours', rows: ['contours'] },     // gap audit SK-106
  ],
  Sweep: [{ id: 'contours', label: 'Selected contours', rows: ['contours'] }],
  // Loft's Thin feature (Audit PF-025) moved to panelGroups.js with the Loft's other groups (tool guide re-check TG-221, 2026-12-09)
  // Hole Wizard as SolidWorks has it (Audit PF-006, 2026-12-08): the Type part (what hole) and the Positions part (the face and every point it goes
  // at). Both always on; the rest of the wizard's inputs stay under More.
  HoleWizard: [
    { id: 'type', label: 'Type', rows: ['kind', 'size', 'pipeThread', 'diameter', 'depth'] },     // pipeThread: round 3
    { id: 'positions', label: 'Positions', rows: ['solid', 'at', 'positions'] },
  ],
};

// row -> [[the row it depends on, the words that show it], ...]: shown when any pair holds
const WHEN = {
  Extrude: {
    fromOffset: [['from', ['offset']]], fromPlane: [['from', ['plane']]], depthFrom: [['from', ['plane']]],
    // Audit PF-042, PF-041, PF-043 (2026-12-08): from a vertex or a surface; offset from surface as a true offset or flipped; the direction of
    // extrusion clicked on an edge (alongAt), its line and body under More-like rows only once a click is made
    fromVertex: [['from', ['vertex']]], fromAt: [['from', ['surface']]], fromSolid: [['from', ['surface']]],
    offsetMode: [['end', ['offset from surface']], ['end2', ['offset from surface']]], flipOffset: [['end', ['offset from surface']], ['end2', ['offset from surface']]],
    alongAxis: [['alongAxis', [SET]]], alongSolid: [['alongSolid', [SET]]],
    distance: [['end', ['blind', 'mid plane']]], at: [['end', FACE_ENDS]], vertex: [['end', ['up to vertex']]], toPlane: [['end', ['up to plane']]],
    offset: [['end', PAST_ENDS]], upTo: [['end', BODY_ENDS], ['end2', BODY_ENDS]],
    distance2: [['end2', ['blind']]], at2: [['end2', FACE_ENDS]], vertex2: [['end2', ['up to vertex']]], toPlane2: [['end2', ['up to plane']]], offset2: [['end2', PAST_ENDS]],
    draft2: [['end2', ['blind', 'through all', 'up to next', 'up to vertex', 'up to face', 'offset from surface', 'up to body', 'up to plane']]],
    wall2: [['wallSide', ['both']]],
  },
  RevolveProfile: { wall2: [['wallSide', ['both']]] },
};

const short = className => String(className || '').split('.').pop();

export const panelGroupsFor = className => GROUPS[short(className)] || null;

// The group a row sits in, or null.
export const groupOfRow = (className, name) => (panelGroupsFor(className) || []).find(group => group.rows.includes(name)) || null;

// Rows a group's header tick box stands for (Thin's `thin`): not shown as rows of their own.
export const toggleRows = className => (panelGroupsFor(className) || []).map(group => group.toggle?.row).filter(name => name && !(panelGroupsFor(className) || []).some(group => group.rows.includes(name)));

// Is the group on? `valueOf(name)` is the row's text, or its class default when nothing is typed; `ticked` the groups ticked by hand (Draft
// is on while an angle is typed, or once its box is ticked).
export function groupOn(group, valueOf, ticked = new Set()) {
  if (!group.toggle) return true;
  if (group.toggle.row) return word(valueOf(group.toggle.row)) !== word(group.toggle.off);
  return ticked.has(group.id) || group.toggle.rows.some(name => nonzero(valueOf(name)));
}

// The values after the group's box is ticked or cleared: a cleared group's rows go back to their class defaults (removed), so it writes
// nothing; a ticked Direction 2 starts blind, a ticked Thin writes thin = true.
export function toggledValues(group, on, values) {
  const next = { ...values };
  if (group.toggle?.row) next[group.toggle.row] = on ? group.toggle.on : '';
  if (!on) for (const name of group.toggle?.rows || group.rows) if (name !== group.toggle?.row) next[name] = '';
  return next;
}

// What a new feature writes: the sizes the panel filled in by itself for rows it does not show (Direction 2's depth, a Thin feature's wall) are
// left out, so the code says only what the feature uses. `filled`: { row: the text the panel put there }; a value changed by hand is kept.
export function withoutUnusedFill(className, changes, filled, valueOf, ticked = new Set()) {
  if (!panelGroupsFor(className)) return changes;
  return Object.fromEntries(Object.entries(changes).filter(([name, text]) => !(name in filled && filled[name] === text && !rowShown(className, name, valueOf, ticked))));
}

// Is the row shown? Not when its group is off, nor when its end condition does not use it.
export function rowShown(className, name, valueOf, ticked = new Set()) {
  if (toggleRows(className).includes(name)) return false;
  const group = groupOfRow(className, name);
  if (group && !groupOn(group, valueOf, ticked)) return false;
  const when = WHEN[short(className)]?.[name];
  return !when || when.some(([row, words]) => words.includes(word(valueOf(row))) || (words.includes(SET) && ![...EMPTY].includes(word(valueOf(row)))));
}

// The rows laid out for the panel: the ones in no group first, then each group (shown even when off, for its tick box) with its rows in order.
export function layoutRows(className, rows) {
  const groups = panelGroupsFor(className);
  if (!groups) return [{ group: null, rows }];
  const loose = rows.filter(row => !groups.some(group => group.rows.includes(row.name)));
  return [{ group: null, rows: loose }, ...groups.map(group => ({ group, rows: group.rows.map(name => rows.find(row => row.name === name)).filter(Boolean) }))];
}
