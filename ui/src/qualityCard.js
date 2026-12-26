// How well a model is built (harness/build_quality.py), as the Review panel, a build's card and a proposal say it.
export const LEVELS = { high: 'Breaks the model', medium: 'Hard to change', low: 'Small' };
export const TONES = { high: 'open', medium: 'changed', low: 'small' };

const some = (count, one, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;
export const freshFaults = card => (card?.faults || []).filter(row => !row.old);

/** What the Chat is asked when a person wants one finding mended. */
export const mendText = row => `/live Mend this in the open model and change nothing else: ${row.title}${row.where?.length ? ` (${row.where.slice(0, 8).join(', ')})` : ''}. ${row.detail || ''}`.trim();

/** The score's own colour: good, fair or poor. */
export const scoreTone = score => (score >= 85 ? 'good' : score >= 60 ? 'fair' : 'poor');
// A score whose interference check did not finish is not a clean score: never shown green (HB-014)
export const unfinished = card => ['unchecked', 'partly'].includes(card?.overlaps?.state);
export const cardTone = card => (unfinished(card) && card.score >= 60 ? 'fair' : scoreTone(card?.score));

/** The line in pieces, each with the colour it is told apart by: the score, what was mended on the way, what is left and what was not tried. */
export function qualityParts(card) {
  if (!card) return [];
  const left = freshFaults(card), serious = left.filter(row => row.level !== 'low').length, told = card.told || [], mended = told.filter(row => row.mended).length;
  const parts = [{ kind: 'score', tone: cardTone(card), text: `Build quality ${card.score} of 100` }];   // the overlaps part below says what was not checked
  if (told.length) parts.push({ kind: 'mended', tone: mended === told.length ? 'good' : 'fair', text: mended === told.length ? `${some(mended, 'finding')} mended` : `${mended} of ${told.length} findings mended` });
  if (serious) parts.push({ kind: 'left', tone: 'fair', text: `${some(serious, 'thing')} to look at` }); else if (left.length) parts.push({ kind: 'left', tone: 'small', text: some(left.length, 'small thing') });
  if (!card.resized?.length && !card.not_tried?.length) parts.push({ kind: 'untried', tone: '', text: 'no size was changed to try it' });
  else if (card.not_tried?.length) parts.push({ kind: 'untried', tone: '', text: `${some(card.not_tried.length, 'size')} not tried` });
  if (card.overlaps?.state === 'unchecked') parts.push({ kind: 'overlaps', tone: '', text: 'overlaps not checked' });
  else if (card.overlaps?.state === 'partly') parts.push({ kind: 'overlaps', tone: '', text: 'overlaps only partly checked' });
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

/** How far the search for parts that run into each other got, for the panel. '' when there are no two parts near each other, or on an older card. */
export const overlapText = card => {
  const found = card?.overlaps;
  if (!found) return '';
  if (found.state === 'unchecked') return `Not checked whether parts run into each other: ${found.why || 'it ran out of time'}.`;
  const left = [found.allowed && `${found.allowed} meant to be there`, found.thin && `${found.thin} thin, such as a press fit`, found.unmeasured && `${found.unmeasured} that could not be measured`].filter(Boolean);
  const seen = found.state === 'partly' ? `Only ${found.checked} of ${some(found.of, 'pair')} of parts checked for running into each other: ${found.why || 'it ran out of time'}.` : `${some(found.checked, 'pair')} of parts checked for running into each other.`;
  return `${seen}${left.length ? ` Not counted: ${left.join(', ')}. Analysis > Check > Interference lists them.` : ''}`;
};
