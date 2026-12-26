import React from 'react';
import { MAX_EXTRA_SECTIONS, customOffset, nextExtra, positionAt, positionForOffset, sectionAt } from './sectionView.js';
import NumberInput from './NumberInput.jsx';
import { t } from './i18n/index.js';

// The Section view's panel on the 3D view (audit PF-060, 2026-12-08): the cut across X, Y or Z with a slider and a typed place (mm along
// that axis, or mm off the picked face), Flip, and up to two more cuts across the other axes. Saving a named view keeps the cuts with it.
const mm = metres => Number((metres * 1000).toFixed(3));

function Cut({ label, row, box, onChange, onRemove, axisButtons }) {
  return <div className="three-section-row">
    <b>{label}</b>
    {axisButtons}
    <input type="range" min="0" max="1" step="0.002" value={row.position} aria-label={t('Position of {value}', { value: label.toLowerCase() })} onChange={event => onChange({ position: Number(event.target.value) })} />
    <label className="three-section-at" title={t('Where {value} sits along {value2} (mm)', { value: label.toLowerCase(), value2: row.axis.toUpperCase() })}>{row.axis.toUpperCase()}
      <NumberInput step="any" aria-label={t('{label} at (mm)', { label: label })} value={mm(sectionAt(row.axis, row.position, box))} onNumber={at => onChange({ position: positionAt(row.axis, at / 1000, box) })} /></label>
    <button type="button" onClick={() => onChange({ flip: !row.flip })} aria-pressed={row.flip}>{t('Flip')}</button>
    {onRemove && <button type="button" onClick={onRemove} aria-label={t('Remove {value}', { value: label.toLowerCase() })}>{t('Remove')}</button>}
  </div>;
}

export default function SectionPanel({ state, box, onChange, uncut = { fasteners: true, parts: [] }, selected = [], onUncut }) {
  const extra = state.extra || [];
  const setExtra = (index, change) => onChange({ extra: extra.map((row, i) => (i === index ? { ...row, ...change } : row)) });
  const axisButtons = (current, pick, label) => <div className="three-section-axes" role="radiogroup" aria-label={label}>{['x', 'y', 'z'].map(axis =>
    <button key={axis} type="button" role="radio" aria-checked={current === axis} className={current === axis ? 'on' : ''} onClick={() => pick(axis)}>{axis.toUpperCase()}</button>)}</div>;
  const more = nextExtra(state);
  return <div className="three-section" role="group" aria-label={t('Section view')}>
    {state.plane
      ? <div className="three-section-row"><b>{t('Section')}</b>
        <input type="range" min="0" max="1" step="0.002" value={state.position} aria-label={t('Position of the cut')} onChange={event => onChange({ position: Number(event.target.value) })} />
        <label className="three-section-at" title={t('How far the cut is moved off the picked face (mm)')}>{t('Offset')}
          <NumberInput step="any" aria-label={t('Offset from the face (mm)')} value={mm(customOffset(state.position, box))} onNumber={offset => onChange({ position: positionForOffset(offset / 1000, box) })} /></label></div>
      : <Cut label={t('Section')} row={state} box={box} onChange={onChange}
        axisButtons={axisButtons(state.axis, axis => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: `view:section:${axis}` } })), 'Cut across')} />}
    {extra.map((row, index) => <Cut key={index} label={`Section ${index + 2}`} row={row} box={box} onChange={change => setExtra(index, change)}
      onRemove={() => onChange({ extra: extra.filter((_, i) => i !== index) })} axisButtons={axisButtons(row.axis, axis => setExtra(index, { axis }), `Section ${index + 2} across`)} />)}
    {onUncut && <div className="three-section-row three-section-uncut"><b>{t('Do not cut')}</b>
      <label><input type="checkbox" checked={uncut.fasteners} onChange={event => onUncut({ ...uncut, fasteners: event.target.checked })} /> {t('Fasteners')}</label>
      {uncut.parts.map(name => <button type="button" key={name} title={t('Cut {name} again', { name: name })} onClick={() => onUncut({ ...uncut, parts: uncut.parts.filter(row => row !== name) })}>{name} ×</button>)}
      <button type="button" disabled={!selected.some(name => !uncut.parts.includes(name))} title={t('Select parts in the 3D view first')} onClick={() => onUncut({ ...uncut, parts: [...new Set([...uncut.parts, ...selected])] })}>{t('Add selected')}</button></div>}
    <div className="three-section-row">
      {more && extra.length < MAX_EXTRA_SECTIONS && <button type="button" onClick={() => onChange({ extra: [...extra, more] })}>{t('Add a cut')}</button>}
      <button type="button" onClick={() => onChange({ active: false })}>{t('Close')}</button>
    </div>
  </div>;
}
