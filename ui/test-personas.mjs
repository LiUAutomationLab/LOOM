import assert from 'node:assert/strict';
import { test } from 'node:test';
import { DEFAULT_PERSONA, PERSONAS, PERSONA_IDS, browserVoiceFor, greetingFor, personaOf, voiceFor } from './src/help/personas.js';
import { BY_ID, clean, defaultValues } from './src/settings.js';
import { PHONON_VOICES, voiceChoices } from './src/help/phononVoices.js';

test('Oscar is the default helper, and the colleagues are Aref, Mehdi and Hamideh', () => {
  assert.equal(DEFAULT_PERSONA, 'oscar');
  assert.deepEqual(PERSONA_IDS, ['oscar', 'aref', 'mehdi', 'hamideh']);
  assert.equal(defaultValues()['assistant.helper'], 'oscar');
  assert.deepEqual(BY_ID.get('assistant.helper').options.map(row => row.value), PERSONA_IDS);
  assert.equal(BY_ID.get('assistant.helper').scope, 'computer');   // a choice for this computer, not a profile
  assert.equal(clean(BY_ID.get('assistant.helper'), 'hamideh'), 'hamideh');
  assert.equal(clean(BY_ID.get('assistant.helper'), 'somebody'), undefined);
});

test('an unknown or empty choice is Oscar', () => {
  for (const value of [undefined, null, '', 'nobody', 7]) assert.equal(personaOf(value).id, 'oscar');
  assert.equal(personaOf('mehdi').name, 'Mehdi');
});

test('every helper has a name, a face and a voice of their own', () => {
  const voices = new Set();
  for (const person of Object.values(PERSONAS)) {
    assert.ok(person.name && person.full.startsWith(person.name), person.id);
    assert.ok(['curlcap', 'curlytop', 'short', 'long'].includes(person.look.hair), `${person.id} hair`);
    assert.ok(['big', 'trim', 'full', 'none'].includes(person.look.beard), `${person.id} beard`);
    assert.match(person.voice, /^[A-Z][a-z]+$/, `${person.id} has a Phonon voice name`);
    voices.add(person.voice);
  }
  assert.equal(voices.size, 4, 'no two helpers share a voice');
  assert.equal(PERSONAS.oscar.voice, 'Edwin', 'Oscar: calm and thorough, so efficient and firm');
});

test('each helper wears a shirt colour of their own', () => {
  const colours = Object.values(PERSONAS).map(person => person.shirt);
  for (const colour of colours) assert.match(colour, /^#[0-9a-f]{6}$/i);
  assert.equal(new Set(colours).size, 4);
});

test('each helper has a Phonon voice of their own, in the voice list', () => {
  const names = new Set(PHONON_VOICES.map(voice => voice.name));
  for (const person of Object.values(PERSONAS)) assert.ok(names.has(person.voice), person.id);
  assert.equal(new Set(PERSONA_IDS.map(id => PERSONAS[id].voice)).size, 4);
  assert.equal(PHONON_VOICES.length, 42);
});

test('one voice typed for all wins, then the one picked for the helper, then their own', () => {
  assert.equal(voiceFor(PERSONAS.hamideh, ''), 'Tilly');
  assert.equal(voiceFor('aref', undefined), 'Easton');
  assert.equal(voiceFor(null, ''), 'Edwin');   // nobody chosen: Oscar
  assert.equal(voiceFor('aref', '', 'Toby'), 'Toby');           // picked for this helper
  assert.equal(voiceFor('aref', ' Maeve ', 'Toby'), 'Maeve');   // one voice for all wins
  assert.equal(voiceFor('aref', 'default', 'Toby'), 'Toby');    // "default" was the old setting's value: it counts as empty
  assert.equal(voiceFor('aref', '', 'am_puck'), 'Easton');      // a Kokoro voice picked before is not sent to Phonon
  assert.equal(defaultValues()['assistant.voiceName'], '');
  assert.equal(defaultValues()['assistant.voiceEngine'], 'phonon');
});

test('each helper can pick any voice of the list: their own first, the storybook voices last', () => {
  for (const person of Object.values(PERSONAS)) {
    const options = voiceChoices(person), row = BY_ID.get(`assistant.voiceOf.${person.id}`);
    assert.deepEqual(row.options.map(item => item.value), options.map(item => item.value));
    assert.equal(row.default, '');
    assert.match(options[0].label, new RegExp(`^${person.voice} .*their own$`));
    assert.equal(options.length, PHONON_VOICES.length);
    assert.ok(!options.slice(1).some(item => item.value === person.voice));
    assert.equal(options.at(-1).value, PHONON_VOICES.filter(voice => voice.character).at(-1).name);
  }
});

test('the three men get three different browser voices when the browser has several, and different pitches', () => {
  const list = ['David', 'Daniel', 'Alex', 'Samantha'].map(name => ({ name, lang: 'en-US' }));
  const chosen = ['oscar', 'aref', 'mehdi'].map(id => browserVoiceFor(id, list).name);
  assert.equal(new Set(chosen).size, 3, chosen.join());
  assert.equal(browserVoiceFor('hamideh', list).name, 'Samantha');
  assert.equal(new Set(['oscar', 'aref', 'mehdi'].map(id => PERSONAS[id].pitch)).size, 3);
  assert.equal(browserVoiceFor('mehdi', [{ name: 'David', lang: 'en-US' }]).name, 'David', 'one matching voice is shared rather than none');
});

test('each helper has their own greeting; Settings still wins', () => {
  assert.equal(greetingFor('oscar', ''), 'Hi!');
  assert.equal(new Set(PERSONA_IDS.map(id => greetingFor(id, ''))).size, 4);
  assert.equal(greetingFor('hamideh', ' Hello! '), 'Hello!');
  assert.equal(greetingFor(null, undefined), 'Hi!');
});

test('the browser voice is a matching one when the browser has it, else none (the pitch still differs)', () => {
  const list = [{ name: 'Microsoft David - English (United States)', lang: 'en-US' }, { name: 'Microsoft Zira - English (United States)', lang: 'en-US' }, { name: 'Microsoft Hedda', lang: 'de-DE' }];
  assert.equal(browserVoiceFor('hamideh', list).name, 'Microsoft Zira - English (United States)');
  assert.equal(browserVoiceFor('mehdi', list).name, 'Microsoft David - English (United States)');
  assert.equal(browserVoiceFor('hamideh', [{ name: 'Microsoft David', lang: 'en-US' }]), null);
  assert.equal(browserVoiceFor('oscar', []), null);
  assert.ok(PERSONAS.hamideh.pitch > 1 && PERSONAS.mehdi.pitch < 1);
});

