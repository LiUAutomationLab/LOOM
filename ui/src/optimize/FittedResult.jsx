import React from 'react';
import { CheckCircle2, AlertTriangle } from 'lucide-react';
import { t } from '../i18n/index.js';
import InfoTip from '../InfoTip.jsx';
import { QUICK_ONLY, beforeRun, fittedSaid, formatNumber, minutesSpan } from './optimizeModel.js';

const short = name => String(name).replace(/^chk_structure_solid__|^structure\.solid:/, '').replaceAll('_', ' ');
const LABELS = { max_von_mises: 'Most stress, MPa', max_von_mises_away: 'Most stress, MPa', max_displacement: 'Most movement, mm', safety_factor: 'Safety factor', first_frequency: 'First frequency, Hz' };
const labelOf = name => { const key = short(name).replaceAll(' ', '_'); return LABELS[key] ? t(LABELS[key]) : short(name); };
const shown = (name, value) => formatNumber(/max_displacement$/.test(name) && Number.isFinite(value) ? value * 1000 : value);

/** The designs solved with Fitted, beside what Quick said of them, and the winner (optimization/fitted_check.py). `names`: the numbers to show;
    `title(id)`: what a design is called; `onSelect(id)`: click a row. Used by Optimise, the sweep and the gallery. */
export function FittedTable({ found, names, title = id => t('Design {id}', { id }), onSelect = null, selected = null }) {
  if (!found) return null;
  const rows = [...(found.rows || [])].sort((a, b) => (found.order.indexOf(a.design) + 1 || 99) - (found.order.indexOf(b.design) + 1 || 99));
  const pair = found.mode !== 'every', warn = found.state === 'failed' || (found.state !== 'checking' && found.winner === null);
  return <div className="opt-fitted">
    {found.state === 'checking' && <p className="opt-hint" role="status">{found.now === null || found.now === undefined ? t('Checking the best designs with Fitted…') : t('Solving {design} with Fitted. {n} checked so far.', { design: title(found.now), n: rows.length })}</p>}
    {fittedSaid(found).length > 0 && <p className={`opt-fitted-said${warn ? ' warn' : ''}`} role="status">{warn ? <AlertTriangle size={14} aria-hidden="true" /> : <CheckCircle2 size={14} aria-hidden="true" />}<span>{fittedSaid(found).join(' ').replace(/(design|variant) (\d+)/gi, (all, word, id) => (onSelect ? all : title(Number(id))))}</span></p>}
    {rows.length > 0 && <div className="opt-scroll"><table className="opt-compare opt-fitted-table"><thead><tr><th>{t('Design')}</th>{names.map(name => <th key={name} title={name}>{labelOf(name)}{pair ? <small>{t('Quick → Fitted')}</small> : null}</th>)}<th>{t('Limits')}</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.design} className={`${row.design === selected ? 'selected' : ''}${row.design === found.winner ? ' winner' : ''}`} onClick={onSelect ? () => onSelect(row.design) : undefined}>
        <td>{onSelect ? <button type="button" className="opt-linkish" onClick={event => { event.stopPropagation(); onSelect(row.design); }}>{title(row.design)}</button> : title(row.design)}
          {row.design === found.winner && <b className="opt-badge c-front">{t('Winner')}</b>}{row.start && <small>{t('Start')}</small>}</td>
        {row.status === 'ok' ? <>{names.map(name => <td key={name}>{pair ? `${shown(name, row.quick?.[name])} → ` : ''}<b>{shown(name, row.fitted?.[name])}</b></td>)}
          <td className={row.feasible ? '' : 'err'}>{row.feasible ? t('holds') : t('breaks {limits}', { limits: row.broken.map(name => labelOf(name).split(',')[0].toLowerCase()).join(', ') })}{row.flags.includes('stress') || row.flags.includes('movement') ? <small className="err">{t('not settled')}</small> : null}</td></>
          : <td colSpan={names.length + 1} className="err">{row.error}</td>}</tr>)}</tbody></table></div>}
  </div>;
}

/** Asked before a run whose walls are too thin for Quick, or whose Fitted part takes long. */
export function BeforeRun({ found, onRun, onEvery, onQuick, onCancel }) {
  const { lines } = beforeRun(found);
  return <div className="opt-banner opt-before" role="alertdialog" aria-label={t('Before this run')}>
    <AlertTriangle size={16} aria-hidden="true" />
    <span>{lines.map(line => <span key={line} className="opt-before-line">{line}</span>)}</span>
    <button type="button" className="button primary" onClick={onRun}>{t(found.missing || found.mode === 'off' ? 'Run with Quick only' : 'Run it')}</button>
    {found.mode === 'best' && !found.missing && found.every_minutes !== undefined && <button type="button" className="button" onClick={onEvery}>{t('Every design with Fitted, about {time}', { time: minutesSpan(found.every_least, found.every_minutes) })}</button>}
    {found.long && !found.missing && <button type="button" className="button" onClick={onQuick}>{t('Without the check')}</button>}
    <button type="button" className="button" onClick={onCancel}>{t('Cancel')}</button>
  </div>;
}

/** How a study has its best designs checked: shown in its setup when a goal or limit is a stress. */
export function FittedChoice({ value, onChange, dis }) {
  return <div className="opt-fitted-choice">
    <label className="opt-field wide"><span>{t('Check with Fitted')} <InfoTip about={t('the check with Fitted')}>{t('The search solves every design with Quick. The start and the best designs are then solved with Fitted, and the winner is named from those answers only. If none holds the limits, the next ones are checked, up to the most you allow. Designs that were not checked say so.')}</InfoTip></span>
      <select aria-label={t('Check with Fitted')} value={value.mode} onChange={event => onChange({ ...value, mode: event.target.value })} {...dis}>
        <option value="best">{t('The best few designs')}</option><option value="every">{t('Every design (slow)')}</option><option value="off">{t('None: Quick only')}</option></select></label>
    {value.mode === 'best' && <><label className="opt-field"><span>{t('How many')}</span><input type="number" min="1" max="20" value={value.count} onChange={event => onChange({ ...value, count: event.target.value === '' ? '' : Number(event.target.value) })} {...dis} /></label>
      <label className="opt-field"><span>{t('At most')}</span><input type="number" min="1" max="20" value={value.most} onChange={event => onChange({ ...value, most: event.target.value === '' ? '' : Number(event.target.value) })} {...dis} /></label></>}
    {value.mode === 'off' && <small className="opt-hint">{t('The best design will say: {label}.', { label: t(QUICK_ONLY) })}</small>}
  </div>;
}
