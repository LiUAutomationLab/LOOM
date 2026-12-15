import assert from 'node:assert/strict';
import { test } from 'node:test';
import { DEFAULT_PERSONA, PERSONAS, PERSONA_IDS, browserVoiceFor, greetingFor, kokoroVoiceFor, personaOf, phononVoiceFor } from './src/help/personas.js';
import { BY_ID, clean, defaultValues } from './src/settings.js';
import { KOKORO_VOICES, voiceChoices } from './src/help/kokoroVoices.js';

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
    assert.match(person.voice, /^[abefhijpz][fm]_[a-z]+$/, `${person.id} is a Kokoro voice name`);
    voices.add(person.voice);
  }
  assert.equal(voices.size, 4, 'no two helpers share a voice');
  assert.equal(PERSONAS.oscar.voice, 'bm_george', 'Oscar keeps the voice chosen for him');
});

test('each helper wears a shirt colour of their own', () => {
  const colours = Object.values(PERSONAS).map(person => person.shirt);
  for (const colour of colours) assert.match(colour, /^#[0-9a-f]{6}$/i);
  assert.equal(new Set(colours).size, 4);
});

test('Hamideh has a woman voice (Kokoro: second letter f) and the men have men voices (m)', () => {
  assert.equal(PERSONAS.hamideh.voice[1], 'f');
  assert.equal(PERSONAS.hamideh.gender, 'female');
  for (const id of ['oscar', 'aref', 'mehdi']) { assert.equal(PERSONAS[id].voice[1], 'm', id); assert.equal(PERSONAS[id].gender, 'male', id); }
});

test('a voice typed in Settings wins over the helper own voice; empty means their own', () => {
  assert.equal(kokoroVoiceFor(PERSONAS.hamideh, ''), 'af_heart');
  assert.equal(kokoroVoiceFor('aref', undefined), 'am_eric');
  assert.equal(kokoroVoiceFor(PERSONAS.hamideh, ' bf_emma '), 'bf_emma');
  assert.equal(kokoroVoiceFor(null, ''), 'bm_george');   // nobody chosen: Oscar
  assert.equal(defaultValues()['assistant.voiceKokoro'], '');
  assert.equal(kokoroVoiceFor('aref', '', 'am_puck'), 'am_puck');           // picked for this helper
  assert.equal(kokoroVoiceFor('aref', 'bf_emma', 'am_puck'), 'bf_emma');    // one voice for all wins
});

test('each helper can have another voice of the installed model, the newer ones first', () => {
  assert.equal(KOKORO_VOICES.length, 28);
  for (const person of Object.values(PERSONAS)) {
    const options = voiceChoices(person), row = BY_ID.get(`assistant.voiceOf.${person.id}`);
    assert.deepEqual(row.options.map(item => item.value), options.map(item => item.value));
    assert.equal(row.default, '');
    assert.match(options[0].label, /their own$/);
    assert.ok(options.slice(1).every(item => item.value[1] === person.voice[1] && item.value !== person.voice), person.id);
    assert.match(options[1].label, /, newer$/);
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

test('inside Phonon each helper has their own voice; a typed name is used for everyone', () => {
  const listed = ['default', 'Zoey', 'Easton', 'Freya', 'Mina', 'Jonas'];
  assert.equal(phononVoiceFor('oscar', 'default', listed), 'default');
  assert.equal(phononVoiceFor('aref', 'default', listed), 'Easton');
  assert.equal(phononVoiceFor('hamideh', 'default', listed), 'Zoey');
  assert.equal(phononVoiceFor('hamideh', '', ['default', 'freya']), 'freya');        // the model's own spelling
  assert.equal(phononVoiceFor('mehdi', 'default', listed), 'Mina', 'Mehdi gets one that no other helper uses');
  assert.equal(phononVoiceFor('mehdi', 'default', ['default', 'Zoey', 'Easton']), 'default');   // nothing else to give him
  assert.equal(phononVoiceFor('aref', 'default', []), 'Easton', 'the list could not be asked: the documented name is sent');
  assert.equal(phononVoiceFor('hamideh', 'default', ['default', 'Easton']), 'default', 'a voice the model does not have is not sent');
  assert.equal(phononVoiceFor('hamideh', 'Zoey ', listed), 'Zoey');
  assert.equal(phononVoiceFor('hamideh', 'Ravi', listed), 'Ravi', 'a typed name wins for every helper');
  assert.equal(new Set(PERSONA_IDS.map(id => phononVoiceFor(id, 'default', listed))).size, 4);
});
