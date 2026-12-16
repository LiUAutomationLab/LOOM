import assert from 'node:assert/strict';
import test from 'node:test';

const store = new Map();
globalThis.localStorage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)), removeItem: key => store.delete(key) };
const { hydrateWorkspace, createDelta, deltaHeader, heldReplies, DeltaMiss, dropLargeReplies } = await import('./src/workspaceTransport.js');
const { api } = await import('./src/model.js');

const envelope = (gen, meshes, fps, extra = {}) => ({ mt_transport: 'shared-workspace-v1', value: { geometry: { wireframe: { meshes, ports: extra.ports } } }, refs: [], delta: { gen, lists: [{ path: ['geometry', 'wireframe', 'meshes'], fps }, ...(extra.lists || [])] } });

test('records left out are taken from the reply the request named', () => {
  const delta = createDelta();
  const first = hydrateWorkspace(envelope(1, [{ id: 'a' }, { id: 'b' }], ['fa', 'fb']), delta, 0);
  assert.equal(delta.last, 1);
  const second = hydrateWorkspace(envelope(2, [null, { id: 'c' }], ['fa', 'fc']), delta, 1);
  assert.equal(second.geometry.wireframe.meshes[0], first.geometry.wireframe.meshes[0], 'the very same object, not a copy');
  assert.deepEqual(second.geometry.wireframe.meshes, [{ id: 'a' }, { id: 'c' }]);
  assert.equal(deltaHeader(delta), `${delta.id}.2.1`, 'the last reply read, then the others it keeps');
});

test('a record that is not held is a DeltaMiss', () => {
  const delta = createDelta();
  hydrateWorkspace(envelope(1, [{ id: 'a' }], ['fa']), delta, 0);
  assert.throws(() => hydrateWorkspace(envelope(2, [null], ['fz']), delta, 1), DeltaMiss);
  assert.throws(() => hydrateWorkspace(envelope(3, [null], ['fa']), delta, 99), DeltaMiss, 'a reply number this browser never kept');
});

test('objects keyed by name are restored too', () => {
  const delta = createDelta();
  const reply = (gen, make, fps) => ({ mt_transport: 'shared-workspace-v1', value: { make }, refs: [], delta: { gen, lists: [{ path: ['make'], fps }] } });
  const first = hydrateWorkspace(reply(1, { wheel: { r: 1 }, tiny: 5 }, { wheel: 'fw', tiny: null }), delta, 0);
  const second = hydrateWorkspace(reply(2, { wheel: null, tiny: 6 }, { wheel: 'fw', tiny: null }), delta, 1);
  assert.equal(second.make.wheel, first.make.wheel);
  assert.equal(second.make.tiny, 6);
});

test('a reply without a delta section, or a caller without memory, is read as before', () => {
  const plain = { mt_transport: 'shared-workspace-v1', value: { a: [1] }, refs: [] };
  assert.deepEqual(hydrateWorkspace(plain), { a: [1] });
  assert.deepEqual(hydrateWorkspace(envelope(1, [null], ['fa']), null).geometry.wireframe.meshes, [null]);
});

test('api: asks with the header on a model call, and asks again for the whole reply after a miss', async () => {
  const sent = [];
  let answer = 0;
  globalThis.fetch = async (path, options) => {
    sent.push(options.headers['X-MT-Delta']);
    answer += 1;
    const body = answer === 1 ? envelope(1, [{ id: 'a' }], ['fa']) : answer === 2 ? envelope(2, [null], ['gone']) : { mt_transport: 'shared-workspace-v1', value: { whole: true }, refs: [] };
    return { ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => body, body: null };
  };
  await api('/api/library/workspace?path=x');
  assert.match(sent[0], /^[A-Za-z0-9-]+\.0$/);
  const value = await api('/api/library/configuration', { method: 'POST', body: '{}' });
  assert.deepEqual(value, { whole: true });
  assert.match(sent[1], /\.1$/, 'the second call named the reply it holds');
  assert.equal(sent[2], undefined, 'the retry is a plain call');
  await api('/api/library/command', { method: 'POST', body: '{}' });
  assert.equal(sent.at(-1), undefined, 'other calls never ask for a delta');
});

const solid = (id, provenance = {}) => ({ id, vertices: [1, 2, 3], provenance: { output_port: 'body', ...provenance } });

test('a record is taken from any reply the request named', () => {
  const delta = createDelta();
  const first = hydrateWorkspace(envelope(1, [{ id: 'a' }], ['fa']), delta, heldReplies(delta));
  hydrateWorkspace(envelope(2, [{ id: 'b' }], ['fb']), delta, heldReplies(delta));
  const third = hydrateWorkspace(envelope(3, [null, null], ['fa', 'fb']), delta, heldReplies(delta));
  assert.equal(third.geometry.wireframe.meshes[0], first.geometry.wireframe.meshes[0], 'from the reply before last');
  assert.throws(() => hydrateWorkspace(envelope(4, [null], ['fa']), delta, 2), DeltaMiss, 'a number names that reply only (2 holds fb)');
});

