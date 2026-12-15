import assert from 'node:assert/strict';
import { addressFor, menuChoices, modelLabel, placeOf, saveBlocker, usable } from './src/chatModel.js';

assert.equal(placeOf({ provider: '' }), 'off');
assert.equal(placeOf(null), 'off');
assert.equal(placeOf({ provider: 'ollama', endpoint: 'http://127.0.0.1:11434' }), 'local');
assert.equal(placeOf({ provider: 'ollama', endpoint: 'http://localhost:11434' }), 'local');
assert.equal(placeOf({ provider: 'ollama', endpoint: '' }), 'local');
assert.equal(placeOf({ provider: 'ollama', endpoint: 'http://10.240.195.7:11434' }), 'remote');

const big = { name: 'qwen3.8:27b', tools: true, completion: true, parameters: '27.3B', size_gb: 17.7 };
const ocr = { name: 'glm-ocr', tools: false, completion: true, parameters: '1.1B', size_gb: 2.2 };
const embed = { name: 'qwen3-embedding:8b', tools: true, completion: false, embedding_only: true };
assert.ok(usable(big)); assert.ok(!usable(ocr)); assert.ok(!usable(embed));
assert.equal(modelLabel(big), 'qwen3.8:27b (27.3B, 17.7 GB)');
assert.match(modelLabel(ocr), /no tool calling/);
assert.match(modelLabel(embed), /embeddings only/);

assert.equal(addressFor('local', 'ignored'), 'http://127.0.0.1:11434');
assert.equal(addressFor('remote', '  http://10.0.0.5:11434 '), 'http://10.0.0.5:11434');
assert.equal(addressFor('off', 'x'), '');
const all = [big, ocr];
assert.equal(saveBlocker('off', '', '', []), '');
assert.match(saveBlocker('remote', '', '', []), /address/);
assert.match(saveBlocker('local', 'http://127.0.0.1:11434', '', []), /Load the models/);
assert.match(saveBlocker('local', 'u', '', all), /Choose a model/);
assert.match(saveBlocker('local', 'u', 'glm-ocr', all), /cannot call tools/);
assert.match(saveBlocker('local', 'u', 'gone', all), /not on this machine/);
assert.equal(saveBlocker('local', 'u', 'qwen3.8:27b', all), '');
// the Chat's model menu: usable models only, the one in use ticked, Claude only with a kept key, each row the body to save
const listing = { base_url: 'http://127.0.0.1:11434', models: [big, ocr, embed, { name: 'qwen3.5:4b', tools: true, completion: true, vision: true, parameters: '4B' }] };
const claude = { available: true, models: [{ name: 'claude-sonnet-5-5', label: 'Claude Sonnet 5.5' }] };
const now = { provider: 'ollama', model: 'qwen3.8:27b', endpoint: 'http://127.0.0.1:11434', origin: 'preferences' };
let menu = menuChoices(now, listing, { saved: { include_source: false }, claude });
assert.deepEqual(menu.ollama.map(row => row.label), ['qwen3.8:27b', 'qwen3.5:4b']);
assert.deepEqual(menu.ollama.map(row => row.current), [true, false]);
assert.equal(menu.ollama[1].detail, '4B · sees pictures');
assert.deepEqual(menu.ollama[1].body, { provider: 'ollama', model: 'qwen3.5:4b', base_url: 'http://127.0.0.1:11434', include_source: false });
assert.deepEqual(menu.claude, []);                                   // no key kept: Claude is set up in Preferences
menu = menuChoices({ provider: 'anthropic', model: 'claude-sonnet-5-5' }, listing, { saved: { has_api_key: true }, claude });
assert.deepEqual(menu.claude.map(row => [row.label, row.current, row.body.provider]), [['Claude Sonnet 5.5', true, 'anthropic']]);
assert.ok(!menu.ollama.some(row => row.current));
assert.equal(menuChoices({ ...now, origin: 'environment' }, listing, {}).fixed, true);   // MT_CHAT_ variables win: switching would not take
assert.deepEqual(menuChoices(now, null, null), { ollama: [], cloud: [], claude: [], server: [], fixed: false });
// another model server: one row in the menu, and an address outside the network is named before it is used
{
  const { outsideHost, placeText, serverBlocker } = await import('./src/chatModel.js');
  const kept = { compatible_url: 'https://api.example.com/v1', compatible_model: 'big', compatible_outside: 'api.example.com', compatible_vision: true };
  const status = { provider: 'compatible', model: 'big', outside: 'api.example.com', endpoint: 'https://api.example.com' };
  const [row] = menuChoices(status, listing, { saved: kept }).server;
  assert.deepEqual([row.label, row.detail, row.current], ['big', 'api.example.com · sees pictures', true]);
  assert.equal(placeOf(status), 'server');
  assert.equal(placeText(status), 'api.example.com, outside your network');
  for (const near of ['http://127.0.0.1:1234/v1', 'localhost:8000', '10.0.0.5', 'http://172.20.0.1/v1', 'gpu-box:8000', 'http://[::1]:80', 'gpu.local']) assert.equal(outsideHost(near), '', near);
  assert.equal(outsideHost('https://api.example.com/v1'), 'api.example.com');
  assert.equal(outsideHost('172.40.0.1'), '172.40.0.1');
  assert.match(serverBlocker({ address: 'https://api.example.com', model: 'm', outside: 'api.example.com', agreed: false }), /^api.example.com is outside your network/);
  assert.equal(serverBlocker({ address: 'x', model: 'm', outside: '', agreed: false }), '');
  assert.match(serverBlocker({ address: 'x', model: '', outside: '' }), /model/);
  assert.equal(serverBlocker({ address: 'x', model: '', outside: '' }, true), '');
}
// Ollama cloud models (name:cloud, name-cloud) get their own group, so they are easy to find
menu = menuChoices(now, { ...listing, models: [...listing.models, { name: 'nemotron-3-super:cloud', tools: true, completion: true, parameters: '120B' }, { name: 'gpt-oss:120b-cloud', tools: true, completion: true }] }, {});
assert.deepEqual(menu.cloud.map(row => row.label), ['nemotron-3-super:cloud', 'gpt-oss:120b-cloud']);
assert.ok(!menu.ollama.some(row => row.label.endsWith('cloud')));
console.log('chat model helpers ok');
const textless = { name: 'flash', tools: true, completion: false };
assert.ok(!usable(textless));
assert.match(modelLabel(textless), /not a text model/);
console.log('capability rules ok');

// Claude (the Anthropic add-on)
{
  const { placeText } = await import('./src/chatModel.js');
  const claude = { available: true, models: [{ name: 'claude-sonnet-5-5', label: 'Sonnet' }] };
  assert.equal(placeOf({ provider: 'anthropic', endpoint: 'https://api.anthropic.com' }), 'claude');
  assert.equal(placeText({ provider: 'anthropic' }), 'Anthropic (Claude)');
  assert.match(saveBlocker('claude', '', 'claude-sonnet-5-5', [], { ...claude, available: false }), /add-on/);
  assert.match(saveBlocker('claude', '', '', [], claude), /Claude model/);
  assert.match(saveBlocker('claude', '', 'claude-sonnet-5-5', [], claude), /API key/);
  assert.equal(saveBlocker('claude', '', 'claude-sonnet-5-5', [], { ...claude, key: 'sk-ant-x' }), '');
  assert.equal(saveBlocker('claude', '', 'claude-sonnet-5-5', [], { ...claude, hasKey: true }), '');
  console.log('claude choice ok');
}
