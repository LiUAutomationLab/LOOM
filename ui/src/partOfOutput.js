// Which part (a class in the same User Library project) a body of an assembly comes from, read from the model's own text.
// The 3D view labels a body by its output, with the item number for a list ("desk 0", "Fastener_D52_L52 3"). From that
// output, follow what each name is made from — `output ... source steps.m.port`, `x.port = ...`, `let T x = ...` and
// `append ... to x` — back to the nearest instance of a class of this project.
// A list built item by item (`let List<Solid> white = [];` then `append whiteRook0.solid to white;` ...) is followed to the
// numbered item first: following the whole list took its first part for every body (ChessSet opened the rook for every piece).
const NAME = /(?<![.\w])([A-Za-z_]\w*)/g;

// The surest answer, when the build gives it: the body's call chain (provenance.mt_call_chain, innermost first) names every file its
// geometry passed through; the outermost file of this project other than the open model is the part. Exact for lists filled in loops,
// where the text alone cannot say which item a body is.
export function partFromChain(chain, libraryPath) {
  const project = String(libraryPath || '').split('/');
  if (project[0] !== 'User Library' || !Array.isArray(chain)) return '';
  const inProject = new RegExp(`^User Library/${project[1].replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}/.+\\.mt$`);
  const parts = chain.map(row => row?.source_path || '').filter(path => inProject.test(path) && path !== libraryPath);
  return parts.length ? parts[parts.length - 1] : '';
}
const FIRST = /([A-Za-z_]\w*)/;

export function partOfOutput(source, label, libraryPath) {
  const project = String(libraryPath || '').split('/'), own = project[0] === 'User Library' ? project[1] : '';
  const start = String(label || '').replace(/(\s+\d+)+$/, '').trim();
  const numbered = /^\s*\S+\s+(\d+)\s*$/.exec(String(label || ''));   // "white 5": item 5, counted from 0, of the list output white
  if (!source || !start || !own) return '';
  const classes = new Map(), outputs = new Map(), from = new Map(), items = new Map();   // items: what a list holds, in the order written
  const link = (target, text) => { for (const [, name] of String(text).matchAll(NAME)) if (name !== target) from.set(target, [...(from.get(target) || []), name]); };
  for (const raw of source.replace(/\/\/[^\n]*/g, '').split(';')) {
    const statement = raw.replace(/^[\s\S]*[{}]/, '').trim();
    let m;
    if ((m = /^module\s+([\w.]+)\s+(\w+)$/.exec(statement))) classes.set(m[2], m[1]);
    else if ((m = /^output\s[\s\S]*?\b(\w+)\s+source\s+(?:steps|algorithm)\.(\w+)/.exec(statement))) outputs.set(m[1], m[2]);
    else if ((m = /^let\s[\s\S]*?\b(\w+)\s*=(?!=)([\s\S]*)$/.exec(statement))) {
      link(m[1], m[2]);
      const written = /^\s*\[([\s\S]*)\]\s*$/.exec(m[2]);
      items.set(m[1], written && written[1].trim() ? written[1].split(',').map(item => (FIRST.exec(item) || [])[1]).filter(Boolean) : []);
    }
    else if ((m = /^append\s([\s\S]*)\sto\s+(\w+)$/.exec(statement))) {
      link(m[2], m[1]);
      const item = (FIRST.exec(m[1]) || [])[1];
      if (item && items.has(m[2])) items.get(m[2]).push(item);
    }
    else if ((m = /^(\w+)(?:\.\w+)*\s*=(?!=)([\s\S]*)$/.exec(statement))) link(m[1], m[2]);
  }
  const walk = first => {
    const seen = new Set(), queue = [first];
    while (queue.length) {
      const name = queue.shift();
      if (seen.has(name)) continue;
      seen.add(name);
      const parts = (classes.get(name) || '').split('.');
      if (parts.length > 1 && parts[0] === own) return `User Library/${parts[0]}/${parts.slice(1).join('/')}.mt`;
      queue.push(...(from.get(name) || []));
    }
    return '';
  };
  const list = outputs.get(start) || start;
  // the written order is the list's order only when nothing is appended to it inside a loop (a loop's one line makes many items)
  const looped = new RegExp(`for\\s+each[^{]*\\{[^}]*\\bappend\\b[^;]*\\bto\\s+${list}\\b`).test(source);
  const item = numbered && !looped ? (items.get(list) || [])[Number(numbered[1])] : null;
  return (item && walk(item)) || walk(list);
}

