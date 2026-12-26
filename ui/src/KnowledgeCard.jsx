import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, Bookmark, Check, FileSymlink, Pencil, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { canReview, cardCommand, cardGroups } from './knowledgeMarks.js';
import { t } from './i18n/index.js';

// What the bookmark on a feature says (2026-11-24): each knowledge object on it as name = value, what governs it, how far it is trusted, and what is wrong with it,
// with Edit and Mark reviewed on each. What a part carries is shown here too and changed where it lives: the card says which file an edit writes (the part's, so
// every placement of the part gets it). KnowledgeList is the list; KnowledgeCard puts it in a popover beside the mark; the Inspector shows the same list inline.

// The objects come from the open text or a part's file: ask again, and wait (up to 10 s) for the new list, so a card never shows the old value after Save.
const changed = () => new Promise(resolve => {
  const done = () => { window.removeEventListener('mt-knowledge-data', done); window.clearTimeout(timer); resolve(); };
  const timer = window.setTimeout(done, 10000);
  window.addEventListener('mt-knowledge-data', done);
  window.dispatchEvent(new CustomEvent('mt-knowledge-changed'));
});

function Row({ row, run, onError, onDone }) {
  const [editing, setEditing] = useState(false), [busy, setBusy] = useState(false);
  const startText = row.value != null ? (row.isString ? row.valueText.slice(1, -1) : row.valueText) : row.statement;
  const [draft, setDraft] = useState(startText);
  useEffect(() => { if (!editing) setDraft(startText); }, [startText, editing]);
  const go = async change => {
    setBusy(true);
    try { const [command, params] = cardCommand(row, change); await run(command, params); await changed(); setEditing(false); onDone?.(); }
    catch (failure) { onError?.(failure.message); }
    finally { setBusy(false); }
  };
  const save = () => go(row.value != null ? { value: draft } : { statement: draft });
  const meta = [row.governedBy.length ? `governed by ${row.governedBy.join(', ')}` : '', row.trustWord, row.how && row.how !== 'typed' ? `${row.how}${row.author ? ` by ${row.author}` : ''}${row.recorded ? `, ${row.recorded}` : ''}` : ''].filter(Boolean);
  return <div className={`kcard-row${row.warnings.length ? ' kcard-trouble' : ''}`} data-knowledge-item={row.id}>
    {editing
      ? <form className="kcard-edit" onSubmit={event => { event.preventDefault(); save(); }}>
        <label><span>{row.id}</span><input autoFocus value={draft} aria-label={`${row.id} ${row.value != null ? 'value' : 'text'}`} spellCheck={false} onChange={event => setDraft(event.target.value)}
          onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); setEditing(false); } }} /></label>
        <button type="submit" className="button primary" disabled={busy || draft === startText}>{t('Save')}</button>
        <button type="button" className="button" disabled={busy} onClick={() => setEditing(false)}>{t('Cancel')}</button>
      </form>
      : <div className="kcard-line">
        <span className="kcard-kind">{row.kind}</span>
        {row.value != null ? <><b className="kcard-name">{row.id}</b><span className="kcard-eq">=</span><span className="kcard-value">{row.text || t('(empty)')}</span></> : <span className="kcard-text">{row.text || row.id}</span>}
        <span className="kcard-actions">
          {canReview(row) && <button type="button" className="icon-button" title={t('Mark reviewed: you have checked it')} aria-label={t('Mark {id} reviewed', { id: row.id })} disabled={busy} onClick={() => go({ review: 'reviewed' })}><Check size={13} /></button>}
          {row.editable && <button type="button" className="icon-button" title={t('Edit {id}', { id: row.id })} aria-label={t('Edit {id}', { id: row.id })} disabled={busy} onClick={() => setEditing(true)}><Pencil size={12} /></button>}
        </span>
      </div>}
    {!editing && meta.length > 0 && <div className="kcard-meta">{row.value == null && <span>{row.id}</span>}{meta.map(item => <span key={item}>{item}</span>)}</div>}
    {!editing && row.warnings.map(message => <div className="kcard-warning" key={message} role="note"><AlertTriangle size={12} aria-hidden="true" />{message}</div>)}
  </div>;
}

export function KnowledgeList({ element, data, run, onError, onOpenPart, onDone }) {
  const groups = cardGroups(element, data);
  if (!groups.length) return null;
  return <div className="kcard-list">{groups.map(group => <section className="kcard-group" key={group.file || 'own'}>
    <header><span>{group.group === 'own' ? t('Written on this feature') : t('Carried by the part {part}', { part: group.part })}</span>
      {group.group === 'part' && onOpenPart && <button type="button" className="icon-button" title={t('Open {part} in its own tab', { part: group.part })} aria-label={t('Open {part}', { part: group.part })} onClick={() => onOpenPart(group.file)}><FileSymlink size={13} /></button>}</header>
    {group.rows.map(row => <Row key={`${group.file}:${row.id}`} row={row} run={run} onError={onError} onDone={onDone} />)}
    {group.group === 'part' && <footer>{t('Saves')} {group.part}.mt at once, for every placement. <InfoTip about="saving">{t('A backup of the file is kept.')}</InfoTip></footer>}
  </section>)}</div>;
}

// The popover a bookmark opens: beside the mark, closed by Escape or a click elsewhere.
export default function KnowledgeCard({ element, anchor, data, run, onError, onClose, onOpenPart, onShowGroup }) {
  const box = useRef(null);
  useEffect(() => {
    const away = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !event.target.closest?.('.kcard, .browser-knowledge-mark')) onClose(); };
    window.addEventListener('keydown', away); window.addEventListener('pointerdown', away);
    return () => { window.removeEventListener('keydown', away); window.removeEventListener('pointerdown', away); };
  }, [onClose]);
  const left = Math.min((anchor?.right ?? 40) + 10, Math.max(8, window.innerWidth - 392)), top = Math.max(8, Math.min(anchor?.top ?? 80, window.innerHeight - 160));
  return createPortal(<div className="kcard" ref={box} role="dialog" aria-label={t('Knowledge on {element}', { element: element })} style={{ left, top, maxHeight: `calc(100vh - ${Math.round(top)}px - 12px)` }}>
    <div className="kcard-head"><Bookmark size={14} aria-hidden="true" /><strong>{t('Knowledge on {element}', { element: element })}</strong>
      {onShowGroup && <button type="button" className="link-button" onClick={() => { onShowGroup(); onClose(); }}>{t('In the Knowledge group')}</button>}
      <button type="button" className="icon-button" aria-label={t('Close')} onClick={onClose}><X size={13} /></button></div>
    <KnowledgeList element={element} data={data} run={run} onError={onError} onOpenPart={file => { onOpenPart?.(file); onClose(); }} />
    {!cardGroups(element, data).length && <p className="kcard-empty">{t('Nothing is recorded on this feature any more.')}</p>}
  </div>, document.body);
}
