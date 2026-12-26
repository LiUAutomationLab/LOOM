// Small panels of the sketch editor added by work package P3: the box a tool asks its values in, the Sketch Constrainer (every rule and
// dimension in one list, the ones the solver flags marked), and Inspect Sketch (degrees of freedom, loose ends, crossings, suggestions).
import { USES } from './sketchFeatureChecks.js';
import { smallGaps } from './sketchAreas.js';
import React, { useEffect, useRef, useState } from 'react';
import { stepFor, stepText } from './sketchTyped.js';
import { StepButtons, ValueBox, ValueField } from '../ValueBox.jsx';
import { profileSummary } from './sketchModel.js';
import { CircleCheck, CircleX, Ruler, TriangleAlert, Unlink } from 'lucide-react';
import { RelationIcon } from './RelationIcon.jsx';
import { RELATION_FILTERS, STATUS_WORDS, filterRelations } from './sketchRelationList.js';
import { t } from '../i18n/index.js';

// The step buttons now live with the one value box (ValueBox.jsx, audit X-001); kept here for the editor's imports.
export { StepButtons };
// The arrow keys in a typed box: ↑ and ↓ step the number in it (Shift 10, Alt 0.1). Returns the new text, or null for any other key.
export const stepKey = event => (event.key === 'ArrowUp' || event.key === 'ArrowDown') ? stepText(event.target.value, event.key === 'ArrowUp' ? 1 : -1, stepFor(event)) : null;
const NUMBERISH = /^\s*-?(\d+(\.\d*)?|\.\d+)\s*[A-Za-z°]*\s*$/;

