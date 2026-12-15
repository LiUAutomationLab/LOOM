// The Text tool and what can be done to a text afterwards: words that show a size or a parameter, {width} (audit SK-026), letters along a curve
// (SK-025) and the single-line font (SK-027). kernel/sketch.py draws the letters; kernel/sketch_sizes.py fills the braces the same way when the part is built.
import { arcGeometry, edgesOf, evalAngle, evalCount, evalDimension, pointAt, readSketch, writeSketch } from './sketchModel.js';
import { mtLength } from '../format.js';
import { withPrefix } from '../expressionHints.js';
import { sizeBody, sizeName } from './sizeName.js';
import { inWords, wordsValue } from './sketchWords.js';

const IN_WORDS = /\{([A-Za-z_]\w*)\}/g, SPLIT = /"(?:[^"\\]|\\.)*"|\S+/g;
const splitText = text => String(text).match(SPLIT) || [];
const isText = item => item?.t === 'raw' && /^\s*text\s/.test(item.text);

// ---- sizes in the words
// The statements as the solver is asked: {name} in a text as the size's value. (The file keeps the name.)
export function filledRows(model, parameters = [], rows = writeSketch(model)) {
  if (!rows.some(text => /^\s*text\s.*\{/.test(text))) return rows;
  const said = new Map();
  for (const text of model.dims || []) if (sizeName(text)) said.set(sizeName(text), inWords('#', evalDimension(text, parameters)));
  for (const text of model.angles || []) if (sizeName(text)) said.set(sizeName(text), inWords('@', evalAngle(text, parameters)));
  for (const text of model.counts || []) if (sizeName(text)) said.set(sizeName(text), inWords('%', evalCount(text, parameters)));
  for (const text of model.words || []) if (sizeName(text)) said.set(sizeName(text), wordsValue(text, parameters) ?? '');
  return rows.map(text => (/^\s*text\s.*\{/.test(text) ? text.replace(/"(?:[^"\\]|\\.)*"/, words => words.replace(IN_WORDS, (all, name) => (said.has(name) ? said.get(name).replace(/(["\\])/g, '\\$1') : all))) : text));
}

// The sketch with a size for each {name} in the words that has none yet: a parameter of that name is brought in. { model } or { error }.
function withSizes(model, words, parameters) {
  let m = model;
  for (const [, name] of words.matchAll(IN_WORDS)) {
    if ([...(m.dims || []), ...(m.angles || []), ...(m.counts || []), ...(m.words || [])].some(text => sizeName(text) === name)) continue;
    const type = parameters.find(row => !row.size && row.name === name)?.type, list = { Length: 'dims', Angle: 'angles', Integer: 'counts', String: 'words', Text: 'words' }[type];
    if (!list) return { error: `There is no size or parameter called ${name} a text can show. Name a size, or take the braces out.` };
    m = { ...m, [list]: [...(m[list] || []), `${name} := inputs.${name}`] };
  }
  return { model: m };
}

// ---- the box
const FIELDS = (words = 'MT', height = '10 mm', font = '') => [
  { key: 'text', label: 'Text ({width} shows a size)', value: words }, { key: 'height', label: 'Height', value: height },
  { key: 'single', label: 'Single lines, for engraving', type: 'check', value: /^single.?line$/i.test(font) }, { key: 'font', label: 'Font (empty: Arial)', value: /^single.?line$/i.test(font) ? '' : font }];