// The part a module of the open file is made from, following the body itself and not what shaped it: a cut reads its target, a material,
// fillet or mate its solid. So a knight with eyes cut into it is still the knight, and a plate made here that a part was cut out of is no part
// (bug report 20261213-b7e1ffe6: a cut body has a call chain that starts at the cut, and the search of the whole text found the felt pad first).
const BODY_INPUTS = ['target', 'solid', 'solids', 'body', 'bodies', 'base', 'source'];
export function partOfModule(source, name, libraryPath) {
  const project = String(libraryPath || '').split('/'), own = project[0] === 'User Library' ? project[1] : '';
  if (!source || !name || !own) return '';
  const classes = new Map(), inputs = new Map();
  for (const raw of source.replace(/\/\/[^\n]*/g, '').split(';')) {
    const statement = raw.replace(/^[\s\S]*[{}]/, '').trim();
    let m;
    if ((m = /^module\s+([\w.]+)(?:<[^>]*>)?\s+(\w+)$/.exec(statement))) classes.set(m[2], m[1]);
    else if ((m = /^(\w+)\.(\w+)\s*=(?!=)([\s\S]*)$/.exec(statement))) inputs.set(m[1], { ...(inputs.get(m[1]) || {}), [m[2]]: m[3] });
  }
  const seen = new Set();
  const walk = at => {
    if (seen.has(at) || !classes.has(at)) return '';
    seen.add(at);
    const [folder, ...rest] = classes.get(at).replace(/\.Variant_(?:[0-9a-f]{2})+$/, '').split('.');
    if (folder === own && rest.length) return `User Library/${folder}/${rest.join('/')}.mt`;
    const read = inputs.get(at) || {}, port = BODY_INPUTS.find(key => read[key] !== undefined);
    for (const [, next] of String(port ? read[port] : '').matchAll(NAME)) { const found = walk(next); if (found) return found; }
    return '';
  };
  return walk(name);
}

/** The part file a body in the 3D view comes from: its call chain first (exact, also for lists filled in loops); when no part file is in it
 *  because the body was cut or joined in this file, the module that made it, followed back; the text alone only without a chain. */
export function partOfBody({ chain, source, label, libraryPath }) {
  const exact = partFromChain(chain, libraryPath);
  if (exact) return exact;
  const maker = (Array.isArray(chain) ? chain : []).map(row => String(row?.instance_path || '').split('.').filter(part => !/^each_\w+\[\d+\]$/.test(part))[1]).find(Boolean);
  return maker ? partOfModule(source, maker, libraryPath) : partOfOutput(source, label, libraryPath);
}

/** What a question from the 3D view's right-click menu is about, in words: the clicked bodies, each with the part or sub-assembly file it comes from
    (what Open in new tab opens). `bodies`: [{ label, file }]; a file named like its body is not said twice. */
export function askedAbout(bodies) {
  const stem = file => String(file || '').split('/').pop().replace(/\.mt$/, '');
  const files = [...new Set(bodies.map(body => stem(body.file)).filter(Boolean))], labels = bodies.map(body => body.label);
  const from = files.filter(name => !labels.includes(name));
  return `${labels.length > 1 ? `${labels.length} selected bodies (${labels.join(', ')})` : labels[0] || 'this body'}${from.length ? `, from ${from.join(', ')}` : ''}`;
}
