// The edges a sketch takes from another solid: `project ref1 0`, `face ref1 0 profile`, `spun s 0 axis1` ... The statement is kept in the MT as it
// is; the editor asks the server for the fixed lines it stands for, draws those, and writes the statement again when the sketch is finished.
import { readSketch, writeItem } from './sketchModel.js';
import { isCopy, placeWords, readCopy } from './blockText.js';

// Another sketch, a curve, an axis or a point has a list of its own beside `references` (kernel sketch_datums.py LISTS, audit SK-080 / SK-081).
export const LISTS = { sketch: 'sketches', derived: 'sketches', curve: 'curves', pierce: 'curves', datum: 'axes', spot: 'marks' };
export const LIST_NAMES = ['sketches', 'curves', 'axes', 'marks'];
export const listOf = statement => LISTS[wordsOf(statement)[0]] || 'references';
const WORDS = ['project', 'silhouette', 'intersect', 'include', 'face', 'spun', 'sketch', 'derived', 'curve', 'pierce', 'datum', 'spot'];      // ops/sketch.py REFERENCE_WORDS (audit SK-076: three of them were unknown here)
const wordsOf = text => String(text ?? '').trim().split(/\s+/);
export const isLinkStatement = text => WORDS.includes(wordsOf(text)[0]);
export const isLink = item => item.t === 'raw' && isLinkStatement(item.text);
export const referenceIndex = statement => Number(wordsOf(statement)[2]);

// The names of the statement's edges and corners the rest of the sketch uses (`ref1.e2`)
function usedNames(items, statement) {
  const head = `${wordsOf(statement)[1]}.`, found = new Set();
  for (const item of items) if (!item.linkedStatement && !isLink(item)) for (const word of wordsOf(writeItem(item)).slice(1)) if (word.startsWith(head)) found.add(word);
  return [...found];
}
// What the server is asked for one statement: its reference is the only one sent, so it is number 0 there.
// `sizes`: the sketch's values { dimensions, angles, counts }, which place the axis a spun outline turns about.
// `near`: a click on the part ({ at: [u, v], reach, take: 'edge' | 'loop', for: the lost name it takes the place of }, metres), SK-073 and SK-079.
export function linkRequest(items, statement, sizes = {}, near = null) {
  const words = wordsOf(statement);
  return { statement: [...words.slice(0, 2), '0', ...words.slice(3)].join(' '), names: usedNames(items, statement), ...(near ? { near } : {}),
    ...(words[0] === 'spun' ? { entities: items.filter(item => !item.linkedStatement && !isLink(item)).map(writeItem), ...sizes } : {}) };
}
// The server's answer as items: they carry the statement as it is to be written, which says where each edge lies now (`was ...`, audit SK-078).
export function linkItems(statement, answer) {
  const words = wordsOf(answer.statement || statement), linkedStatement = [...words.slice(0, 2), wordsOf(statement)[2], ...words.slice(3)].join(' ');
  const lost = new Set(answer.lost || []);
  return readSketch(answer.entities).items.map(item => ({ ...item, linkedStatement, ...(lost.has(item.name) ? { lost: true } : {}) }));
}
// The sketch's statements for the MT: each link once, in its place, with where its edges lie only when something in the sketch uses one of them.
export function writeLinked(items) {
  const done = new Set();
  return items.flatMap(item => {
    const link = item.linkedStatement;
    if (!link) return [writeItem(item)];
    if (done.has(link)) return [];
    done.add(link);
    if (wordsOf(link)[0] === 'derived') return [derivedAt(items, link)];
    const text = usedNames(items, link).length || / only .* was /.test(link) ? link : link.replace(/\s+was\s.*$/, '');
    return asDrawn(items, link, text);
  });
}
// A derived sketch (SK-115) is one rigid copy of another sketch: its place is written as it is now.
function derivedAt(items, link) {
  const copy = items.find(item => item.linkedStatement === link && isCopy(item));
  return copy ? [...wordsOf(link).slice(0, 3), placeWords(readCopy(copy.text))].join(' ') : link;
}
// The link with Construction as it was switched on its edges: the statement says it for all of them (`profile`), and a line beside it for some.
function asDrawn(items, link, text) {
  const edges = items.filter(item => item.linkedStatement === link && item.name && item.t !== 'point').map(item => item.name);
  const helps = row => row.t === 'construction' ? row.refs : [], own = new Set(items.filter(item => item.linkedStatement !== link).flatMap(helps));
  const made = new Set([...own, ...items.filter(item => item.linkedStatement === link).flatMap(helps)]), on = edges.filter(name => made.has(name));
  const words = wordsOf(text), ends = words.findIndex((word, index) => index > 2 && (word === 'only' || word === 'was')), head = (ends < 0 ? words : words.slice(0, ends)).filter((word, index) => index < 3 || word !== 'profile');
  if (!edges.length || on.length === edges.length) return [[...head, ...(ends < 0 ? [] : words.slice(ends))].join(' ')];
  const rest = on.filter(name => !own.has(name));
  return [[...head, 'profile', ...(ends < 0 ? [] : words.slice(ends))].join(' '), ...(rest.length ? [`construction ${rest.join(' ')}`] : [])];
}
// What a sketch's links read, by list: the model's own lists, else those it was opened with.
export const listsOf = (model, session = {}) => Object.fromEntries(['references', ...LIST_NAMES].map(list => [list, model[list] || session[list] || []]));
export const referenceFor = (lists, statement) => lists[listOf(statement)]?.[referenceIndex(statement)];
// The lists the statements still read, numbered afresh: a broken or deleted link leaves the part it came from out of the sketch.
export function usedReferences(entities, references, others = {}) {
  let rows = entities;
  const out = {};
  for (const [list, values] of Object.entries({ references, ...others })) {
    const mine = text => isLinkStatement(text) && listOf(text) === list;
    const used = [...new Set(rows.filter(mine).map(referenceIndex))].filter(index => index < (values?.length || 0)).sort((a, b) => a - b);
    if (!values?.length || used.length === values.length) { out[list] = values; continue; }
    out[list] = used.map(index => values[index]);
    rows = rows.map(text => { if (!mine(text)) return text; const words = wordsOf(text); words[2] = String(used.indexOf(Number(words[2]))); return words.join(' '); });
  }
  return { entities: rows, ...out };
}

