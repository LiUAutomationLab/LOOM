import React, { useState } from 'react';
import InfoTip from './InfoTip.jsx';
import { SETTINGS, getValues, setValues } from './settings.js';
import { WORKSPACES } from './commandMap.js';
import { markFileLayoutAnswered } from './FileLayoutBar.jsx';
import { DEFAULT_LAYOUT, LAYOUT_EVENT, applyLayout, assignLayout, deleteLayout, isLayoutSetting, readAssignments, readLayouts, renameLayout, saveLayout } from './layouts.js';
import { t } from './i18n/index.js';

const storage = () => { try { return window.localStorage; } catch { return null; } };
const defaults = () => Object.fromEntries(SETTINGS.filter(row => isLayoutSetting(row.id)).map(row => [row.id, row.default]));

// Bring a layout back: its saved state is written, the layout settings change at once, and the panels re-read what they remembered (layouts.js LAYOUT_EVENT).
export function applyLive(layout) {
  const next = applyLayout(storage(), layout, getValues(), defaults());
  setValues(next);
  window.dispatchEvent(new Event(LAYOUT_EVENT));
}

// Preferences > Layout > Saved layouts: save the window as it is under a name, bring one back, rename it, delete it. With a model open (`file`:
// { path, layout, run }), a layout can also be kept in that file (document.layout.set: the descriptor's `layout`), for a tutorial or a hand-over;
// opening the file then offers it (FileLayoutBar), as the "A file's own layout" setting says.
export default function LayoutManager({ values, file = null, onError, onApplied }) {
  const use = layout => { applyLive(layout); onApplied?.(); };
  const [layouts, setLayouts] = useState(() => readLayouts(storage()));
  const [assigned, setAssigned] = useState(() => readAssignments(storage()));
  const [name, setName] = useState(''), [renaming, setRenaming] = useState(null), [draft, setDraft] = useState('');
  const attempt = action => { try { setLayouts(action()); onError?.(''); return true; } catch (error) { onError?.(error.message); return false; } };
  const assign = (space, id) => { setAssigned(assignLayout(storage(), space, id || null)); };
  const save = () => { if (attempt(() => saveLayout(storage(), name, values))) setName(''); };
  const [kept, setKept] = useState(() => file?.layout || null);
  const keep = async layout => {
    try { markFileLayoutAnswered(file.path, { name: layout.name, snapshot: layout.snapshot }); await file.run('document.layout.set', { name: layout.name, snapshot: layout.snapshot }); setKept({ name: layout.name, snapshot: layout.snapshot }); onError?.(''); }
    catch (error) { onError?.(error.message); }
  };
  const unkeep = async () => { try { await file.run('document.layout.clear', {}); setKept(null); onError?.(''); } catch (error) { onError?.(error.message); } };
  const fileName = file?.path ? file.path.split('/').pop() : '';
  const rename = layout => { if (attempt(() => renameLayout(storage(), layout.id, draft))) setRenaming(null); };
  return <div className="layout-manager">
    <form className="layout-save" onSubmit={event => { event.preventDefault(); save(); }}>
      <input aria-label={t('Layout name')} placeholder={t('Name this arrangement, for example Code focus')} maxLength={40} value={name} onChange={event => setName(event.target.value)} />
      <button type="submit" className="button" disabled={!name.trim()}>{t('Save the layout as it is now')}</button> <InfoTip about="layouts">{t('A layout keeps the panel widths, the Browser\'s place and state, the right-hand pane, the ribbon pins and the layout settings on this page. Not the models that are open, the theme or the mouse. Changes you make inside a workspace last until it is opened again; save the layout under the same name to keep them.')}</InfoTip>
    </form>
    <ul className="layout-list" aria-label={t('Saved layouts')}>
      <li><span className="layout-name">{DEFAULT_LAYOUT.name}<small>{t('panel widths, Browser, ribbon pins and the layout settings, back to the factory')}</small></span>
        <button type="button" className="button" onClick={() => use(DEFAULT_LAYOUT)}>{t('Apply')}</button></li>
      {layouts.map(layout => <li key={layout.id}>
        {renaming === layout.id
          ? <form className="layout-rename" onSubmit={event => { event.preventDefault(); rename(layout); }}>
              <input aria-label={t('New name for {name}', { name: layout.name })} autoFocus maxLength={40} value={draft} onChange={event => setDraft(event.target.value)} />
              <button type="submit" className="button">{t('Rename')}</button><button type="button" className="button" onClick={() => setRenaming(null)}>{t('Cancel')}</button></form>
          : <><span className="layout-name">{layout.name}<small>{Object.keys(layout.snapshot.keys).length + Object.keys(layout.snapshot.settings).length} {t('saved values')}</small></span>
              <button type="button" className="button" onClick={() => use(layout)}>{t('Apply')}</button>
              {file?.path && <button type="button" className="link-button" title={t('Keep this layout in {fileName}: opening the file offers it', { fileName: fileName })} onClick={() => keep(layout)}>{t('Keep with this file')}</button>}
              <button type="button" className="link-button" onClick={() => { setRenaming(layout.id); setDraft(layout.name); }}>{t('Rename')}</button>
              <button type="button" className="link-button" onClick={() => { attempt(() => deleteLayout(storage(), layout.id)); setAssigned(readAssignments(storage())); }}>{t('Delete')}</button></>}
      </li>)}
    </ul>
    {file?.path && <p className="layout-file-line">{kept ? <>{fileName} {t('keeps the layout')} <strong>{kept.name}</strong>.
      <button type="button" className="button" onClick={() => use(kept)}>{t('Apply')}</button><button type="button" className="link-button" onClick={unkeep}>{t('Stop keeping it')}</button></>
      : <>{fileName} {t('keeps no layout. Save one above, then press Keep with this file.')}</>} {t('Save the file to keep it.')}</p>}
    <h4 className="layout-subhead">{t('Apply automatically when a workspace opens')}</h4>
    <div className="layout-assign">{WORKSPACES.map(space => <label key={space.id}><span>{space.label}</span>
      <select aria-label={t('Layout for the {label} workspace', { label: space.label })} value={assigned[space.id] || ''} onChange={event => assign(space.id, event.target.value)}>
        <option value="">{t('None (keep what I have)')}</option><option value={DEFAULT_LAYOUT.id}>{DEFAULT_LAYOUT.name}</option>
        {layouts.map(layout => <option key={layout.id} value={layout.id}>{layout.name}</option>)}</select></label>)}</div>
  </div>;
}
