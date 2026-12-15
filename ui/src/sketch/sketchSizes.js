// Names for a sketch's sizes (choice 2A, 2026-12-13): in the file `sizes = [width = 80 mm, corner = 6 mm]`, and the statements say
// `rectangle r O width ...`. The editor goes on with numbered entries (#0, @0, %0); a size's name stands in front of its entry's text,
// `width := 80 mm`, so it moves with the entry when others are deleted. (`height = 120 mm`, with a plain =, makes a model parameter.)
// readSizes turns names into numbers when a sketch opens, writeSizes turns them back; kernel/sketch_sizes.py reads what is written.
import { evalAngle, evalCount, evalDimension, listItems, stringsIn } from './sketchModel.js';
import { sizeBody, sizeName } from './sizeName.js';
import { filledRows } from './sketchText.js';
import { renamedInWords, usedInWords, wordsValue } from './sketchWords.js';

export { sizeBody, sizeName };
const LISTS = { '#': 'dims', '@': 'angles', '%': 'counts' };
// Words a statement can hold beside its sizes; held to kernel/sketch_sizes.keywords() by tests/test_sketch_sizes.py
export const SIZE_WORDS = new Set([
  'H', 'O', 'V', 'ahead', 'align', 'angle', 'arc', 'at', 'back', 'bold', 'both', 'bottom', 'by', 'canvas', 'caparc', 'capline', 'centre', 'chamfer',
  'circular', 'circumscribed', 'closed', 'condition', 'count', 'cw', 'degree', 'dia', 'diameter', 'edge', 'every', 'fixed', 'flats', 'flip', 'font',
  'free', 'handle', 'hidden', 'infinite', 'inscribed', 'inside', 'italic', 'knots', 'left', 'linear', 'linegap', 'linespacing', 'middle', 'midpoint',
  'near', 'oneway', 'only', 'opacity', 'ordinate', 'outer', 'outline', 'outside', 'overall', 'path', 'profile', 'quadrant', 'reverse', 'right', 'rotated',
  'round', 'skip', 'spacing', 'symmetric', 'tangent', 'threepoint', 'through', 'top', 'valign', 'was'
]);
const TOKEN = /"(?:[^"\\]|\\.)*"|(^|\s)([-+]?)([#@%])(\d+)(?![\w.])/g;
const BARE = /(?<![\w.])([A-Za-z_]\w*)(?![\w.]|\s*\()/g;
const textsOf = model => [...(model.dims || []), ...(model.angles || []), ...(model.counts || []), ...(model.words || [])];
const readsOf = text => [...String(sizeBody(text)).matchAll(BARE)].map(match => match[1]);

// The sort of value a size holds: 'angle', 'count' or 'length'. A size nothing can read counts as a length, whose fault the editor then names.
function sortOf(text, parameters) {
  if (/^\s*\d+\s*$/.test(text)) return '%';
  if (/^\s*inputs\.\w+\s*$/.test(text)) {
    const type = parameters.find(row => !row.size && row.name === text.trim().slice(7))?.type;
    return type === 'Integer' ? '%' : type === 'Angle' ? '@' : '#';
  }
  if (Number.isFinite(evalDimension(text, parameters))) return '#';
  return Number.isFinite(evalAngle(text, parameters)) ? '@' : Number.isFinite(evalCount(text, parameters)) ? '%' : '#';
}

// A sketch as its module holds it, { entities, dimensions, angles, counts, sizes } (lists of texts), with every size a numbered entry.
export function readSizes(sketch, parameters = []) {
  const out = { ...sketch, dimensions: [...(sketch.dimensions || [])], angles: [...(sketch.angles || [])], counts: [...(sketch.counts || [])] };
  const tokens = new Map(), rows = [...parameters];
  for (const text of sketch.sizes || []) {
    const found = /^\s*([A-Za-z_]\w*)\s*=(?!=)\s*([\s\S]*)$/.exec(text);
    if (!found) continue;
    if (wordsValue(found[2], rows) !== null) { out.words = [...(out.words || []), `${found[1]} := ${found[2].trim()}`]; continue; }      // words, for a text to show
    const [, name, body] = found, sign = sortOf(body, rows), list = sign === '#' ? out.dimensions : sign === '@' ? out.angles : out.counts;
    tokens.set(name, `${sign}${list.length}`);
    list.push(`${name} := ${body.trim()}`);
    rows.unshift({ name, size: true, type: sign === '#' ? 'Length' : sign === '@' ? 'Angle' : 'Integer', default: body.trim() });
  }
  if (tokens.size) out.entities = (sketch.entities || []).map(text => {
    let word = 0;
    return String(text).replace(/"(?:[^"\\]|\\.)*"|[^\s;]+|;/g, token => {      // a `;` parts the statements of a block (SK-114)
      word += 1;
      const found = word > 2 && /^([-+]?)([A-Za-z_]\w*)(\*[-+]?[\d.]+)?$/.exec(token);      // the first two words say what it is and its name
      return found && tokens.has(found[2]) ? `${found[1]}${tokens.get(found[2])}${found[3] || ''}` : token;
    });
  });
  return out;
}

