import React, { useEffect, useRef, useState } from 'react';
import { Check, FileText, FolderInput, MessageSquare, Pencil, Pin, PinOff, Plus, Search, Trash2, X } from 'lucide-react';
import { api } from '../model.js';
import { groupThreads, historyLine } from './threads.js';
import { t } from '../i18n/index.js';

// The Conversations pop-over: search every conversation (this file, this project or all projects), and pin, rename, group or delete one.
// A result in another file opens that file with the conversation (the panel of that file picks it up from sessionStorage).
export default function HistoryPop({ excluded = false, project, sourcePath, threads, setThreads, threadId, pending, onChoose, onRemove, onError }) {
  const [query, setQuery] = useState(''), [scope, setScope] = useState('project'), [results, setResults] = useState(null);
  const [editing, setEditing] = useState(null);   // { id, field: 'title' | 'folder', value }
  const searchRef = useRef(null);
  useEffect(() => { searchRef.current?.focus(); }, []);
  useEffect(() => {
    const text = query.trim();
    if (text.length < 2) { setResults(null); return undefined; }
    const controller = new AbortController();
    const timer = setTimeout(() => api('/api/chat/search', { method: 'POST', signal: controller.signal, body: JSON.stringify({ project, source_path: sourcePath, query: text, scope }) })
      .then(value => setResults(value.results)).catch(failure => { if (failure.name !== 'AbortError') onError?.(failure.message); }), 220);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [query, scope, project, sourcePath]);

  const update = async (id, change) => {
    try {
      const saved = await api('/api/chat/thread', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: id, ...change }) });
      setThreads(current => current.map(item => item.thread_id === id ? { ...item, ...saved } : item)
        .sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned))));
    } catch (failure) { onError?.(failure.message); }
  };
  const commit = () => {
    if (!editing) return;
    const value = editing.value.trim();
    if (editing.field === 'title' && !value) { setEditing(null); return; }
    update(editing.id, { [editing.field]: value });
    setEditing(null);
  };
  const keys = event => {
    if (event.key === 'Enter') { event.preventDefault(); commit(); }
    if (event.key === 'Escape') { event.preventDefault(); event.nativeEvent.stopPropagation(); setEditing(null); }   // close the field, not the pop-over
  };
  const open = row => {
    if (row.source_path === sourcePath && row.project_id === project) { onChoose(row.thread_id); return; }
    sessionStorage.setItem(`mt-chat:${row.project_id}:${row.source_path}`, row.thread_id);
    window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: row.source_path } }));
    // a file already open in a tab keeps its chat mounted and does not read sessionStorage again: its chat opens the thread on this
    window.dispatchEvent(new CustomEvent('mt-chat-open-thread', { detail: { path: row.source_path, project: row.project_id, thread_id: row.thread_id } }));
  };
  const folders = [...new Set(threads.map(item => item.folder).filter(Boolean))].sort();
  const fileName = path => path.split('/').pop().replace(/\.mt$/, '');

  const row = item => {
    const edit = editing?.id === item.thread_id ? editing : null;
    if (edit) return <div key={item.thread_id} className="mtc-row on mtc-edit-row">
      <input autoFocus aria-label={edit.field === 'title' ? t('Conversation name') : t('Group name (empty: no group)')} list={edit.field === 'folder' ? 'mtc-folders' : undefined}
        placeholder={edit.field === 'title' ? t('Name') : t('Group, or empty for none')} value={edit.value} maxLength={edit.field === 'title' ? 120 : 60}
        onChange={event => setEditing({ ...edit, value: event.target.value })} onKeyDown={keys} onBlur={commit} />
      <button type="button" className="mtc-tool" aria-label={t('Save')} onMouseDown={event => event.preventDefault()} onClick={commit}><Check size={13} /></button>
    </div>;
    return <div key={item.thread_id} className={`mtc-row ${item.thread_id === threadId ? 'on' : ''}`}>
      <button type="button" className="mtc-row-main" disabled={pending} onClick={() => onChoose(item.thread_id)} title={item.title}>
        {item.pinned ? <Pin size={13} aria-label={t('Pinned')} /> : <MessageSquare size={14} aria-hidden="true" />}<span>{item.title?.slice(0, 80) || t('Conversation')}<small className="mtc-row-sub">{historyLine(item)}</small></span></button>
      <span className="mtc-row-tools">
        <button type="button" className="mtc-tool" title={item.pinned ? t('Unpin') : t('Pin to the top')} aria-label={`${item.pinned ? 'Unpin' : 'Pin'} ${item.title?.slice(0, 40) || 'conversation'}`} onClick={() => update(item.thread_id, { pinned: !item.pinned })}>{item.pinned ? <PinOff size={13} /> : <Pin size={13} />}</button>
        <button type="button" className="mtc-tool" title={t('Rename')} aria-label={`Rename ${item.title?.slice(0, 40) || 'conversation'}`} onClick={() => setEditing({ id: item.thread_id, field: 'title', value: item.title || '' })}><Pencil size={13} /></button>
        <button type="button" className="mtc-tool" title={t('Move to a group')} aria-label={`Move ${item.title?.slice(0, 40) || 'conversation'} to a group`} onClick={() => setEditing({ id: item.thread_id, field: 'folder', value: item.folder || '' })}><FolderInput size={13} /></button>
        <button type="button" className="mtc-tool" title={t('Delete this conversation')} aria-label={`Delete ${item.title?.slice(0, 40) || 'conversation'}`} disabled={pending} onClick={() => onRemove(item.thread_id)}><Trash2 size={13} /></button>
      </span>
    </div>;
  };

  return <div className="mtc-pop mtc-history" role="dialog" aria-label={t('Conversations')}>
    <div className="mtc-history-search">
      <Search size={13} aria-hidden="true" />
      <input ref={searchRef} type="search" aria-label={t('Search conversations')} placeholder={t('Search conversations')} value={query} onChange={event => setQuery(event.target.value)}
        onKeyDown={event => { if (event.key === 'Escape' && query) { event.preventDefault(); event.nativeEvent.stopPropagation(); setQuery(''); } }} />
      <select aria-label={t('Where to search')} value={scope} onChange={event => setScope(event.target.value)}>
        <option value="file">{t('File')}</option><option value="project">{t('Project')}</option><option value="all">{t('All')}</option></select>
    </div>
    <datalist id="mtc-folders">{folders.map(name => <option key={name} value={name} />)}</datalist>
    {results ? <>
      {results.length === 0 && <p className="mtc-dim mtc-pad">{t('Nothing found for “')}{query.trim()}”.</p>}
      {results.map((hit, i) => <React.Fragment key={hit.thread_id}>
        {hit.found_in === 'meaning' && results[i - 1]?.found_in !== 'meaning' && <h4 className="mtc-group-head" title={t('Found by meaning: they use other words')}>{t('About the same thing')}</h4>}
        <button type="button" className={`mtc-row mtc-hit ${hit.thread_id === threadId ? 'on' : ''}`} disabled={pending} onClick={() => open(hit)}>
        <span><strong>{hit.title?.slice(0, 70) || t('Conversation')}</strong>
          {(hit.source_path !== sourcePath || hit.project_id !== project) && <em><FileText size={11} aria-hidden="true" />{scope === 'all' ? `${hit.project_id} / ` : ''}{fileName(hit.source_path)}</em>}
          {hit.found_in !== 'title' && hit.found_in !== 'meaning' && <small>{hit.snippet}</small>}</span>
      </button></React.Fragment>)}
    </> : <>
      <button type="button" className={`mtc-row ${threadId ? '' : 'on'}`} disabled={pending} title={pending ? t('Stop the answer first') : undefined} onClick={() => onChoose('')}><Plus size={14} /><span>{t('New chat')}</span></button>
      {threads.length === 0 && <p className="mtc-dim mtc-pad">{excluded ? t('This project is turned off for the assistant, so its conversations are not shown. Turn it on under the chat to see them.') : t('No earlier conversations for this file.')}</p>}
      {groupThreads(threads).map(group => <div key={group.key} role="group" aria-label={group.label}>
        {group.label && <h4 className="mtc-group-head">{group.label}{group.folder && <button type="button" className="mtc-tool" title={t('Ungroup these conversations')} aria-label={t('Ungroup {label}', { label: group.label })}
          onClick={() => group.items.forEach(item => update(item.thread_id, { folder: '' }))}><X size={11} /></button>}</h4>}
        {group.items.map(row)}
      </div>)}
      {threads.length > 1 && <button type="button" className="mtc-row mtc-danger" disabled={pending} onClick={() => onRemove(null, true)}><Trash2 size={14} /><span>{t('Delete all conversations')}</span></button>}
    </>}
  </div>;
}
