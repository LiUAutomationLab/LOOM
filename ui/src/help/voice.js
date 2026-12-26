// The helpers' voice. Two voices behind one call: Phonon, a small speech model the Studio server runs on this computer's CPU (the ptts
// package, on Windows, macOS and Linux), which returns WAV audio, and the voice built into this browser. The setting picks one. The browser
// voice is also the last resort, so a helper is never mute; the caller is told why Phonon was not used.

import { browserVoiceFor } from './personas.js';

export function spokenText(markdown, limit = 600) {
  let text = String(markdown || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]*)`/g, '$1')
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/\S+/g, ' ')
    .replace(/^[ \t]*(#{1,6}|[-*+]|\d+[.)])[ \t]+/gm, '')
    .replace(/([^.!?:\s])[ \t]*\n+/g, '$1. ')
    .replace(/[*~]+/g, '')
    .replace(/[_>|#]+/g, ' ')
    .replace(/\s+/g, ' ').trim()
    .replace(/\s+([.,;:!?])(?=\s|$)/g, '$1');   // "Box ." becomes "Box.", but " .mt" keeps its space
  if (text.length <= limit) return text;
  const cut = text.slice(0, limit), end = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('? '), cut.lastIndexOf('! '));
  return end > limit * 0.4 ? cut.slice(0, end + 1) : cut.slice(0, cut.lastIndexOf(' ')) + '…';
}

let playing = null;   // { stop() } for whatever is being said now
let turn = 0;         // counts the calls to speak(); a call that is no longer the latest says nothing, so two answers never play over each other
let pending = null;   // the AbortController of the voice request still on its way, if any

export function stopSpeaking() {
  turn += 1;   // whatever is still being fetched or prepared is out of date now
  try { pending?.abort(); } catch { /* nothing to cancel */ }
  pending = null;
  const now = playing; playing = null;
  try { now?.stop(); } catch { /* already finished */ }
  try { window.speechSynthesis?.cancel(); } catch { /* no browser voice */ }
}

let known = null;   // the last answer to "which voices can speak here?", for a moment
export async function voiceStatus(force = false) {
  if (!force && known && Date.now() - known.at < 20000) return known.value;
  let value;
  try {
    const response = await fetch('/api/help/voice', { headers: { 'X-MT-Transport': 'shared-workspace-v1' } });
    value = response.ok ? await response.json() : { engines: {}, reason: `The Studio could not check (HTTP ${response.status}).` };
  } catch (failure) { value = { engines: {}, reason: 'The Studio could not be reached.' }; }
  known = { at: Date.now(), value };
  return value;
}

/** Which voices to try, in order, and why the ones left out cannot speak. `choice` is phonon or browser (auto and kokoro, the old choices,
 *  read as phonon); `engines` is the server's status. Phonon when it can speak, then the computer's voice, with the reason when it cannot. */
export function enginePlan(choice, engines = {}) {
  if (choice === 'browser') return { order: ['browser'], skipped: {} };
  const wanted = ['phonon'];
  const can = name => Boolean(engines?.[name]?.available), why = name => [engines?.[name]?.reason, engines?.[name]?.hint].filter(Boolean).join(' ') || `${name} cannot speak here.`;
  return { order: [...wanted.filter(can), 'browser'], skipped: Object.fromEntries(wanted.filter(name => !can(name)).map(name => [name, why(name)])) };
}

/** Sentences grouped into pieces of at most `size` characters. Chrome silently stops a long utterance after about 15 seconds, so the browser
 *  voice is given short pieces, one after the other. */
export function speechPieces(text, size = 170) {
  const sentences = String(text).match(/[^.!?;]+[.!?;]*\s*/g) || [String(text)], pieces = [];
  for (const sentence of sentences) {
    const last = pieces.length - 1;
    if (last >= 0 && pieces[last].length + sentence.length <= size) pieces[last] += sentence;
    else if (sentence.length <= size) pieces.push(sentence);
    else for (let at = 0; at < sentence.length; at += size) pieces.push(sentence.slice(at, at + size));
  }
  return pieces.map(piece => piece.trim()).filter(Boolean);
}

function browserSpeak(text, { onStart, onEnd }, persona) {
  const synthesis = window.speechSynthesis;
  if (!synthesis || typeof SpeechSynthesisUtterance === 'undefined') throw new Error('This browser has no built-in voice.');
  synthesis.cancel();
  const voice = persona ? browserVoiceFor(persona, synthesis.getVoices?.() || []) : null;   // a voice of the right kind if the browser has one, and a pitch either way
  const pieces = speechPieces(text), token = {};
  let at = 0, stopped = false;
  const finish = () => { if (playing?.token === token) playing = null; if (!stopped) { stopped = true; onEnd?.(); } };
  const next = () => {
    if (stopped) return;
    if (at >= pieces.length) { finish(); return; }
    const utterance = new SpeechSynthesisUtterance(pieces[at]);
    if (voice) utterance.voice = voice;
    if (persona) utterance.pitch = persona.pitch || 1;
    if (at === 0) utterance.onstart = () => onStart?.();
    utterance.onend = () => { at += 1; next(); };
    utterance.onerror = event => { if (event?.error === 'canceled' || event?.error === 'interrupted') return; at += 1; next(); };   // a piece that fails is skipped, the rest is still read
    synthesis.speak(utterance);
  };
  playing = { token, stop: () => { stopped = true; synthesis.cancel(); onEnd?.(); } };
  window.setTimeout(next, 60);   // Chrome drops a speak() made in the same moment as a cancel()
}

async function engineSpeak(engine, text, options, { onStart, onEnd }, engines = {}, signal, current = () => true) {
  const response = await fetch('/api/help/speak', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' },
    signal, body: JSON.stringify({ text, engine, voice: options.voice || '' }) });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try { message = (await response.json()).error || message; } catch { /* not JSON */ }
    throw new Error(message);
  }
  const blob = await response.blob();
  if (!current()) return false;   // another answer took over while this one was being made
  const address = URL.createObjectURL(blob);
  const audio = new Audio(address), token = {};
  const finish = () => { if (playing?.token === token) playing = null; URL.revokeObjectURL(address); onEnd?.(); };
  audio.onended = audio.onerror = finish;
  playing = { token, stop: () => { audio.onended = audio.onerror = null; audio.pause(); URL.revokeObjectURL(address); onEnd?.(); } };
  await audio.play();   // a browser may refuse until the person has clicked or typed on the page
  onStart?.();
  return true;
}

/** What Oscar says when he is opened: "Hi!" unless a greeting is typed in Settings. English on purpose: the Phonon model speaks English
 *  and says anything else with the wrong pronunciation. */
export const greeting = (custom, fallback = 'Hi!') => String(custom || '').trim() || fallback;

/** Say an answer with the voice chosen in Settings. Returns { engine, fallback }: the engine that spoke, and, when it was the browser's voice,
 *  why no better voice was used (empty when none was asked for). */
export async function speak(markdown, options = {}, callbacks = {}) {
  const text = spokenText(markdown);
  if (!text) return { engine: 'none' };
  stopSpeaking();
  const mine = turn, current = () => mine === turn, abort = new AbortController();
  pending = abort;
  const reasons = [];
  if ((options.engine || 'auto') !== 'browser') {
    const engines = (await voiceStatus()).engines, plan = enginePlan(options.engine || 'phonon', engines);
    if (!current()) return { engine: 'none', superseded: true };
    reasons.push(...Object.values(plan.skipped));
    for (const engine of plan.order.filter(name => name !== 'browser')) {
      try {
        if (!await engineSpeak(engine, text, options, callbacks, engines, abort.signal, current)) return { engine: 'none', superseded: true };
        if (pending === abort) pending = null;
        return { engine, fallback: '' };
      } catch (failure) {
        if (!current()) return { engine: 'none', superseded: true };   // cancelled on purpose: not a failure, and no other voice should step in
        reasons.push(failure.message);
      }
    }
  }
  if (!current()) return { engine: 'none', superseded: true };
  if (pending === abort) pending = null;
  browserSpeak(text, callbacks, options.persona);
  return { engine: 'browser', fallback: reasons.join(' ') };
}
