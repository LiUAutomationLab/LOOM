// Which paper a document is printed on in Page view, read from what the document says about itself (its profile, genre and document type).
//   standard  A4, a serif face and a running head, as a standard or specification is printed
//   report    A4, a title block and a plain sans face: reports, change orders, lists, manuals
//   sheet     A3 on its side, with a frame and a title block: drawings
//   mail      messages one after the other, as a mail program shows them
//   note      ruled notebook paper and handwriting (genre note)
export const PAPERS = { standard: 'A4 page', report: 'A4 page', sheet: 'A3 sheet', mail: 'Email', note: 'Notebook' };

export function paperOf(descriptor = {}) {
  const type = String(descriptor.documentType || '').split('.').pop();
  if (descriptor.genre === 'note') return 'note';
  if (type === 'MeetingMinutes') return 'report';   // filed with the correspondence, written as a page
  if (descriptor.profile === 'conv') return 'mail';
  if (descriptor.profile === 'draw' || /(?:Drawing|Schematic|Diagram)$/.test(type)) return 'sheet';
  return descriptor.profile === 'norm' ? 'standard' : 'report';
}

const DAY = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}:\d{2}))?/;
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
/** 2026-04-28T09:10:00+02:00 as "28 April 2026, 09:10": the time the document states, not turned into the reader's own zone. Other text stays as written. */
export function readableDate(text) {
  const found = DAY.exec(text || '');
  if (!found || !MONTHS[found[2] - 1]) return text || '';
  return `${Number(found[3])} ${MONTHS[found[2] - 1]} ${found[1]}${found[4] ? `, ${found[4]}` : ''}`;
}

const OPS = { '<=': 'at most', '>=': 'at least', '<': 'below', '>': 'above', '==': '' };
const plain = value => typeof value === 'number' ? String(Math.round(value * 10000) / 10000) : String(value);

/** A requirement as a sentence. Its own statement is used when it has one; otherwise its title and the limit it states. */
export function requirementText(unit, title = unit.title) {
  if (unit.statement) return unit.statement;
  const limit = unit.check ? { op: unit.check.op, value: unit.check.limit, unit: unit.check.unit } : unit.limit;
  const ends = /[.!?]$/.test(title || '') ? '' : '.';
  if (!limit || limit.value === undefined || limit.value === null || !(limit.op in OPS)) return `${title}${ends}`;
  return `${(title || '').replace(/[.]$/, '')}: ${unit.modality || 'shall'} be ${[OPS[limit.op], plain(limit.value), limit.unit].filter(Boolean).join(' ')}.`;
}

/** Who wrote a message: the name when the address has one ("Ann Berg <ann@example.com>"), the address otherwise, and the letters for the round badge. */
export function sender(address = '') {
  const found = /^\s*"?([^"<]*?)"?\s*<([^>]+)>\s*$/.exec(address);
  const name = found?.[1] || '', mail = found ? found[2] : address.trim();
  const words = (name || mail.split('@')[0]).split(/[\s._-]+/).filter(Boolean);
  return { name: name || mail, mail: name ? mail : '', letters: (words.length > 1 ? words[0][0] + words.at(-1)[0] : (words[0] || '?').slice(0, 2)).toUpperCase() };
}
