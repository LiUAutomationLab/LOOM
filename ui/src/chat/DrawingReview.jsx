import React, { useState } from 'react';
import { Check, Loader2, X } from 'lucide-react';
import { api } from '../model.js';
import './drawingReview.css';

const VIEW_ORDER = [['top', 'Top'], ['iso', '3D'], ['front', 'Front'], ['right', 'Right']];

/** 'At the front (y 0 to 20)' -> ['At the front', 'y 0–20']: the choice in words, its range quieter beside it. */
const splitOption = label => {
  const found = /^(.*?)\s*\(([^()]*)\)\s*$/.exec(String(label || ''));
  return found ? [found[1], found[2].replace(/(\d)\s+to\s+(-?\d)/g, '$1–$2')] : [String(label || ''), ''];
};

/** What a part built from a drawing is checked by, on its proposal card: the drawing beside the built part's views (laid out as a
 *  third-angle drawing: top above front), the stated sizes ticked against the built part, and what the drawing left open, asked as
 *  choices. An answer rebuilds the part from the spec without a model (/api/chat/drawing-answer) and replaces the card's proposal. */
export default function DrawingReview({ review, payload, onRebuilt }) {
  const [answers, setAnswers] = useState(() => Object.fromEntries((review.choices || []).map(row => [row.id, row.current])));
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [zoom, setZoom] = useState(null);
  if (review.error) return <p className="chat-hint">The drawing comparison could not be made: {review.error}</p>;
  const pictures = review.pictures || {}, ticks = review.ticks || [], choices = review.choices || [];
  const failed = ticks.filter(row => !row.ok).length;
  const changed = choices.some(row => answers[row.id] && answers[row.id] !== row.current);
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
  return <div className="mtc-drawing" role="group" aria-label="Built part against the drawing">
    {choices.length > 0 && <fieldset className="mtc-drawing-choices">
      <legend>Left open by the drawing</legend>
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
          title={changed ? 'Build the part again with these choices' : 'The part is built with the choices marked now'}>
          {busy ? <><Loader2 size={13} className="mtc-spin" /> Rebuilding…</> : choices.length > 1 ? 'Rebuild with these' : 'Rebuild with this'}</button>
        {!changed && <span className="mtc-dim">Built with the one marked now</span>}
      </div>
      {error && <p className="chat-error" role="alert">{error}</p>}
    </fieldset>}
    {(review.sheets?.length > 0 || Object.keys(pictures).length > 0) && <div className="mtc-drawing-compare">
      {review.sheets?.[0] && <figure className="mtc-drawing-sheet"><button type="button" onClick={() => setZoom(review.sheets[0])} title="Show the drawing larger">
        <img src={review.sheets[0]} alt="The drawing" /></button><figcaption>Drawing</figcaption></figure>}
      <div className="mtc-drawing-views">{VIEW_ORDER.filter(([key]) => pictures[key]).map(([key, label]) =>
        <figure key={key}><button type="button" onClick={() => setZoom(pictures[key])} title={`Show the ${label} view larger`}>
          <img src={pictures[key]} alt={`Built part, ${label} view`} /></button><figcaption>{label}</figcaption></figure>)}</div>
    </div>}
    {ticks.length > 0 && <details className="mtc-drawing-ticks" open={failed > 0}>
      <summary>{failed ? <><X size={13} className="bad" aria-hidden="true" /> {failed} of {ticks.length} stated sizes do not match</>
        : <><Check size={13} className="good" aria-hidden="true" /> All {ticks.length} stated sizes match the built part</>}</summary>
      <table><thead><tr><th></th><th>What</th><th>Stated</th><th>Built</th></tr></thead>
        <tbody>{ticks.map((row, i) => <tr key={i} data-ok={row.ok ? 'yes' : 'no'}>
          <td>{row.ok ? <Check size={12} className="good" aria-label="matches" /> : <X size={12} className="bad" aria-label="does not match" />}</td>
          <td>{row.name}</td><td>{row.stated}</td><td>{row.measured}{row.note ? <small> · {row.note}</small> : null}</td></tr>)}</tbody></table>
      <p className="chat-hint">The ticks check the part against the sizes read from the drawing. A size read wrongly, or a feature on the wrong side, still
        ticks: compare the views with the drawing.</p>
    </details>}
    {(review.assumptions?.length > 0 || review.questions?.length > 0) && <details className="mtc-drawing-open">
      <summary>What the reader assumed ({(review.assumptions || []).length}) and asked ({(review.questions || []).length})</summary>
      {review.assumptions?.length > 0 && <ul>{review.assumptions.map((text, i) => <li key={i}>{text}</li>)}</ul>}
      {review.questions?.length > 0 && <ul className="asked">{review.questions.map((text, i) => <li key={i}>{text}</li>)}</ul>}
      <p className="chat-hint">If one is wrong, say so in the Chat (or point at the part with the crosshair) and it is changed.</p>
    </details>}
    {zoom && <div className="mtc-drawing-zoom" role="dialog" aria-label="Picture" onClick={() => setZoom(null)}><img src={zoom} alt="" /></div>}
  </div>;
}
