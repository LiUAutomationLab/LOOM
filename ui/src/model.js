import { meshDetailHeader } from './meshDetail.js';
import { sheetFlatHeader } from './sheetFlat.js';
import { hydrateWorkspace, createDelta, deltaHeader, heldReplies, forgetDelta, DeltaMiss } from './workspaceTransport.js';
import { getValues } from './settings.js';
import { withAddedFile } from './libraryAdd.js';
import { fetchRetrying } from './networkRetry.js';

export const GEOMETRY_TYPES = [
  'GeometricAssembly', 'GeometricRegion', 'CrossSection', 'Profile',
  'Surface', 'Curve', 'Line', 'Circle', 'Arc', 'Spline',
  'Plane', 'Axis', 'Point', 'Direction',
];
export const RELATION_TYPES = [
  'DefinedBy', 'BoundedBy', 'OrderedMember', 'SupportedBy',
  'StartPoint', 'EndPoint', 'CenterPoint', 'LiesOn', 'References',
];
export const BINDING_ROLES = [
  'Start', 'End', 'Center', 'Direction', 'Boundary', 'Support',
  'MeasuredObject', 'First', 'Second',
];
export const MEASUREMENT_KINDS = [
  'Distance', 'ProjectedDistance', 'Radius', 'Diameter',
  'Angle', 'Count', 'Ratio', 'Scalar',
];
export const PHYSICAL_RELATIONS = ['AttachedTo', 'ContainedIn', 'AdjacentTo', 'AlignedWith'];
export const PARAMETER_TYPES = ['Length', 'Angle', 'Ratio', 'Integer', 'Boolean', 'Real'];

export const slug = (value) => String(value || 'item')
  .toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'item';

export function uniqueId(base, collections) {
  const used = new Set(collections.flat().map((item) => item.id));
  let candidate = slug(base);
  let index = 2;
  while (used.has(candidate)) candidate = `${slug(base)}_${index++}`;
  return candidate;
}

// Read a JSON body while reporting how much has arrived. X-MT-Length is the size after decompression, which is what the stream counts.
async function readJson(response, onReceive) {
  if (!onReceive || !response.body?.getReader) return response.json();
  const total = Number(response.headers.get('X-MT-Length')) || 0, reader = response.body.getReader(), chunks = [];
  let received = 0, reported = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value); received += value.length;
    const now = performance.now();
    if (now - reported > 120) { reported = now; onReceive(received, total); }
  }
  onReceive(received, total);
  const bytes = new Uint8Array(received);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
  return JSON.parse(new TextDecoder().decode(bytes));
}

const inFlight = new Map();
/** A GET that several parts of the page ask for at the same moment is sent once and answered to all of them, then forgotten (a later ask goes to the
 *  server again). The page and the library tree both want the library list as it opens: two requests for the same four seconds of work. Callers get the
 *  same object, so they read it and do not change it. */
// The last answer of a slow, big call is kept in the browser (IndexedDB), so a reload can show it at once and replace it when the new answer arrives.
const SNAPSHOTS = 'mt-studio-snapshots';
const openSnapshots = () => new Promise((resolve, reject) => { const request = indexedDB.open(SNAPSHOTS, 1); request.onupgradeneeded = () => request.result.createObjectStore('kv'); request.onsuccess = () => resolve(request.result); request.onerror = () => reject(request.error); });
export async function readSnapshot(key) {
  try { const db = await openSnapshots(); return await new Promise(resolve => { const query = db.transaction('kv').objectStore('kv').get(key); query.onsuccess = () => resolve(query.result || null); query.onerror = () => resolve(null); }); } catch { return null; }
}
export async function saveSnapshot(key, value) {
  try { const db = await openSnapshots(); db.transaction('kv', 'readwrite').objectStore('kv').put(value, key); } catch { /* not kept */ }
}
// The library list. `onStale(list)` is called first with the list the browser kept from the last visit, when that is there before the server has answered; the promise
// is the fresh list, which is also kept for next time.
// `added` (File > New MT file: { entry, folders, project }, see libraryAdd.js): the new file is put into the list this window last read, and
// nothing is asked of the server; with no list read yet, the server is asked as usual.
let lastLibrary = null;
const recentAdds = [];   // { at, added }: put again into a list that was asked for before they were made and answers after
export function apiLibrary(onStale, { after = false, added = null } = {}) {
  if (added) {
    const merged = withAddedFile(lastLibrary, added);
    recentAdds.push({ at: performance.now(), added });
    if (recentAdds.length > 20) recentAdds.shift();
    if (merged) { lastLibrary = merged; saveSnapshot('library', merged); return Promise.resolve(merged); }
  }
  let answered = false;
  const asked = performance.now();
  // `after`: the list must be read after a change just made, so a request already on its way (sent before the change) will not do
  const fresh = apiShared('/api/library', { after }).then(value => {
    answered = true;
    for (const row of recentAdds) if (row.at > asked) value = withAddedFile(value, row.added) || value;
    lastLibrary = value; saveSnapshot('library', value); return value;
  });
  if (onStale) readSnapshot('library').then(kept => { if (kept && !answered) onStale(kept); });
  return fresh;
}