// Audit SK-073 / SK-074: a new link, written as the statement the server is asked for: { statement, reference, lists: what changes in the
// model's lists }. `words`: what the statement says besides (`outer`, the axis of a spun outline, SK-075). `kind`: project, include, face, sketch, pierce ...
export function newLink(model, session, reference, kind, profile = false, words = []) {
  const list = LISTS[kind] || 'references', refs = [...listsOf(model, session)[list]];
  if (!refs.includes(reference)) refs.push(reference);
  let suffix = 1;
  while (model.items.some(item => item.name?.startsWith(`ref${suffix}.`) || (isCopy(item) && readCopy(item.text).name === `ref${suffix}`))) suffix++;
  return { statement: [kind, `ref${suffix}`, refs.indexOf(reference), ...(kind === 'derived' ? ['0mm', '0mm', 'fixed'] : [...(words || []), ...(profile ? ['profile'] : [])])].join(' '), reference, lists: { [list]: refs } };
}
// The edges of a link that the part no longer has (drawn brown), and the link with its items changed for the server's new ones.
export const lostEdges = model => model.items.filter(item => item.lost && item.t !== 'point').map(item => item.name);
export function relinked(model, oldStatement, items) {
  const at = model.items.findIndex(item => item.linkedStatement === oldStatement), rest = model.items.filter(item => item.linkedStatement !== oldStatement);
  return { ...model, items: [...rest.slice(0, Math.max(at, 0)), ...items, ...rest.slice(Math.max(at, 0))] };
}
