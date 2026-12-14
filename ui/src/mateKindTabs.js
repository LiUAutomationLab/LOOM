// The Mate panel's Kind row as tabs (Audit AS-001 round 3, 2026-12-09): Standard, Advanced and Mechanical, as a CAD Mate command groups them.
// Each kind of the Mate split button says its tab (commandMap.js); a kind may be a class with an input written in (Symmetric is Constrain with
// kind "symmetric"), so the kind shown is found from the class and that input together.
export const TAB_ORDER = ['Standard', 'Advanced', 'Mechanical'];
const plain = text => String(text ?? '').trim().replace(/^"|"$/g, '');

// The tabs the kinds use, in their usual order.
export function kindTabs(kinds = []) {
  const used = new Set(kinds.map(kind => kind.tab).filter(Boolean));
  return TAB_ORDER.filter(tab => used.has(tab));
}

// The kind the panel is on: the one of this class whose written inputs the values have, else the first of this class.
export function currentKind(kinds = [], cls = '', values = {}) {
  const mine = kinds.filter(kind => kind.class === cls);
  return mine.find(kind => kind.bindings && Object.entries(kind.bindings).every(([port, text]) => plain(values[port]) === plain(text)))
    || mine.find(kind => !kind.bindings || Object.keys(kind.bindings).every(port => values[port] === undefined || values[port] === ''))
    || mine[0] || null;
}

// The kinds of a tab.
export const kindsIn = (kinds = [], tab) => kinds.filter(kind => kind.tab === tab);