test('the replies named when a request was sent resolve it, even if one is let go meanwhile', () => {
  const delta = createDelta();
  hydrateWorkspace(envelope(1, [{ id: 'a' }], ['fa']), delta, heldReplies(delta));
  const held = heldReplies(delta);           // the request goes out naming reply 1
  for (let gen = 2; gen <= 6; gen++) hydrateWorkspace(envelope(gen, [{ id: 'x' + gen }], ['fx' + gen]), delta, heldReplies(delta));
  assert.equal(delta.replies.has(1), false, 'reply 1 was let go');
  assert.deepEqual(hydrateWorkspace(envelope(7, [null], ['fa']), delta, held).geometry.wireframe.meshes, [{ id: 'a' }]);
});

test('parameter origins sent beside a record go into a copy; the record kept stays as named', () => {
  const delta = createDelta();
  const edit = hydrateWorkspace(envelope(1, [solid('a'), solid('b')], ['fa', 'fb']), delta, heldReplies(delta));
  const origins = { configuration_dependencies: ['wheelbase'], parameter_origin: { parameter: 'stations', row: 1 } };
  const lists = [{ path: ['geometry', 'wireframe', 'meshes'], fps: ['fa', 'fb', 'fc'], extra: { 0: origins, 2: { configuration_dependencies: [] } } }];
  const evaluateReply = { mt_transport: 'shared-workspace-v1', value: { geometry: { wireframe: { meshes: [null, null, solid('c')] } } }, refs: [], delta: { gen: 2, lists } };
  const evaluated = hydrateWorkspace(evaluateReply, delta, heldReplies(delta)).geometry.wireframe.meshes;
  assert.deepEqual(evaluated, [solid('a', origins), solid('b'), solid('c', { configuration_dependencies: [] })]);
  assert.equal(evaluated[1], edit.geometry.wireframe.meshes[1], 'a record without origins is the held one itself');
  assert.equal(evaluated[0].vertices, edit.geometry.wireframe.meshes[0].vertices, 'the copy shares its lists');
  assert.deepEqual(edit.geometry.wireframe.meshes[0], solid('a'), 'the /edit reply is not changed');
  const again = hydrateWorkspace(envelope(3, [null, null], ['fa', 'fc']), delta, heldReplies(delta)).geometry.wireframe.meshes;
  assert.deepEqual(again, [solid('a'), solid('c')], 'a later reply gets them as named, without the origins');
});

test('a record in two lists with origins stays one record', () => {
  const delta = createDelta();
  hydrateWorkspace(envelope(1, [solid('a')], ['fa']), delta, heldReplies(delta));
  const origins = { parameter_origin: { parameter: 'p', row: 0 } };
  const reply = { mt_transport: 'shared-workspace-v1', value: { wireframe: { meshes: [null] }, geometry: { wireframe: { meshes: [null] } } }, refs: [],
    delta: { gen: 2, lists: [{ path: ['geometry', 'wireframe', 'meshes'], fps: ['fa'], extra: { 0: origins } }, { path: ['wireframe', 'meshes'], fps: ['fa'], extra: { 0: origins } }] } };
  const value = hydrateWorkspace(reply, delta, heldReplies(delta));
  assert.equal(value.wireframe.meshes[0], value.geometry.wireframe.meshes[0]);
  assert.deepEqual(value.wireframe.meshes[0], solid('a', origins));
});

test('api: a model call waits for the one on its way, so it names that reply', async () => {
  const sent = [];
  let finishEdit;
  globalThis.fetch = async (path, options) => {
    sent.push([path, options.headers['X-MT-Delta']]);
    const body = path.endsWith('/edit') ? envelope(101, [{ id: 'a' }], ['fa']) : envelope(102, [null], ['fa']);
    if (path.endsWith('/edit')) await new Promise(resolve => { finishEdit = resolve; });
    return { ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => body, body: null };
  };
  const edit = api('/api/library/edit', { method: 'POST', body: '{}' });
  const evaluate = api('/api/library/evaluate', { method: 'POST', body: '{}' });
  await new Promise(resolve => setTimeout(resolve, 20));
  assert.deepEqual(sent.map(([path]) => path), ['/api/library/edit'], '/evaluate is not sent while /edit is on its way');
  finishEdit();
  const [edited, evaluated] = await Promise.all([edit, evaluate]);
  assert.match(sent[1][1], /\.101(\.|$)/, '/evaluate names the /edit reply');
  assert.equal(evaluated.geometry.wireframe.meshes[0], edited.geometry.wireframe.meshes[0]);
  await api('/api/library/command', { method: 'POST', body: '{}' });   // other calls never wait
});

