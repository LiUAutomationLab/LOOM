// One check of a sketch's outline for Finish, Save and the status chip (sketcher audit, 2026-12-24). It reads the solver's answer: `loops` (the closed
// outlines, and which are holes), `crosses` (where an outline crosses itself) and `twice` (curves on top of each other).
// Pure, so ui/test-sketch-outline-check.mjs reads it without a browser.
const list = names => names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
const nameOf = loop => loop.edges.length === 1 ? loop.edges[0] : `the outline with ${loop.edges[0]}`;
const start = text => text.replace(/^the /, 'The ');

// What the check compares: how the sketch was when it was opened. A sketch that was open, or crossed itself, then is not asked about again.
export const outlineOf = solved => solved?.solved && !solved.partial ? { loops: solved.closed ? solved.loops || [] : [], paths: solved.open_paths || 0,
  known: [...(solved.crosses || []), ...(solved.twice || [])].map(row => row.edges.join(' ')) } : null;

// The features that take the profile of the sketch `name`, read from the MT text.
export function profileReaders(source, name) {
  if (!name) return [];
  const text = String(source || '').replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, ''), found = new Set();
  const reads = new RegExp(String.raw`(?<![\w.])${name}\.profile\b`);
  for (const line of text.split(';')) {
    const match = /(\w+)\.\w+\s*=([\s\S]*)$/.exec(line);
    if (match && reads.test(match[2])) found.add(match[1]);
  }
  return [...found];
}

export const crossWords = ({ edges }) => edges.length === 1 ? `${edges[0]} crosses itself: no solid can be made of it. Move a point so that it goes round without crossing.`
  : `The outline crosses itself where ${edges.join(' meets ')}: no solid can be made of it. Move a point, or cut the lines there.`;
export const twiceWords = ({ edges }) => `${edges[0]} and ${edges[1]} lie on top of each other. Delete one of them.`;

// Whether a line from `p` to `q` would have no length: nobody could see it, and no solid can be built with it.
export const noLength = (p, q) => Math.hypot(q.u - p.u, q.v - p.v) < 1e-9;
export const SECOND_PLACE = 'The line needs a second place: both clicks were at the same one, so nothing was drawn.';

// A short word for the status chip, or ''.
export const outlineWord = solved => solved?.crosses?.length ? 'crosses itself' : solved?.twice?.length ? 'curves on top of each other' : '';
export const outlineTitle = solved => solved?.crosses?.length ? crossWords(solved.crosses[0]) : solved?.twice?.length ? twiceWords(solved.twice[0]) : '';

// Why the outline a feature was made from no longer is one, or ''. `was`: outlineOf when the sketch was opened.
export function openedWords(solved, was, readers) {
  if (!readers.length || !was?.loops.length) return '';
  if (solved.closed && !solved.loops) return '';      // areas chosen by hand say what the profile is
  const loops = solved.closed ? solved.loops : [], paths = solved.open_paths || 0;
  const ends = (solved.inspect?.loose_ends || []).slice(0, 4), where = ends.length ? ` (loose ends ${list(ends)})` : '';
  const holeEdges = new Set(was.loops.filter(loop => loop.hole).flatMap(loop => loop.edges));
  const outer = loops.filter(loop => !loop.hole), risen = outer.filter(loop => loop.edges.some(edge => holeEdges.has(edge)));
  const opened = paths > was.paths, users = list(readers), makes = readers.length > 1 ? 'are' : 'is';
  if (!loops.length) return `The outline is open${where}. ${users} ${makes} made from it and will fail until it is closed.`;
  if (risen.length) return `${opened ? `The outline is open${where}` : 'The outline round it is gone'}, so ${list(risen.map(nameOf))} is no longer a hole: ${users} will be made from ${risen.length > 1 ? 'those shapes' : 'that shape'} alone.`;
  if (opened && outer.length < was.loops.filter(loop => !loop.hole).length) return `One of the outlines is open${where}: ${users} will be made without it.`;
  return '';
}

// What Finish asks before it writes the sketch: { open, lines }, or null when there is nothing to say.
export function finishQuestion(solved, was, readers) {
  if (!solved?.solved) return null;
  const known = new Set(was?.known || []), fresh = row => !known.has(row.edges.join(' '));
  const open = openedWords(solved, was, readers);
  const lines = [open && start(open), ...(solved.crosses || []).filter(fresh).slice(0, 1).map(crossWords), ...(solved.twice || []).filter(fresh).slice(0, 2).map(twiceWords)].filter(Boolean);
  return lines.length ? { open: Boolean(open), title: !open ? 'Check the outline' : /^the outline round/i.test(open) ? 'The hole is the outline now' : 'The outline is open', lines } : null;
}
