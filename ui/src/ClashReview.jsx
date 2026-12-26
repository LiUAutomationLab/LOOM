import React, { useState } from 'react';
import { Check, RotateCcw } from 'lucide-react';
import { formatValue } from './analysisPanelModel.js';
import { lengthLabel } from './format.js';
import { REASONS, accepted, alike, clashVerdict, familyLabel, pairOf, plainName, takenBack } from './clashReview.js';
import { t } from './i18n/index.js';

async function keep(payload) {
  const response = await fetch('/api/harness/clash', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' }, body: JSON.stringify(payload) });
  let data = null;
  try { data = await response.json(); } catch { /* not JSON */ }
  if (!response.ok) throw new Error(data?.error || `Request failed (${response.status})`);
  return data;
}

// One thing found in the 3D view: its number (as on the marker), the two parts, and a click that shows only it.
export function Card({ row, focus, onFocus, tone = '', children, title }) {
  const on = focus === row.no;
  return <li className={`find-card ${tone}${on ? ' on' : ''}`}>
    <button type="button" className="find-head" aria-pressed={on} disabled={!row.at_m} title={!row.at_m ? t('Its place could not be found') : on ? t('Show all of them again') : t('Show only this one in the 3D view')} onClick={() => onFocus(on ? null : row.no)}>
      <b className="find-no">{row.no}</b><span className="find-name">{title}</span></button>
    {children}</li>;
}

const Pair = ({ a, b }) => <>{a} <i aria-label="and">×</i> {b}</>;

/** Interference, judged by a person: what is open first, then what was accepted. `onResult` takes the answer after a change. */
export default function ClashReview({ path, result, units, decimals, display, focus, onFocus, onResult, onSkip, onFurther }) {
  const [asking, setAsking] = useState(null), [reason, setReason] = useState(''), [also, setAlso] = useState(true), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const rows = result.rows || [], open = rows.filter(row => row.state !== 'accepted' && row.state !== 'expected'), meant = rows.filter(row => row.state === 'expected'), done = rows.filter(row => row.state === 'accepted'), quiet = result.quiet || [];
  const verdict = clashVerdict(result, open.length, done.length + meant.length > 0);   // audit REV-004: green only when every pair was checked
  const amount = row => (row.problem === 'too close' && !(row.gap_m > 1e-6) ? t('touching') : row.problem === 'too close' ? `${lengthLabel(row.gap_m, units, decimals, display)} apart` : row.overlap_m3 ? `${formatValue(row.overlap_m3, 'm3', units, decimals)} shared` : 'overlap, size not measured');
  const was = row => (row.was?.max_volume_m3 ? `You accepted up to ${formatValue(row.was.max_volume_m3, 'm3', units, decimals)}.` : row.was?.min_gap_m ? `You accepted a gap down to ${formatValue(row.was.min_gap_m, 'm', units, decimals)}.` : 'It was accepted as a gap, and now it overlaps.');
  const act = async work => { setBusy(true); setError(''); try { await work(); setAsking(null); } catch (failure) { setError(failure.message); } finally { setBusy(false); } };
  const accept = row => act(async () => {
    const list = [row, ...(also ? alike(rows, row) : [])], why = reason.trim();
    const { rules, on } = await keep({ path, pairs: list.map(pairOf), reason: why });
    onResult(accepted(result, list.map(item => item.no), why, rules, on));
  });
  const back = rule => act(async () => { await keep({ path, forget: true, a: rule[0], b: rule[1] }); onResult(takenBack(result, rule)); });
  const ask = row => { setAsking(row.no); setReason(row.reason || ''); setAlso(true); setError(''); };
  return <div className="clash-review">
    {error && <p className="three-group-error" role="alert">{error}</p>}
    {verdict && <p className={verdict.tone === 'clear' ? 'find-clear' : 'dialog-hint find-partial'} role="status">{verdict.tone === 'clear' && <Check size={14} />} {verdict.text}</p>}
    {result.truncated && <p className="dialog-hint find-partial" role="status">{open.length ? 'It stopped at its time limit, so there may be more. ' : ''}<button type="button" className="link-button" onClick={onFurther}>{t('Look longer')}</button></p>}
    {open.length > 0 && <ul className="find-list" aria-label={t('To look at')}>{open.map(row => {
      const others = asking === row.no ? alike(rows, row) : [];
      return <Card key={row.no} row={row} focus={focus} onFocus={onFocus} tone={row.state} title={<Pair a={row.a} b={row.b} />}>
        <p className="find-facts">{amount(row)}{row.state === 'changed' && <em> {t('Worse than before.')} {was(row)}{row.reason ? ` (${row.reason})` : ''}</em>}</p>
        {asking === row.no ? <form className="find-accept" onSubmit={event => { event.preventDefault(); accept(row); }}>
          <label>{t('Why is this fine?')}<input type="text" list="clash-reasons" autoFocus value={reason} maxLength={300} placeholder={t('Press fit, screw thread…')} onChange={event => setReason(event.target.value)}
            onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); setAsking(null); } }} /></label>
          <datalist id="clash-reasons">{REASONS.map(text => <option key={text} value={text} />)}</datalist>
          {others.length > 0 && <label className="analysis-check"><input type="checkbox" checked={also} onChange={event => setAlso(event.target.checked)} />{t('Also the')} {others.length} other{others.length === 1 ? '' : 's'} between {familyLabel(row)}</label>}
          <div className="find-actions"><button type="submit" className="button primary" disabled={busy}>{t('Accept')}{also && others.length ? ` ${others.length + 1}` : ''}</button>
            <button type="button" className="button" onClick={() => setAsking(null)}>{t('Cancel')}</button></div>
        </form> : <div className="find-actions">{result.can_accept
          ? <button type="button" className="link-button" title={t('This overlap is meant to be there. It is asked about again if it gets worse.')} onClick={() => ask(row)}>{t('Accept…')}</button>
          : <button type="button" className="link-button" title={t('Leave this pair out until the panel closes')} onClick={() => onSkip(row.a, row.b)}>{t('Skip pair')}</button>}</div>}
      </Card>; })}</ul>}
    {!result.can_accept && open.length > 0 && !result.notes?.length && <p className="dialog-hint">{t('To keep accepted pairs, save this model in a project of your User Library.')}</p>}
    {meant.length > 0 && <details className="find-done"><summary>{t('Meant to be there ({length})', { length: meant.length })}</summary><ul className="find-list">{meant.map(row =>
      <Card key={row.no} row={row} focus={focus} onFocus={onFocus} tone="accepted" title={<Pair a={row.a} b={row.b} />}><p className="find-facts">{amount(row)} · {row.reason}</p></Card>)}</ul></details>}
    {done.length > 0 && <details className="find-done"><summary>{t('Accepted ({length})', { length: done.length })}</summary><ul className="find-list">{done.map(row => {
      const shared = rows.filter(other => other.rule && row.rule && other.rule[0] === row.rule[0] && other.rule[1] === row.rule[1]).length;
      return <Card key={row.no} row={row} focus={focus} onFocus={onFocus} tone="accepted" title={<Pair a={row.a} b={row.b} />}>
        <p className="find-facts">{amount(row)}{row.reason ? ` · ${row.reason}` : ''}{row.on ? ` · ${row.on}` : ''}</p>
        {row.rule && <div className="find-actions"><button type="button" className="link-button" disabled={busy} title={shared > 1 ? t('One rule covers {shared} pairs: all of them are open again', { shared: shared }) : t('Ask about this pair again')} onClick={() => back(row.rule)}>
          <RotateCcw size={12} /> {t('Take back')}{shared > 1 ? ` (${shared} pairs)` : ''}</button></div>}</Card>; })}</ul></details>}
    {quiet.length > 0 && <details className="find-done"><summary>{t('Accepted before, not clashing now ({length})', { length: quiet.length })}</summary><ul className="find-list">{quiet.map(rule =>
      <li key={`${rule.a}|${rule.b}`} className="find-card accepted"><span className="find-name"><Pair a={plainName(rule.a)} b={plainName(rule.b)} /></span>
        <p className="find-facts">{rule.reason || t('No reason given')}</p><div className="find-actions"><button type="button" className="link-button" disabled={busy} onClick={() => back([rule.a, rule.b])}>{t('Remove')}</button></div></li>)}</ul></details>}
  </div>;
}

