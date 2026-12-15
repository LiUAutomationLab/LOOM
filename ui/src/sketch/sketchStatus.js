// The sketch's state in words, for the status chip at the top of the sketch and the status bar under the window (design tools audit, 2026-12-08).
// Pure, so ui/test-sketch-status.mjs reads it without a browser.
//
// SK-076: an empty sketch says 'Empty', not 'Fully defined' (nothing is drawn, so nothing is defined).
// SK-078: the words SolidWorks uses: 'No solution' when the relations cannot all be met, 'Over defined' when one repeats the others.
// SK-037: an open profile no longer hides the state: '3 degrees free' stays, and 'open at 2 ends' is shown beside it.
// SK-077: relations that name a point or shape no longer in the sketch are counted as dangling, in their own colour.
// SK-082: the selection filter, when anything is filtered out, is named in the chip.

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

// { text, tone }: tone is '' (solving), 'empty', 'good' (fully defined), 'open' (under defined: still free) or 'bad' (no solution, over defined).
// `redundantText`: the first repeated relation in words (readableStatement), or ''. `held`: points kept where typed (not by a relation).
export function sketchState({ solved = null, empty = false, redundantText = '', held = 0 } = {}) {
  if (empty) return { text: 'Empty', tone: 'empty' };
  if (!solved) return { text: 'Solving', tone: '' };
  if (!solved.solved) return { text: 'No solution', tone: 'bad' };
  const tight = /does not fit/.test(solved.profile_message || '') && /"fillet (\S+)/.exec(solved.profile_message);      // DM-051: the build refuses it, so the editor says so too
  if (tight) return { text: `Fillet ${tight[1]} is too big`, tone: 'bad' };
  if (redundantText) return { text: `Over defined: ${redundantText} repeats the others`, tone: 'bad' };
  if (solved.redundant?.length) return { text: 'Over defined', tone: 'bad' };
  if (solved.dof === 0) return { text: 'Fully defined', tone: 'good' };
  const free = Number.isFinite(solved.dof) ? `${plural(solved.dof, 'degree')} free` : 'Under defined';
  return { text: held ? `${free} (${plural(held, 'point')} held where typed, not by a relation)` : free, tone: 'open' };
}

// What is open about the profile, said beside the state (SK-037), or '' when it is closed (or nothing is drawn). `openLabel` is sketchModel's
// ('Open path', '2 open paths', 'Open profile'); the loose ends the solver lists (inspect.loose_ends) give the count of ends.
export function openPart(solved, open, openLabel = () => 'Open profile') {
  if (!open || !solved) return '';
  const ends = solved.inspect?.loose_ends?.length || 0;
  return ends ? `open at ${plural(ends, 'end')}` : openLabel(solved).replace(/^O/, 'o');
}

// SK-082: the selection filter in a few words ('Picks: no points, no dimensions'), or '' when everything can be picked. The palette keys are the
// editor's (selPoints, selCurves, selDims, selRules: false when that kind is filtered out).
const FILTERS = [['selPoints', 'points'], ['selCurves', 'curves'], ['selDims', 'dimensions'], ['selRules', 'relations']];
export function filterBadge(palette = {}) {
  const off = FILTERS.filter(([key]) => palette[key] === false).map(([, word]) => `no ${word}`);
  return off.length ? `Picks: ${off.join(', ')}` : '';
}

// SK-077: the relations that name something no longer in the sketch (rows from sketchRelationList.relationRows).
export const danglingCount = rows => (rows || []).filter(row => row.status === 'dangling').length;
export const danglingPart = count => count ? `${count} dangling` : '';

// SK-040: the first dimension (or angle) whose value cannot be read, named and found in the items so the editor can select it.
// `values` / `angles`: the evaluated numbers, in the order of model.dims / model.angles. Returns null when every value reads, else
// { message, key } where key selects the dimension's item (r:N) when there is one.
export function unreadValue(model, values = [], angles = []) {
  const find = (list, prefix, what, example) => {
    const at = list.findIndex(value => !Number.isFinite(value));
    if (at < 0) return null;
    const text = String((prefix === '#' ? model.dims : model.angles || [])[at] ?? '').trim();
    const index = model.items.findIndex(item => (item.t === 'dim' || item.t === 'fillet') && String(item.value) === `${prefix}${at}`);
    const name = /^([A-Za-z_]\w*)\s*:?=/.exec(text)?.[1];
    const said = name ? `${what} ${name}` : text ? `${what} "${text.length > 24 ? `${text.slice(0, 23)}…` : text}"` : `A ${what.toLowerCase()}`;
    return { message: `${said} could not be read. Use a value like ${example}.`, key: index >= 0 ? `r:${index}` : null };
  };
  return find(values, '#', 'The dimension', '45 mm or inputs.height') || find(angles, '@', 'The angle', '30 deg or inputs.tilt');
}

// SK-079: what the status bar under the window shows while a sketch is open, in place of the 3D view's bodies and volume.
export function sketchCounts(model, solved, { edgesOf, pointsOf }) {
  const shapes = edgesOf(model).length, points = pointsOf(model).length;
  const dims = model.items.filter(item => item.t === 'dim').length;
  const free = !solved ? '' : !solved.solved ? 'no solution' : solved.dof === 0 ? 'fully defined' : `${plural(solved.dof, 'degree')} free`;
  return { shapes, points, dims, free, text: [plural(shapes, 'shape'), plural(points, 'point'), plural(dims, 'dimension'), free].filter(Boolean).join(' · ') };
}