const LETTERS = [['left', 'Start there'], ['centre', 'In the middle'], ['right', 'At the end'], ['both', 'Spread evenly']];
const lengthWord = (model, text, parameters) => {
  const typed = withPrefix(String(text ?? '').trim(), parameters), metres = evalDimension(typed, parameters);
  if (!(metres > 0)) return { error: `"${text}" is not a height. Type a length such as 10 mm, or a parameter.` };
  if (/^[\d.]+\s*(mm)?$/.test(typed)) return { model, word: mtLength(metres, 6) };
  const at = (model.dims || []).findIndex(row => sizeBody(row) === typed || sizeName(row) === typed);
  return at >= 0 ? { model, word: `#${at}` } : { model: { ...model, dims: [...model.dims, typed] }, word: `#${model.dims.length}` };
};
// What the answers make of a text: { model, parts: [height, words, ...options] } or { error }.
function answered(model, answers, parameters) {
  const words = String(answers.text || '').replace(/"/g, "'").trim();
  if (!words) return { error: 'Type the text first.' };
  const sized = withSizes(model, words, parameters);
  if (sized.error) return sized;
  const height = lengthWord(sized.model, answers.height, parameters);
  if (height.error) return height;
  const font = answers.single ? 'Single line' : String(answers.font || '').replace(/"/g, '').trim();
  return { model: height.model, parts: [height.word, `"${words}"`, ...(font ? [`font "${font}"`] : [])] };
}
export function askText(make, parameters = [], more = []) {
  return { title: 'Text', ask: [...FIELDS(), ...more], finish(current, answers) {
    const out = answered(current, answers, parameters);
    return out.error ? out : make(out.model, out.parts, answers);
  } };
}

// ---- along a curve
// Where a click on a curve is: { path, at (metres from where the letters start to run), reverse, below }. The letters read from left to right where the
// click is, and stand on the side of the curve it is on.
export function onCurve(model, name, world, samples = {}) {
  const edge = edgesOf(model).find(row => row.name === name), centre = edge?.c && pointAt(model, edge.c);
  let round = 0, run = samples[name], along = 0, way = [1, 0], foot = world, length = 0, best = Infinity;
  if (centre && (edge.t === 'circle' || edge.t === 'arc')) {
    const r = Math.hypot(world[0] - centre.u, world[1] - centre.v), turn = Math.atan2(world[1] - centre.v, world[0] - centre.u);
    if (r < 1e-12) return null;
    const a = edge.t === 'arc' && pointAt(model, edge.a), radius = edge.t === 'circle' ? edge.r : Math.hypot(a.u - centre.u, a.v - centre.v);
    const ccw = edge.t === 'circle' || !edge.cw, from = a ? Math.atan2(a.v - centre.v, a.u - centre.u) : 0, whole = 2 * Math.PI, sign = ccw ? 1 : -1;
    along = ((((turn - from) * sign) % whole + whole) % whole) * radius; length = (edge.t === 'circle' ? whole : arcGeometry(model, edge).sweep) * radius;
    round = radius; way = [-Math.sin(turn) * sign, Math.cos(turn) * sign]; foot = [centre.u + radius * Math.cos(turn), centre.v + radius * Math.sin(turn)];
  } else {
    if (!run && edge?.a) run = [edge.a, edge.b].map(end => { const p = pointAt(model, end); return [p.u, p.v]; });
    if (!run) return null;
    run.slice(1).forEach((b, i) => {
      const a = run[i], d = [b[0] - a[0], b[1] - a[1]], long = Math.hypot(...d);
      if (long < 1e-15) return;
      const t = Math.max(0, Math.min(1, ((world[0] - a[0]) * d[0] + (world[1] - a[1]) * d[1]) / (long * long))), spot = [a[0] + t * d[0], a[1] + t * d[1]], off = Math.hypot(world[0] - spot[0], world[1] - spot[1]);
      if (off < best) { best = off; along = length + t * long; way = [d[0] / long, d[1] / long]; foot = spot; }
      length += long;
    });
  }
  const reverse = Math.abs(way[0]) > 1e-9 ? way[0] < 0 : way[1] < 0, [du, dv] = reverse ? [-way[0], -way[1]] : way;
  return { path: name, round, reverse, at: Math.max(0, Math.min(length, reverse ? length - along : along)), below: (world[0] - foot[0]) * -dv + (world[1] - foot[1]) * du < 0 };
}
// The options of a text along a curve. Spread evenly starts at the curve's own start on an open curve, and where the click was on a closed one.
export const pathOptions = ({ path, round, reverse, at, below }, align, closed) => [...(align !== 'left' ? [`align ${align}`] : []), ...(below ? ['valign top'] : []), `path ${path}`, ...(reverse ? ['reverse'] : []),
  ...(at > 5e-5 && (align === 'left' || closed) ? [`at ${round ? `${Number((at / round * 180 / Math.PI).toFixed(3))}deg` : mtLength(at, 4)}`] : [])];
export const ASK_LETTERS = { key: 'align', label: 'Letters', type: 'select', value: 'left', options: LETTERS };
export const curveAnchor = (model, name) => { const edge = edgesOf(model).find(row => row.name === name); return edge?.c || edge?.a || edge?.points?.[0] || 'O'; };
export const curveClosed = (model, name) => { const edge = edgesOf(model).find(row => row.name === name); return edge?.t === 'circle' || edge?.t === 'ellipse' || Boolean(edge?.closed); };

// ---- a text already drawn
// The text under a spot of the plane: inside one of its letters, or within `reach` of a stroke. Its letters are no lines of the sketch, so the lines' own search passes them by.
// A letter of a copy in a pattern is the text the pattern copies: its menu changes the words or the pattern (2026-12-14: a right-click on a copy found nothing).
export function textAt(model, samples = {}, [u, v], reach = 0) {
  for (const item of model.items.filter(isText)) {
    const name = splitText(item.text)[1];
    for (const [key, run] of Object.entries(samples)) {
      if (!`.${key}`.includes(`.${name}.g`) || !Array.isArray(run) || run.length < 2) continue;
      let inside = false;
      for (let i = 1; i < run.length; i += 1) {
        const [a, b] = run[i - 1], [c, d] = run[i], long = (c - a) ** 2 + (d - b) ** 2, t = long ? Math.max(0, Math.min(1, ((u - a) * (c - a) + (v - b) * (d - b)) / long)) : 0;
        if (Math.hypot(u - a - t * (c - a), v - b - t * (d - b)) <= reach) return name;
        if ((b > v) !== (d > v) && u < (c - a) * (v - b) / (d - b) + a) inside = !inside;
      }
      if (inside && Math.hypot(run[0][0] - run.at(-1)[0], run[0][1] - run.at(-1)[1]) < 1e-9) return name;
    }
  }
  return null;
}
export const textOf = (model, edge) => model.items.find(item => isText(item) && (splitText(item.text)[1] === edge || String(edge).startsWith(`${splitText(item.text)[1]}.g`)));
export function editText(model, edge, parameters = []) {
  const item = textOf(model, edge);
  if (!item) return { error: 'That text is not in the sketch any more.' };
  const words = splitText(item.text), option = word => { const at = words.indexOf(word, 5); return at < 0 ? '' : words[at + 1]; }, along = option('path');
  const height = /^#\d+$/.test(words[3]) ? sizeName(model.dims[Number(words[3].slice(1))]) || sizeBody(model.dims[Number(words[3].slice(1))]) : `${Number((evalDimension(/^[\d.]+$/.test(words[3]) ? `${words[3]} m` : words[3]) * 1000).toFixed(6))} mm`;
  const ask = [...FIELDS(words[4].slice(1, -1), height, option('font').replace(/"/g, '')), ...(along ? [{ ...ASK_LETTERS, value: option('align') || 'left' }, { key: 'reverse', label: 'Run the other way', type: 'check', value: words.includes('reverse', 5) }] : [])];
  return { title: 'Edit text', ask, finish(current, answers) {
    const out = answered(current, answers, parameters), now = current.items.indexOf(textOf(current, edge));
    if (out.error) return out;
    if (now < 0) return { error: 'That text is not in the sketch any more.' };
    const left = [];
    for (let at = 5; at < words.length; at += 1) {      // what the box does not show stays
      if (words[at] === 'font' || along && words[at] === 'align') at += 1;
      else if (!(along && words[at] === 'reverse')) left.push(words[at]);
    }
    if (along && answers.align !== 'left') left.unshift('align', answers.align);
    if (along && answers.reverse) left.splice(left.indexOf('path') + 2, 0, 'reverse');
    const [made] = readSketch([['text', words[1], words[2], ...out.parts, ...left].join(' ')]).items;
    return { ...out.model, items: out.model.items.map((row, at) => (at === now ? made : row)) };
  } };
}
