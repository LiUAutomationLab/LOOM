import React, { useState } from 'react';
import { X } from 'lucide-react';

// Small in-app replacement for window.confirm / window.prompt, so questions look the same everywhere and
// work where native dialogs are blocked. With `value` defined it asks for text; otherwise it just confirms.
// `alternative`: { label, onSubmit } adds a second answer beside the main one (Suppress with dependents beside Suppress anyway, audit PF-035).
export default function AskDialog({ title, message, value, confirmLabel = 'OK', danger = false, onSubmit, onCancel, alternative = null }) {
  const [text, setText] = useState(value ?? '');
  const asks = value !== undefined;
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onCancel(); }}>
    <form className="modal ask-dialog" role="dialog" aria-modal="true" aria-labelledby="ask-title"
      onSubmit={event => { event.preventDefault(); if (!asks || text.trim()) onSubmit(text.trim()); }} onKeyDown={event => { if (event.key === 'Escape') onCancel(); }}>
      <div className="modal-heading"><h2 id="ask-title">{title}</h2>
        <button type="button" className="icon-button" title="Close" aria-label="Close" onClick={onCancel}><X size={16} /></button></div>
      <div className="modal-body">
        {message && <p className="ask-message">{message}</p>}
        {asks && <label className="field"><span>Name</span><input aria-label="Name" autoFocus value={text} spellCheck={false} onChange={event => setText(event.target.value)} /></label>}
      </div>
      <div className="modal-actions"><button type="button" className="button" onClick={onCancel}>Cancel</button>
        {alternative && <button type="button" className="button" onClick={alternative.onSubmit}>{alternative.label}</button>}
        <button className={`button ${danger ? 'danger' : 'primary'}`} autoFocus={!asks} disabled={asks && !text.trim()}>{confirmLabel}</button></div>
    </form>
  </div>;
}
