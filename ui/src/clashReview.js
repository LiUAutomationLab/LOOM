// The interference review's pure part: which pairs are alike, what changes in the answer when a person accepts or takes back, and the overlay of
// one row. The answer itself comes from the kernel (kind "interference", mtstudio/studio/studio_analysis.py); accepted pairs are kept with the
// project (POST /api/harness/clash, harness/allowances.json), the same list the Brief's check and the agents read.
const OPEN = '#d9453b', ACCEPTED = '#8a949e';
export const REASONS = ['Press fit', 'Screw thread', 'Welded joint', 'Glued or moulded together', 'Simplified part'];

const family = name => String(name).replace(/[\s_.-]*\[?\d+\]?$/, '');
const familyOf = row => [family(row.a), family(row.b)].sort().join('\u0000') + row.problem;

/** The other pairs still open between parts of the same two names but for their number (wheel x chain 29, wheel x chain 30). */
export const alike = (rows, row) => rows.filter(other => other.no !== row.no && other.state !== 'accepted' && other.state !== 'expected' && familyOf(other) === familyOf(row));
export const familyLabel = row => [family(row.a), family(row.b)].join(' and ');

/** The pair as the server accepts it: an overlap with its volume (none when it could not be measured), a too-close pair with its gap. */
export const pairOf = row => ({ a: row.a, b: row.b, ...(row.problem === 'too close' ? { distance_m: row.gap_m } : row.overlap_m3 ? { overlap_m3: row.overlap_m3 } : {}) });

const count = (rows, state) => rows.filter(row => row.state === state).length;

function withRows(result, rows) {
  const tone = new Map(rows.map(row => [row.no, row.state === 'accepted' || row.state === 'expected'])), color = no => (tone.get(no) ? ACCEPTED : OPEN), o = result.overlay || {};
  const left = { 'To look at': count(rows, 'open') + count(rows, 'changed'), 'Of those, worse than accepted': count(rows, 'changed'), Accepted: count(rows, 'accepted') };
  return { ...result, rows, summary: (result.summary || []).map(([label, value, unit]) => [label, left[label] ?? value, unit]),
    overlay: { ...o, meshes: (o.meshes || []).map(mesh => ({ ...mesh, values: (mesh.values || []).map(() => (tone.get(mesh.row) ? 1 : 0)) })),
      lines: (o.lines || []).map(line => ({ ...line, color: color(line.row) })),
      markers: (o.markers || []).map(mark => ({ ...mark, color: color(mark.row), label: tone.get(mark.row) ? '' : String(mark.row) })) } };
}

/** The answer after these rows were accepted; `rules` are the patterns the server kept, one for each row. Nothing is measured again. */
export function accepted(result, nos, reason, rules, on) {
  const at = new Map(nos.map((no, index) => [no, rules?.[index] || null]));
  return withRows(result, result.rows.map(row => (at.has(row.no) ? { ...row, state: 'accepted', reason, on, rule: at.get(row.no) } : row)));
}

/** The answer after one accepted rule was taken away: every row it covered is open again. */
export function takenBack(result, rule) {
  const same = other => Array.isArray(other) && other[0] === rule[0] && other[1] === rule[1];
  const next = withRows(result, result.rows.map(row => (same(row.rule) ? { ...row, state: 'open', reason: '', on: '', rule: null, was: undefined } : row)));
  return { ...next, quiet: (result.quiet || []).filter(old => !same([old.a, old.b])) };
}

/** The overlay with only one row's shapes (null: every row's). */
export function overlayOf(overlay, no) {
  if (!overlay || no == null) return overlay;
  const mine = item => item.row === undefined || item.row === no;
  return { ...overlay, meshes: (overlay.meshes || []).filter(mine), lines: (overlay.lines || []).filter(mine), markers: (overlay.markers || []).filter(mine) };
}

/** A pattern as a plain name: the server writes [ ] * ? of a part's name as one-letter sets. */
export const plainName = pattern => String(pattern || '').replace(/\[([*?[])\]/g, '$1');

/** Audit REV-004: the verdict line of the Interference panel, from what was looked at. tone: 'clear' (green) only when every pair was checked and
 * nothing is open; 'partial' (amber) when pairs were left out or the time ran out; 'none' when there was nothing to check; null when rows are open. */
export function clashVerdict(result, open, settled) {
  if (open > 0) return null;
  const c = result?.coverage;
  if (!c) return { tone: 'clear', text: settled ? 'Nothing left to look at.' : 'No parts overlap.' };
  if (c.bodies < 2) return { tone: 'none', text: 'One body: there is nothing to check it against.' };
  const left = [];
  if (c.truncated) left.push(`stopped at its time limit after ${c.pairs_checked} of ${c.candidate_pairs} pairs`);
  if (c.same_group_left_out) left.push(`${c.same_group_left_out} pair${c.same_group_left_out === 1 ? '' : 's'} inside one part not checked`);
  if (c.reference_left_out) left.push(`${c.reference_left_out} reference part${c.reference_left_out === 1 ? '' : 's'} left out`);
  const gaps = c.clearance_m > 0 ? '' : ' Gaps were not looked at (clearance 0).';
  const what = c.clearance_m > 0 ? 'No overlaps and no gaps under the clearance' : 'No overlaps';
  if (left.length) return { tone: 'partial', text: `${what} found, but ${left.join('; ')}.${gaps}` };
  if (!c.candidate_pairs) return { tone: 'clear', text: `No two parts come near each other: nothing overlaps.${gaps}` };
  const head = settled ? 'Nothing left to look at' : what;
  return { tone: 'clear', text: `${head} in ${c.pairs_checked} of ${c.candidate_pairs} pairs whose boxes meet.${gaps}` };
}
