// What an agent builds in files of its own while it makes a product of many parts (harness/product_tools.py): the live card hears of it, the open
// assembly shows it as a strip of parts under the 3D view (PartStrip.jsx). One build runs at a time, so one is held:
// {home, project, parts: [{name, state, size}], drawing: [{name, path, source, label, by}], part: the one of them to follow, or null}, or null when nothing is
// being built. Several agents can draw at once (harness/product_team.py); `by` is then the agent's number.
let live = null;
const listeners = new Set();
export const subscribe = listener => { listeners.add(listener); return () => listeners.delete(listener); };
/** The product being built for this assembly, or null. */
export const liveProductOf = home => (live?.home === home ? live : null);

const same = (a, b) => a === b || JSON.stringify(a) === JSON.stringify(b);
/** The parts being drawn after the server's answer, which leaves out the text of the ones that have not changed. */
export const drawnNow = (before, rows) => rows.map(row => ('source' in row ? row : { ...before.find(old => old.name === row.name), ...row })).filter(row => 'source' in row);
/** The part to follow: the same one until it is finished, then the first of the others. With three at work, going with the newest change would jump between them. */
export const followed = (before, drawing) => drawing.find(row => row.name === before?.name) || drawing[0] || null;
/** Say what has changed: {parts}, {drawing}; null when the build is over. The same news again tells nobody, so the 3D view is not drawn for nothing. */
export function liveProduct(home, news) {
  if (!news) { if (live?.home !== home) return; live = null; }
  else {
    const before = live?.home === home ? live : { home, project: '', parts: [], drawing: [], part: null }, next = { ...before, ...news, finished: Boolean(news.finished) };   // a new build ends the last one's strip (CH-016)
    if (news.drawing) { next.drawing = drawnNow(before.drawing, news.drawing); next.part = followed(before.part, next.drawing); }
    if (live?.home === home && same(before, next)) return;
    live = next;
  }
  listeners.forEach(listener => listener());
}

export const ASSEMBLY = '';
const READY = new Set(['done', 'built']);
// the place of a part in a run from before the parts carried their own `path`
export const partPath = (project, name) => `User Library/${project}/library/${name}.mt`;
// Where the Chat puts the files it makes (CH-025): a model the person works on (a new part, a saved Chat change) at the project's top, where
// the library opens it; the parts of a planned product in library/, under the assembly that holds them (partPath).
export const modelPath = (project, name) => `User Library/${project}/${name}.mt`;
/** The part as it is being drawn now, or null. */
export const drawnOf = (product, name) => product?.drawing?.find(row => row.name === name) || null;
/** Whether a part has something to look at: it is being drawn, or its file is there. */
export const canShow = (product, name) => name === ASSEMBLY || Boolean(drawnOf(product, name)) || product.parts.some(row => row.name === name && READY.has(row.state));
/** What the 3D view shows: the person's own pick while there is something to see of it, else the part the agent is on, else the assembly. */
export const shownOf = (product, picked) => (!product ? ASSEMBLY : picked != null && canShow(product, picked) ? picked : product.part?.name || ASSEMBLY);
/** `Drawing Piston, part 2 of 4`. */
export function partTitle(product, name) {
  if (name === ASSEMBLY) return 'The assembly so far';
  const real = realParts(product.parts), at = real.findIndex(row => row.name === name) + 1, form = product.parts.some(row => row.form && row.name === name);
  return `${drawnOf(product, name) ? 'Drawing ' : ''}${name}${form ? ', the outer shape the parts are cut from' : at && real.length > 1 ? `, part ${at} of ${real.length}` : ''}`;
}
/** The parts of a plan without the outer shape they are cut from, which is no part of the product. */
export const realParts = parts => parts.filter(row => !row.form);
