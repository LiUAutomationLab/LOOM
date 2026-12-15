// Which row of a feature panel comes first, where Enter goes, which rows are left out, and the words on them (hand-built assembly, 2026-12-13).
// Pure functions; ModuleForm.jsx calls them.
import { choicesFor, countPicks, pointFieldKind } from './moduleCommands.js';
import { operationWord } from './featureGuide.js';
import { bodyPickRow, isClickMate } from './matePicks.js';
import { moduleWords, valueWords, zeroWords } from './plainWords.js';

const short = cls => String(cls || '').split('.').pop();
const text = value => String(value ?? '').trim();
const hasPick = value => countPicks(value) > 0;
const NUMBER = /^(Length|Angle|Integer|Real|Number)$/;

// A body made from typed sizes (Extrude, Cylinder, Box ...) opens on its first size: a pick it can do without (the direction, the axis) is taken when
// its row is clicked. Extrude opened on "Direction of extrusion" and Cylinder on "Axis" (GAP-015, GAP-031). A bolt or a plane still asks for its click first.
const sizedFirst = cls => /^Geometry\.(?:Solids|Surfaces)\./.test(String(cls || ''));

// The row that opens first: a required one still empty; a point to click; the first size to type; any other empty row.
export function firstRow(cls, steps = [], values = {}, { inserting = false, oneOf = null } = {}) {
  const empty = row => !text(values[row.name]);
  return steps.find(row => (row.required || (inserting && oneOf === row.name)) && empty(row))
    || (inserting && steps.find(row => pointFieldKind(row.type) && (row.required || !sizedFirst(cls))))
    || steps.find(row => NUMBER.test(row.type || '')) || steps.find(empty) || steps[0] || null;
}

// Does Enter stop at this row on its way down? A size does, unless its zero means it is not used (Extrude's start offset). A zero that stands for
// something (a cylinder's height: "default 100 mm", a hole's depth: "through") is a size to see first, so Enter does the same in both (GAP-030, GAP-039).
export function enterStopsAt(cls, row, values = {}) {
  if (!NUMBER.test(row?.type || '')) return false;
  const means = zeroWords(cls, row, values);
  if (means !== null) return means === 'through' || means.startsWith('default');
  return !/^[-+]?0+(\.0*)?\s*[a-z°]*$/i.test(text(row.default));
}

// Rows the feature does not read as it stands (GAP-025): the bodies to join or cut while it makes a new body, the body of an axis nobody clicked, the
// body or face it ends at until that end is used. A row with a value of its own always shows.
export function rowNotUsed(cls, name, values = {}, inputs = []) {
  const has = port => inputs.some(input => input.name === port);
  // read only with the choice they belong to, whatever they hold
  if (name === 'cageStart' && has('cage')) return text(values.cage) !== 'true';
  if (/^(?:turn|landing)$/.test(name) && has('flights')) return text(values.flights) !== '2';
  if (text(values[name]).replace(/^\[\s*\]$/, '')) return false;
  if (name === 'targets' && has('operation')) return operationWord(values.operation) === 'new';
  if (name === 'axisSolid' && has('axisAt')) return !hasPick(values.axisAt);
  if (name === 'upToSolid' && has('upTo')) return !hasPick(values.upTo) && !hasPick(values.upToFaceAt);
  if (name === 'upToOffset' && has('upTo')) return !hasPick(values.upTo) && !hasPick(values.upToFaceAt) && !text(values.upToPlane).replace(/^\[\s*\]$/, '');
  return isClickMate(cls) && /^(?:fromSolid|fromFrame|toFrame)$/.test(name);       // what the clicks write for themselves (GAP-057)
}

// A mate's Part and Other part are filled by the two clicks: no rows of their own beside them, they wait under More (GAP-057).
export const mateBodyRow = (cls, name) => bodyPickRow(cls, name) !== null;

// What a panel still waits for, in words. A body its click fills is not asked for beside that click.
export function stillNeeded(cls, missing = [], label = name => name) {
  const asked = missing.filter(name => !(mateBodyRow(cls, name) && missing.includes(bodyPickRow(cls, name))));
  return [...new Set(asked.map(label))].join(', ');
}

// A prompt's first sentence stays in the panel, the rest goes behind the info icon (GAP-020). A dot inside a number or after a single letter ends nothing.
export function splitPrompt(prompt) {
  const all = text(prompt), end = /[^\s.](?:[.!?]|\.\))(?=\s+[A-Z0-9])/.exec(all);
  return end ? [all.slice(0, end.index + end[0].length), all.slice(end.index + end[0].length).trim()] : [all, ''];
}

// The choices of a row in the words a mate is spoken of (GAP-078): the MT words are the kernel's (pointOnLine).
const RELATIONS = { coincident: 'against each other', parallel: 'only parallel', perpendicular: 'only square', pointOnPlane: 'point on the face', pointOnLine: 'point on the axis', lineOnPlane: 'axis in the face' };
const ENTITIES = { face: 'face', edge: 'edge', point: 'typed point' };
export function rowChoices(cls, row) {
  const choices = choicesFor(row), words = !isClickMate(cls) ? null : row?.name === 'relation' ? RELATIONS : /^(?:from|to)Entity$/.test(row?.name || '') ? ENTITIES : null;
  return choices && words ? choices.map(choice => ({ ...choice, label: words[JSON.parse(choice.value)] || choice.label })) : choices;
}

// The row that changes the tool itself: "Tool" where the tool has a kind of its own below it (Hole wizard: which hole), so no two rows share a name (GAP-036).
export function toolRowName(kinds = [], inputs = []) {
  if (inputs.some(input => input.name === 'kind') && !kinds.some(kind => kind.tab)) return 'Tool';
  if (kinds.some(kind => kind.tab)) return 'Type of mate';
  return kinds.some(kind => /blind|depth|up to|through|mid plane|two sides|revolve/i.test(kind.label)) ? 'Type' : 'Kind';
}

// A row's bodies by the part's name: "Flanged bush 1", not "Mate solid 1 · solid", the step that moved it last (GAP-077). `suggestions` say which part a
// moving step carries (moduleCommands.suggestionsFor, `part`). A step that gives more than one body keeps the output's name beside it.
export function bodyWords(value, suggestions = []) {
  const one = reference => {
    const row = suggestions.find(item => item.text === reference && item.type === 'Solid');
    if (!row) return null;
    if (row.part) return moduleWords(row.part);
    const owner = reference.split('.')[0];
    return suggestions.filter(item => item.type === 'Solid' && item.text.startsWith(`${owner}.`)).length === 1 ? moduleWords(owner) : valueWords(reference);
  };
  const all = text(value), list = /^\[(.*)\]$/s.exec(all);
  if (!list) return one(all);
  const items = list[1].split(',').map(text).filter(Boolean), words = items.map(one);
  return items.length && words.every(Boolean) ? words.join(', ') : null;
}

// No depth handle where a depth of zero means the hole goes through (GAP-037): "0 mm" at a through hole said the opposite.
export const handleSaysNothing = (cls, handle, sizeText) => handle?.field === 'depth' && zeroWords(cls, { name: 'depth', default: '0 mm' }) === 'through' && /^[-+]?0*(\.0*)?\s*[a-z]*$/i.test(text(sizeText));
