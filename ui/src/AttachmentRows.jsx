// The Browser's Attachments section: the links and file paths kept with the model (the descriptor's `binder`, browserMarks.js).
// Rows look like the Knowledge rows: the title, then edit and remove at the right. Double-click a row, or its pencil, to change it;
// "Add link or file" opens the same small form. Notes left in the binder by older files are listed with a button that moves them to Knowledge.
import React, { useState } from 'react';
import { ArrowRight, Link2, Paperclip, Pencil, Plus, StickyNote, Trash2 } from 'lucide-react';
import { addBinderEntry, binderEntry, binderLabel, openableLink, removeBinderEntry, replaceBinderEntry } from './browserMarks.js';
import { t } from './i18n/index.js';

function EntryForm({ start, label, onSave, onCancel }) {
  const [draft, setDraft] = useState(start), [error, setError] = useState('');
  const save = event => {
    event.preventDefault();
    const made = binderEntry(draft.kind, draft.title, draft.target);
    if (made.error) { setError(made.error); return; }
    onSave(made.entry);
  };
  const note = draft.kind === 'note';
  return <form className="browser-attach-form" aria-label={label} onSubmit={save} onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); onCancel(); } }}>
    <select aria-label={t('Binder entry kind')} value={draft.kind} onChange={event => { setError(''); setDraft({ ...draft, kind: event.target.value }); }}>
      <option value="link">{t('Link')}</option><option value="file">{t('File path')}</option>{note && <option value="note">{t('Note')}</option>}</select>
    <input aria-label={t('Binder title')} placeholder={note ? t('Note') : t('Title')} autoFocus value={draft.title} spellCheck={false} onChange={event => setDraft({ ...draft, title: event.target.value })} />
    {!note && <input className="browser-attach-target" aria-label={t('Binder target')} placeholder={draft.kind === 'link' ? 'https://…' : 'C:\\path\\file.pdf'} value={draft.target}
      spellCheck={false} onChange={event => setDraft({ ...draft, target: event.target.value })} />}
    {error && <div className="browser-binder-error" role="alert">{error}</div>}
    <div className="browser-knowledge-actions">
      <button type="submit" aria-label={label === 'Add attachment' ? t('Add to the binder') : t('Save the attachment')}>{label === 'Add attachment' ? t('Add') : t('Save')}</button>
      <button type="button" onClick={onCancel}>{t('Cancel')}</button></div>
  </form>;
}

export function AttachmentRows({ binder, setBinder, onMoveNotes, onCopy }) {
  const [editing, setEditing] = useState(null), [adding, setAdding] = useState(false);
  const notes = binder.filter(entry => entry.kind === 'note').length;
  return <>
    {binder.map((entry, at) => {
      if (editing === at) return <EntryForm key={`edit:${at}`} label={t('Edit {title}', { title: entry.title })} start={entry}
        onSave={made => { setEditing(null); setBinder(replaceBinderEntry(binder, at, made)); }} onCancel={() => setEditing(null)} />;
      const Icon = entry.kind === 'note' ? StickyNote : entry.kind === 'link' ? Link2 : Paperclip;
      return <div className={`browser-row browser-attach${entry.kind === 'note' ? ' browser-muted' : ''}`} key={`${at}:${entry.title}`} data-binder={entry.kind}
        title={t('{value} Double-click to edit', { value: binderLabel(entry) })} onDoubleClick={() => { setAdding(false); setEditing(at); }}>
        <Icon size={12} aria-hidden="true" />
        <span className="browser-attach-text">
          {openableLink(entry) ? <a href={entry.target} target="_blank" rel="noopener noreferrer">{entry.title}</a> : entry.title}
          {entry.kind === 'file' && <button type="button" className="browser-link-button" title={t('Click to copy the path')} onClick={() => onCopy(entry.target)}>{entry.target}</button>}
        </span>
        <button type="button" className="icon-button" title={t('Edit')} aria-label={t('Edit {title}', { title: entry.title })} onClick={() => { setAdding(false); setEditing(at); }}><Pencil size={12} /></button>
        <button type="button" className="icon-button" title={t('Remove')} aria-label={t('Remove {title} from the attachments', { title: entry.title })} onClick={() => setBinder(removeBinderEntry(binder, at))}><Trash2 size={12} /></button>
      </div>;
    })}
    {notes > 0 && <div className="browser-attach-move">
      <span>{notes === 1 ? t('1 note') : t('{notes} notes', { notes: notes })}</span>
      <button type="button" className="button" title={t('Move the notes into the Knowledge section as Note objects; links and file paths stay here. Ctrl+Z puts them back.')}
        onClick={onMoveNotes}>{t('Move to Knowledge')}<ArrowRight size={12} aria-hidden="true" /></button></div>}
    {adding
      ? <EntryForm label={t('Add attachment')} start={{ kind: 'link', title: '', target: '' }} onSave={made => { setAdding(false); setBinder(addBinderEntry(binder, made)); }} onCancel={() => setAdding(false)} />
      : <button type="button" className="browser-row browser-action" aria-label={t('Add link or file')} onClick={() => { setEditing(null); setAdding(true); }}>
        <Plus size={12} aria-hidden="true" /><span>{binder.length ? t('Add link or file') : t('Add a link or file path that belongs with this model')}</span></button>}
  </>;
}
