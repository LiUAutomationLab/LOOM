// How well a model is built (harness/build_quality.py), as the Review panel, a build's card and a proposal say it.
export const LEVELS = { high: 'Breaks the model', medium: 'Hard to change', low: 'Small' };
export const TONES = { high: 'open', medium: 'changed', low: 'small' };

const some = (count, one, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;
export const freshFaults = card => (card?.faults || []).filter(row => !row.old);

/** The score's own colour: good, fair or poor. */
export const scoreTone = score => (score >= 85 ? 'good' : score >= 60 ? 'fair' : 'poor');

/** The line in pieces, each with the colour it is told apart by: the score, what was mended on the way, what is left and what was not tried. */
export function qualityParts(card) {
  if (!card) return [];
  const left = freshFaults(card), serious = left.filter(row => row.level !== 'low').length, told = card.told || [], mended = told.filter(row => row.mended).length;
  const parts = [{ kind: 'score', tone: scoreTone(card.score), text: `Build quality ${card.score} of 100` }];
  if (told.length) parts.push({ kind: 'mended', tone: mended === told.length ? 'good' : 'fair', text: mended === told.length ? `${some(mended, 'finding')} mended` : `${mended} of ${told.length} findings mended` });
  if (serious) parts.push({ kind: 'left', tone: 'fair', text: `${some(serious, 'thing')} to look at` }); else if (left.length) parts.push({ kind: 'left', tone: 'small', text: some(left.length, 'small thing') });
  if (!card.resized?.length && !card.not_tried?.length) parts.push({ kind: 'untried', tone: '', text: 'no size was changed to try it' });
  else if (card.not_tried?.length) parts.push({ kind: 'untried', tone: '', text: `${some(card.not_tried.length, 'size')} not tried` });
  return parts;
}
/** The same as plain text. '' without a card. */
export const qualityLine = card => qualityParts(card).map(part => part.text).join(' · ');

/** What the sizes were put through, for the panel. */
export const triedText = card => {
  const tried = card?.resized?.length || 0, left = card?.not_tried || [];
  if (!tried && !left.length) return 'No size was changed: the model has no size to change by name, or that was switched off.';
  return `${some(tried, 'size')} changed 10 % down and up on a copy.${left.length ? ` No time for ${left.slice(0, 8).join(', ')}${left.length > 8 ? ` and ${left.length - 8} more` : ''}: give it longer, then Run.` : ''}`;
};
