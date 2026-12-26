import React, { useState } from 'react';
import { Check, CircleAlert, RotateCcw } from 'lucide-react';
import { t } from '../i18n/index.js';

/* Changes the assistant tried that did not pass their checks, as one quiet card instead of one red box per try: what went wrong in
   plain words, how many tries, and the checker's exact words folded underneath. A try that is followed by one that passed is not shown
   at all: it was the assistant correcting itself. */

/** The checker's message in a few plain words, and the line it points at. */
export function plainProblem(problem) {
  const text = String(problem || '');
  const line = /\.mt:(\d+):/.exec(text)?.[1] || /\bline (\d+)\b/.exec(text)?.[1];
  const symbol = /Unknown MT symbol ([\w.]+)/.exec(text)?.[1];
  const at = line ? ` (line ${line})` : '';
  if (symbol) return `Uses ${symbol}, which MT does not know${at}`;
  if (/SEARCH text is not in the file/i.test(text)) return 'The text it meant to replace is not in the file';
  if (/does not build/i.test(text)) return `It does not build${at}`;
  return text.split(/(?<=\.)\s/)[0].slice(0, 120);
}

/** Cards in the order they came, with every failed change folded into one entry (or none, when a later change passed). */
export function groupFailed(cards) {
  const failed = cards.filter(item => item.skill === 'propose_edit' && !item.result?.ok && !item.result?.error);
  if (!failed.length) return cards.map(observation => ({ observation }));
  const passed = cards.some(item => item.skill === 'propose_edit' && item.result?.ok);
  const out = [];
  for (const observation of cards) {
    if (!failed.includes(observation)) out.push({ observation });
    else if (!passed && observation === failed[0]) out.push({ tries: failed.map(item => item.result) });
  }
  return out;
}

export function FailedTries({ tries, onInsertDraft, onUndoInsert, stale }) {
  const last = tries[tries.length - 1] || {};
  const reason = plainProblem((last.problems || [])[0]);
  const [opened, setOpened] = useState(false);
  const draft = [...tries].reverse().find(row => row.proposed_source);   // the last try that got as far as a whole text
  return <div className="chat-methods mtc-proposal mtc-card mtc-failed" role="group" aria-label={t('A change that did not pass its checks')}>
    <div className="mtc-failed-head"><CircleAlert size={15} aria-hidden="true" />
      <div><strong>{t('Couldn’t make a change that builds')}</strong>
        <span className="mtc-dim">{tries.length > 1 ? `${tries.length} tries · ` : ''}{reason}</span></div></div>
    <details className="mtc-failed-details"><summary>{t('What the checks said')}</summary>
      <ol>{tries.map((row, i) => <li key={i}><span>{plainProblem((row.problems || [])[0])}</span>
        <pre>{(row.problems || []).join('\n')}</pre></li>)}</ol></details>
    {draft && onInsertDraft && <div className="mtc-card-foot">
      <span className="mtc-dim">{opened ? t('In the unsaved draft: fix it in the code (the Chat waits until it builds), or Undo') : t('You can still open it and fix it by hand')}</span>
      <button type="button" className="button" disabled={opened || stale}
        title={stale ? t('The model changed since: ask again') : t('Put the last try in this file’s unsaved draft and show the code beside the 3D view (Split). It did not pass its checks, so the code shows what is wrong.')}
        onClick={async () => { if (await onInsertDraft({ proposed_source: draft.proposed_source, label: `${draft.summary || 'The change'} (it did not pass its checks)` })) setOpened(true); }}>
        {opened ? <><Check size={14} /> {t('In the draft')}</> : t('Open in the draft')}</button>
      {opened && onUndoInsert && <button type="button" className="button" title={t('Put the draft back as it was before this try')}
        onClick={() => { if (onUndoInsert(draft.proposed_source, draft.summary || 'The change')) setOpened(false); }}><RotateCcw size={14} /> {t('Undo')}</button>}</div>}
  </div>;
}
