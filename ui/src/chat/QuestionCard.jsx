import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Check, Circle, Crosshair, MapPin, X } from 'lucide-react';
import { t } from '../i18n/index.js';

/* Questions for the person (ask_person, mtstudio/studio/chat/questions.py): one card, one question open at a time.
   - Answered questions fold to a line above the open one (click a line to change it); questions not reached yet wait below, faded.
   - A question with a suggested answer starts filled in ("suggested"), so the card opens on what needs a look. A question whose answers
     are places (options with at_mm) always starts open: a place needs the person's click or their yes, never a silent default.
   - Picking an answer moves on to the next open question. Keys 1-n pick, the next number points in 3D, Enter takes the suggested one.
   - Pointing arms the 3D view's pick (mt-pick-points / mt-point-picked, the Chat crosshair's protocol); each click is a numbered pin on
     the card and in 3D (mt-question-marks). One place answers at once; several end with Done (or Esc).
   - An option that is a place previews in the real 3D view while it is hovered, open or chosen (its at_mm points as markers).
   The answers go back as the next message, with each point's face selector and position in mm so the model can use them exactly. */

const pointText = (pick, index) => `${index + 1}: ${pick.kind}${pick.owner ? ` of ${pick.owner}` : ''}${pick.meaning ? ` (${pick.meaning})` : ''} at ${pick.point_mm.map(value => Math.round(value * 10) / 10).join(', ')} mm`;
const showMarks = marks => window.dispatchEvent(new CustomEvent('mt-question-marks', { detail: { marks } }));
const toMarks = (points, kind) => (points || []).map((at, i) => ({ at: at.map(value => value / 1000), label: kind === 'pick' ? String(i + 1) : '', kind }));
const suggested = row => row.options.findIndex(option => option.recommended);
const isPlace = row => row.options.some(option => option.at_mm);   // its answers are places on the part: it waits for a look, never fills itself
// A label as the row shows it: a trailing "(explanation)" moves to the tooltip, so the row stays a few words.
const splitLabel = label => { const m = /^(.{3,}?)\s*\(([^()]+)\)\s*$/.exec(label || ''); return m ? [m[1], m[2]] : [label || '', '']; };

// Someone is typing: the box, a field or an editor has the keys, and a card that appears must not take them (its number keys pick answers).
const typing = () => { const at = document.activeElement; return Boolean(at && (['TEXTAREA', 'INPUT', 'SELECT'].includes(at.tagName) || at.isContentEditable)); };

