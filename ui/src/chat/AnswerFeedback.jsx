import React, { useState } from 'react';
import { Check, ThumbsDown, ThumbsUp } from 'lucide-react';
import { api } from '../model.js';
import { getSetting } from '../settings.js';
import { t } from '../i18n/index.js';

/* Thumbs under an answer, as in Claude. Up only marks the answer on this computer. Down asks what was wrong in one line, and Send saves it
   as a report in the app's feedback list (the same one the helpers and Report a problem use), with the question, the start of the answer
   and the tools it used; nothing is sent until Send is pressed. */
export default function AnswerFeedback({ turn, sourcePath }) {
  const key = `mt-chat-vote:${turn.thread_id || ''}:${String(turn.question || '').slice(0, 80)}`;
  const [vote, setVote] = useState(() => sessionStorage.getItem(key) || '');
  const [asking, setAsking] = useState(false), [reason, setReason] = useState(''), [sent, setSent] = useState(false), [error, setError] = useState('');
  const mark = value => { setVote(value); if (value) sessionStorage.setItem(key, value); else sessionStorage.removeItem(key); };
  const send = async () => {
    setError('');
    try {
      await api('/api/feedback/create', { method: 'POST', body: JSON.stringify({
        kind: 'bug', title: `Chat answer: ${String(turn.question || '').slice(0, 120)}`, description: reason.trim() || 'The answer was not right.',
        actual: String(turn.reply || '').slice(0, 1500), steps: (turn.trace || turn.steps || []).map(step => step.label).filter(Boolean).slice(0, 20),
        context: { workspace: 'chat', file: sourcePath || '', view: turn.mode || '' }, reporter: getSetting('general.name') || '' }) });
      setSent(true); setAsking(false);
    } catch (failure) { setError(failure.message); }
  };
  return <>
    <button type="button" className={`mtc-tool ${vote === 'up' ? 'on' : ''}`} title={t('Good answer')} aria-label={t('Good answer')} aria-pressed={vote === 'up'}
      onClick={() => { mark(vote === 'up' ? '' : 'up'); setAsking(false); }}><ThumbsUp size={14} /></button>
    <button type="button" className={`mtc-tool ${vote === 'down' ? 'on' : ''}`} title={sent ? t('Reported: thank you') : t('Not right: say what was wrong')} aria-label={t('Bad answer')} aria-pressed={vote === 'down'}
      onClick={() => { mark(vote === 'down' && !sent ? '' : 'down'); setAsking(!sent && vote !== 'down'); }}>{sent ? <Check size={14} /> : <ThumbsDown size={14} />}</button>
    {asking && <form className="mtc-vote-form" onSubmit={event => { event.preventDefault(); send(); }}>
      <input autoFocus value={reason} maxLength={400} placeholder={t('What was wrong?')} aria-label={t('What was wrong with this answer')} onChange={event => setReason(event.target.value)} />
      <button type="submit" className="mtc-link-btn">{t('Send')}</button>
      <button type="button" className="mtc-link-btn" onClick={() => setAsking(false)}>{t('Cancel')}</button>
      {error && <span className="chat-error">{error}</span>}
    </form>}
  </>;
}
