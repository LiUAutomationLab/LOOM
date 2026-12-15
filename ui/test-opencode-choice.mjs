import assert from 'node:assert/strict';
import { agentName, conversationModel, costText, earlierSession, firstRows, foldedGroups, openCodeLabel, openCodeMessage, openCodeRows, pickModel, pickedModel, saveFolded } from './src/chat/openCodeChoice.js';

const kept = new Map(), store = { getItem: key => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, value), removeItem: key => kept.delete(key) };
assert.equal(pickedModel(store), '');
pickModel('opencode/muse', store, null); assert.equal(pickedModel(store), 'opencode/muse');
pickModel('', store, null); assert.equal(pickedModel(store), '');
assert.equal(openCodeLabel('ollama/eriktonon/qwen3.8:latest'), 'qwen3.8');

// a conversation keeps who answered it; one with no turns says nothing
assert.equal(conversationModel([]), null);
assert.equal(conversationModel([{ question: 'a', reply: 'b' }]), '');
assert.equal(conversationModel([{ question: 'a' }, { question: 'b', built: { agent: 'opencode', model: 'opencode/muse' } }]), 'opencode/muse');
assert.equal(conversationModel([{ slash: { command: 'live', live: {}, agent: 'opencode', model: 'm/x' } }, { slash: { command: 'mass' } }]), 'm/x');
assert.equal(earlierSession([{ built: { session: 's1' } }, { agentSession: 's2' }, { question: 'x' }]), 's2');
assert.equal(earlierSession([]), '');

const models = [...'abcde'].map(id => ({ id: `ollama/${id}`, online: false })).concat([...'pqrst'].map(id => ({ id: `opencode/${id}`, online: true })));
assert.deepEqual(openCodeRows([{ id: 'ollama/k:cloud', online: true }, { id: 'opencode/m', online: true }], '').online.map(row => row.id), ['opencode/m', 'ollama/k:cloud']);
const menu = openCodeRows(models, 'opencode/t');
assert.deepEqual([menu.here.length, menu.online.length], [5, 5]);
assert.deepEqual(firstRows(menu.online, 3).map(row => row.id.split('/')[1]).join(''), 'pqrt');   // three, and the one in use
saveFolded(new Set(['opencode']), store); assert.deepEqual([...foldedGroups(store)], ['opencode']);

assert.equal(openCodeMessage('Round this', { pick: { kind: 'edge', owner: 'base', selector: 'base.top.edge' }, symbol: 'base' }),
  'Round this\n\n(They point at the edge of base: base.top.edge.)\n\n(They have base selected.)');
assert.equal(openCodeMessage('Hi'), 'Hi');
assert.deepEqual([agentName('claude-agent/claude-opus-5-5'), agentName('opencode/muse'), agentName('')], ['Claude Agent', 'OpenCode', 'OpenCode']);
assert.equal(openCodeLabel('claude-agent/claude-opus-5-5'), 'claude-opus-5-5');
assert.deepEqual([costText({ cost: 0.0312 }), costText({ cost: 1.5, currency: 'EUR' }), costText({}), costText(null)], ['$0.031', 'EUR 1.50', '', '']);
console.log('opencode choice ok');