// What is written: the statements with the names, the entries without one numbered as before, and sizes: [{ name, value }], a size after those it reads.
export function writeSizes({ entities, dims = [], angles = [], counts = [], words = [] }, keep = new Set()) {
  const lists = { '#': dims, '@': angles, '%': counts || [] }, place = {}, left = { '#': [], '@': [], '%': [] }, sizes = [];
  const used = new Set(), shown = usedInWords(entities);
  for (const text of entities) for (const match of String(text).matchAll(TOKEN)) if (match[3]) used.add(match[3] + match[4]);
  for (const sign of '#@%') lists[sign].forEach((text, index) => {
    const name = sizeName(text);
    if (name) { place[sign + index] = name; sizes.push({ name, value: sizeBody(text), used: sign !== '%' || used.has(sign + index) || shown.has(name) }); }
    else { place[sign + index] = `${sign}${left[sign].length}`; left[sign].push(text); }
  });
  for (const text of words) sizes.push({ name: sizeName(text), value: sizeBody(text), used: shown.has(sizeName(text)) });
  const written = entities.map(text => String(text).replace(TOKEN, (all, before, minus, sign, index) => (sign && place[sign + index] ? `${before}${minus}${place[sign + index]}` : all)));
  const names = new Set(sizes.map(row => row.name)), done = new Set(), rows = [];
  const needs = row => readsOf(row.value).filter(name => names.has(name) && name !== row.name);
  const add = (row, above = []) => {
    if (done.has(row.name) || above.includes(row.name)) return;
    needs(row).forEach(name => add(sizes.find(other => other.name === name), [...above, row.name]));
    if (!done.has(row.name)) { done.add(row.name); rows.push({ name: row.name, value: row.value }); }
  };
  sizes.filter(row => row.used || keep.has(row.name)).forEach(row => add(row));
  return { entities: written, dims: left['#'], angles: left['@'], counts: counts ? left['%'] : counts, sizes: rows };
}

