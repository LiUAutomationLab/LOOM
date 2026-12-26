import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Download, Eraser, Pin, Plus, RotateCcw, Upload, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { bind, conflicts, effectiveKeys, eventChord, exportBindings, filterCommands, parseBindings, resetCommand, unbind } from './keybindings.js';
import { inBar, modeOf, toggleInBar } from './shortcutBar.js';
import { updateSetting } from './settings.js';
import { useSetting } from './useSettings.js';
import { t } from './i18n/index.js';

// The Shortcuts page: every command with its id and keys. Click + (or a key), press the new chord, and Escape
// cancels. A chord that another command uses asks before taking it over. Clear removes all keys of a command,
// Reset returns it to its default. The table is searchable by name, id or key, grouped by area, and can show only the changed
// commands; bindings import and export as JSON. The command id is in the name's tooltip.
export default function ShortcutsEditor({ commands, overrides, onChange, onError }) {
  const [query, setQuery] = useState(''), [recording, setRecording] = useState(null), [pending, setPending] = useState(null), [changedOnly, setChangedOnly] = useState(false);
  const file = useRef(null);
  const bar = useSetting('shortcuts.bar');      // the S bar's commands (shortcutBar.js, audit X-007): the pin puts a command in its ring
  const rows = useMemo(() => filterCommands(commands, overrides, query).filter(command => !changedOnly || Object.prototype.hasOwnProperty.call(overrides, command.id)), [commands, overrides, query, changedOnly]);
  const groups = useMemo(() => { const byGroup = new Map(); for (const command of rows) { const name = command.group || 'Other'; if (!byGroup.has(name)) byGroup.set(name, []); byGroup.get(name).push(command); } return [...byGroup]; }, [rows]);
  useEffect(() => {
    if (!recording) return undefined;
    const keydown = event => {
      event.preventDefault(); event.stopPropagation();
      if (event.key === 'Escape') { setRecording(null); return; }
      const chord = eventChord(event);
      if (!chord) return;                                        // only modifiers so far
      const clash = conflicts(commands, overrides, chord, recording.id);
      if (clash.length) setPending({ id: recording.id, chord, replace: recording.replace, clash });
      else onChange(bind(commands, overrides, recording.id, chord, { replace: recording.replace }));
      setRecording(null);
    };
    window.addEventListener('keydown', keydown, true);
    return () => window.removeEventListener('keydown', keydown, true);
  }, [recording, commands, overrides, onChange]);
  const download = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([exportBindings(overrides)], { type: 'application/json' }));
    link.download = 'mt-studio-shortcuts.json';
    link.click();
    URL.revokeObjectURL(link.href);
  };
  const importFile = async event => {
    const chosen = event.target.files?.[0];
    event.target.value = '';
    if (!chosen) return;
    try { onChange(parseBindings(await chosen.text(), commands)); } catch (failure) { onError(failure.message); }
  };
  return <div className="shortcuts-editor">
    <div className="shortcuts-bar">
      <input aria-label={t('Filter commands or keys')} placeholder={t('Filter commands or keys')} value={query} onChange={event => setQuery(event.target.value)} />
      <button type="button" className={`button${changedOnly ? ' on' : ''}`} aria-pressed={changedOnly} onClick={() => setChangedOnly(value => !value)}>{t('Changed only ({length})', { length: Object.keys(overrides).length })}</button>
      <button type="button" className="button" disabled={!Object.keys(overrides).length} onClick={() => onChange({})}><RotateCcw size={13} />{t('Reset all')}</button>
      <button type="button" className="button" onClick={() => file.current?.click()}><Upload size={13} />{t('Import…')}</button>
      <button type="button" className="button" onClick={download}><Download size={13} />{t('Export…')}</button>
      <input ref={file} type="file" accept="application/json,.json" hidden onChange={importFile} />
    </div>
    <p className="dialog-hint">{t('Click +, then press the new keys.')} <InfoTip about={t('changing keys')}>{t('Click a key to change it. Escape cancels. Esc itself always closes the current window and cannot be reassigned. The pin puts a command in the S bar, the ring of commands that Shift+S (or a right-drag) opens at the pointer. Sketch keys work only in a sketch, so they never clash with the 3D view\'s.')}</InfoTip></p>
    {pending && <div className="shortcuts-confirm" role="alert"><span><kbd>{pending.chord}</kbd> {t('is used by')} {pending.clash.map(row => row.label).join(', ')}. Move it to {commands.find(row => row.id === pending.id)?.label}?</span>
      <button type="button" className="button primary" onClick={() => { onChange(bind(commands, overrides, pending.id, pending.chord, { replace: pending.replace })); setPending(null); }}>{t('Move it')}</button>
      <button type="button" className="button" onClick={() => setPending(null)}>{t('Cancel')}</button></div>}
    {rows.length > 0 && <div className="shortcuts-card"><table className="shortcuts-table"><colgroup><col className="c-name" /><col /><col className="c-act" /></colgroup>
      {groups.map(([group, list]) => <tbody key={group}><tr className="shortcut-group"><th colSpan={3} scope="colgroup">{group}<small>{list.length}</small></th></tr>
      {list.map(command => { const keys = effectiveKeys(command, overrides), changed = Object.prototype.hasOwnProperty.call(overrides, command.id); const active = recording?.id === command.id; return <tr key={command.id} className={changed ? 'shortcut-changed' : ''}>
        <td title={command.id}><strong>{command.label}</strong></td>
        <td><div className="shortcut-keys">{keys.map(chord => <button type="button" key={chord} className="key-chip" title={t('Replace {chord}', { chord: chord })} aria-label={t('Replace {chord} for {label}', { chord: chord, label: command.label })} onClick={() => setRecording({ id: command.id, replace: true })}><kbd>{chord}</kbd>
          <span role="button" tabIndex={-1} aria-label={t('Remove {chord}', { chord: chord })} onClick={event => { event.stopPropagation(); onChange(unbind(commands, overrides, command.id, chord)); }}><X size={10} /></span></button>)}
          <button type="button" className={`key-add ${active ? 'recording' : ''}`} aria-label={t('Add a key for {label}', { label: command.label })} title={t('Add a key')} onClick={() => setRecording({ id: command.id, replace: false })}>{active ? t('Press keys…') : <Plus size={12} />}</button></div></td>
        <td className="row-actions">{command.id !== 'shortcut-bar' && command.id !== 'sketch:shortcut-bar' && (on => <button type="button" className={`icon-button shortcut-bar-pin${on ? ' on' : ''}`} aria-pressed={on} title={on ? `In the ${modeOf(command) === 'sketch' ? 'sketch' : 'part'} S bar: click to take it out` : `Put it in the ${modeOf(command) === 'sketch' ? 'sketch' : 'part'} S bar (Shift+S, or a right-drag)`} aria-label={t('S bar: {label}', { label: command.label })} onClick={() => updateSetting('shortcuts.bar', toggleInBar(bar, modeOf(command), command.id))}><Pin size={14} /></button>)(inBar(bar, modeOf(command), command.id))}
          <button type="button" className="icon-button" title={t('Clear: remove every key')} aria-label={t('Clear the keys of {label}', { label: command.label })} disabled={!keys.length} onClick={() => onChange({ ...overrides, [command.id]: [] })}><Eraser size={14} /></button>
          <button type="button" className="icon-button" title={t('Reset to the default keys')} aria-label={t('Reset {label}', { label: command.label })} disabled={!changed} onClick={() => onChange(resetCommand(commands, overrides, command.id))}><RotateCcw size={14} /></button></td></tr>; })}</tbody>)}
    </table></div>}
    {!rows.length && <p className="dialog-hint">{changedOnly && !query ? t('No shortcut is changed from its default.') : t('No command matches “{query}”.', { query: query })}</p>}
  </div>;
}
