import React from 'react';
import { Check, X } from 'lucide-react';
import './drawingReview.css';
import { t } from '../i18n/index.js';

/** The built part checked against the drawing dimension by dimension (harness/validator.against_spec, no model): "N of M dimensions
 *  match", each mismatch by name with the drawing's value against the part's, and what could not be checked. A mismatch is never folded
 *  away: the list is open whenever one fails. Used by the drawing card and by the guided plan's steps card. */
export default function DimensionCheck({ validation }) {
  if (!validation) return null;
  const rows = validation.rows || [], mismatches = validation.mismatches || rows.filter(row => !row.ok), unchecked = validation.unchecked || [];
  if (!rows.length && !unchecked.length && !(validation.problems || []).length) return null;
  const failed = mismatches.length > 0 || validation.verdict === 'fail';
  // green only when every dimension was measured: "5 of 5 match" with 11 never checked is not a pass (the clevis, 2026-12-11)
  const complete = rows.length > 0 && !unchecked.length;
  return <div className="mtc-dimcheck" role="group" aria-label={t('Checked against the drawing')} data-verdict={validation.verdict || 'unknown'}>
    <p className={`mtc-dimcheck-head ${failed ? 'bad' : complete ? 'good' : ''}`}>
      {failed ? <X size={13} aria-hidden="true" /> : complete ? <Check size={13} aria-hidden="true" /> : null}
      <strong>{t('Dimensions:')}</strong> {rows.length ? `${validation.matched} of ${validation.total} measured match${unchecked.length ? `, ${unchecked.length} could not be measured` : ''}` : (validation.summary || t('nothing could be measured'))}</p>
    {mismatches.length > 0 && <ul className="mtc-dimcheck-bad">{mismatches.map((row, i) => <li key={i}>
      <span>{row.name}</span>{t(': the drawing has')} <b>{row.expected}</b>{t(', the part has')} <b>{row.measured}</b>{row.note ? <small> · {row.note}</small> : null}</li>)}</ul>}
    {!rows.length && (validation.problems || []).length > 0 && <p className="chat-hint">{validation.problems[0]}</p>}
    {(rows.length > 0 || unchecked.length > 0) && <details className="mtc-dimcheck-all">
      <summary>{rows.length} measured{unchecked.length ? t(', {length} not checked', { length: unchecked.length }) : ''}</summary>
      {rows.length > 0 && <table><thead><tr><th></th><th>{t('Dimension')}</th><th>{t('Drawing')}</th><th>{t('Part')}</th></tr></thead>
        <tbody>{rows.map((row, i) => <tr key={i} data-ok={row.ok ? 'yes' : 'no'}>
          <td>{row.ok ? <Check size={12} className="good" aria-label="matches" /> : <X size={12} className="bad" aria-label={t('does not match')} />}</td>
          <td>{row.name}</td><td>{row.expected}</td><td>{row.measured}</td></tr>)}</tbody></table>}
      {unchecked.length > 0 && <><p className="mtc-dim">{t('Could not check:')}</p><ul>{unchecked.map((text, i) => <li key={i}>{text}</li>)}</ul></>}
    </details>}
  </div>;
}