test('api: a failed call does not hold up the next one', async () => {
  let calls = 0;
  globalThis.fetch = async () => { calls += 1; if (calls === 1) throw new Error('offline'); return { ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => ({ fine: true }), body: null }; };
  await assert.rejects(api('/api/library/edit', { method: 'POST', body: '{}' }), /offline/);
  assert.deepEqual(await api('/api/library/evaluate', { method: 'POST', body: '{}' }), { fine: true });
});

test('a list named as the ones that differ from a held reply, a record sent once per reply, arrays taken from a held record', () => {
  const delta = createDelta();
  const wheel = { id: 'w', vertices: [1, 2], triangles: [0, 1, 2] };
  const first = hydrateWorkspace(envelope(1, [{ id: 'a' }, wheel], ['fa', 'fw']), delta, heldReplies(delta));
  // the wheel moved: new vertices, its triangles left out (held by fw); the same moved wheel again in a port, left out there
  const reply = { mt_transport: 'shared-workspace-v1', refs: [],
    value: { geometry: { wireframe: { meshes: [null, { id: 'w', vertices: [5, 6], triangles: null }] } }, port: { parts: [null] } },
    delta: { gen: 2, lists: [{ path: ['geometry', 'wireframe', 'meshes'], base: 1, changed: { 1: 'fw2' }, arrays: { 1: { triangles: 'fw' } } },
      { path: ['port', 'parts'], fps: ['fw2'] }] } };
  const second = hydrateWorkspace(reply, delta, heldReplies(delta));
  assert.equal(second.geometry.wireframe.meshes[0], first.geometry.wireframe.meshes[0]);
  assert.deepEqual(second.geometry.wireframe.meshes[1], { id: 'w', vertices: [5, 6], triangles: [0, 1, 2] });
  assert.equal(second.geometry.wireframe.meshes[1].triangles, wheel.triangles, 'the held list itself');
  assert.equal(second.port.parts[0], second.geometry.wireframe.meshes[1], 'sent once, taken where it comes again');
  // the next reply names its list against reply 2 (which was itself named against 1)
  const third = hydrateWorkspace({ mt_transport: 'shared-workspace-v1', refs: [], value: { geometry: { wireframe: { meshes: [null, null] } } },
    delta: { gen: 3, lists: [{ path: ['geometry', 'wireframe', 'meshes'], base: 2, changed: {} }] } }, delta, heldReplies(delta));
  assert.equal(third.geometry.wireframe.meshes[1], second.geometry.wireframe.meshes[1]);
  assert.throws(() => hydrateWorkspace({ mt_transport: 'shared-workspace-v1', refs: [], value: { geometry: { wireframe: { meshes: [null] } } },
    delta: { gen: 4, lists: [{ path: ['geometry', 'wireframe', 'meshes'], base: 99, changed: {} }] } }, delta, heldReplies(delta)), DeltaMiss, 'a base it never held');
});

test('api: the Code view edits that answer with the whole model name what the browser holds; /command does not', async () => {
  const sent = [];
  globalThis.fetch = async (path, options) => { sent.push([path, options.headers['X-MT-Delta']]); return { ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => ({ fine: true }), body: null }; };
  for (const route of ['expression', 'module', 'connect', 'graph/add', 'collection', 'configuration', 'input', 'edit', 'evaluate', 'command', 'save'])
    await api('/api/library/' + route, { method: 'POST', body: '{}' });
  assert.deepEqual(sent.filter(([, header]) => header).map(([path]) => path.split('/library/')[1]),
    ['expression', 'module', 'connect', 'graph/add', 'collection', 'configuration', 'input', 'edit', 'evaluate']);
});

test('a very large model is kept once, not four times (a gas turbine froze the page at its third change)', () => {
  const rows = count => Array.from({ length: count }, () => [0, 0, 0]), replies = made => ({ id: 'x', last: made.length, replies: new Map(made.map((reply, i) => [i + 1, new Map(Object.entries(reply))])) });
  const large = replies([1, 2, 3].map(i => ({ ['f' + i]: { vertices: rows(60), triangles: rows(60) } })));
  dropLargeReplies(large, 100);
  assert.deepEqual([...large.replies.keys()], [3], 'the last one stays, however large');
  assert.equal(deltaHeader(large), 'x.3', 'the server is not told of the ones let go');
  const small = replies([1, 2, 3, 4].map(i => ({ ['f' + i]: { vertices: rows(20) } })));
  dropLargeReplies(small, 100);
  assert.equal(small.replies.size, 4, 'small ones are kept as before');
  const shared = rows(80), same = replies([1, 2, 3, 4].map(i => ({ ['f' + i]: { vertices: shared } })));
  dropLargeReplies(same, 100);
  assert.equal(same.replies.size, 4, 'a list that several share counts once');
  const mixed = replies([{ f1: { vertices: rows(80) } }, { f2: { vertices: rows(30) } }, { f3: { vertices: rows(30) } }]);
  dropLargeReplies(mixed, 100);
  assert.deepEqual([...mixed.replies.keys()], [2, 3], 'the oldest goes first');
});
