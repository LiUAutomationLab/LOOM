// chat/liveHandoff.js: a new part handed to the live build from a file that holds a model gets a file of its own, once.
import assert from 'node:assert/strict';
import { createPartFile, leaveHandoff, partSource, takeHandoff } from './src/chat/liveHandoff.js';

leaveHandoff({ path: 'User Library/Demo/WallHook.mt', task: 'a wall hook' }, 1000);
assert.equal(takeHandoff('User Library/Demo/Other.mt', 1001), null);                       // another file does not take it
assert.equal(takeHandoff('User Library/Demo/WallHook.mt', 1002).task, 'a wall hook');
assert.equal(takeHandoff('User Library/Demo/WallHook.mt', 1003), null);                    // once
leaveHandoff({ path: 'a.mt', task: 'x' }, 1000);
assert.equal(takeHandoff('a.mt', 1000 + 121_000), null);                                   // left behind: never started later
assert.match(partSource('WallHook'), /^MT WallHook \{/);

const calls = [];
const api = taken => async (route, options) => {
  if (route.startsWith('/api/library/new-model')) return { name: 'NewModel4' };
  const body = JSON.parse(options.body); calls.push(body.source_path);
  if (body.source_path.endsWith(taken)) throw new Error('A file of that name already exists');
  return { entry: { source_path: body.source_path } };
};
assert.equal(await createPartFile(api('none'), 'Demo', 'wall hook'), 'User Library/Demo/WallHook.mt');
assert.equal(await createPartFile(api('none'), 'Demo', 'wall hook plate with one through hole'), 'User Library/Demo/WallHookPlate.mt');
assert.equal(await createPartFile(api('WallHook.mt'), 'Demo', 'wall hook'), 'User Library/Demo/NewModel4.mt');
assert.equal(await createPartFile(api('none'), 'Demo', ''), 'User Library/Demo/NewModel4.mt');
console.log('chat live handoff: ok');

// 2026-12-12: an agent that says "this is a new assembly" while the file holds a part goes on in a new file of that kind, once
const { firstTime, onwardTask } = await import('./src/chat/liveHandoff.js');
const store = new Map(), session = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, value) };
assert.equal(firstTime('run-1', session), true);
assert.equal(firstTime('run-1', session), false);
store.set('mt-live-onward:run-2', '1');
assert.equal(firstTime('run-2', session), false);   // a reload: the window's storage remembers
assert.match(partSource('Trolley', 'assembly'), /^MT Trolley \{[\s\S]*role Assembly;/);
assert.match(partSource('Pin'), /role Part;/);
const made = [];
await createPartFile(async (route, options) => { made.push(JSON.parse(options.body)); return {}; }, 'Demo', 'TrolleyAssembly', 'assembly');
assert.equal(made[0].source_path, 'User Library/Demo/TrolleyAssembly.mt');
assert.match(made[0].source, /^MT TrolleyAssembly \{[\s\S]*role Assembly;/);
assert.match(onwardTask('a trolley', made[0].source_path, 'assembly'), /^a trolley\n\n\(LOOM opened TrolleyAssembly\.mt for this: a new, empty assembly file\./);
console.log('chat live handoff, a new file by kind: ok');

// 2026-12-24: what the person pointed at goes along to the file the build moves to, and to a typed /live
leaveHandoff({ path: 'b.mt', task: 'a cap for this face', pointed: 'These are in a.mt' }, 1000);
assert.equal(takeHandoff('b.mt', 1001).pointed, 'These are in a.mt');
const { openCodeMessage } = await import('./src/chat/openCodeChoice.js');
assert.equal(openCodeMessage('thicker', { note: 'a table' }), 'thicker\n\na table');
console.log('chat live handoff, what was pointed at: ok');

// 2027-01-02: the person wants it in a project of its own: the file and its project are made in one call
const sent = [];
const library = there => async (route, options) => {
  const body = JSON.parse(options.body); sent.push(body);
  if (body.create_project && there) throw new Error('A project called Watch already exists');
  return {};
};
assert.equal(await createPartFile(library(false), 'Watch', 'WatchAssembly', 'assembly', true), 'User Library/Watch/WatchAssembly.mt');
assert.equal(sent[0].create_project, true);
assert.equal(await createPartFile(library(true), 'Watch', 'WatchAssembly', 'assembly', true), 'User Library/Watch/WatchAssembly.mt');   // made meanwhile: it goes in it
assert.equal(sent.at(-1).create_project, undefined);
console.log('chat live handoff, a new project: ok');