// The names a file reads of a sketch's sizes elsewhere (plate.sizes.width), and those no statement uses: an edit of the sketch keeps them.
export function sizesToKeep(sketch, name, source = '') {
  const keep = new Set(name ? [...String(source).matchAll(new RegExp(`(?<![\\w.])${name}\\.sizes\\.(\\w+)`, 'g'))].map(match => match[1]) : []);
  const words = new Set((sketch.entities || []).flatMap(text => String(text).split(/[\s*;{}"]+/).map(word => word.replace(/^[-+]/, ''))));
  for (const text of sketch.sizes || []) { const found = /^\s*([A-Za-z_]\w*)\s*=/.exec(text); if (found && !words.has(found[1])) keep.add(found[1]); }
  return keep;
}

// ---- new names
const SAYS = { dx: 'width', dy: 'height', distance: 'length', gap: 'gap', between: 'apart', radius: 'radius', diameter: 'diameter', arclength: 'arc_length', major: 'major_length', minor: 'minor_length' };
const SHAPES = { rectangle: ['width', 'height'], slot: ['slot_width', 'slot_length'], polygon: ['polygon_radius'], chamfer: ['chamfer_size', 'chamfer_size'], offset: ['offset_distance'], pattern: ['step'], circle: ['radius'] };
// What an entry sizes, in one word: a distance across is width, a fillet corner, a pattern's count copies
function wordFor(model, sign, index) {
  const text = sizeBody(textListOf(model, sign)[index]), given = /^\s*(?:inputs\.([A-Za-z_]\w*)\s*$|([A-Za-z_]\w*)\s*=(?!=))/.exec(text);
  if (given) return given[1] || given[2];
  if (sign === '%') return 'copies';
  const token = `${sign}${index}`;
  for (const item of model.items) {
    if (item.t === 'raw') {
      const words = item.text.trim().replace(/;/g, ' ; ').split(/\s+/), at = words.findIndex(word => word.replace(/^[-+]/, '').split('*')[0] === token);
      if (at < 0) continue;
      const before = words.slice(0, at).filter(word => /^[-+]?(?:[#@%]\d|[\d.])/.test(word)).length;
      if (words[0] === 'offset' && words[at].endsWith('*0.5')) return 'slot_width';      // a slot along a shape (SK-014)
      return sign === '@' ? 'turn' : SHAPES[words[0]]?.[Math.min(before, SHAPES[words[0]].length - 1)] || 'size';
    }
    if (String(item.value ?? '').replace(/^[-+]/, '').split('*')[0] !== token) continue;
    return sign === '@' ? 'turn' : item.t === 'fillet' ? 'corner' : SAYS[item.kind] || 'size';
  }
  return sign === '@' ? 'turn' : 'size';
}
const textListOf = (model, sign) => model[LISTS[sign]] || [];
const itemNames = model => new Set(model.items.flatMap(item => [item.name, item.t === 'raw' ? item.text.trim().split(/\s+/)[1] : null]).filter(Boolean));

// The model with a name for every size that has none. `parameters`: a new name is none of theirs, unless the size is that parameter.
export function nameSizes(model, parameters = []) {
  if (textsOf(model).every(text => sizeName(text))) return model;
  const taken = new Set([...textsOf(model).map(sizeName).filter(Boolean), ...itemNames(model), ...SIZE_WORDS]), theirs = new Set(parameters.filter(row => !row.size).map(row => row.name));
  const next = { ...model };
  for (const sign of '#@%') {
    if (!model[LISTS[sign]]) continue;
    next[LISTS[sign]] = model[LISTS[sign]].map((text, index) => {
      if (sizeName(text)) return text;
      const word = wordFor(model, sign, index), own = new RegExp(`^\\s*(?:inputs\\.${word}\\s*$|${word}\\s*=(?!=))`).test(text);
      const free = name => !taken.has(name) && (own && name === word || !theirs.has(name));
      let name = word;      // a word of the language (diameter) is counted from 1, so one circle has diameter1 and not diameter2
      for (let n = SIZE_WORDS.has(word) ? 1 : 2; !free(name); n += 1) name = `${word}${n}`;
      taken.add(name);
      return `${name} := ${String(text).trim()}`;
    });
  }
  return next;
}

// Why a name cannot be given to a size, in words; '' when it can. `own`: the name it has now.
export function sizeNameProblem(model, name, own = '') {
  const clean = String(name ?? '').trim();
  if (!/^[A-Za-z_]\w*$/.test(clean)) return 'A name is one word: letters, digits and _, starting with a letter (width, hole_1).';
  if (clean === own) return '';
  if (SIZE_WORDS.has(clean) || FUNCTIONS.has(clean)) return `The sketch language uses the word ${clean}. Pick another name.`;
  if (itemNames(model).has(clean)) return `${clean} is the name of a shape in this sketch. Pick another name.`;
  return textsOf(model).some(text => sizeName(text) === clean) ? `Another size is called ${clean}. Pick another name.` : '';
}
const FUNCTIONS = new Set(['sqrt', 'sin', 'cos', 'tan', 'min', 'max', 'abs', 'round', 'pi', 'tau', 'e', 'if', 'then', 'else', 'true', 'false', 'not', 'and', 'or', 'inputs', 'parameters', 'steps', 'configuration']);

// Entry `index` of a list ('dims', 'angles', 'counts') under a new name; the sizes that read it follow. { model } or { problem }.
export function renameSize(model, list, index, name) {
  const text = model[list]?.[index], own = sizeName(text), clean = String(name ?? '').trim(), problem = text === undefined ? 'That size is gone.' : sizeNameProblem(model, clean, own);
  if (problem) return { problem };
  if (clean === own) return { model };
  const follow = row => {
    if (!own || !sizeName(row)) return row;
    return `${sizeName(row)} := ${sizeBody(row).replace(BARE, word => (word === own ? clean : word))}`;
  };
  const next = { ...model, ...(own && model.items ? { items: renamedInWords(model.items, own, clean) } : {}) };
  for (const key of [...Object.values(LISTS), 'words']) if (model[key]) next[key] = model[key].map((row, at) => (key === list && at === index ? `${clean} := ${sizeBody(row)}` : follow(row)));
  return { model: next };
}
// What every change of the sketch goes through. A size given another name in place (the panel, the dimension box): the sizes that read it follow, and
// model.renamed notes it for the steps of the model that do (model.keepSizes holds their names). Then, in a sketch with named sizes (`named`: a new
// one, or one opened with them; an older one from its first name on), every size without a name gets one.
export function withSizeNames(before, after, parameters = [], named = false) {
  let next = after;
  for (const list of Object.values(LISTS)) {
    const old = before?.[list] || [], now = next[list] || [];
    if (old.length !== now.length) continue;
    for (let at = 0; at < now.length; at += 1) {
      const was = sizeName(old[at]), name = sizeName(now[at]);
      if (!was || !name || was === name || textsOf(next).some(text => sizeName(text) === was) || textsOf(before).some(text => sizeName(text) === name)) continue;
      const follow = rows => rows?.map(text => (sizeName(text) ? `${sizeName(text)} := ${sizeBody(text).replace(BARE, word => (word === was ? name : word))}` : text));
      const first = Object.keys(next.renamed || {}).find(key => next.renamed[key] === was) || was;
      next = { ...next, items: renamedInWords(next.items, was, name), dims: follow(next.dims), angles: follow(next.angles), ...(next.counts ? { counts: follow(next.counts) } : {}) };
      if (next.keepSizes?.includes(was)) next = { ...next, keepSizes: next.keepSizes.map(word => (word === was ? name : word)), renamed: { ...next.renamed, [first]: name } };
    }
  }
  return named || textsOf(next).some(text => sizeName(text)) ? nameSizes(next, parameters) : next;
}

// Every size of the sketch as a row: { list, index, name, value }.
export const sizeRows = model => [...Object.values(LISTS), 'words'].flatMap(list => (model[list] || []).map((text, index) => ({ list, index, name: sizeName(text), value: sizeBody(text) })));

// A module's bindings with its named sizes as numbered entries, for what draws a sketch outside the editor. A size that reads another holds that one's text.
export function numberedBindings(bindings, parameters = []) {
  if (!bindings?.sizes || !/=/.test(bindings.sizes)) return bindings || {};
  const said = new Map(), sizes = listItems(bindings.sizes).map(text => {
    const found = /^\s*([A-Za-z_]\w*)\s*=(?!=)\s*([\s\S]*)$/.exec(text);
    if (!found) return text;
    const body = found[2].replace(BARE, word => (said.has(word) ? `(${said.get(word)})` : word));
    said.set(found[1], body);
    return `${found[1]} = ${body}`;
  });
  const read = readSizes({ entities: stringsIn(bindings.entities), dimensions: listItems(bindings.dimensions), angles: listItems(bindings.angles), counts: listItems(bindings.counts), sizes }, parameters);
  const rows = filledRows({ dims: read.dimensions, angles: read.angles, counts: read.counts, words: read.words }, parameters, read.entities);      // a size shown in a text
  return { ...bindings, entities: `[${rows.map(text => JSON.stringify(text)).join(', ')}]`, dimensions: `[${read.dimensions.join(', ')}]`, angles: `[${read.angles.join(', ')}]`, counts: `[${read.counts.join(', ')}]` };
}
// The bindings that change one size of a sketch from outside the editor: `entry` is its text in the numbered lists.
export function sizeBinding(bindings, entry, value) {
  const name = sizeName(entry), items = listItems(bindings?.sizes), at = items.findIndex(text => new RegExp(`^\\s*${name}\\s*=(?!=)`).test(text));
  if (!name || at < 0) return null;
  items[at] = `${name} = ${value}`;
  return { sizes: `[${items.join(', ')}]` };
}
