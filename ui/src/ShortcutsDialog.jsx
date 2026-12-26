import React, { useMemo, useState } from 'react';
import { Search, X } from 'lucide-react';
import { t } from './i18n/index.js';

// `rows`: the commands that have keys now, with the user's own bindings: [{ keys: 'F6', label, text, group }].
// A cheat sheet: tabs (All, General, View, Window, Features), a search box, headings for each group and a card for each key. The long
// explanation of a command is the card's hover tip, so the whole list reads at a glance.
const TABS = ['All', 'General', 'View', 'Window', 'Features'];
const VIEWISH = /\bview\b|zoom|fit/i;
const WINDOWISH = /model tab|model library|side panel/i;   // the top bar's tabs and panels
export const categoryOf = row => (WINDOWISH.test(row.label) ? 'Window' : VIEWISH.test(row.label) && !/^Insert /.test(row.label) ? 'View' : (row.group || 'General') === 'General' ? 'General' : 'Features');

export default function ShortcutsDialog({ rows = [], onClose }) {
  const [tab, setTab] = useState('All'), [query, setQuery] = useState('');
  const all = useMemo(() => [{ keys: 'Esc', label: 'Close', text: 'Close the palette, a dialog or the start screen', group: 'General' }, ...rows].map(row => ({ ...row, category: categoryOf(row) })), [rows]);
  const needle = query.trim().toLowerCase();
  const shown = all.filter(row => (tab === 'All' || row.category === tab) && (!needle || `${row.label} ${row.keys} ${row.text || ''}`.toLowerCase().includes(needle)));
  const groups = [];
  for (const row of shown) {
    const name = row.category === 'Features' ? row.group : row.category;
    let group = groups.find(item => item.name === name);
    if (!group) { group = { name, rows: [] }; groups.push(group); }
    group.rows.push(row);
  }
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal shortcuts-dialog" role="dialog" aria-modal="true" aria-labelledby="shortcuts-title" onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="shortcuts-title">{t('Keyboard shortcuts')}</h2><button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="shortcut-tools">
        <div className="shortcut-tabs" role="tablist" aria-label={t('Kinds of shortcut')}>{TABS.map(name => <button type="button" role="tab" key={name} aria-selected={tab === name} className={tab === name ? 'on' : ''} onClick={() => setTab(name)}>{name}</button>)}</div>
        <label className="shortcut-search"><Search size={13} aria-hidden="true" /><input type="search" autoFocus aria-label={t('Search shortcuts')} placeholder={t('Search shortcuts')} value={query} spellCheck={false} onChange={event => setQuery(event.target.value)} /></label>
      </div>
      <div className="modal-body shortcut-sheet">
        {groups.map(group => <section key={group.name}><h3>{group.name}</h3>
          <div className="shortcut-cards">{group.rows.map(row => <div className="shortcut-card" key={row.label + row.keys} title={row.text ? `${row.label}: ${row.text}` : row.label}>
            <span className="shortcut-keys">{row.keys.split(' / ').map(key => <kbd key={key}>{key}</kbd>)}</span><span className="shortcut-name">{row.label}</span></div>)}</div></section>)}
        {!groups.length && <p className="dialog-hint" role="status">{t('No shortcut matches “{query}”.', { query: query })}</p>}
        <p><button type="button" className="button" title={t('Open Preferences, Shortcuts')} onClick={() => { onClose(); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'preferences:shortcuts' } })); }}>{t('Change shortcuts')}</button></p>
      </div>
    </div>
  </div>;
}
