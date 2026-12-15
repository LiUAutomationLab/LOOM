import React from 'react';
import { MAX_EXTRA_SECTIONS, customOffset, nextExtra, positionAt, positionForOffset, sectionAt } from './sectionView.js';

// The Section view's panel on the 3D view (audit PF-060, 2026-12-08): the cut across X, Y or Z with a slider and a typed place (mm along
// that axis, or mm off the picked face), Flip, and up to two more cuts across the other axes. Saving a named view keeps the cuts with it.
const mm = metres => Number((metres * 1000).toFixed(3));
const typed = (event, apply) => { const value = Number(event.target.value); if (event.target.value !== '' && Number.isFinite(value)) apply(value / 1000); };

function Cut({ label, row, box, onChange, onRemove, axisButtons }) {
  return <div className="three-section-row">
    <b>{label}</b>
    {axisButtons}
    <input type="range" min="0" max="1" step="0.002" value={row.position} aria-label={`Position of ${label.toLowerCase()}`} onChange={event => onChange({ position: Number(event.target.value) })} />
    <label className="three-section-at" title={`Where ${label.toLowerCase()} sits along ${row.axis.toUpperCase()} (mm)`}>{row.axis.toUpperCase()}
      <input type="number" step="any" aria-label={`${label} at (mm)`} value={mm(sectionAt(row.axis, row.position, box))} onChange={event => typed(event, at => onChange({ position: positionAt(row.axis, at, box) }))} /></label>
    <button type="button" onClick={() => onChange({ flip: !row.flip })} aria-pressed={row.flip}>Flip</button>
    {onRemove && <button type="button" onClick={onRemove} aria-label={`Remove ${label.toLowerCase()}`}>Remove</button>}
  </div>;
}

export default function SectionPanel({ state, box, onChange, uncut = { fasteners: true, parts: [] }, selected = [], onUncut }) {
  const extra = state.extra || [];
  const setExtra = (index, change) => onChange({ extra: extra.map((row, i) => (i === index ? { ...row, ...change } : row)) });
  const axisButtons = (current, pick, label) => <div className="three-section-axes" role="radiogroup" aria-label={label}>{['x', 'y', 'z'].map(axis =>
    <button key={axis} type="button" role="radio" aria-checked={current === axis} className={current === axis ? 'on' : ''} onClick={() => pick(axis)}>{axis.toUpperCase()}</button>)}</div>;
  const more = nextExtra(state);
  return <div className="three-section" role="group" aria-label="Section view">
    {state.plane
      ? <div className="three-section-row"><b>Section</b>
        <input type="range" min="0" max="1" step="0.002" value={state.position} aria-label="Position of the cut" onChange={event => onChange({ position: Number(event.target.value) })} />
        <label className="three-section-at" title="How far the cut is moved off the picked face (mm)">Offset
          <input type="number" step="any" aria-label="Offset from the face (mm)" value={mm(customOffset(state.position, box))} onChange={event => typed(event, offset => onChange({ position: positionForOffset(offset, box) }))} /></label></div>
      : <Cut label="Section" row={state} box={box} onChange={onChange}
        axisButtons={axisButtons(state.axis, axis => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: `view:section:${axis}` } })), 'Cut across')} />}
    {extra.map((row, index) => <Cut key={index} label={`Section ${index + 2}`} row={row} box={box} onChange={change => setExtra(index, change)}
      onRemove={() => onChange({ extra: extra.filter((_, i) => i !== index) })} axisButtons={axisButtons(row.axis, axis => setExtra(index, { axis }), `Section ${index + 2} across`)} />)}
    {onUncut && <div className="three-section-row three-section-uncut"><b>Do not cut</b>
      <label><input type="checkbox" checked={uncut.fasteners} onChange={event => onUncut({ ...uncut, fasteners: event.target.checked })} /> Fasteners</label>
      {uncut.parts.map(name => <button type="button" key={name} title={`Cut ${name} again`} onClick={() => onUncut({ ...uncut, parts: uncut.parts.filter(row => row !== name) })}>{name} ×</button>)}
      <button type="button" disabled={!selected.some(name => !uncut.parts.includes(name))} title="Select parts in the 3D view first" onClick={() => onUncut({ ...uncut, parts: [...new Set([...uncut.parts, ...selected])] })}>Add selected</button></div>}
    <div className="three-section-row">
      {more && extra.length < MAX_EXTRA_SECTIONS && <button type="button" onClick={() => onChange({ extra: [...extra, more] })}>Add a cut</button>}
      <button type="button" onClick={() => onChange({ active: false })}>Close</button>
    </div>
  </div>;
}