export function apiShared(path, { after = false } = {}) {
  const now = performance.now(), running = inFlight.get(path);
  // after a change, share only a request sent in the same moment (the other listeners of the same event), not an older one
  if (!running || (after && now - running.at > 50)) {
    const entry = { at: now, promise: null };
    entry.promise = api(path).finally(() => { if (inFlight.get(path) === entry) inFlight.delete(path); });
    inFlight.set(path, entry);
    return entry.promise;
  }
  return running.promise;
}

// The replies that carry a whole model leave out the solids this browser already holds (see workspaceTransport.js). Only for calls that evaluate
// and change nothing, so asking again for the whole reply after a miss is harmless: every one of these builds an edited text and saves
// nothing (/save does). The Code view's expression, module, connect, add-node and collection edits each answer with the whole model too.
// Not /command: some commands write files (module.extract), and none answers with a model.
const delta = createDelta();
const WITH_DELTA = /^\/api\/library\/(workspace\?|configuration$|input$|edit$|evaluate$|expression$|module$|connect$|graph\/add$|collection$)/;

// One such call at a time: the next is sent once the one before it is read (or DELTA_WAIT_MS has passed), so it can name that reply. A changed
// parameter sends /edit and, 150 ms later, /evaluate of the same build; sent together, both named the reply before, and the solids that moved
// came twice (13 MB in each for a bicycle). Waiting, /evaluate takes them from the /edit reply. The server builds both from one build anyway.
const DELTA_WAIT_MS = 5000;
let deltaTurn = Promise.resolve();

export async function api(path, options = {}, whole = false) {
  if (whole || !WITH_DELTA.test(path)) return send(path, options, false);
  const before = deltaTurn;
  let release, timer;
  deltaTurn = new Promise(resolve => { release = resolve; });
  try {
    await Promise.race([before, new Promise(resolve => { timer = setTimeout(resolve, DELTA_WAIT_MS); })]);
    clearTimeout(timer);
    return await send(path, options, true, release);
  } finally { clearTimeout(timer); release(); }
}

async function send(path, options, useDelta, release) {
  const { onReceive, ...request } = options;
  const held = useDelta ? heldReplies(delta) : null;     // taken with the header: the replies it names
  const response = await fetchRetrying(path, {   // reads wait for a server that is still starting (HP-06)
    ...request,
    headers: { 'Content-Type': 'application/json', 'X-MT-Transport':'shared-workspace-v1', 'X-Mesh-Quality': getValues()['graphics.quality'],
      ...(getValues()['general.name'] ? { 'X-MT-Person': encodeURIComponent(getValues()['general.name']) } : {}),   // who saves (studio_person.py)
      ...meshDetailHeader(path, request.body), ...sheetFlatHeader(path, request.body), ...(useDelta ? { 'X-MT-Delta': deltaHeader(delta) } : {}), ...(request.headers || {}) },
  });
  let value;
  try { value = hydrateWorkspace(await readJson(response, onReceive), useDelta ? delta : null, held); }
  catch (failure) {
    if (!(failure instanceof DeltaMiss)) throw failure;
    forgetDelta(delta);
    release?.();          // the whole reply names nothing; the next call need not wait for it
    return send(path, options, false);
  }
  if (!response.ok) {
    const message = value.problems?.join('\n') || value.error || `Request failed (${response.status})`;
    const error = new Error(message);
    error.problems = value.problems;
    throw error;
  }
  return value;
}
