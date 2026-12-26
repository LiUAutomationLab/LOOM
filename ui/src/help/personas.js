// The helpers: Oscar (the default) and three colleagues who can take his place in the corner. Each is one person's name, a face for the 3D
// mascot (Mascot3D.jsx reads `look`), a Phonon voice (a name from phononVoices.js), and a hint for the voice built into the browser.
//
// Each helper also wears a shirt colour of their own (`shirt`); an error still turns it amber.
// A face is a few plain choices, not a likeness: skin and hair colours, how the hair is cut (`hair`), whether there is a beard and how full
// (`beard`), brow thickness and how heavy the lids sit. `colors` overrides only what differs from Oscar's palette, so Oscar's own entry has none.
// The voice is the person's own; one picked for them in Preferences, or one voice typed for all, wins over it.

export const DEFAULT_PERSONA = 'oscar';

export const PERSONAS = {
  oscar: {
    id: 'oscar', name: 'Oscar', full: 'Oscar Ikechukwu', voice: 'Edwin', pitch: 0.97, gender: 'male', rank: 0, greeting: 'Hi!',
    blurb: 'Calm and thorough: a short curly cap of hair and a full curly beard.',
    look: { hair: 'curlcap', beard: 'big', brow: 0.064, lidScale: 1, lipY: 1 },
    shirt: '#34a56f',   // green
    colors: {},
  },
  aref: {
    id: 'aref', name: 'Aref', full: 'Aref Aghaee Hakkak', voice: 'Easton', pitch: 1.12, gender: 'male', rank: 1, greeting: 'Hey, good to see you!',
    blurb: 'Friendly and quick: a head of dark curls and a short, neat beard.',
    look: { hair: 'curlytop', beard: 'trim', brow: 0.06, lidScale: 0.8, lipY: 1 },
    shirt: '#3b4f86',   // navy
    colors: { skin: 0xd0a07e, skinDark: 0xaa7c5e, nose: 0xc58f70, hair: 0x2b1b13, beard: 0x3d281d, lip: 0xb06a5c, iris: 0x4a2d1b },
  },
  mehdi: {
    id: 'mehdi', name: 'Mehdi', full: 'Mehdi Tarkian', voice: 'Preston', pitch: 0.8, gender: 'male', rank: 2, greeting: 'Hello! What can I do?',
    blurb: 'Steady and direct: short dark hair and a thick full beard.',
    look: { hair: 'short', beard: 'full', brow: 0.07, lidScale: 0.85, lipY: 1 },
    shirt: '#8b9099',   // grey
    colors: { skin: 0xad7a55, skinDark: 0x8c5e42, nose: 0xa0704d, hair: 0x1b1411, lip: 0xa66258, iris: 0x35210f },
  },
  hamideh: {
    id: 'hamideh', name: 'Hamideh', full: 'Hamideh Pourrasoul Ouzi', voice: 'Tilly', pitch: 1.2, gender: 'female', rank: 0, greeting: 'Hi there!',
    blurb: 'Warm and clear: long, straight dark hair, parted in the middle.',
    look: { hair: 'long', beard: 'none', brow: 0.046, lidScale: 0.68, lipY: 1.2, nose: 0.105, longFace: true },
    shirt: '#9a9c78',   // sage
    colors: { skin: 0xdcae8c, skinDark: 0xbf9074, nose: 0xd2a283, hair: 0x2a1a14, lip: 0xb23d4c, mouth: 0x3a171b, iris: 0x2e1a10 },
  },
};

export const PERSONA_IDS = Object.keys(PERSONAS);

/** The persona for a setting value: an unknown or empty one is Oscar. */
export const personaOf = id => PERSONAS[id] || PERSONAS[DEFAULT_PERSONA];

/** What the helper says when opened (with their voice on) unless Settings has a greeting typed in. English: Phonon reads other languages badly. */
export const greetingFor = (persona, custom) => String(custom || '').trim() || personaOf(persona?.id || persona).greeting;

/** The Phonon voice to use: one typed in Settings for every helper if there is one ("default" counts as none: it was the old setting's value),
 *  else the one picked in Preferences for this helper, else the helper's own. */
export function voiceFor(persona, custom, picked) {
  const typed = String(custom || '').trim();
  const chosen = String(picked || '').trim(), kokoro = /^[a-z][fm]_[a-z]+$/.test(chosen);   // a Kokoro voice (am_puck) picked before Phonon replaced it
  return (typed.toLowerCase() === 'default' ? '' : typed) || (kokoro ? '' : chosen) || personaOf(persona?.id || persona).voice;
}

/** A voice from the browser's own list that suits the person, or null (the browser then uses its default voice with the pitch). */
export function browserVoiceFor(persona, voices = []) {
  const who = personaOf(persona?.id || persona);
  const english = voices.filter(voice => /^en[-_]/i.test(voice.lang || ''));
  const female = /\b(female|woman|zira|hazel|susan|samantha|aria|jenny|emma|libby|sonia|natasha|karen|moira|tessa|victoria|fiona|kate|serena|allison|ava|catherine)\b/i;
  const male = /\b(male|man|david|mark|george|james|guy|ryan|daniel|alex|fred|oliver|thomas|tom|richard|lee|rishi|evan|arthur|aaron)\b/i;
  const wanted = who.gender === 'female' ? female : male;
  const matching = english.filter(voice => wanted.test(voice.name || ''));
  const pool = matching.length ? matching : voices.filter(voice => wanted.test(voice.name || ''));
  return pool.length ? pool[who.rank % pool.length] : null;   // each helper takes a different one of the matching voices, so three men do not sound alike
}
