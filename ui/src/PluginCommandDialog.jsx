import React, { useState } from 'react';
import { Plug, X } from 'lucide-react';
import { pluginCommandValues } from './pluginRibbon.js';
import { t } from './i18n/index.js';

// A plugin command's inputs (from its plugin.json), asked for before it runs on the open model. The command is the Studio's own editing steps in a
// row (studio_plugins), so the result is checked by the compiler like any other edit, and Undo takes it back.
export default function PluginCommandDialog({ command, plugin, onRun, onClose }) {
  const [typed, setTyped] = useState({}), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const run = async event => {
    event.preventDefault();
    setBusy(true); setProblem('');
    try { await onRun(command.pluginCommand, pluginCommandValues(command.inputs, typed)); onClose(); }
    catch (failure) { setProblem(failure.message); setBusy(false); }
  };
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <form className="modal plugin-command-dialog" role="dialog" aria-modal="true" aria-label={command.label} onSubmit={run} onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="plugin-command-head"><Plug size={14} aria-hidden="true" /><h4>{command.label}</h4><small>{t('from plugin {plugin}', { plugin: plugin })}</small>
        <button type="button" className="icon-button" aria-label={t('Close')} onClick={onClose}><X size={14} /></button></div>
      {command.description && <p className="dialog-hint">{command.description}</p>}
      {command.inputs.map((input, index) => <label key={input.name} className="pref-row plugin-command-input"><span>{input.name}{input.description && <small>{input.description}</small>}</span>
        <input autoFocus={index === 0} value={typed[input.name] ?? input.default ?? ''} spellCheck={false} onChange={event => setTyped(current => ({ ...current, [input.name]: event.target.value }))} /></label>)}
      {problem && <p className="three-group-error" role="alert">{problem}</p>}
      <div className="plugin-sheet-foot"><button type="button" className="button" onClick={onClose}>{t('Cancel')}</button>
        <button type="submit" className="button primary" disabled={busy}>{busy ? t('Running…') : t('Run')}</button></div>
    </form>
  </div>;
}
