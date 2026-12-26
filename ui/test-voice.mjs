import assert from 'node:assert/strict';
import { test } from 'node:test';
import { enginePlan, greeting, speak, spokenText, stopSpeaking } from './src/help/voice.js';
import { BY_ID, SETTINGS, clean, defaultValues } from './src/settings.js';

test('only the prose of an answer is spoken', () => {
  const text = 'Press **B** for the Box.\n\n```mt\nmodule Geometry.Solids.Box b;\n```\n\n- See [the guide](https://example.com/x) or https://example.com/y.\n1. Then `size` it.';
  const spoken = spokenText(text);
  assert.equal(spoken, 'Press B for the Box. See the guide or. Then size it.');
  for (const unwanted of ['```', 'module', 'http', '**', '`', '[', '#']) assert.ok(!spoken.includes(unwanted), unwanted);
  assert.equal(spokenText('Set size_x to 2 m.'), 'Set size x to 2 m.');
  assert.equal(spokenText('A text file ending in .mt describes it.'), 'A text file ending in .mt describes it.');
  assert.equal(spokenText('Hi!'), 'Hi!');   // the greeting when Oscar is opened
  assert.equal(spokenText('```only code```'), '');
  assert.equal(spokenText(null), '');
});

test('Oscar greets in English unless a greeting is set', () => {
  assert.equal(greeting(''), 'Hi!');
  assert.equal(greeting(undefined), 'Hi!');
  assert.equal(greeting('   '), 'Hi!');
  assert.equal(greeting(' Hello there! '), 'Hello there!');
});

test('which voices are tried, in order, and why one is left out', () => {
  const ready = { phonon: { available: true } };
  const missing = { phonon: { available: false, reason: 'The ptts package (Phonon) is not installed.', hint: 'Run: pip install ptts.' } };
  assert.deepEqual(enginePlan('phonon', ready), { order: ['phonon', 'browser'], skipped: {} });
  assert.deepEqual(enginePlan('phonon', missing), { order: ['browser'], skipped: { phonon: 'The ptts package (Phonon) is not installed. Run: pip install ptts.' } });
  assert.deepEqual(enginePlan('browser', ready), { order: ['browser'], skipped: {} });
  for (const old of ['auto', 'kokoro']) assert.deepEqual(enginePlan(old, ready).order, ['phonon', 'browser'], old);   // the choices before Phonon ran here
  assert.deepEqual(enginePlan('phonon', undefined).order, ['browser']);   // the Studio could not say: the computer's voice
  assert.match(enginePlan('phonon', {}).skipped.phonon, /cannot speak/);
});

test('a long answer is cut at a sentence', () => {
  const long = Array.from({ length: 60 }, (_, n) => `Sentence number ${n} says something.`).join(' ');
  const spoken = spokenText(long, 200);
  assert.ok(spoken.length <= 200);
  assert.ok(spoken.endsWith('.'));
});

test('the voice settings: off by default, every one valid, and free text is checked', () => {
  const defaults = defaultValues();
  assert.equal(defaults['assistant.voice'], false);
  assert.equal(defaults['assistant.voiceEngine'], 'phonon');
  assert.equal(defaults['assistant.voiceName'], '');   // empty: the helper's own voice (Oscar's is Edwin, see test-personas.mjs)
  assert.deepEqual(BY_ID.get('assistant.voiceEngine').options.map(row => row.value), ['phonon', 'browser']);   // Phonon on this computer, or the browser's voice
  for (const gone of ['assistant.voiceUrl', 'assistant.voiceModel', 'assistant.voiceKokoro']) assert.equal(BY_ID.get(gone), undefined, gone);   // the Ollama route and Kokoro are gone
  for (const id of ['assistant.voice', 'assistant.voiceEngine', 'assistant.voiceName', 'assistant.voiceGreeting']) {
    const row = BY_ID.get(id);
    assert.ok(row, id);
    assert.equal(row.scope, 'computer', `${id} belongs to this computer, not a profile`);
    assert.notEqual(clean(row, row.default), undefined, `${id} default does not validate`);
  }
  const name = BY_ID.get('assistant.voiceName');
  assert.equal(clean(name, 'Maeve'), 'Maeve');
  assert.equal(clean(name, 'x'.repeat(41)), undefined);
  assert.equal(clean(name, 'a\nb'), undefined);
  assert.equal(clean(name, 3), undefined);
  assert.equal(clean(BY_ID.get('assistant.voiceEngine'), 'shout'), undefined);
  assert.ok(SETTINGS.every(row => row.type !== 'text' || row.max > 0));
});

test('an answer that is still being made never plays over the next one', async () => {
  const plays = [], saved = { fetch: globalThis.fetch, window: globalThis.window, Audio: globalThis.Audio };
  globalThis.window = globalThis;
  URL.createObjectURL = () => 'blob:x'; URL.revokeObjectURL = () => {};
  globalThis.Audio = class { constructor() { this.n = plays.length; } play() { plays.push(this.n); return Promise.resolve(); } pause() {} };
  globalThis.fetch = (address, init) => {
    if (String(address).includes('/api/help/voice')) return Promise.resolve({ ok: true, json: async () => ({ engines: { phonon: { available: true } } }) });
    const slow = JSON.parse(init.body).text.startsWith('First');   // the first request is slow, as Phonon is while it loads
    return new Promise((resolve, reject) => {
      init.signal?.addEventListener('abort', () => reject(Object.assign(new Error('aborted'), { name: 'AbortError' })));
      setTimeout(() => resolve({ ok: true, blob: async () => new Blob(['x']) }), slow ? 60 : 5);
    });
  };
  try {
    const options = { engine: 'phonon', voice: 'Edwin' };
    const first = speak('First answer.', options), second = speak('Second answer.', options);
    const [a, b] = await Promise.all([first, second]);
    assert.equal(a.superseded, true);
    assert.equal(b.engine, 'phonon');
    assert.equal(plays.length, 1, 'only the latest answer is played');
    const third = speak('First again.', options); stopSpeaking();   // closing the panel
    assert.equal((await third).superseded, true);
    assert.equal(plays.length, 1);
  } finally { Object.assign(globalThis, saved); stopSpeaking(); }
});
