import React, { useMemo, useState } from 'react';
import { escCloses } from '../dialogEscape.js';
import { createPortal } from 'react-dom';
import { BookmarkPlus, Trash2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { ARGUMENT_TYPES, argumentsProblem, commandNameProblem, detectValues, savePayload, suggestName, withArgument } from './saveCommand.js';
import { t } from '../i18n/index.js';

// Save as command, in a Chat turn's action row: the person's question as a project command (<project>/harness/commands/<name>.md). The
// form offers the numbers it finds as typed arguments; the Studio writes the file only from this window and never over one that is there.
export default function SaveAsCommand({ question, sourcePath, project, taken = [], onSaved }) {
  const [open, setOpen] = useState(false);
  if (!question || question.startsWith('/')) return null;
  return <>
    <button type="button" className="mtc-tool" title={project ? t('Save this question as a / command of the project') : t('Open a model of a project to save this as a command')}
      aria-label={t('Save as command')} disabled={!project} onClick={() => setOpen(true)}><BookmarkPlus size={14} /></button>
    {open && <SaveCommandForm question={question} sourcePath={sourcePath} project={project} taken={taken} onClose={() => setOpen(false)} onSaved={onSaved} />}
  </>;
}

export function SaveCommandForm({ question, sourcePath, project, taken = [], onClose, onSaved }) {
  const [name, setName] = useState(() => suggestName(question)), [description, setDescription] = useState('');
  const [body, setBody] = useState(question), [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [saved, setSaved] = useState(null);
  const values = useMemo(() => detectValues(question), [question]);
  const nameProblem = commandNameProblem(name, taken), rowsProblem = argumentsProblem(rows, body);
  const offered = values.filter(value => body.includes(value.text) && !rows.some(row => row.name === value.name));
  const setRow = (index, change) => setRows(current => current.map((row, i) => i === index ? { ...row, ...change } : row));
  const makeArgument = value => {
    setBody(current => withArgument(current, value, value.name));
    setRows(current => [...current, { name: value.name, type: value.type, default: value.text }]);
  };
  const removeRow = index => {   // its $name goes back to the value it stood for (its default), so the message still reads
    const row = rows[index];
    setBody(current => row.default ? current.replace(new RegExp(`\\$${row.name}(?!\\w)`, 'g'), row.default) : current);
    setRows(current => current.filter((_, i) => i !== index));
  };
  const save = async () => {
    setBusy(true); setError('');
    try {
      const found = await api('/api/chat/commands/save', { method: 'POST', body: JSON.stringify(savePayload({ name, description, body, rows, sourcePath, project })) });
      setSaved(found); onSaved?.(found);
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  return createPortal(<div className="mtc-save-cmd-back" onKeyDown={escCloses} onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
    <section className="mtc-pop mtc-save-cmd" role="dialog" aria-label={t('Save as command')}>
      <header><strong>{t('Save as command')}</strong>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={15} /></button></header>
      {saved ? <div className="mtc-save-cmd-done">
        <p>{t('Saved')} <code>/{saved.name}</code> in {project}'s harness/commands. Type <code>/{saved.name}</code> {t('in the Chat to use it.')}</p>
        <button type="button" className="button primary" onClick={onClose}>{t('Done')}</button></div> : <>
        <label>{t('Name')} <span className="mtc-dim">{t('(typed as /name)')}</span>
          <input value={name} maxLength={40} spellCheck={false} onChange={event => setName(event.target.value.toLowerCase().replace(/\s+/g, '-'))} aria-invalid={Boolean(nameProblem)} /></label>
        {nameProblem && <p className="mtc-save-cmd-problem" role="alert">{nameProblem}</p>}
        <label>{t('Description')} <input value={description} maxLength={200} placeholder={t('One line for the / menu and /help')} onChange={event => setDescription(event.target.value)} /></label>
        <label>{t('Message')} <textarea rows={4} value={body} onChange={event => setBody(event.target.value)} /></label>
        <p className="mtc-dim">{t('Use $1, $2 or $ARGUMENTS for the words typed after it.')} <InfoTip about={t('the words typed after it')}>{t('$1 and $2 are the first and second word; $ARGUMENTS is all of them. You can also make them typed arguments below: their values are checked (units, names in the model) before anything is sent.')}</InfoTip></p>
        {offered.length > 0 && <div className="mtc-save-cmd-found"><span className="mtc-dim">{t('Found:')}</span>
          {offered.map(value => <button type="button" key={`${value.at}-${value.text}`} className="mtc-chip" title={t('Make {text} the argument ${name} ({type}, default {text2})', { text: value.text, name: value.name, type: value.type, text2: value.text })}
            onClick={() => makeArgument(value)}>{value.text} → ${value.name}</button>)}</div>}
        {rows.length > 0 && <table className="mtc-save-cmd-args"><thead><tr><th>{t('Argument')}</th><th>{t('Type')}</th><th>{t('Default')}</th><th /></tr></thead><tbody>
          {rows.map((row, index) => <tr key={index}>
            <td><input value={row.name} spellCheck={false} aria-label={t('Argument name')} onChange={event => {
              const next = event.target.value.replace(/\W/g, '');
              setBody(current => current.replace(new RegExp(`\\$${row.name}(?!\\w)`, 'g'), `$${next}`)); setRow(index, { name: next });
            }} /></td>
            <td><select value={row.type} aria-label={t('Argument type')} onChange={event => setRow(index, { type: event.target.value })}>
              {ARGUMENT_TYPES.map(type => <option key={type} value={type}>{type}</option>)}</select></td>
            <td><input value={row.default} aria-label={t('Default')} placeholder={t('none: must be typed')} onChange={event => setRow(index, { default: event.target.value })} /></td>
            <td><button type="button" className="icon-button" title={t('Not an argument: put the value back')} aria-label={t('Remove argument')} onClick={() => removeRow(index)}><Trash2 size={13} /></button></td>
          </tr>)}</tbody></table>}
        {rowsProblem && <p className="mtc-save-cmd-problem" role="alert">{rowsProblem}</p>}
        {error && <p className="mtc-save-cmd-problem" role="alert">{error}</p>}
        <footer><button type="button" className="button" onClick={onClose}>{t('Cancel')}</button>
          <button type="button" className="button primary" disabled={busy || Boolean(nameProblem || rowsProblem) || !body.trim()} onClick={save}>{busy ? t('Saving…') : t('Save')}</button></footer>
      </>}
    </section></div>, document.body);
}
