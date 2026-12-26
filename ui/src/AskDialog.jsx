import React, { useState } from 'react';
import { X } from 'lucide-react';
import { t } from './i18n/index.js';

// Small in-app replacement for window.confirm / window.prompt, so questions look the same everywhere and
// work where native dialogs are blocked. With `value` defined it asks for text; otherwise it just confirms.
// `alternative`: { label, onSubmit } adds a second answer beside the main one (Suppress with dependents beside Suppress anyway, audit PF-035).
// `check`: { label, checked } adds one tick box; its state is the second argument of onSubmit (Also delete absorbed features, 2026-12-10).
export default function AskDialog({ title, message, value, confirmLabel = 'OK', danger = false, onSubmit, onCancel, alternative = null, check = null }) {
  const [text, setText] = useState(value ?? '');
  const [ticked, setTicked] = useState(Boolean(check?.checked));
  const asks = value !== undefined;
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onCancel(); }}>
    <form className="modal ask-dialog" role="dialog" aria-modal="true" aria-labelledby="ask-title"
      onSubmit={event => { event.preventDefault(); if (!asks || text.trim()) onSubmit(text.trim(), ticked); }} onKeyDown={event => { if (event.key === 'Escape') onCancel(); }}>
      <div className="modal-heading"><h2 id="ask-title">{title}</h2>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onCancel}><X size={16} /></button></div>
      <div className="modal-body">
        {message && <p className="ask-message">{message}</p>}
        {check && <label className="ask-check"><input type="checkbox" checked={ticked} onChange={event => setTicked(event.target.checked)} /> {check.label}</label>}
        {asks && <label className="field"><span>{t('Name')}</span><input aria-label={t('Name')} autoFocus value={text} spellCheck={false} onChange={event => setText(event.target.value)} /></label>}
      </div>
      <div className="modal-actions"><button type="button" className="button" onClick={onCancel}>{t('Cancel')}</button>
        {alternative && <button type="button" className="button" onClick={alternative.onSubmit}>{alternative.label}</button>}
        <button className={`button ${danger ? 'danger' : 'primary'}`} autoFocus={!asks} disabled={asks && !text.trim()}>{confirmLabel}</button></div>
    </form>
  </div>;
}