export function AskBox({ ask, onDone, onCancel, onChange }) {
  const [values, setValues] = useState(() => Object.fromEntries(ask.fields.map(field => [field.key, field.value ?? ''])));
  useEffect(() => { onChange?.(values); }, [values]);   // eslint-disable-line react-hooks/exhaustive-deps   // what is typed, as it is typed: the Offset box draws its copy from it
  const first = useRef(null);
  // The box opens on the press of a click, and the click's own default then moves focus to the page: focus the first field again just after it, so a value can be typed at once.
  useEffect(() => {
    const focus = () => { first.current?.focus(); first.current?.select?.(); };
    focus();
    const later = setTimeout(focus, 40);
    return () => clearTimeout(later);
  }, []);
  // the same box as a dimension's (audit SK-008): ✓ and ✗ in its header, Enter and Esc
  return <ValueBox className="sk-ask" style={{ left: ask.x, top: ask.y }} title={ask.title} acceptLabel={ask.okLabel || 'OK'} onAccept={() => onDone(values)} onCancel={onCancel}>
    {ask.lines && <ul className="sk-ask-lines">{ask.lines.map((line, index) => <li key={index}>{line}</li>)}</ul>}
    {ask.fields.map((field, index) => field.type === 'check'
      ? <label key={field.key} className="sk-ask-check"><input type="checkbox" checked={!!values[field.key]} aria-label={field.label} onChange={event => setValues(old => ({ ...old, [field.key]: event.target.checked }))} /> {field.label}</label>
      : field.type === 'select'
        ? <label key={field.key} className="sk-ask-row">{field.label}
          <select value={values[field.key]} aria-label={field.label} onChange={event => setValues(old => ({ ...old, [field.key]: event.target.value }))}>{field.options.map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>
        : <label key={field.key} className="sk-ask-row">{field.label}
          <ValueField inputRef={index === 0 ? first : undefined} value={values[field.key]} label={field.label} step={NUMBERISH.test(String(field.value ?? ''))} selectOnFocus={false}
            onChange={text => setValues(old => ({ ...old, [field.key]: text }))} /></label>)}
  </ValueBox>;
}

// The Sketch Constrainer, as SolidWorks' Display/Delete Relations (audit SK-015, 2026-12-08): each relation and dimension in words with its
// icon ('Horizontal: L1'), a status mark (met, cannot be met, over-defining, dangling) and filters. Rows come from sketchRelationList.relationRows.
// Hovering a row lights what it holds on the drawing (onHover), a click selects it there (onPick), Remove takes it out.
const STATUS_ICONS = { ok: CircleCheck, conflict: CircleX, redundant: TriangleAlert, dangling: Unlink };
// Audit SK-088 (2026-12-08): `docked`: drawn in the right-hand column with Properties (the editor portals it there), not floating over the drawing.
export function ConstrainerPanel({ rows, selectedNames = [], onRemove, onPick, onHover, onClose, docked = false }) {
  const [filter, setFilter] = useState('all');
  const shown = filterRelations(rows, filter, selectedNames);
  const count = id => filterRelations(rows, id, selectedNames).length;
  return <div className={`sk-side-panel${docked ? ' docked' : ''}`} role="dialog" aria-label={t('Relations list')} onPointerDown={event => event.stopPropagation()} onPointerLeave={() => onHover?.(null)}>
    <div className="sk-side-head"><strong>{t('Relations and dimensions')}</strong><button type="button" className="sk-pill" onClick={onClose} aria-label={t('Close')}>{t('Close')}</button></div>
    <div className="sk-rel-filters" role="radiogroup" aria-label={t('Show')}>{RELATION_FILTERS.map(([id, label]) => <button key={id} type="button" role="radio" aria-checked={filter === id} className={filter === id ? 'on' : ''} onClick={() => setFilter(id)}>{label} {count(id)}</button>)}</div>
    {!rows.length && <p className="sk-side-empty">{t('No relations or dimensions yet.')}</p>}
    {rows.length > 0 && !shown.length && <p className="sk-side-empty">{filter === 'selected' ? t('Nothing selected has a relation or dimension.') : t('None.')}</p>}
    <ul className="sk-side-list">{shown.map(row => { const Status = STATUS_ICONS[row.status] || CircleCheck; return <li key={row.index} className={`${row.status === 'conflict' ? 'bad' : row.status === 'ok' ? '' : 'warn'}`}
      onPointerEnter={() => onHover?.(row)} onPointerLeave={() => onHover?.(null)}>
      <span className={`sk-rel-status ${row.status}`} title={STATUS_WORDS[row.status]} aria-label={STATUS_WORDS[row.status]}><Status size={13} /></span>
      {row.relation ? <RelationIcon name={row.relation} size={15} /> : <Ruler size={15} className="sk-rel-svg" aria-hidden="true" />}
      <button type="button" className="sk-side-text" onClick={() => onPick(row)} title={t('{value}. In MT: {statement}', { value: STATUS_WORDS[row.status], statement: row.statement })}>{row.text}</button>
      <button type="button" className="sk-side-remove" onClick={() => onRemove(row)} aria-label={t('Remove {text}', { text: row.text })}>{t('Remove')}</button></li>; })}</ul>
  </div>;
}

// Inspect Sketch: what is left free, what does not join, what crosses.
export function InspectPanel({ solved, onApply, onClose, use = 'extrude', onUse, checks = [], onShow, say = text => text, docked = false, onCloseGaps }) {      // say: a solver statement in words (sketchRelationList.readableStatement)
  const look = solved?.inspect || {};
  const [reach, setReach] = useState('0.1'), gaps = smallGaps(solved, Number(reach) > 0 ? Number(reach) / 1000 : 0);      // audit SK-095
  const lines = [
    ['Solved', solved ? (solved.solved ? 'yes' : 'no: ' + (solved.failed || []).slice(0, 2).map(say).join('; ')) : '...'],
    ['Degrees of freedom', solved?.dof ?? '...'],
    ['Profile', profileSummary(solved)],
    ['Loose ends', (look.loose_ends || []).join(', ') || 'none'],
    ['Branch points', (look.branches || []).join(', ') || 'none'],
    ['Crossing or overlapping', (look.crossings || []).map(row => row.edges.join(' x ')).join(', ') || 'none'],
    ['Repeated relations', (solved?.redundant || []).map(say).join('; ') || 'none'],
    ...(solved?.notes?.length ? [['Check', solved.notes.join('; ')]] : []),
  ];
  return <div className={`sk-side-panel${docked ? ' docked' : ''}`} role="dialog" aria-label={t('Inspect sketch')} onPointerDown={event => event.stopPropagation()}>
    <div className="sk-side-head"><strong>{t('Inspect sketch')}</strong><button type="button" className="sk-pill" onClick={onClose} aria-label={t('Close')}>{t('Close')}</button></div>
    {onUse && <label className="sk-ask-row">{t('Check it for')} <select value={use} aria-label={t('Check it for')} onChange={event => onUse(event.target.value)}>{USES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>}
    <dl className="sk-inspect">{lines.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{String(value)}</dd></div>)}</dl>
    {checks.length > 0 && <ul className="sk-inspect-findings" aria-label={t('Where the problems are')}>{checks.slice(0, 12).map((row, index) => <li key={index}><button type="button" className="sk-pill" onClick={() => onShow?.(row)}>{row.kind === 'open' ? t('Open end') : row.kind === 'cross' ? t('Crossing') : row.kind === 'use' ? USES.find(([id]) => id === use)[1] : t('Overlap')}</button> {row.message}</li>)}
      {checks.length > 12 && <li>and {checks.length - 12} more</li>}</ul>}
    {onCloseGaps && look.loose_ends?.length > 1 && <div className="sk-side-suggest"><label>{t('Close gaps up to')} <input value={reach} size={5} inputMode="decimal" aria-label={t('Largest gap to close (mm)')} onChange={event => setReach(event.target.value)} /> mm</label>
      <button type="button" className="sk-pill done" disabled={!gaps.length} onClick={() => onCloseGaps(gaps)}>{gaps.length ? t('Close {length} (largest {value} mm)', { length: gaps.length, value: Number((gaps[gaps.length - 1].gap * 1000).toPrecision(2)) }) : t('None this small')}</button></div>}
    {solved?.suggest?.length > 0 && <div className="sk-side-suggest"><span>{solved.suggest.length} relation{solved.suggest.length === 1 ? '' : 's'} {t('the drawing nearly keeps:')} {solved.suggest.slice(0, 6).join('; ')}</span>
      <button type="button" className="sk-pill done" onClick={onApply}>{t('AutoConstrain')}</button></div>}
  </div>;
}
