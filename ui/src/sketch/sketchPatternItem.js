// A sketch pattern kept as its one statement (gap audit 2026-12-13, SK-044, SK-045): `pattern P linear DU DV N [by DU2 DV2 N2] items [skip K ...]` and
// `pattern P circular CENTRE N [ANGLE] items [skip K ...]`. The copies were written out one by one, so going from 6 to 8 holes meant drawing again. Now
// Edit pattern on any copy (or on what it copies) opens the same box, with a count or step that may be a parameter, and a click on a copy skips it.
// Pure, tested in ui/test-sketch-gaps-round2.mjs. A grid's copy number is row x count + place in the row; 0 is the original.
import { mtLength } from '../format.js';
import { withPrefix } from '../expressionHints.js';
import { sizeBody } from './sizeName.js';
import { circularOrbs, linearOrbs } from './sketchGaps.js';
import { edgesOf, evalAngle, evalCount, evalDimension, pointAt, pruneDimensions } from './sketchModel.js';

const WHOLE = /^\d+$/, words = text => text.trim().split(/\s+/);
export const isPattern = item => item?.t === 'raw' && /^\s*pattern\s+\S+\s+(linear|circular)\s/.test(item.text);

// The statement's parts as they are written: { name, kind, step: [du, dv], count, second: [du, dv], count2, centre, angle, items, skip }
export function readPatternItem(item) {
  if (!isPattern(item)) return null;
  const [, name, kind, ...rest] = words(item.text), cut = rest.indexOf('skip', 3), body = cut < 0 ? rest : rest.slice(0, cut), skip = cut < 0 ? [] : rest.slice(cut + 1).map(Number);
  if (kind === 'circular') {
    const turned = /^[@\d.+-]/.test(body[2] || '');
    return { name, kind, centre: body[0], count: body[1], angle: turned ? body[2] : null, items: body.slice(turned ? 3 : 2), skip };
  }
  const grid = body[3] === 'by' && body.length > 7;
  return { name, kind, step: [body[0], body[1]], count: body[2], second: grid ? [body[4], body[5]] : null, count2: grid ? body[6] : null, items: body.slice(grid ? 7 : 3), skip };
}
export function writePatternItem(p) {
  const tail = [...p.items, ...(p.skip?.length ? ['skip', ...[...new Set(p.skip)].sort((a, b) => a - b)] : [])];
  return { t: 'raw', text: (p.kind === 'circular' ? ['pattern', p.name, 'circular', p.centre, p.count, ...(p.angle ? [p.angle] : []), ...tail]
    : ['pattern', p.name, 'linear', ...p.step, p.count, ...(p.second ? ['by', ...p.second, p.count2] : []), ...tail]).join(' ') };
}

// The pattern an edge belongs to: one it is a copy in, or one that copies it. Its name, or null.
export function patternOf(model, edge) {
  const made = edgesOf(model).find(row => row.name === edge)?.made;
  for (const item of model.items) {
    const p = readPatternItem(item);
    if (p && (p.name === made || p.items.some(name => name === edge || name === made || edge.startsWith(`${name}.`)))) return p.name;
  }
  return null;
}
const findPattern = (model, name) => model.items.findIndex(item => readPatternItem(item)?.name === name);

// The names to copy, a shape kept as one statement by its own name when all its drawn sides are picked.
function wholeShapes(model, names) {
  const picked = new Set(names), out = [];
  for (const name of names) {
    const shape = edgesOf(model).find(row => row.name === name)?.made;
    const whole = shape && edgesOf(model).filter(row => row.made === shape && !row.construction).every(row => picked.has(row.name));
    const word = whole ? shape : name;
    if (!out.includes(word)) out.push(word);
  }
  return out;
}

