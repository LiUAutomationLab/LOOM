import React from 'react';
import { LockKeyhole, LockKeyholeOpen, X } from 'lucide-react';
import { t } from '../i18n/index.js';
import { markLabel, markTitle } from './viewRecord.js';

// The marks of the message being written, above its text: which face each is on, the part to pick when it covers several, and "Change only this".
export default function MarkChips({ marks, onChoose, onLock, onRemove }) {
  if (!marks.length) return null;
  return <div className="mtc-files mtc-spotmarks" aria-label={t('Marked in 3D')}>{marks.map((mark, i) => <span key={mark.id} className={`mtc-spotmark ${mark.lost ? 'lost' : ''}`} data-testid="chat-mark">
    <b title={mark.record ? markTitle(mark) : undefined}>{i + 1}. {mark.body ? markLabel(mark) : t('Which part?')}</b>
    {mark.lost && <em>{mark.lost}</em>}
    {mark.bodies.length > 1 && <span className="mtc-spotmark-parts" role="group" aria-label={t('The part you mean')}>{mark.bodies.slice(0, 6).map(row =>
      <button type="button" key={row.body} className={row.body === mark.body ? 'on' : ''} aria-pressed={row.body === mark.body} onClick={() => onChoose(mark.id, row.body)}>{row.name}</button>)}</span>}
    {mark.record?.part && <button type="button" className={mark.only ? 'on' : ''} aria-pressed={mark.only} onClick={() => onLock(mark.id, !mark.only)}
      title={mark.only ? t('Only this part may change. Click to let other parts change too') : t('Other parts may change too. Click to change only this part')}>
      {mark.only ? <LockKeyhole size={12} aria-hidden="true" /> : <LockKeyholeOpen size={12} aria-hidden="true" />}{t('Change only')} {mark.record.part}</button>}
    <button type="button" className="mtc-spotmark-x" aria-label={t('Remove this mark')} onClick={() => onRemove(mark.id)}><X size={12} /></button></span>)}</div>;
}

export const SentMarks = ({ marks }) => (Array.isArray(marks) ? marks : []).map((mark, i) => <span key={`mark${i}`} className="mtc-chip mtc-pick" title={markTitle(mark)}>{markLabel(mark)}</span>);
