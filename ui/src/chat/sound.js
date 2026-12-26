import { getSetting, subscribe } from '../settings.js';

/* A short sound when the Chat is done, needs an answer, or stopped on an error (the user, 2026-12-17: as OpenCode's desktop app does). The notes
   are made here, so no sound file is shipped. Preferences > Assistant > Chat > Sound when done. */
const ID = 'assistant.chatSound', QUICK_SECONDS = 3;   // an answer that is there at once needs no sound
// [hertz, start in seconds]: done goes up, a question stays on one note, an error goes down
export const NOTES = { done: [[659.26, 0], [987.77, 0.11]], ask: [[783.99, 0], [783.99, 0.16]], error: [[440, 0], [329.63, 0.14]] };

export const isAway = doc => Boolean(doc) && (doc.hidden || !(doc.hasFocus?.() ?? true));
/** Whether it makes a sound: never when off, only with the window out of sight when `away`, and not for what took a moment. */
export function wanted({ mode, kind = 'done', seconds = Infinity, away = false }) {
  if (!NOTES[kind] || mode === 'off' || (mode === 'away' && !away)) return false;
  return kind === 'ask' || seconds >= QUICK_SECONDS;
}

let audio = null;
export function play(kind) {
  const Context = globalThis.AudioContext || globalThis.webkitAudioContext;
  if (!Context) return;
  try {
    audio ||= new Context();
    if (audio.state === 'suspended') audio.resume().catch(() => {});   // a browser holds sound back until the person has clicked or typed
    const now = audio.currentTime + 0.02;
    for (const [pitch, at] of NOTES[kind]) for (const [times, level] of [[1, 0.11], [3, 0.018]]) {   // a soft bell: the note and a little of its overtone
      const tone = audio.createOscillator(), volume = audio.createGain();
      tone.type = 'sine'; tone.frequency.value = pitch * times;
      volume.gain.setValueAtTime(0.0001, now + at);
      volume.gain.exponentialRampToValueAtTime(level, now + at + 0.012);
      volume.gain.exponentialRampToValueAtTime(0.0001, now + at + 0.55 / times);
      tone.connect(volume).connect(audio.destination);
      tone.start(now + at); tone.stop(now + at + 0.6);
    }
  } catch { /* no sound device: the card says it too */ }
}

/** The Chat has something to say: 'done', 'ask' or 'error', after `seconds` of work. */
export function chime(kind, seconds) {
  if (!wanted({ mode: getSetting(ID), kind, seconds, away: isAway(globalThis.document) })) return;
  globalThis.window?.dispatchEvent(new CustomEvent('mt-chat-sound', { detail: { kind } }));
  play(kind);
}

let chosen = null;
subscribe(() => {   // choosing a sound lets the person hear it
  const mode = getSetting(ID), before = chosen;
  chosen = mode;
  if (before && before !== mode && mode !== 'off' && globalThis.navigator?.userActivation?.isActive) play('done');
});
