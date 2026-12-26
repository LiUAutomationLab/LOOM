import React, { useEffect, useMemo, useState } from 'react';
import { Search, X } from 'lucide-react';
import { api } from './model.js';
import { commandKeys } from './commandMap.js';
import { buildReference, filterReference } from './commandReference.js';
import './featureGuide.css';
import { t } from './i18n/index.js';

const KINDS = ['All', 'Feature', 'Studio'];
const ask = command => api('/api/library/command', { method: 'POST', body: JSON.stringify({ command, params: {} }) });

// Ctrl+K "Command reference": every command of the app, searchable, with the values each takes. Features come from the library catalog, studio commands from
// the server's own list (`commands.list`), so the page is never behind the code.
export default function CommandReference({ onClose }) {
  const [catalog, setCatalog] = useState(null), [commands, setCommands] = useState(null), [error, setError] = useState('');
  const [query, setQuery] = useState(''), [kind, setKind] = useState('All');
  useEffect(() => {
    let cancelled = false;
    ask('module.catalog').then(result => { if (!cancelled) setCatalog(result.classes || []); }).catch(failure => { if (!cancelled) { setCatalog([]); setError(failure.message); } });
    ask('commands.list').then(result => { if (!cancelled) setCommands(result.commands || []); }).catch(failure => { if (!cancelled) { setCommands([]); setError(failure.message); } });
    return () => { cancelled = true; };
  }, []);
  const rows = useMemo(() => {
    const keys = {};
    for (const [key, action] of Object.entries(commandKeys(catalog || []))) if (action.startsWith('insert:')) keys[action.slice(7)] = key.toUpperCase();
    return buildReference({ commands: commands || [], catalog: catalog || [], keys });
  }, [catalog, commands]);
  const shown = useMemo(() => filterReference(rows, query, kind), [rows, query, kind]);
  const loading = catalog === null || commands === null;
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal command-reference-dialog" role="dialog" aria-modal="true" aria-labelledby="command-reference-title" style={{ width: 'min(960px, 94vw)', maxHeight: '88vh', display: 'flex', flexDirection: 'column' }}
      onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="command-reference-title">{t('Command reference')}</h2><button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="command-reference">
        <header>
          <Search size={14} aria-hidden="true" />
          <input type="search" autoFocus aria-label={t('Search commands')} placeholder={t('Search by name, value or what it does')} value={query} spellCheck={false} onChange={event => setQuery(event.target.value)} />
          <span role="tablist" aria-label={t('Kinds of command')}>{KINDS.map(name => <button type="button" role="tab" key={name} aria-selected={kind === name} className={`module-word${kind === name ? ' on' : ''}`} onClick={() => setKind(name)}>{name}</button>)}</span>
          <small>{loading ? t('Loading…') : t('{length} of {length2}', { length: shown.length, length2: rows.length })}</small>
        </header>
        {error && <p role="alert" className="three-group-error">{error}</p>}
        <div className="cr-list">
          <table aria-label={t('Commands')}>
            <thead><tr><th>{t('Command')}</th><th>{t('What it does')}</th><th>{t('Values')}</th></tr></thead>
            <tbody>{shown.map(row => <tr key={`${row.kind}:${row.id}`}>
              <td><b>{row.name}</b>{row.key && <> <kbd>{row.key}</kbd></>}<br /><small>{row.kind}{row.group ? ` · ${row.group}` : ''}</small></td>
              <td>{row.summary}{row.outputs.length > 0 && <><br /><small>gives {row.outputs.join(', ')}</small></>}</td>
              <td>{row.values.length ? row.values.map(text => <div key={text}><code>{text}</code></div>) : <small>none</small>}</td>
            </tr>)}</tbody>
          </table>
          {!loading && shown.length === 0 && <p>{t('No command matches "{query}".', { query: query })}</p>}
        </div>
      </div>
    </div>
  </div>;
}
