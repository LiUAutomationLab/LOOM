// Helpers asking each other. When the helper in the corner is not sure of an answer, they say so and ask a colleague, who takes a second look
// (the server's second opinion: a different pass over the same question, not the same lookup again). Now and then a helper also hands over a
// question they could have answered, for company. Pure rules, so they are tested without a browser; HelpBot.jsx does the showing and the speaking.
//
// Never: in an error explanation, a bug report, an empty or failed reply, when the switch is off, or twice for the same question.

export const COOLDOWN = 3;   // answers that must pass between two friendly handoffs
export const CHANCE = { low: 1, medium: 0.12, high: 0.05 };   // the chance of asking a colleague, by how sure the helper was (a reply that says "I do not know", or an unsure one, always asks: a coin toss made the same question behave differently each time)

/** Decide whether to hand the question to a colleague.
 *  `result` is the server's reply (kind, confidence); `current` the helper in the corner; `personas` every helper's id; `random` a function giving 0 to 1;
 *  `sinceLast` how many answers have passed since the last handoff; `lastGuest` who was asked last time; `alreadyAsked` is true for a question that has
 *  been handed over once already. Returns { handoff: false } or { handoff: true, guest, second, why }; `second` says whether the colleague takes a real
 *  second look (the helper was unsure) or only presents the answer (a friendly handoff). */
export function planHandoff({ result, enabled = true, error = false, current, personas = [], random = Math.random, sinceLast = Infinity, lastGuest = '', alreadyAsked = false }) {
  const no = { handoff: false };
  if (!enabled || error || alreadyAsked || !result) return no;
  if (result.kind !== 'answer' && result.kind !== 'gap') return no;
  const others = personas.filter(id => id !== current);
  if (!others.length) return no;
  const confidence = result.kind === 'gap' ? 'none' : (result.confidence || 'high');
  const choose = () => { const pool = others.filter(id => id !== lastGuest), list = pool.length ? pool : others; return list[Math.min(list.length - 1, Math.floor(random() * list.length))]; };
  if (confidence === 'none') return { handoff: true, guest: choose(), second: true, why: 'unsure' };
  if (confidence === 'low') return random() < CHANCE.low ? { handoff: true, guest: choose(), second: true, why: 'unsure' } : no;
  if (sinceLast < COOLDOWN) return no;
  const chance = CHANCE[confidence] ?? CHANCE.high;
  return random() < chance ? { handoff: true, guest: choose(), second: false, why: 'friendly' } : no;
}

/** What the first helper says when asking a colleague (also spoken, with the voice on). Three ways to say it each way, picked by `random`. */
export function handoffLine(from, to, why, random = Math.random) {
  const unsure = [`I am not sure about this one. Let me ask ${to}.`, `Hmm, not sure. I will ask ${to}.`, `I do not know this one well. Let me check with ${to}.`];
  const friendly = [`Let me ask ${to}, they may see it differently.`, `${to} is right here. Let me pass this over.`, `I will ask ${to} too.`];
  const list = why === 'unsure' ? unsure : friendly;
  return list[Math.min(list.length - 1, Math.floor(random() * list.length))];
}

/** A short label for an answer that came by handoff: "Aref, asked by Hamideh". Empty when nobody was asked. */
export const byline = (by, askedBy) => (by && askedBy ? `${by}, asked by ${askedBy}` : '');
