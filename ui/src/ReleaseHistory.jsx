import React, { useEffect, useRef, useState } from 'react';
import { History, X } from 'lucide-react';
import { api } from './model.js';

const filters = [
  ['all', 'All releases'],
  ['main', 'Stable'],
  ['experimental', 'Experimental'],
  ['unreleased', 'Unreleased'],
];
const channels = { main: 'Stable', experimental: 'Experimental', unreleased: 'Unreleased' };

function Change({ text }) {
  return text.split(/(`[^`]+`)/g).map((part, index) =>
    part.startsWith('`') && part.endsWith('`') ? <code key={index}>{part.slice(1, -1)}</code> : part);
}

export default function ReleaseHistory() {
  const dialog = useRef(null);
  const request = useRef(null);
  const [history, setHistory] = useState(null);
  const [filter, setFilter] = useState('all');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => () => request.current?.abort(), []);

  async function load() {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setLoading(true);
    setError('');
    try {
      const data = await api('/api/releases', { signal: controller.signal });
      if (!controller.signal.aborted) setHistory(data);
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure.message);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  const releases = history?.releases.filter(entry => filter === 'all' || entry.channel === filter) || [];
  return <>
    <button type="button" className="button secondary" title="Release history" aria-label="Release history"
      onClick={() => { dialog.current.showModal(); load(); }}>
      <History size={16} /><span>Release history</span>
    </button>
    <dialog ref={dialog} className="modal release-history" aria-labelledby="release-history-title">
      <div className="modal-heading">
        <div>
          <h2 id="release-history-title">Release history</h2>
          {history && <span>
            Current version v{history.build.version} · {channels[history.build.channel]}
            {history.build.branch && ` · ${history.build.branch}`}
            {history.build.commit && ` · ${history.build.commit}`}
          </span>}
        </div>
        <form method="dialog">
          <button className="icon-button" aria-label="Close release history" autoFocus><X size={16} /></button>
        </form>
      </div>
      <div className="modal-body">
        <div className="release-history-filters" role="group" aria-label="Filter releases">
          {filters.map(([id, label]) => <button type="button" key={id} aria-pressed={id === filter}
            className={`button ${id === filter ? 'primary' : 'secondary'}`} onClick={() => setFilter(id)}>{label}</button>)}
        </div>
        {loading && <p role="status">Loading release history…</p>}
        {error && <div role="alert"><p>{error}</p><button className="button secondary" onClick={load}>Retry</button></div>}
        {history && !loading && !error && (releases.length ? releases.map(entry =>
          <article key={entry.version}>
            <div className="release-history-entry">
              <h3>{entry.channel === 'unreleased' ? entry.version : `v${entry.version}`}</h3>
              {entry.date && <time dateTime={entry.date}>{entry.date}</time>}
              {entry.date && <span>{channels[entry.channel]}</span>}
              {entry.version === history.build.version && <span>Current version</span>}
            </div>
            <ul>{entry.changes.map((change, index) => <li key={index}><Change text={change} /></li>)}</ul>
          </article>) : <p>No entries in this category.</p>)}
      </div>
    </dialog>
  </>;
}
