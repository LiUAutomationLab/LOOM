import React, { useState } from 'react';
import { X } from 'lucide-react';
import { api } from './model.js';

export default function InterfaceImpact({ sourcePath, source, contentHash, onClose, onOpenSource, setNotice }) {
  const [report, setReport] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [reviewed, setReviewed] = useState(null);
  const [editing, setEditing] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [version, setVersion] = useState(null);
  const request = { source_path: sourcePath, source, content_hash: contentHash };
  const stale = reviewed && (reviewed.source !== source || reviewed.drafts !== drafts);

  async function check() {
    setBusy('check');
    setError('');
    try {
      const result = await api('/api/library/interface-impact', {
        method: 'POST', body: JSON.stringify({ ...request, drafts }),
      });
      setReport(result);
      setReviewed({ source, drafts });
    } catch (failure) { setError(failure.message); }
    finally { setBusy(''); }
  }

  async function openDraft(path) {
    if (editing === path) { setEditing(''); return; }
    setError('');
    if (Object.hasOwn(drafts, path)) { setEditing(path); return; }
    setBusy('draft');
    try {
      const file = await api('/api/library/source?path=' + encodeURIComponent(path));
      setDrafts(current => ({ ...current, [path]: file.source }));
      setEditing(path);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(''); }
  }

  async function createVersion() {
    setBusy('version');
    setError('');
    try {
      const result = await api('/api/library/interface-version', { method: 'POST', body: JSON.stringify(request) });
      setVersion(result);
      setNotice('Created ' + result.entry.name + '.');
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: result.source_path } }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(''); }
  }

  return <div className="modal-backdrop">
    <section className="modal interface-impact" role="dialog" aria-modal="true" aria-labelledby="interface-impact-title"
      onKeyDown={event => { if (event.key === 'Escape' && !busy) onClose(); }}>
      <div className="modal-heading">
        <h2 id="interface-impact-title">Interface impact</h2>
        <button type="button" className="icon-button" title="Close impact preview" autoFocus disabled={Boolean(busy)} onClick={onClose}><X size={16} /></button>
      </div>
      <div className="modal-body">
        <p>Check the interface draft against the MTs that depend on it. You can edit or paste their MT source here and recheck it. These drafts are discarded when you close the panel.</p>
        {error && <p className="handoff-problems" role="alert">{error}</p>}
        {stale && <p role="status">Drafts changed. Recheck to refresh the results.</p>}
        {report && <>
          <div>
            <strong>Port changes</strong>
            {report.changes.length ? <ul>{report.changes.map(({ direction, name, before, after }) =>
              <li key={direction + name}>{direction} <code>{name}</code> · {before && after ? `${before} → ${after}`
                : before ? `Removed ${before}` : `Added ${after}`}</li>)}</ul>
              : <p>No changes to port names, directions, or types.</p>}
          </div>
          {report.models.length > 0 && <div>
            <strong>Affected MTs</strong>
            <ul className="interface-impact-models">{report.models.map(row => <li key={row.source_path}>
              <div className="interface-impact-row">
                <div><strong>{row.source_path.split('/').at(-1)}</strong>
                  <small className="library-path">{row.source_path}</small>
                  <span>Compilation {row.compilation.toLowerCase()} · Geometry {row.geometry.toLowerCase()}{row.draft ? ' · Draft checked' : ''}</span>
                </div>
                <button type="button" className="button secondary" disabled={Boolean(busy)} onClick={() => openDraft(row.source_path)}>
                  {editing === row.source_path ? 'Hide draft' : 'Edit draft'}
                </button>
              </div>
              <details><summary>Dependencies</summary><ul>{row.references.map(link =>
                <li key={link.kind + link.path}>{link.kind} · {link.path}</li>)}</ul></details>
              {row.diagnostics.map(message => <pre key={message}>{message}</pre>)}
              {editing === row.source_path && <>
                <textarea aria-label={`Draft for ${row.source_path}`} spellCheck={false} className="handoff-response"
                  disabled={Boolean(busy)} value={drafts[row.source_path]}
                  onChange={event => setDrafts(current => ({ ...current, [row.source_path]: event.target.value }))} />
                <button type="button" className="button secondary" disabled={Boolean(busy)} onClick={() =>
                  navigator.clipboard.writeText(drafts[row.source_path]).then(() => setNotice('MT draft copied.'))
                    .catch(failure => setError(failure.message))}>Copy draft</button>
              </>}
            </li>)}</ul>
          </div>}
          {report.changes.length > 0 && report.models.length === 0 && <p>The library graph found no dependent MTs.</p>}
        </>}
        {version && <p role="status">Created {version.source_path}.{' '}
          <button type="button" className="button secondary" onClick={() => onOpenSource(version.source_path)}>Open version</button></p>}
      </div>
      <div className="modal-actions">
        <button type="button" className="button secondary" title="Save the interface draft as a new version in the same folder"
          disabled={Boolean(busy) || !source || Boolean(version)} onClick={createVersion}>{busy === 'version' ? 'Creating…' : 'Create new interface version'}</button>
        <button type="button" className="button primary" disabled={Boolean(busy) || !source} onClick={check}>
          {busy === 'check' ? 'Checking…' : report ? 'Recheck impact' : 'Preview impact'}
        </button>
      </div>
    </section>
  </div>;
}
