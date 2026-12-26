// The English voices of Phonon's voice catalog (gradium/phonon-voices, read through ptts.catalog_voices), with a short line from each one's own
// description. `character`: a storybook voice (a pirate, a dragon), offered last. tests/test_studio_voice.py checks the names against the catalog.
const row = (name, kind, character = false) => ({ name, kind, character });
export const PHONON_VOICES = [
  row('Zoey', 'Playful, upbeat and Gen Z energy voice'),
  row('Juniper', 'Cheerful presence'),
  row('Everly', 'Rounded, soft-edged tone'),
  row('Harper', 'Modern, confident and friendly voice'),
  row('Hadley', 'Settled, even-toned and genuinely kind'),
  row('Delia', 'Low, grounded and quick to the point'),
  row('Easton', 'Punchy and close in'),
  row('Micah', 'Buoyant and high in energy'),
  row('Trevor', 'Buoyant energy over a resonant mid-low core'),
  row('Russell', 'High-energy American adult voice'),
  row('Preston', 'Trim, focused delivery'),
  row('Miles', 'Resonant and decisive'),
  row('Sterling', 'Warm energetic American adult voice'),
  row('Marlowe', 'Bubbly, warm young American voice'),
  row('Brooklyn', 'Warm, effusive young American voice'),
  row('Maeve', 'Sparky, attentive British English adult voice'),
  row('Freya', 'Young British voice, glossy and confident'),
  row('Pippa', 'Confident, upbeat British English adult voice'),
  row('Elodie-Rose', 'Young British voice'),
  row('Imogen', 'Bubbly, friendly British English adult voice'),
  row('Lottie', 'Sparky and to the point, high forward energy'),
  row('Alfie', 'Punchy and forward'),
  row('Hugh', 'Soft and close, airy in texture'),
  row('Edwin', 'Efficient and firm, sincere in attention'),
  row('Spencer', 'Light and airy, sitting a touch higher'),
  row('Toby', 'Sparky, attentive British English adult voice'),
  row('Teddy', 'Sparky and close in, quick off the mark'),
  row('Bryony', 'Full, rich mid-range tones, softly relaxed'),
  row('Reuben', 'Confident, upbeat British English adult voice'),
  row('Tilly', 'Bright, welcoming British English adult voice'),
  row('Captain Silas Blackwater', 'Old British pirate captain from the West Country, around sixty', true),
  row('Morwenna of the Deep', 'Sultry, seductive woman in her thirties', true),
  row('Old Mortlake', 'Elderly gravedigger in a Victorian churchyard', true),
  row('Azgorath', 'Enormous ancient demon', true),
  row('Fennick the Young Elf', 'Curious, kind-hearted elf boy of about ten', true),
  row('The Thing Under the Stairs', 'Monstrous creature lurking in the dark', true),
  row('Vyrmathrax the Ancient', 'Ancient dragon, thousands of years old', true),
  row('Grub the Ogre', 'Big, good-natured ogre who lives under a bridge', true),
  row('Master Aldric', 'Wise old British wizard, around eighty', true),
  row('The Snow Queen', 'Regal, cold-hearted queen of ice', true),
  row('Sir Bramwell', 'Brave but pompous English knight, middle-aged', true),
  row('Fairy Godmother', 'Kind fairy godmother, an older woman in her sixties', true),
];

/** The choices for one helper in Preferences: their own voice first, then the everyday voices, then the storybook ones. */
export function voiceChoices(person) {
  const own = PHONON_VOICES.find(voice => voice.name === person.voice) || { name: person.voice, kind: '' };
  const others = PHONON_VOICES.filter(voice => voice !== own).sort((a, b) => Number(a.character) - Number(b.character));
  const label = voice => `${voice.name}${voice.kind ? ` (${voice.kind})` : ''}`;
  return [{ value: '', label: `${label(own)}, their own` }, ...others.map(voice => ({ value: voice.name, label: label(voice) }))];
}