export default function QuestionCard({ result, canSend, onAsk, resolvePick, answered, fresh = false }) {
  const questions = result.questions || [];
  // Each answer: { option, sug } for a chosen answer (sug: filled in from the suggestion, not looked at yet), { pins: true }, or { typed }.
  const [answers, setAnswers] = useState(() => Object.fromEntries(questions
    .filter(row => !isPlace(row) && suggested(row) >= 0).map(row => [row.id, { option: suggested(row), sug: true }])));
  const [open, setOpen] = useState(() => (questions.find(row => !answers[row.id]) || questions[0] || {}).id || '');
  const [picks, setPicks] = useState({}), [pointing, setPointing] = useState(''), [hover, setHover] = useState(null);
  const [typed, setTyped] = useState(''), [sent, setSent] = useState(Boolean(answered)), [problem, setProblem] = useState('');
  const [sentHere, setSentHere] = useState(false);   // the answers were picked on this card; else a later message answered it (typed, or before a reload)
  useEffect(() => { if (answered) setSent(true); }, [answered]);
  const timer = useRef(0), card = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);
  // the keys work at once on a card that just arrived, unless the person is typing (their '1' would pick an answer); never on a remount
  useEffect(() => { if (!answered && fresh && !typing()) card.current?.focus({ preventScroll: true }); }, []);   // eslint-disable-line react-hooks/exhaustive-deps

  const answerOf = row => {
    const got = answers[row.id];
    if (!got) return '';
    if (got.pins) { const pinned = picks[row.id] || []; return pinned.length ? `at the place${pinned.length > 1 ? 's' : ''} I pointed at: ${pinned.map((pick, i) => `${pointText(pick, i)}${pick.selector ? `, selector ${pick.selector}` : ''}`).join('; ')}` : ''; }
    if (got.typed) return got.typed;
    return row.options[got.option]?.label || '';
  };
  const shortAnswer = row => { const got = answers[row.id]; const n = (picks[row.id] || []).length; return got?.pins ? `${n} place${n === 1 ? '' : 's'} picked` : got && 'option' in got ? splitLabel(answerOf(row))[0] : answerOf(row); };

  // Answer the open question and move on to the next one without an answer (after it, then from the top); none left folds the card.
  const answer = (row, value) => {
    const next = { ...answers, [row.id]: value };
    setAnswers(next); setPointing(''); setTyped(''); setProblem('');
    const at = questions.findIndex(item => item.id === row.id);
    const rest = [...questions.slice(at + 1), ...questions.slice(0, at)].find(item => !next[item.id]);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setOpen(rest ? rest.id : ''), 220);   // a moment to see the pick land
  };

  // What the 3D view shows: per question the hovered option's places, else its chosen option's, else (while open) the suggested one's;
  // plus every pin so far.
  const marks = useMemo(() => {
    if (sent) return [];
    const out = [];
    for (const row of questions) {
      const got = answers[row.id];
      const index = hover?.id === row.id ? hover.index : pointing === row.id || got?.pins || got?.typed ? -1   // pointing: only the pins show
        : got && 'option' in got ? got.option : open === row.id ? suggested(row) : -1;
      if (row.options[index]?.at_mm) out.push(...toMarks(row.options[index].at_mm, 'preview'));
      out.push(...toMarks((picks[row.id] || []).map(pick => pick.point_mm), 'pick'));
    }
    return out;
  }, [questions, answers, hover, open, picks, pointing, sent]);
  useEffect(() => { showMarks(marks); }, [marks]);
  useEffect(() => () => showMarks([]), []);   // leaving the card takes its markers away

  useEffect(() => {   // pointing for one question: each click is a pin; one place answers at once, several end with Done or Esc
    if (!pointing) return undefined;
    const row = questions.find(item => item.id === pointing);
    const only = { face: 'face', edge: 'edge', corner: 'vertex' }[row?.point?.kind] || null;   // a question that wants a face takes faces only
    window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: true, only, for: row?.text || '' } }));
    let count = (picks[pointing] || []).length;
    const got = async event => {
      const pick = await resolvePick?.(event.detail || {});
      if (!pick || !row) return;
      count += 1;
      setPicks(current => ({ ...current, [row.id]: row.point?.many ? [...(current[row.id] || []), pick] : [pick] }));
      if (!row.point?.many) answer(row, { pins: true });
    };
    const key = event => { if (event.key === 'Escape') { if (row?.point?.many && count) answer(row, { pins: true }); else setPointing(''); } };
    window.addEventListener('mt-point-picked', got); window.addEventListener('keydown', key);
    return () => { window.removeEventListener('mt-point-picked', got); window.removeEventListener('keydown', key); window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: false } })); };
  }, [pointing]);   // eslint-disable-line react-hooks/exhaustive-deps

  const waiting = questions.filter(row => !answerOf(row));
  const fillable = waiting.filter(row => suggested(row) >= 0);
  const useSuggested = () => {
    const next = { ...answers };
    for (const row of fillable) next[row.id] = { option: suggested(row), sug: true };
    setAnswers(next); setPointing(''); setProblem('');
    setOpen((questions.find(row => !next[row.id]) || {}).id || '');
  };
  const send = () => {
    if (waiting.length) { setProblem(`Answer “${waiting[0].text}” first, or point at the part.`); setOpen(waiting[0].id); return; }
    setPointing(''); setSent(true); setSentHere(true); setOpen(''); showMarks([]);
    onAsk?.(['My answers:', ...questions.map(row => `- ${row.text} → ${answerOf(row)}`)].join('\n'));
  };

  const keys = event => {   // 1-n pick, n+1 points, Enter takes the suggested (or chosen) answer; typing in the box is left alone
    if (sent || !open || event.target.tagName === 'INPUT') return;
    const row = questions.find(item => item.id === open);
    const n = Number(event.key);
    if (n >= 1 && n <= row.options.length) { event.preventDefault(); answer(row, { option: n - 1 }); }
    else if (row.point && n === row.options.length + 1) { event.preventDefault(); setPointing(row.id); }
    else if (event.key === 'Enter' && row.options.length) {
      event.preventDefault();
      const got = answers[row.id];
      answer(row, { option: got && 'option' in got ? got.option : Math.max(0, suggested(row)) });
    }
  };

  const folded = (row, clickable) => <button key={row.id} type="button" className="mtc-qline done" disabled={!clickable}
    onClick={() => { setOpen(row.id); setPointing(''); setTyped(''); }} title={clickable ? t('Change this answer') : undefined}>
    <Check size={13} aria-hidden="true" /><span className="mtc-qline-text">{row.text}</span>
    <span className="mtc-qline-answer">{shortAnswer(row)}</span>{answers[row.id]?.sug && <small className="mtc-rec">suggested</small>}</button>;

  if (sent && !sentHere) return <div className="chat-methods mtc-questions sent" role="group" aria-label={t('Questions answered')}>   {/* not guessed answers (CU-017) */}
    {questions.map(row => <p key={row.id} className="mtc-qline done"><Check size={13} aria-hidden="true" /><span className="mtc-qline-text">{row.text}</span></p>)}
    <p className="mtc-dim mtc-small">{t('Answered in the next message.')}</p></div>;
  if (sent) return <div className="chat-methods mtc-questions sent" role="group" aria-label={t('Your answers')}>
    {questions.map(row => folded(row, false))}</div>;

  const openRow = questions.find(row => row.id === open);
  const keyHint = openRow ? `Keys 1–${openRow.options.length + (openRow.point ? 1 : 0)} pick · Enter takes the suggested one` : undefined;
  return <div className="chat-methods mtc-questions" role="group" aria-label={t('Questions for you')} tabIndex={-1} ref={card} onKeyDown={keys} title={keyHint}>
    {questions.map((row, at) => {
      if (row.id !== open) return answerOf(row) ? folded(row, true)
        : <button key={row.id} type="button" className="mtc-qline later" onClick={() => setOpen(row.id)}><Circle size={11} aria-hidden="true" /><span className="mtc-qline-text">{row.text}</span></button>;
      const got = answers[row.id], pinned = picks[row.id] || [];
      return <section key={row.id} className="mtc-question">
        <p className="mtc-question-text">{row.text}{questions.length > 1 && <span className="mtc-dim">{at + 1}/{questions.length}</span>}</p>
        <div className="mtc-qrows" role="group" aria-label={row.text}>   {/* toggle buttons: Tab moves between them, keys 1-n pick */}
          {row.options.map((option, index) => <button key={index} type="button" aria-pressed={got?.option === index}
            className={`mtc-qrow${got?.option === index ? ' on' : ''}${option.at_mm ? ' place' : ''}`}
            onMouseEnter={() => option.at_mm && setHover({ id: row.id, index })} onMouseLeave={() => setHover(null)}
            onFocus={() => option.at_mm && setHover({ id: row.id, index })} onBlur={() => setHover(null)}
            onClick={() => answer(row, { option: index })}
            title={splitLabel(option.label)[1] || undefined}>
            <kbd>{index + 1}</kbd><span>{splitLabel(option.label)[0]}</span>{option.recommended && <small className="mtc-rec">suggested</small>}</button>)}
          {row.point && <button type="button" className={`mtc-qrow point${pointing === row.id ? ' armed' : ''}${got?.pins ? ' on' : ''}`} disabled={!resolvePick}
            aria-pressed={pointing === row.id} title={row.point.label} onClick={() => { setPointing(current => current === row.id ? '' : row.id); setProblem(''); }}>
            <kbd>{row.options.length + 1}</kbd><Crosshair size={13} aria-hidden="true" />
            <span>{pointing === row.id ? (row.point.many ? t('Click each place, then Done') : t('Click in 3D')) : t('Pick in 3D')}</span></button>}
        </div>
        {pinned.length > 0 && <div className="mtc-pins">{pinned.map((pick, i) => <span key={i} className="mtc-pin" title={pick.selector || ''}>
          <MapPin size={12} aria-hidden="true" />{pointText(pick, i)}
          <button type="button" aria-label={`Remove point ${i + 1}`} onClick={() => setPicks(current => ({ ...current, [row.id]: current[row.id].filter((_, j) => j !== i) }))}><X size={11} /></button></span>)}
          {row.point?.many && !got?.pins && <button type="button" className="button" onClick={() => answer(row, { pins: true })}>{t('Done')}</button>}</div>}
        <input className="mtc-qother" value={typed} placeholder={t('Or type an answer')} aria-label={t('Your own answer to: {text}', { text: row.text })}
          onChange={event => { setTyped(event.target.value); setProblem(''); }}
          onKeyDown={event => { if (event.key === 'Enter' && typed.trim()) { event.preventDefault(); answer(row, { typed: typed.trim() }); } }} />
      </section>;
    })}
    {problem && <p className="chat-error" role="alert">{problem}</p>}
    <div className="mtc-proposal-actions">
      {waiting.length && fillable.length
        ? <button type="button" className="mtc-link" onClick={useSuggested}>{t('Use suggested')}</button>
        : waiting.length ? <span className="mtc-dim">{waiting.some(row => row.point) ? t('Pick in 3D or type an answer') : t('Pick or type an answer')}</span> : <span />}
      {!waiting.length && <button type="button" className="button primary" disabled={!canSend} onClick={send}>{t('Go on')}</button>}
    </div>
  </div>;
}