/** Holes out of line, one card each: how far, the sizes, the widest straight pin that still passes, and the move that mends it. */
export function HoleRows({ result, units, decimals, focus, onFocus }) {
  const rows = result.rows || [], value = label => (result.summary || []).find(row => row[0] === label)?.[1] || 0;
  // offsets are often hundredths of a millimetre: never shown as 0.00
  const fine = number => formatValue(number, 'm', units, Math.abs(number) < 1e-4 ? Math.max(decimals, 3) : decimals);
  if (!rows.length) return <p className={value('In line') ? 'find-clear' : 'dialog-hint'} role="status">{value('In line') ? <><Check size={14} /> {t('Every pair of holes that meets is in line.')}</>
    : t('No hole of one part carries on in another part, so there is nothing to compare. It reads round holes only, and the two ends must be near each other.')}</p>;
  return <ul className="find-list" aria-label={t('Holes out of line')}>{rows.map(row => <Card key={row.no} row={row} focus={focus} onFocus={onFocus} tone="open" title={<Pair a={row.a} b={row.b} />}>
    <p className="find-facts"><strong>{fine(row.offset_m)} off</strong>{row.angle_deg > 0.1 ? t(', tilted {value}', { value: formatValue(row.angle_deg, 'deg', units, decimals) }) : ''}. Holes ⌀{fine(row.diameter_a_m)} {t('and ⌀')}{fine(row.diameter_b_m)}{t('; a straight pin up to ⌀')}{fine(row.largest_pin_m)} {t('passes.')}</p>
    <p className="find-facts find-move">{t('To line up, move the hole in')} {row.b} {t('by X')} {fine(-row.shift_m[0])}, Y {fine(-row.shift_m[1])}, Z {fine(-row.shift_m[2])}.</p></Card>)}</ul>;
}
