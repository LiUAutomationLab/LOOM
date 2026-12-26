import React, { useState } from 'react';
import { Check, Loader2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import DimensionCheck from './DimensionCheck.jsx';
import './drawingReview.css';
import { t } from '../i18n/index.js';

// The words that tell the Chat these are answers for the drawing reader (chat/agent.py passes the message on as the reader's note).
export const READER_ANSWERS = "Answers to the drawing reader's questions:";

const VIEW_ORDER = [['top', 'Top'], ['iso', '3D'], ['front', 'Front'], ['right', 'Right']];

/** 'At the front (y 0 to 20)' -> ['At the front', 'y 0–20']: the choice in words, its range quieter beside it. */
const splitOption = label => {
  const found = /^(.*?)\s*\(([^()]*)\)\s*$/.exec(String(label || ''));
  return found ? [found[1], found[2].replace(/(\d)\s+to\s+(-?\d)/g, '$1–$2')] : [String(label || ''), ''];
};

/** What a part built from a drawing is checked by, on its proposal card: the drawing beside the built part's views (laid out as a
 *  third-angle drawing: top above front), the stated sizes ticked against the built part, and what the drawing left open, asked as
 *  choices. An answer rebuilds the part from the spec without a model (/api/chat/drawing-answer) and replaces the card's proposal. */
/** What the reader model saw comparing the drawing with the built views (chat/drawing.look_views): one line per view that differs,
 *  or one line that they match. Nothing when it did not look. */
/** The card's one answer (chat/check.py verdict): matches the drawing, or does not and why. Above the separate checks, so a lenient one
 *  can never read as a pass over another's failure. */
function Verdict({ verdict }) {
  if (!verdict) return null;
  if (verdict.ok) return <p className="mtc-drawing-verdict good"><Check size={14} aria-hidden="true" /> <strong>{t('Matches the drawing')}</strong>
    {verdict.unchecked ? <span className="mtc-dim">{t('· {unchecked} dimensions could not be checked', { unchecked: verdict.unchecked })}</span> : null}</p>;
  return <div className="mtc-drawing-verdict bad"><p><X size={14} aria-hidden="true" /> <strong>{t('Does not match the drawing yet')}</strong></p>
    <ul>{verdict.reasons.map((text, i) => <li key={i}>{text}</li>)}</ul>
    <p className="mtc-dim">{t('Answer the reader\'s questions below, or say “fix it”.')}</p></div>;
}

function ViewLook({ look }) {
  if (!look || !(look.views || []).length) return look?.error ? <p className="mtc-drawing-look mtc-dim">{t('Did not look at the views: {error}', { error: look.error })}</p> : null;
  const differ = (look.views || []).filter(row => row.matches === 'no' && String(row.difference || '').trim());
  if (!differ.length) return <p className="mtc-drawing-look"><span className="mtc-ok-text">✓</span> {t('Looked at the built views: they match the drawing')}{look.model ? ` (${look.model})` : ''}.</p>;
  return <div className="mtc-drawing-look"><p>{t('Looked at the built views')}{look.model ? ` (${look.model})` : ''}: {differ.length} differ{differ.length === 1 ? 's' : ''} {t('from the drawing')}</p>
    <ul>{differ.map((row, i) => <li key={i}><strong>{row.view}</strong>: {row.difference}</li>)}</ul>
    <p className="mtc-dim">{t('Say “fix it” to rebuild these, or Accept if the drawing is read wrong.')}</p></div>;
}

export default function DrawingReview({ review, payload, onRebuilt }) {
  const [answers, setAnswers] = useState(() => Object.fromEntries((review.choices || []).map(row => [row.id, row.current])));
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [zoom, setZoom] = useState(null);
  const [replies, setReplies] = useState({});   // answers to the reader's own questions (not the placement choices below)
  if (review.error) return <p className="chat-hint">{t('The drawing comparison could not be made: {error}', { error: review.error })}</p>;
  const pictures = review.pictures || {}, ticks = review.ticks || [], choices = review.choices || [];
  const failed = ticks.filter(row => !row.ok).length;
  const changed = choices.some(row => answers[row.id] && answers[row.id] !== row.current);
  // the questions the reader could not settle, even after its closer look: shown open, each with a box, not folded away as notes
  // (the human test of 2026-12-11: they were in a folded list with no way to answer, and the part was built on the guess)
  const questions = (review.questions || []).filter(text => String(text || '').trim());
  const answered = questions.some((_, i) => String(replies[i] || '').trim());
  const readAgain = () => {
    const lines = questions.map((text, i) => String(replies[i] || '').trim() ? `- ${text} Answer: ${String(replies[i]).trim()}` : '').filter(Boolean);
    window.dispatchEvent(new CustomEvent('mt-chat-command', { detail: { mode: 'ask', at: Date.now(), images: review.sheets || [],
      text: `Build this part from the attached drawing again. ${READER_ANSWERS}\n${lines.join('\n')}` } }));
  };
  const rebuild = async () => {
    setBusy(true); setError('');
    try {
      const result = await api('/api/chat/drawing-answer', { method: 'POST', body: JSON.stringify({
        project: review.project || payload?.project, source_path: payload?.source_path, source: payload?.source, answers, sheets: review.sheets || [] }) });
      if (!result.ok) throw new Error((result.problems || []).join('; ') || 'The part did not build with these choices');
      onRebuilt?.(result);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="mtc-drawing" role="group" aria-label={t('Built part against the drawing')}>
    <Verdict verdict={review.verdict} />
    <DimensionCheck validation={review.validation} />
    <ViewLook look={review.look} />
    {choices.length > 0 && <fieldset className="mtc-drawing-choices">
      <legend>{t('Left open by the drawing')}</legend>
      {choices.map(row => <div key={row.id} className="mtc-drawing-choice">
        <p className="mtc-drawing-question">{row.question}</p>
        {row.options.map(option => { const [words, range] = splitOption(option.label);
          return <label key={option.id}>
            <input type="radio" name={row.id} checked={answers[row.id] === option.id} disabled={busy}
              onChange={() => setAnswers(current => ({ ...current, [row.id]: option.id }))} />
            <span>{words}{(range || option.id === row.current) && <small> {[range, option.id === row.current && 'now'].filter(Boolean).join(' · ')}</small>}</span></label>; })}
      </div>)}
      <div className="mtc-drawing-foot">
        <button type="button" className="button" disabled={busy || !changed} onClick={rebuild}
          title={changed ? t('Build the part again with these choices') : t('The part is built with the choices marked now')}>
          {busy ? <><Loader2 size={13} className="mtc-spin" /> {t('Rebuilding…')}</> : choices.length > 1 ? t('Rebuild with these') : t('Rebuild with this')}</button>
        {!changed && <span className="mtc-dim">{t('Built with the one marked now')}</span>}
      </div>
      {error && <p className="chat-error" role="alert">{error}</p>}
    </fieldset>}
    {(review.sheets?.length > 0 || Object.keys(pictures).length > 0) && <div className="mtc-drawing-compare">
      {review.sheets?.[0] && <figure className="mtc-drawing-sheet"><button type="button" onClick={() => setZoom(review.sheets[0])} title={t('Show the drawing larger')}>
        <img src={review.sheets[0]} alt={t('The drawing')} /></button><figcaption>{t('Drawing')}</figcaption></figure>}
      <div className="mtc-drawing-views">{VIEW_ORDER.filter(([key]) => pictures[key]).map(([key, label]) =>
        <figure key={key}><button type="button" onClick={() => setZoom(pictures[key])} title={t('Show the {label} view larger', { label: label })}>
          <img src={pictures[key]} alt={t('Built part, {label} view', { label: label })} /></button><figcaption>{label}</figcaption></figure>)}</div>
    </div>}
    {ticks.length > 0 && <details className="mtc-drawing-ticks" open={failed > 0}>
      <summary>{failed ? <><X size={13} className="bad" aria-hidden="true" /> {failed} of {ticks.length} {t('stated sizes do not match')}</>
        : <><Check size={13} className="good" aria-hidden="true" /> {t('All')} {ticks.length} {t('stated sizes match the built part')}</>}</summary>
      <table><thead><tr><th></th><th>{t('What')}</th><th>{t('Stated')}</th><th>{t('Built')}</th></tr></thead>
        <tbody>{ticks.map((row, i) => <tr key={i} data-ok={row.ok ? 'yes' : 'no'}>
          <td>{row.ok ? <Check size={12} className="good" aria-label="matches" /> : <X size={12} className="bad" aria-label={t('does not match')} />}</td>
          <td>{row.name}</td><td>{row.stated}</td><td>{row.measured}{row.note ? <small> · {row.note}</small> : null}</td></tr>)}</tbody></table>
      <p className="chat-hint">{t('Compare the views with the drawing too.')} <InfoTip about={t('the ticks')}>{t('The ticks check the part against the sizes read from the drawing. A size read wrongly, or a feature on the wrong side, still ticks.')}</InfoTip></p>
    </details>}
    {questions.length > 0 && <fieldset className="mtc-drawing-asked" aria-label={t('The reader\'s questions')}>
      <legend>{t('The reader is not sure about')} {questions.length === 1 ? t('one thing') : t('{length} things', { length: questions.length })}</legend>
      <p className="chat-hint">{t('Answer what you can; it reads the drawing again.')} <InfoTip about={t('the answers')}>{t('The part above is built on its best guess. Answer from the drawing, or say what you mean.')}</InfoTip></p>
      {questions.map((text, i) => <label key={i} className="mtc-drawing-ask">
        <span>{text}</span>
        <input type="text" value={replies[i] || ''} placeholder={t('Your answer (leave empty to keep its guess)')} aria-label={t('Answer: {text}', { text: text })}
          onChange={event => setReplies(current => ({ ...current, [i]: event.target.value }))}
          onKeyDown={event => { if (event.key === 'Enter' && answered) readAgain(); }} />
      </label>)}
      <button type="button" className="button primary" disabled={!answered} onClick={readAgain}
        title={answered ? t('Send your answers and the drawing to the Chat: it reads the drawing again and rebuilds the part') : t('Answer at least one question first')}>
        {t('Read the drawing again with my answers')}</button>
    </fieldset>}
    {review.assumptions?.length > 0 && <details className="mtc-drawing-open">
      <summary>{t('What the reader assumed ({length})', { length: review.assumptions.length })}</summary>
      <ul>{review.assumptions.map((text, i) => <li key={i}>{text}</li>)}</ul>
      <p className="chat-hint">{t('Wrong? Say so in the Chat.')} <InfoTip about={t('correcting it')}>{t('You can also point at the part with the crosshair.')}</InfoTip></p>
    </details>}
    {zoom && <div className="mtc-drawing-zoom" role="dialog" aria-label={t('Picture')} onClick={() => setZoom(null)}><img src={zoom} alt="" /></div>}
  </div>;
}
