import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ChevronLeft, ChevronRight, X } from 'lucide-react';
import ChatMarkdown from './chat/ChatMarkdown.jsx';
import { fileTitle, fileUrl, localLink, picturesBeside, readable } from './libraryFiles.js';
import './chat/chatCards.css';   // how ChatMarkdown's tables and code look
import './libraryFileView.css';
import { t } from './i18n/index.js';

// A picture or a text document of a project, opened from the Library to look at: a picture as large as the window with the folder's other
// pictures before and after it, a text document as a page. Nothing is changed from here.
export default function LibraryFileView({ file, files, onOpen, onClose }) {
  const box = useRef(null), [text, setText] = useState(null), [error, setError] = useState('');
  const pictures = picturesBeside(file, files), at = pictures.findIndex(row => row.path === file.path);
  const step = by => { if (pictures.length > 1) onOpen(pictures[(at + by + pictures.length) % pictures.length]); };
  useEffect(() => {   // the keys work at once, and where you were in the Library is kept for when it closes
    const before = document.activeElement;
    box.current?.focus();
    return () => before?.focus?.();
  }, []);
  useEffect(() => {
    setText(null); setError('');
    if (file.kind !== 'text') return undefined;
    let live = true;
    fetch(fileUrl(file.path)).then(async reply => {
      if (!reply.ok) throw new Error((await reply.json().catch(() => ({}))).error || 'The file could not be read.');
      return reply.text();
    }).then(found => { if (live) setText(found); }).catch(failure => { if (live) setError(failure.message); });
    return () => { live = false; };
  }, [file.path, file.kind]);
  const keys = event => {
    event.stopPropagation();   // the model behind it does not hear them
    if (event.key === 'Escape') { event.preventDefault(); onClose(); }
    if (event.key === 'ArrowRight' && pictures.length) { event.preventDefault(); step(1); }
    if (event.key === 'ArrowLeft' && pictures.length) { event.preventDefault(); step(-1); }
    if (event.key !== 'Tab') return;   // Tab stays in the window
    const stops = [...box.current.querySelectorAll('button, a[href], summary, [tabindex="0"]')], first = stops[0], last = stops.at(-1);
    if (event.shiftKey ? document.activeElement === first || document.activeElement === box.current : document.activeElement === last) { event.preventDefault(); (event.shiftKey ? last : first)?.focus(); }
  };
  const links = { link: (part, key, label) => {
    const target = localLink(part.href);
    if (!target) return null;
    const found = files.find(row => row.path === target.path), name = target.path.split('/').pop();
    if (target.kind === 'picture' && found) return <button type="button" key={key} className="library-doc-picture" title={t('Open {name}', { name: name })} onClick={() => onOpen(found)}><img src={fileUrl(found.path)} alt={fileTitle(found)} loading="lazy" /></button>;
    if (found) return <button type="button" key={key} className="library-doc-link" title={t('Open {name}', { name: name })} onClick={() => onOpen(found)}>{label}</button>;
    if (/\.mt$/i.test(target.path)) return <button type="button" key={key} className="library-doc-link" title={t('Open {name}', { name: name })} onClick={() => { onClose(); window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: target.path } })); }}>{label}</button>;
    return <span key={key} title={t('{path} is not a file the Library can open', { path: target.path })}>{label}</span>;
  } };
  return createPortal(<div className="modal-backdrop library-file-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <section ref={box} tabIndex={-1} className={`library-file-view ${file.kind}`} role="dialog" aria-modal="true" aria-labelledby="library-file-title" onKeyDown={keys}>
      <header>
        <h2 id="library-file-title" title={file.path}>{fileTitle(file)}</h2>
        {pictures.length > 1 && <span className="library-file-count">{at + 1} of {pictures.length}</span>}
        <button type="button" className="icon-button" aria-label={t('Close')} title={t('Close (Esc)')} onClick={onClose}><X size={17} /></button>
      </header>
      {error ? <p className="library-file-error" role="alert">{error}</p>
        : file.kind === 'picture' ? <div className="library-file-picture">
          {pictures.length > 1 && <button type="button" className="icon-button" aria-label={t('Previous picture')} title={t('Previous picture (left arrow)')} onClick={() => step(-1)}><ChevronLeft size={20} /></button>}
          <img key={file.path} src={fileUrl(file.path)} alt={fileTitle(file)} onError={() => setError(`${file.name} could not be shown.`)} />
          {pictures.length > 1 && <button type="button" className="icon-button" aria-label={t('Next picture')} title={t('Next picture (right arrow)')} onClick={() => step(1)}><ChevronRight size={20} /></button>}
        </div>
        : <div className="library-doc" tabIndex={0} role="region" aria-label={fileTitle(file)}>{text === null ? <p>{t('Opening…')}</p> : <ChatMarkdown text={readable(text, file.path)} links={links} />}</div>}
    </section>
  </div>, document.body);
}
