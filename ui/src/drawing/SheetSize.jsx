// A size double-clicked on the sheet (audit DM-158): the server finds the typed size of the model that makes it (mtstudio/studio/model_sizes.py), the value box
// changes it there, and the sheet is drawn again. With more than one, the person chooses.
import React, { useEffect, useRef, useState } from 'react';
import { api } from '../model.js';
import { readDraft } from '../workspaceMemory.js';
import { ValueBox } from '../ValueBox.jsx';
import { sizeAsked } from './drawingSource.js';
import { t } from '../i18n/index.js';

/** The size under the pointer, or null: { role, text }. */
export const sizeUnder = (x, y) => document.elementsFromPoint(x, y).filter(element => element.tagName === 'text' || element.tagName === 'tspan')
  .map(element => sizeAsked(element.closest('[data-role]')?.dataset.role, element.closest('text')?.textContent)).find(Boolean) || null;

export default function SheetSize({ asked, source, path, onClose, onChanged }) {
  const [found, setFound] = useState(null), [said, setSaid] = useState(''), [busy, setBusy] = useState(false), [name, setName] = useState(''), [value, setValue] = useState(''), mine = useRef(0);
  useEffect(() => {
    const ticket = ++mine.current;
    setFound(null); setSaid('');
    api('/api/drawings/size-behind', { method: 'POST', body: JSON.stringify({ source_path: path, source, role: asked.role, text: asked.text }) })
      .then(reply => { if (ticket === mine.current) { setFound(reply); setName(reply.sizes[0].name); setValue(reply.sizes[0].value); } }, error => { if (ticket === mine.current) setSaid(error.message); });
    return () => { mine.current += 1; };
  }, [asked]);      // eslint-disable-line react-hooks/exhaustive-deps
  const row = found?.sizes.find(item => item.name === name);
  const accept = async () => {
    if (!row || busy) return;
    if (value.trim() === row.value) { onClose(); return; }
    if (readDraft(found.model)) { setSaid('The model has changes that are not saved. Save it first.'); return; }
    setBusy(true); setSaid('');
    try {
      await api('/api/drawings/size-change', { method: 'POST', body: JSON.stringify({ model: found.model, name, from: row.value, to: value }) });
      window.dispatchEvent(new CustomEvent('mt-file-changed-on-disk', { detail: { path: found.model } }));
      onChanged(`${name} is ${value} in ${found.model.split('/').pop()}.`);
    } catch (error) { setSaid(error.message); setBusy(false); }
  };
  return <div className="sheet-size" style={{ left: asked.x, top: asked.y }} onPointerDown={event => event.stopPropagation()} onDoubleClick={event => event.stopPropagation()}>
    {row ? <ValueBox title={t('Change in the model')} label={name} value={value} onChange={setValue} onAccept={accept} onCancel={onClose}>
      {found.sizes.length > 1 ? <select aria-label={t('Size')} value={name} onChange={event => { setName(event.target.value); setValue(found.sizes.find(item => item.name === event.target.value).value); }}>{found.sizes.map(item => <option key={item.name} value={item.name}>{item.name}</option>)}</select>
        : <small>{name}</small>}
      {(said || busy) && <small className={said ? 'problem' : ''} role="status">{said || t('Building the model…')}</small>}
    </ValueBox> : <p role="status">{said || t('Looking for what makes {text}…', { text: asked.text })} <button type="button" className="link-button" onClick={onClose}>{t('Close')}</button></p>}
  </div>;
}
