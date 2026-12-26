// The words a page adds around what a document says (Table 1., Revision, Note:, the date, "shall be at most"), in the language the page is
// shown in (DOC-048). The document's own words come from its `languages` section (Languages.jsx); these are the app's, so they live here.
// A language without a table here falls back to English, word by word.

export const PAGE_WORDS = {
  en: {
    table: 'Table', figure: 'Figure', equation: 'Equation', appliesWhen: 'Applies when', usedWhenNothingElse: 'Used when nothing else is stated.', note: 'Note', caution: 'Caution', warning: 'Warning',
    title: 'Title', owner: 'Owner', issuer: 'Issuer', number: 'Number', revision: 'Revision', revisionWord: 'revision', date: 'Date', status: 'Status', size: 'Size', to: 'to', by: 'by',
    signed: 'signed', inForceFrom: 'in force from', contents: 'Contents', figures: 'Figures', tables: 'Tables', page: 'Page', of: 'of',
    history: 'Revision history', approvals: 'Approvals', prepared: 'Prepared', reviewed: 'Reviewed', checked: 'Checked', approved: 'Approved', name: 'Name', change: 'Change',
    notInFile: 'The figure is not in this file.', restsOn: 'Rests on',
    status_draft: 'Draft', 'status_in-review': 'In review', status_released: 'Released', status_superseded: 'Superseded', status_withdrawn: 'Withdrawn',
    'status_as-received': 'As received', status_archived: 'Archived', status_live: 'Live', status_obsolete: 'Obsolete',
    state_accepted: 'Accepted', state_proposed: 'Proposed', state_rejected: 'Rejected', state_superseded: 'Superseded',
    shall: 'shall', should: 'should', may: 'may', be: 'be', atMost: 'at most', atLeast: 'at least', below: 'below', above: 'above',
  },
  sv: {
    table: 'Tabell', figure: 'Figur', equation: 'Ekvation', appliesWhen: 'Gäller när', usedWhenNothingElse: 'Används när inget annat anges.', note: 'Not', caution: 'Observera', warning: 'Varning',
    title: 'Titel', owner: 'Ägare', issuer: 'Utfärdare', number: 'Nummer', revision: 'Revision', revisionWord: 'revision', date: 'Datum', status: 'Status', size: 'Format', to: 'till', by: 'av',
    signed: 'undertecknat', inForceFrom: 'gäller från', contents: 'Innehåll', figures: 'Figurer', tables: 'Tabeller', page: 'Sida', of: 'av',
    history: 'Revisionshistorik', approvals: 'Godkännanden', prepared: 'Upprättad', reviewed: 'Granskad', checked: 'Kontrollerad', approved: 'Godkänd', name: 'Namn', change: 'Ändring',
    notInFile: 'Figuren finns inte i den här filen.', restsOn: 'Vilar på',
    status_draft: 'Utkast', 'status_in-review': 'Under granskning', status_released: 'Fastställd', status_superseded: 'Ersatt', status_withdrawn: 'Indragen',
    'status_as-received': 'Som mottagen', status_archived: 'Arkiverad', status_live: 'Levande', status_obsolete: 'Utgången',
    state_accepted: 'Beslutat', state_proposed: 'Föreslaget', state_rejected: 'Avslaget', state_superseded: 'Ersatt',
    shall: 'ska', should: 'bör', may: 'får', be: 'vara', atMost: 'högst', atLeast: 'minst', below: 'under', above: 'över',
  },
};

const MONTHS = {
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
  sv: ['januari', 'februari', 'mars', 'april', 'maj', 'juni', 'juli', 'augusti', 'september', 'oktober', 'november', 'december'],
};

/** The base of a language code: "sv-SE" -> "sv". */
export const baseOf = code => String(code || 'en').toLowerCase().split('-')[0];

/** The page's words in one language: w('table'), w.status('draft'), w.date('2026-12-18'). A word missing in that language is the English one. */
export function pageWords(code) {
  const own = PAGE_WORDS[baseOf(code)] || {}, months = MONTHS[baseOf(code)] || MONTHS.en;
  const w = key => own[key] ?? PAGE_WORDS.en[key] ?? key;
  w.code = baseOf(code);
  w.status = value => value ? (own[`status_${value}`] ?? PAGE_WORDS.en[`status_${value}`] ?? value[0].toUpperCase() + value.slice(1)) : '';
  w.state = value => value ? (own[`state_${value}`] ?? PAGE_WORDS.en[`state_${value}`] ?? value[0].toUpperCase() + value.slice(1)) : '';
  w.date = text => {   // 2026-04-28T09:10 as "28 April 2026, 09:10" / "28 april 2026, 09:10": the time as written, not moved to the reader's zone
    const found = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}:\d{2}))?/.exec(text || '');
    if (!found || !months[found[2] - 1]) return text || '';
    return `${Number(found[3])} ${months[found[2] - 1]} ${found[1]}${found[4] ? `, ${found[4]}` : ''}`;
  };
  return w;
}
