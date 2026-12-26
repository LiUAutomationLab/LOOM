import React from 'react';
import { Check, History, Loader2, RotateCcw, X } from 'lucide-react';
import { runAction } from '../actions.js';
import { t } from '../i18n/index.js';

// The answer to a / command in the Chat thread (chat/slashCommands.js, mtstudio/studio/chat/slash.py): a title, rows of
// [what, value, verdict] and short lines. A /param card that waits (Ask before applying) has Apply; once applied it says so.
// A row of one cell is a heading (/help's Project commands). A card may carry `open` ({ label, action }): a button to the page it talks about (Agents > Proposals, the Brief),
// and `actions` ([{ label, line?, save?, of_saved? }]): buttons that run a / line again (onAction), as /compact's Undo and /checkpoint's Save first.
// `row_commands` (one / line per row, /find and /class) makes each row's name a link that runs it (onCommand); `example` is MT shown as code.
const VERDICT = { pass: 'pass', fail: 'fail', measured: '', added: 'added', removed: 'removed', changed: 'changed', unknown: 'unknown', error: 'error', unchecked: 'unchecked', duplicate: 'duplicate' };

export default function SlashCard({ card, applied, stale, onApply, onUndo, onRewind, onCommand, onAction }) {
  if (!card) return null;
  const wide = card.command === 'help', plain = card.command === 'skills' || Boolean(card.plain);   // the third column is text, not a verdict
  const linked = (row, i) => card.row_commands?.[i] && onCommand
    ? <button type="button" className="mtc-slash-link" onClick={() => onCommand(card.row_commands[i])} title={card.row_commands[i]}><code>{row[0]}</code></button> : null;
  return <div className={`chat-methods mtc-slash${card.ok ? '' : ' failed'}`} role="group" aria-label={`/${card.command} result`}>
    <p className="mtc-proposal-head">{card.pending ? <Loader2 size={13} className="mtc-spin" aria-hidden="true" /> : card.ok ? <Check size={13} aria-hidden="true" /> : <X size={13} aria-hidden="true" />}<strong>{card.title}</strong></p>
    {card.rows?.length > 0 && <table className={`mtc-slash-rows${wide ? ' help' : ''}`}><tbody>{card.rows.map((row, i) => row.length === 1 ? <tr key={i}><th scope="colgroup" colSpan={3}>{row[0]}</th></tr> : <tr key={i}>
      <th scope="row">{linked(row, i) || (wide || plain ? <code>{row[0]}</code> : row[0])}</th><td>{row[1]}</td>
      <td>{wide ? <code>{row[2]}</code> : plain ? <small>{row[2]}</small> : row[2] && VERDICT[row[2]] !== '' ? <span className={`mtc-verdict ${row[2]}`}>{(VERDICT[row[2]] || row[2]).replace(/_/g, ' ')}</span> : null}</td></tr>)}</tbody></table>}
    {(card.lines || []).map((line, i) => <p key={i} className="chat-hint">{line}</p>)}
    {card.example && <pre className="mtc-slash-example"><code>{card.example}</code></pre>}
    {card.actions?.length > 0 && onAction && <div className="mtc-proposal-actions">{card.actions.map((action, i) =>   // /compact's Undo, /checkpoint's Save first
      <button key={i} type="button" className={`button${i === 0 ? ' primary' : ''}`} onClick={() => onAction(action)}>{action.label}</button>)}</div>}
    {card.open && <div className="mtc-proposal-actions"><button type="button" className="button" onClick={() => runAction(card.open.action)}>{card.open.label}</button></div>}
    {card.proposed_source && <div className="mtc-proposal-actions">
      {applied ? <span className="chat-hint"><Check size={13} aria-hidden="true" /> {t('In the draft.')}</span>
        : <button type="button" className="button primary" disabled={stale} onClick={onApply}
          title={stale ? t('The draft changed since: type the command again') : t('Put this change in the unsaved draft')}>{t('Apply to draft')}</button>}
      {applied && onUndo && <button type="button" className="button" onClick={onUndo} title={t('Take this change back (the same as /undo)')}><RotateCcw size={14} /> {t('Undo')}</button>}
      {applied && onRewind && <button type="button" className="button" onClick={onRewind} title="Take back this change and every Chat change after it (/redo puts them back)"><History size={14} /> {t('Go back to here')}</button>}
      {stale && !applied && <span className="chat-hint">{t('The draft changed since: type the command again.')}</span>}
    </div>}
  </div>;
}