// ---- values: a plain number is written in the statement; anything else (a parameter, a sum) is an entry of the sketch's dimensions, angles or counts list
const put = (model, list, text) => { const rows = model[list] || [], at = rows.findIndex(row => sizeBody(row) === text); return at >= 0 ? [model, at] : [{ ...model, [list]: [...rows, text] }, rows.length]; };
function lengthWord(model, text, parameters) {
  const typed = withPrefix(String(text ?? '').trim(), parameters), metres = evalDimension(typed, parameters);
  if (!Number.isFinite(metres)) return { error: `"${text}" is not a length. Type a number in mm, or a parameter.` };
  if (/^[-+]?[\d.]+\s*(mm)?$/.test(typed)) return { model, word: mtLength(metres, 6), value: metres };
  const [next, at] = put(model, 'dims', typed);
  return { model: next, word: `#${at}`, value: metres };
}
function countWord(model, text, parameters, least) {
  const typed = withPrefix(String(text ?? '').trim(), parameters), value = evalCount(typed, parameters);
  if (!(value >= least)) return { error: `"${text}" is not a number of copies. Type a whole number of ${least} or more, or a parameter.` };
  if (WHOLE.test(typed)) return { model, word: typed, value };
  const [next, at] = put(model, 'counts', typed);
  return { model: next, word: `%${at}`, value };
}
function angleWord(model, text, parameters) {
  const typed = withPrefix(String(text ?? '').trim(), parameters), degrees = evalAngle(typed, parameters) * 180 / Math.PI;
  if (!Number.isFinite(degrees) || Math.abs(degrees) < 1e-9) return { error: `"${text}" is not an angle. Type degrees, or a parameter.` };
  if (Math.abs(Math.abs(degrees) - 360) < 1e-9 && /^[-+]?[\d.]+\s*(deg)?$/.test(typed)) return { model, word: null, value: degrees };
  if (/^[-+]?[\d.]+\s*(deg)?$/.test(typed)) return { model, word: String(Number(degrees.toFixed(6))), value: degrees };
  const [next, at] = put(model, 'angles', typed);
  return { model: next, word: `@${at}`, value: degrees };
}
// What a word stands for, as the box shows it: the list's entry, or the number in mm or degrees
const shown = (model, word, list = 'dims') => /^[#@%]\d+$/.test(word || '') ? sizeBody(model[list]?.[Number(word.slice(1))] ?? word)
  : list === 'dims' ? (metres => String(Number((metres * 1000).toFixed(6))))(/^[-+]?[\d.]+(e-?\d+)?$/i.test(word) ? Number(word) : evalDimension(word)) : word;

// A pattern from the box's answers: { model } with the statement added (or changed, when `name` is of one there), or { error }.
// answers: { count, du, dv, count2?, du2?, dv2? } (mm) or { count, angle }; `centre` for a circular one; `skip`: the box's keys of the copies left out.
export function putPattern(model, { name = null, kind, names = [], centre = null }, answers, skip = [], parameters = []) {
  const at = name === null ? -1 : findPattern(model, name), old = at < 0 ? null : readPatternItem(model.items[at]);
  let m = model, failed = null;
  const take = made => { if (made.error) { failed ||= made.error; return { word: '0', value: 0 }; } m = made.model; return made; };
  const items = old ? old.items : wholeShapes(model, names);
  if (!items.length) return { error: 'Select the shapes to copy first.' };
  const count = take(countWord(m, answers.count, parameters, kind === 'linear' && answers.count2 ? 1 : 2));
  const base = { name: old?.name || freshPattern(model), kind, items, count: count.word };
  let p;
  if (kind === 'circular') {
    const angle = take(angleWord(m, answers.angle, parameters));
    p = { ...base, centre: old?.centre || centre, angle: angle.word, skip: skip.map(Number) };
  } else {
    const du = take(lengthWord(m, answers.du, parameters)), dv = take(lengthWord(m, answers.dv, parameters));
    const rows = String(answers.count2 ?? '').trim() ? take(countWord(m, answers.count2, parameters, 1)) : null;
    const grid = rows && (rows.value > 1 || !WHOLE.test(rows.word)), du2 = grid && take(lengthWord(m, answers.du2, parameters)), dv2 = grid && take(lengthWord(m, answers.dv2, parameters));
    if (!failed && count.value > 1 && Math.hypot(du.value, dv.value) < 1e-9) return { error: 'The step is zero: every copy would lie on the original.' };
    if (!failed && grid && rows.value > 1 && Math.hypot(du2.value, dv2.value) < 1e-9) return { error: 'The step between the rows is zero: every row would lie on the first.' };
    if (!failed && count.value * (grid ? rows.value : 1) < 2) return { error: 'One copy is the original alone. Give 2 or more, or delete the pattern.' };
    p = { ...base, step: [du.word, dv.word], second: grid ? [du2.word, dv2.word] : null, count2: grid ? rows.word : null, skip: skip.map(key => { const [i, j = 0] = String(key).split(',').map(Number); return j * count.value + i; }) };
  }
  if (failed) return { error: failed };
  const item = writePatternItem(p);
  return { model: pruneDimensions({ ...m, items: at < 0 ? [...m.items, item] : m.items.map((row, index) => index === at ? item : row) }), name: p.name };
}
function freshPattern(model) {
  const taken = new Set(model.items.flatMap(item => item.name ? [item.name] : item.t === 'raw' ? [words(item.text)[1]] : []));
  let n = 1;
  while (taken.has(`pt${n}`)) n += 1;
  return `pt${n}`;
}

// Whether the box's rule (sketchGaps.patternRule) can be one statement: copies that run on one way from the original, all alike.
export const oneStatement = rule => !rule.vary && !rule.varyDim && !['centre', 'center'].includes(rule.align);
// The answers of that rule, for putPattern: to the right or reversed, the steps run the other way.
export function ruleAnswers(rule) {
  const turn = (rule.reversed ? -1 : 1) * (rule.align === 'right' ? -1 : 1), mm = value => Number((turn * value * 1000).toFixed(6));
  return { count: rule.texts?.count ?? rule.count, du: rule.texts?.du ?? mm(rule.du), dv: rule.texts?.dv ?? mm(rule.dv),
    ...((rule.count2 || 1) >= 2 ? { count2: rule.texts?.count2 ?? rule.count2, du2: rule.texts?.du2 ?? mm(rule.du2 || 0), dv2: rule.texts?.dv2 ?? mm(rule.dv2 || 0) } : {}) };
}

// Edit pattern: what the editor asks (as a click tool's answer: { ask, orbs, skip, finish }), the statement's values in the fields.
export function editPattern(model, name, parameters = []) {
  const at = findPattern(model, name), p = at < 0 ? null : readPatternItem(model.items[at]);
  if (!p) return { error: 'That pattern is not in the sketch any more.' };
  const names = edgesOf(model).filter(row => !row.name.startsWith(`${name}.`) && p.items.some(item => row.name === item || row.made === item || row.name.startsWith(`${item}.`))).map(row => row.name);
  const counted = word => evalCount(withPrefix(String(word ?? '').trim(), parameters), parameters), metres = word => evalDimension(withPrefix(String(word ?? '').trim(), parameters), parameters);
  const finish = (current, answers) => { const out = putPattern(current, { name, kind: p.kind }, answers, answers.skip || [], parameters); return out.error ? out : out.model; };
  if (p.kind === 'circular') {
    const centre = pointAt(model, p.centre);
    return { title: 'Edit pattern', skip: p.skip.map(String), finish,
      ask: [{ key: 'count', label: 'Copies in all', value: shown(model, p.count, 'counts') }, { key: 'angle', label: 'Total angle (deg)', value: p.angle ? shown(model, p.angle, 'angles') : '360' }],
      orbs: (answers, skip = []) => centre ? circularOrbs(model, names, [centre.u, centre.v], counted(answers?.count), evalAngle(withPrefix(String(answers?.angle ?? ''), parameters), parameters) * 180 / Math.PI, skip) : [] };
  }
  const value = word => shown(model, word), n = counted(shown(model, p.count, 'counts')) || 1;
  return { title: 'Edit pattern', finish, skip: p.skip.map(k => `${k % n},${Math.floor(k / n)}`),
    ask: [{ key: 'count', label: 'Copies in all', value: shown(model, p.count, 'counts') }, { key: 'du', label: 'Step across (mm)', value: value(p.step[0]) }, { key: 'dv', label: 'Step up (mm)', value: value(p.step[1]) },
      { key: 'count2', label: 'Rows', value: p.count2 ? shown(model, p.count2, 'counts') : '1' }, { key: 'du2', label: 'Next row across (mm)', value: p.second ? value(p.second[0]) : '0' }, { key: 'dv2', label: 'Next row up (mm)', value: p.second ? value(p.second[1]) : '20' }],
    orbs: (answers, skip = []) => { const rule = { count: counted(answers?.count), du: metres(answers?.du), dv: metres(answers?.dv), count2: counted(answers?.count2) || 1, du2: metres(answers?.du2), dv2: metres(answers?.dv2) };
      return rule.count * rule.count2 <= 2000 && Number.isFinite(rule.du + rule.dv) ? linearOrbs(model, names, rule, skip) : []; } };
}

// Whole copies among the edges to delete: they are skipped in their pattern, which stays one statement. { model, keys } with those taken out of `keys`.
// When every copy is picked the pattern itself goes, as any shape whose sides are all picked.
export function skipCopies(model, keys) {
  let items = model.items;
  const left = new Set(keys);
  for (const item of model.items) {
    const p = readPatternItem(item);
    if (!p) continue;
    const copies = new Map();
    for (const edge of edgesOf(model)) if (edge.made === p.name) { const k = Number(edge.name.slice(p.name.length + 1).split('.')[0]); copies.set(k, [...(copies.get(k) || []), edge]); }
    const gone = [...copies].filter(([, edges]) => edges.some(edge => keys.has(`e:${edge.name}`)) && edges.every(edge => edge.construction || keys.has(`e:${edge.name}`))).map(([k]) => k);
    if (!gone.length || gone.length === copies.size) continue;
    for (const k of gone) for (const edge of copies.get(k)) left.delete(`e:${edge.name}`);
    items = items.map(row => row === item ? writePatternItem({ ...p, skip: [...p.skip, ...gone] }) : row);
  }
  return { model: items === model.items ? model : { ...model, items }, keys: left };
}
