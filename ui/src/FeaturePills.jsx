// Instant3D's pills (audit PF-014, Proposal J, 2026-12-08): a face double-clicked in the 3D view shows the sizes of the feature that made it, and
// its sketch's dimensions, as pills on the model beside the point clicked. A click on a pill opens the one value box (ValueBox.jsx) there; Enter
// or ✓ writes that input (`mt-feature-pill-edit`, useInstant3D.js) and the model rebuilds. Esc, the ×, or a click anywhere else in the view hides
// them. The rows come from the workspace (`mt-feature-pills`, instant3d.js featurePillRows); the 3D view calls draw() every frame so they follow the camera.
import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Pencil, X } from 'lucide-react';
import { ValueBox } from './ValueBox.jsx';
import { configurationChoice } from './configurationChoice.js';
import './featurePills.css';
import { t } from './i18n/index.js';

const tell = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

// A size waiting to be linked (audit DM-079): right-click one size, then, on this card or another feature's, the one that takes its value.
let linkFrom = null;

function Pills({ shown, onClose }) {
  const [, redraw] = useState(0), link = next => { linkFrom = next; redraw(value => value + 1); };
  const onLink = (event, row) => {
    event.preventDefault(); event.stopPropagation();
    if (row.kind !== 'feature') return;
    const size = { module: row.module, field: row.field };
    if (!linkFrom || (linkFrom.module === size.module && linkFrom.field === size.field)) { link(linkFrom ? null : size); return; }
    tell('mt-feature-pill-link', { sizes: [linkFrom, size] }); link(null);
  };
  const [where, setWhere] = useState('');      // which configurations the value goes to (DM-083)
  const [editing, setEditing] = useState(null), [typed, setTyped] = useState(''), [pending, setPending] = useState({});
  const before = useRef(null);
  useEffect(() => {
    const same = shown && before.current === shown.module && !shown.edit; before.current = shown?.module;
    setPending({});
    if (same) return;      // the same step read again (a tick in the open box): the box stays
    const asked = shown?.edit && shown.rows.find(row => row.key === shown.edit && row.editable);      // a value clicked on the model (viewDimensions.js)
    setWhere(''); setEditing(asked ? asked.key : null); setTyped(asked ? asked.text : '');
  }, [shown]);
  if (!shown) return null;
  const features = shown.rows.filter(row => row.kind === 'feature'), sketch = shown.rows.filter(row => row.kind === 'sketch');
  const accept = row => {
    const text = typed.trim();
    setEditing(null);
    const to = configurationChoice(row, shown.configurations) ? where : '';
    if (!text || (text === row.text && !to)) return;
    setPending(previous => (to.startsWith('c:') ? previous : { ...previous, [row.key]: text }));
    tell('mt-feature-pill-edit', { row, text, where: to });
  };
  const choice = row => { const asked = configurationChoice(row, shown.configurations); return asked && <label className="fp-where">{t('Change it in')}
    <select value={where} onChange={event => setWhere(event.target.value)}>{asked.options.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select>
    {!where && asked.note && <small>{asked.note}</small>}</label>; };
  const onDrawing = row => {      // a length placed first on the drawing (DM-155); a sketch has its own tick for it
    if (row.type !== 'Length' || (!row.parameter && row.kind !== 'feature')) return null;
    const name = row.parameter || `${row.module}.${row.field}`;
    return <label className="fp-drawing"><input type="checkbox" checked={(shown.drawingSizes || []).includes(name)} onChange={event => tell('mt-feature-pill-drawing', { name, on: event.target.checked })} /> {t('First on the drawing')}</label>;
  };
  const pill = row => editing === row.key
    ? <ValueBox key={row.key} compact className="fp-box" label={`${row.module} ${row.label}`} value={typed} onChange={setTyped} autoFocus
        onAccept={() => accept(row)} onCancel={() => setEditing(null)} onKeyDown={event => event.stopPropagation()}>{choice(row)}{onDrawing(row)}</ValueBox>
    : <button key={row.key} type="button" className={`fp-pill${row.editable ? '' : ' driven'}${pending[row.key] ? ' pending' : ''}`} aria-disabled={!row.editable} onContextMenu={event => onLink(event, row)}
        title={row.parameter ? `${row.parameter} sets this size${row.others.length ? ` and is also used by ${row.others.join(', ')}` : ''}. ${row.editable ? 'Click to change it. Right-click to link it to another size.' : 'It is worked out: change it under Parameters.'}` : row.editable ? `${row.module}.${row.field}${row.kind === 'sketch' ? `[${row.index}]` : ''}: click to change it` : t('Set by {text}: change it under Dimensions', { text: row.text })}
        onClick={() => { if (!row.editable) return; setTyped(row.text); setEditing(row.key); }}>
        <span className="fp-name">{row.label}</span><b>{row.parameter ? `${row.parameter} = ` : ''}{pending[row.key] ?? row.text}</b>{row.others?.length > 0 && <small>also {row.others.length === 1 ? row.others[0] : t('{length} others', { length: row.others.length })}</small>}
      </button>;
  return <div className="fp-card" role="group" aria-label={t('{module} dimensions', { module: shown.module })} onPointerDown={event => event.stopPropagation()}>
    <div className="fp-head">
      <strong>{shown.module}</strong>
      <button type="button" className="fp-icon" title={t('Edit every input of {module}', { module: shown.module })} aria-label={t('Edit {module}', { module: shown.module })}
        onClick={() => { onClose(); tell('mt-edit-module', { name: shown.module }); }}><Pencil size={12} /></button>
      <button type="button" className="fp-icon" title={t('Hide (Esc)')} aria-label={t('Hide the dimensions')} onClick={onClose}><X size={12} /></button>
    </div>
    {features.map(pill)}
    {sketch.length > 0 && sketch[0].module !== shown.module && <div className="fp-sub">{sketch[0].module}</div>}
    {sketch.map(pill)}
    {linkFrom && <div className="fp-none">{t('Right-click the size that takes the value of {module}.{field}.', { module: linkFrom.module, field: linkFrom.field })} <button type="button" className="link-button" onClick={() => link(null)}>{t('Cancel')}</button></div>}
    {!shown.rows.length && <div className="fp-none">{t('No sizes to change here: Edit opens every input.')}</div>}
  </div>;
}

/** Hooks the pills to a 3D view. place([x, y, z] in model metres) -> [x, y] pixels in the container, or null. Returns { draw, dispose }. */
export function attachFeaturePills({ container, place }) {
  const host = document.createElement('div');
  host.className = 'feature-pills'; host.style.display = 'none';
  container.appendChild(host);
  const root = createRoot(host);
  let shown = null;
  const render = () => root.render(<Pills shown={shown} onClose={hide} />);
  function hide() {
    if (!shown) return;
    shown = null; host.style.display = 'none'; render();
    tell('mt-feature-pills-hidden');
  }
  const draw = () => {
    if (!shown) return;
    const at = place(shown.at);
    if (!at || !Number.isFinite(at[0]) || !Number.isFinite(at[1])) { host.style.visibility = 'hidden'; return; }
    host.style.visibility = ''; host.style.transform = `translate(${Math.round(at[0] + 14)}px, ${Math.round(at[1] - 12)}px)`;
  };
  const onPills = event => {
    const detail = event.detail;
    if (!detail?.module || !Array.isArray(detail.at)) { hide(); return; }
    shown = { ...detail }; host.style.display = ''; render(); draw();
  };
  const onKey = event => {      // Esc hides them (a value box open in them takes its own Esc first)
    if (shown && event.key === 'Escape' && !host.contains(document.activeElement)) { hide(); }
  };
  // a click elsewhere in the view hides them; a drag (turning the view) does not
  let pressed = null;
  const onPress = event => { pressed = shown && !host.contains(event.target) ? [event.clientX, event.clientY] : null; };
  const onRelease = event => { if (pressed && Math.hypot(event.clientX - pressed[0], event.clientY - pressed[1]) < 5) hide(); pressed = null; };
  window.addEventListener('mt-feature-pills', onPills);
  window.addEventListener('keydown', onKey);
  container.addEventListener('pointerdown', onPress, true); container.addEventListener('pointerup', onRelease, true);
  return {
    draw,
    dispose() {
      window.removeEventListener('mt-feature-pills', onPills); window.removeEventListener('keydown', onKey); container.removeEventListener('pointerdown', onPress, true); container.removeEventListener('pointerup', onRelease, true);
      host.remove(); window.setTimeout(() => root.unmount(), 0);
    },
  };
}
