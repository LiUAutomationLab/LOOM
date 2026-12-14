// Instant3D's pills (audit PF-014, Proposal J, 2026-12-08): a face double-clicked in the 3D view shows the sizes of the feature that made it, and
// its sketch's dimensions, as pills on the model beside the point clicked. A click on a pill opens the one value box (ValueBox.jsx) there; Enter
// or ✓ writes that input (`mt-feature-pill-edit`, useInstant3D.js) and the model rebuilds. Esc, the ×, or a click anywhere else in the view hides
// them. The rows come from the workspace (`mt-feature-pills`, instant3d.js featurePillRows); the 3D view calls draw() every frame so they follow the camera.
import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Pencil, X } from 'lucide-react';
import { ValueBox } from './ValueBox.jsx';
import './featurePills.css';

const tell = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

function Pills({ shown, onClose }) {
  const [editing, setEditing] = useState(null), [typed, setTyped] = useState(''), [pending, setPending] = useState({});
  useEffect(() => { setEditing(null); setPending({}); }, [shown]);
  if (!shown) return null;
  const features = shown.rows.filter(row => row.kind === 'feature'), sketch = shown.rows.filter(row => row.kind === 'sketch');
  const accept = row => {
    const text = typed.trim();
    setEditing(null);
    if (!text || text === row.text) return;
    setPending(previous => ({ ...previous, [row.key]: text }));
    tell('mt-feature-pill-edit', { row, text });
  };
  const pill = row => editing === row.key
    ? <ValueBox key={row.key} compact className="fp-box" label={`${row.module} ${row.label}`} value={typed} onChange={setTyped} autoFocus
        onAccept={() => accept(row)} onCancel={() => setEditing(null)} onKeyDown={event => event.stopPropagation()} />
    : <button key={row.key} type="button" className={`fp-pill${row.editable ? '' : ' driven'}${pending[row.key] ? ' pending' : ''}`} disabled={!row.editable}
        title={row.editable ? `${row.module}.${row.field}${row.kind === 'sketch' ? `[${row.index}]` : ''}: click to change it` : `Set by ${row.text}: change it under Dimensions`}
        onClick={() => { setTyped(row.text); setEditing(row.key); }}>
        <span className="fp-name">{row.label}</span><b>{pending[row.key] ?? row.text}</b>
      </button>;
  return <div className="fp-card" role="group" aria-label={`${shown.module} dimensions`} onPointerDown={event => event.stopPropagation()}>
    <div className="fp-head">
      <strong>{shown.module}</strong>
      <button type="button" className="fp-icon" title={`Edit every input of ${shown.module}`} aria-label={`Edit ${shown.module}`}
        onClick={() => { onClose(); tell('mt-edit-module', { name: shown.module }); }}><Pencil size={12} /></button>
      <button type="button" className="fp-icon" title="Hide (Esc)" aria-label="Hide the dimensions" onClick={onClose}><X size={12} /></button>
    </div>
    {features.map(pill)}
    {sketch.length > 0 && <div className="fp-sub">{sketch[0].module}</div>}
    {sketch.map(pill)}
    {!shown.rows.length && <div className="fp-none">No sizes to change here: Edit opens every input.</div>}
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
