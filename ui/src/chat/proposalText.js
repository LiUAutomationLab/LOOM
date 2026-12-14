// The change card's headline is the model's own summary of the change, and the answer above it often opens with the same sentence
// (a real answer and its card both began "Sealing the bore means filling the 12 mm hole ..."). Said once is enough.
const words = text => String(text || '').toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();

/** True when the answer already says the summary (the same words, give or take punctuation). */
export function saidAbove(reply, summary) {
  const said = words(summary);
  return said.length >= 12 && words(reply).includes(said.slice(0, Math.min(said.length, 80)));
}
