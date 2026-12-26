import { MATE_JOINS, MATE_WORDS } from './mtLexicon.js';
// Mates written as one line of MT: `hinge door.pin in frame.barrel turn 30 deg as swing;` (mtstudio/language/mt_mate_lines.py reads them).
// The editor sees a line as a step like a `module` line: it has a name (after `as`, else <part>_<word>, numbered when taken) and a class.
// The words are words of the language only inside such a line: a module may still be called mate, fix or top.
const JOINT = 'Geometry.Joints.';
export const MATE_CLASSES = { fix: `${JOINT}RigidJoint`, hinge: `${JOINT}RevoluteJoint`, slide: `${JOINT}SliderJoint`, mate: `${JOINT}Constrain`, weld: `${JOINT}WeldJoint` };
export const FACE_WORDS = ['top', 'bottom', 'front', 'back', 'left', 'right', 'round', 'wall'];
const WORDS = MATE_WORDS.join('|'), JOINS = new Set(MATE_JOINS), NOT_PART = new Set(['on', 'in', 'at', 'flush', 'tangent', 'parallel', 'square', 'to']);
// `mate.solid = x` is an input of a module called mate, and `mate pin` without a face yet is still being typed
const START = new RegExp(`^(${WORDS})(?=[ \\t]+[A-Za-z_]\\w*[ \\t]*(?:\\.|[ \\t](?:on|in|at|flush|tangent|parallel|square|near|to)\\b))`);
const LINE = new RegExp(`(?:^|[;{}])([ \\t]*)(${WORDS})(?=[ \\t]+[A-Za-z_]\\w*[ \\t]*(?:\\.|[ \\t](?:on|in|at|flush|tangent|parallel|square|near|to)\\b))([^;{}]*)`, 'gm');

/** The mate word a statement starts with, or ''. `text` is what is left of the line. */
export const mateWordAt = text => START.exec(text)?.[1] || '';

/** The mate lines of a masked source (no comments or strings): [{ kind, name, className, from, to, end, parts, words, named }]. `from` and `to` are the
 *  name after `as`, or the first word when the line has none; `end` is where its `;` stands; `words` are the places ([from, to]) that are words of the
 *  language there, `parts` the two parts ([{ name, from, to }]). `taken` holds the other steps' names. */
export function mateLines(masked, taken = new Set()) {
  const found = [], used = new Set(taken);
  for (const match of masked.matchAll(LINE)) {
    const word = match[2], body = match[3], start = match.index + match[0].length - body.length - word.length, from = start + word.length;
    const words = [[start, from]], parts = [];
    let name = '', at = null, depth = 0, next = true;
    for (const piece of body.matchAll(/[A-Za-z_]\w*|[().]/g)) {
      const here = from + piece.index, text = piece[0], member = /\.[ \t]*$/.test(body.slice(0, piece.index));
      if (text === '(') { depth++; continue; }
      if (text === ')') { depth--; continue; }
      if (text === '.') continue;
      const span = [here, here + text.length];
      if (member) continue;
      if (depth > 0) { if (/\bedge[ \t]*\([^()]*$/.test(body.slice(0, piece.index))) words.push(span); continue; }      // edge(top, front)
      const before = /([A-Za-z_]\w*)[ \t]*$/.exec(body.slice(0, piece.index))?.[1];
      if (before === 'as' && !name) { name = text; at = span; continue; }
      if (before === 'along' && /^[xyz]$/.test(text) && !/^[ \t]*\./.test(body.slice(piece.index + text.length))) { words.push(span); continue; }
      if (JOINS.has(text) && !(next && parts.length === 0)) { words.push(span); if (NOT_PART.has(text)) next = true; continue; }
      if (next && parts.length < 2 && !/^\d/.test(text) && !/\d[ \t]*$/.test(body.slice(0, piece.index))) { parts.push({ name: text, from: span[0], to: span[1] }); next = false; }
    }
    found.push({ kind: 'instance', mateLine: word, className: MATE_CLASSES[word], classFrom: start, classTo: from, named: Boolean(name), name,
      from: at ? at[0] : start, to: at ? at[1] : from, end: from + body.length, words, parts });
    if (name) used.add(name);
  }
  for (const line of found) {
    if (line.name) continue;
    const base = `${line.parts[0]?.name || 'part'}_${line.mateLine}`;
    let name = base;
    for (let number = 2; used.has(name); number++) name = `${base}${number}`;
    line.name = name; used.add(name);
  }
  return found;
}

/** What to offer at the caret of a mate line: `before` is the line up to it. null when the caret is not in one. */
export function mateCompletions(before, partNames = []) {
  const statement = before.slice(Math.max(before.lastIndexOf(';'), before.lastIndexOf('{'), before.lastIndexOf('}')) + 1);
  const line = new RegExp(`^\\s*(${WORDS})[ \\t]+(.*)$`).exec(statement);
  if (!line || /^[.=(]/.test(line[2])) return null;
  const [, word, rest] = line, typed = /[A-Za-z_]\w*$/.exec(rest)?.[0] || '', done = rest.slice(0, rest.length - typed.length);
  const offer = (labels, type, detail) => labels.map(label => ({ label, type, detail }));
  if (word === 'weld') {      // weld tube to plate size 4 mm process "TIG" as seam;
    if (!done.trim() || /\bto[ \t]+$/.test(done)) return { typed, options: offer(partNames, 'variable', 'instance') };
    return { typed, options: offer(/[ \t]to[ \t]+[A-Za-z_]/.test(done) ? ['size', 'process', 'as'].filter(join => !new RegExp(`[ \\t]${join}[ \\t]`).test(done)) : ['to'], 'keyword', 'weld') };
  }
  if (/\.[ \t]*$/.test(done)) return { typed, options: offer(FACE_WORDS, 'property', 'a side of the part') };
  if (!done.trim() || /\b(?:on|in|with|to)[ \t]+$/.test(done) && !/\bfrom\b/.test(done)) return { typed, options: offer(partNames, 'variable', 'instance') };
  const second = /[\w)][ \t]+(?:on|in|flush[ \t]+with|(?:tangent|parallel|square)[ \t]+to|at\b.*?\bto)[ \t]+[A-Za-z_]/.test(done);
  if (!second) return { typed, options: offer([...({ fix: ['on', 'in'], hinge: ['in', 'on'], slide: ['on', 'in'] }[word] || ['on', 'in', 'flush with', 'tangent to', 'parallel to', 'square to', 'at 30 deg to']), 'near (0 mm, 0 mm, 0 mm)'], 'keyword') };
  const after = { fix: ['turn', 'by'], hinge: ['turn', 'from', 'to'], slide: ['along', 'by', 'from', 'to'], mate: /[ \t]on[ \t]/.test(done) ? ['by'] : [] }[word];
  return { typed, options: offer([...after.filter(join => !new RegExp(`[ \\t]${join}[ \\t]`).test(done.replace(/^.*?[ \t](?:on|in)[ \t]/, ''))), ...['flipped', 'as'].filter(join => !new RegExp(`[ \\t]${join}[ \\t]`).test(done)), 'near (0 mm, 0 mm, 0 mm)'], 'keyword') };
}
