// The English voices in the installed Kokoro model (kokoro-v1.0, 54 voices in all), in plain words. `newer`: added with version 1.0; the others came
// with the first model. The names are the model's own (studio_voice_kokoro.voices); tests/test_studio_voice.py checks each is in the voice file.
const row = (id, name, kind, newer = true) => ({ id, name, kind, newer });
export const KOKORO_VOICES = [
  row('af_heart', 'Heart', 'American woman'), row('af_alloy', 'Alloy', 'American woman'), row('af_aoede', 'Aoede', 'American woman'), row('af_jessica', 'Jessica', 'American woman'),
  row('af_kore', 'Kore', 'American woman'), row('af_nova', 'Nova', 'American woman'), row('af_river', 'River', 'American woman'),
  row('af_bella', 'Bella', 'American woman', false), row('af_nicole', 'Nicole', 'American woman, whispering', false), row('af_sarah', 'Sarah', 'American woman', false), row('af_sky', 'Sky', 'American woman', false),
  row('bf_alice', 'Alice', 'British woman'), row('bf_lily', 'Lily', 'British woman'), row('bf_emma', 'Emma', 'British woman', false), row('bf_isabella', 'Isabella', 'British woman', false),
  row('am_echo', 'Echo', 'American man'), row('am_eric', 'Eric', 'American man'), row('am_fenrir', 'Fenrir', 'American man'), row('am_liam', 'Liam', 'American man'),
  row('am_onyx', 'Onyx', 'American man, deep'), row('am_puck', 'Puck', 'American man'), row('am_santa', 'Santa', 'American man, old'),
  row('am_adam', 'Adam', 'American man', false), row('am_michael', 'Michael', 'American man', false),
  row('bm_daniel', 'Daniel', 'British man'), row('bm_fable', 'Fable', 'British man'), row('bm_george', 'George', 'British man', false), row('bm_lewis', 'Lewis', 'British man', false),
];

/** The choices for one helper in Preferences: their own voice first, then the others of the same kind, the newer ones first. */
export function voiceChoices(person) {
  const own = KOKORO_VOICES.find(voice => voice.id === person.voice), letter = person.gender === 'female' ? 'f' : 'm';
  const others = KOKORO_VOICES.filter(voice => voice.id[1] === letter && voice !== own).sort((a, b) => Number(b.newer) - Number(a.newer));
  return [{ value: '', label: `${own.name} (${own.kind}), their own` }, ...others.map(voice => ({ value: voice.id, label: `${voice.name} (${voice.kind})${voice.newer ? ', newer' : ''}` }))];
}
