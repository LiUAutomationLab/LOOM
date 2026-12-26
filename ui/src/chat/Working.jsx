import React, { useEffect, useState } from 'react';
import { Check, ChevronRight, Circle, Loader2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import Mark, { markFor } from './Marks.jsx';
import ChatMarkdown from './ChatMarkdown.jsx';
import { t } from '../i18n/index.js';

/* How an answer worked, as Claude shows it. While it runs: the to-dos (the turn's plan, ticked off, kept in view while the chat
   scrolls), one rolling line that says what it is doing now, the model's latest thought, and a row per tool. When done: one folded
   line ("Thought for 14 s · 3 tools · 4 of 4 done") that opens on the same to-dos, the thoughts in order and the tools. */

/** Seconds since a moment, counted while a reply is on its way. */
export function Seconds({ since }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const timer = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer); }, []);
  return <>{Math.max(0, Math.floor((now - since) / 1000))} s</>;
}

/** The rows that say what a long step is doing inside (chat/drawing.py, chat/agent.py): listed under Steps, not folded into a to-do,
 *  so the person sees the reader's rounds and the check's stages while they run (the human test, 2026-12-11). */
const DETAIL_ROWS = new Set(['drawing_read', 'check_stage']);

/** Which stage of the turn's plan a tool belongs to (as the server places it, chat/agent.py _stage_of). */
function stageOf(skill, ids) {
  if (DETAIL_ROWS.has(skill)) return null;   // what the reader and the check are doing, stage by stage: always rows of their own
  const wanted = { inspect_model: 'read', understand_request: 'request', plan_part: 'plan', propose_edit: 'check', look_after: 'check' }[skill]
    || (skill.startsWith('doc_') ? 'search' : skill.startsWith('view_') ? 'look' : null);
  return ids.has(wanted) ? wanted : ids.has('tools') && !['read', 'request'].includes(wanted) ? 'tools' : null;
}

/** The steps the to-do list does not already say: a step that belongs to a to-do (listed under it by PlanList) or says the same as one
 *  ("Reading the request" under the to-do "Read the request") is left out, so one thing is not written three times. */
const sameWords = label => String(label || '').toLowerCase().replace(/[.…]/g, '').split(/\s+/).filter(Boolean).map(word => word.replace(/ing$/, '').replace(/e$/, '')).join(' ');
function stepsBeyond(plan, steps) {
  const shown = plan.filter(row => row.state !== 'skipped');
  if (shown.length < 2) return steps;
  const ids = new Set(shown.map(row => row.id)), labels = new Set(shown.map(row => sameWords(row.label)));
  return steps.filter(step => !stageOf(step.skill || '', ids) && !labels.has(sameWords(step.label)));
}

export const stateIcon = state => state === 'running' ? <Loader2 size={12} className="mtc-spin" aria-hidden="true" />
  : state === 'error' ? <X size={12} aria-hidden="true" />
    : state === 'done' ? <Check size={12} aria-hidden="true" /> : <Circle size={9} aria-hidden="true" />;

/** The turn's plan as a to-do list, as in Claude Code: what it will do, ticked off as it goes, with the tools under the stage they served. */
export function PlanList({ plan, steps }) {
  const ids = new Set(plan.map(row => row.id));
  const toolsOf = id => [...new Set(steps.filter(step => stageOf(step.skill || '', ids) === id && !['inspect_model', 'understand_request', 'plan_part', 'propose_edit'].includes(step.skill)).map(step => step.label))];
  return <ol className="mtc-plan-list">{plan.filter(row => row.state !== 'skipped').map(row => { const tools = toolsOf(row.id);
    return <li key={row.id} data-state={row.state}>{stateIcon(row.state)}
      <span>{row.label}{tools.length > 0 && <small className="mtc-dim"> · {tools.join(', ')}</small>}
        {row.failed > 0 && <small className="mtc-failed"> · {row.failed === 1 ? t('one failed') : t('{failed} failed', { failed: row.failed })}</small>}</span></li>; })}</ol>;
}

/** One row per tool, the same tool run several times in a row as one row with a count. */
function ToolRows({ steps }) {
  const rows = [];
  for (const step of steps) {
    const last = rows[rows.length - 1];
    if (last && last.label === step.label && last.status !== 'running' && step.status !== 'running') { last.count += 1; if (step.status === 'error') last.status = 'error'; }
    else rows.push({ ...step, count: 1 });
  }
  return <ol className="mtc-tool-rows">{rows.map((row, i) => <li key={i} data-status={row.status}>
    {stateIcon(row.status === 'complete' ? 'done' : row.status)}<span>{row.label}{row.count > 1 && <small className="mtc-dim"> × {row.count}</small>}{row.seconds > 0 && <small className="mtc-dim"> · {row.seconds} s</small>}</span></li>)}</ol>;
}

/** While an answer is on its way: one bar, as in Claude. It says what it is doing now and for how long, and shows the turn's to-dos as a
 *  short progress bar (done, now, still to do). It drops down to the to-do list, the model's notes in order, and each tool with its
 *  state; folded, the latest note stays readable under it. */
function LiveWork({ steps, live, started, thoughts, plan }) {
  const [open, setOpen] = useState(false);
  const latest = thoughts[thoughts.length - 1]?.text;
  const running = [...steps].reverse().find(step => step.status === 'running');
  const kind = live.startsWith('Writing') ? 'think' : markFor(running?.skill || '');   // what it is doing now: think, look, a tool, or build
  const shown = plan.filter(row => row.state !== 'skipped'), done = shown.filter(row => row.state === 'done').length;
  const extra = stepsBeyond(plan, steps);
  return <div className="mtc-work live">   {/* not a live region: the panel speaks "Working on the answer" once; this one ticks every second (CU-025) */}
    <button type="button" className="mtc-thinking-bar" aria-expanded={open} title={open ? t('Fold the details') : t('Show its thinking and the steps')} onClick={() => setOpen(value => !value)}>
      <Mark kind={kind} size={15} /><span className="mtc-shimmer" key={live}>{live}</span><span className="mtc-dim">· <Seconds since={started} /></span>
      {shown.length > 1 && <span className="mtc-progress" aria-label={t('{done} of {length} to-dos done', { done: done, length: shown.length })}>
        <span className="mtc-progress-bars" aria-hidden="true">{shown.map(row => <i key={row.id} data-state={row.state} />)}</span>{done} of {shown.length}</span>}
      <ChevronRight size={13} aria-hidden="true" className="mtc-chev" /></button>
    {open ? <div className="mtc-livedrop">
      {shown.length > 1 && <section><h4>{t('To-dos')}</h4><PlanList plan={plan} steps={steps} /></section>}
      <section><h4>{t('Thinking')}</h4>{thoughts.length > 0 ? <div className="mtc-thoughts">{thoughts.map((row, i) => <ChatMarkdown key={i} text={row.text} />)}</div>
        : <p className="mtc-dim">{t('No notes from the model yet.')}</p>}</section>
      {extra.length > 0 && <section><h4>{t('Steps')}</h4><ToolRows steps={extra} /></section>}
    </div> : <>
      {/* the to-dos stay in view while the turn runs, as Claude keeps its list (Chat look review 6); the bar opens onto the thinking too */}
      {shown.length > 1 && <PlanList plan={plan} steps={steps} />}
      {/* the model's notes are markdown: shown as text they read "**Readable dimensions:**" (Problem 1.13, 2026-12-11) */}
      {latest && <div className="mtc-thought-now"><ChatMarkdown text={latest} /></div>}
    </>}
    {!open && !live.startsWith('Writing') && !running && <SlowNote since={started} />}
  </div>;
}

/** Once ever, after 45 s with only the model at work: one line on why (a local model reads its whole prompt before its first word, slower
 *  while the GPUs run other jobs) and how to stop it. It showed on every slow answer and the user found it annoying (2026-12-11). */
const SLOW_SEEN = 'mt.chat.slowNoteSeen';
function SlowNote({ since }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (window.localStorage?.getItem(SLOW_SEEN)) return undefined;
    const timer = setTimeout(() => { setSlow(true); window.localStorage?.setItem(SLOW_SEEN, '1'); }, Math.max(0, 45_000 - (Date.now() - since)));
    return () => clearTimeout(timer);
  }, [since]);
  return slow ? <p className="mtc-slow">{t('Reading the prompt…')} <InfoTip about={t('the wait')}>{t('A local model reads the whole prompt before its first word. That is slower while the GPUs run other jobs. The square button stops it.')}</InfoTip></p> : null;
}

export function Working({ steps = [], seconds, metrics, live, started, plan = [], thoughts = [], children }) {
  const shown = plan.filter(row => row.state !== 'skipped');
  const done = shown.filter(row => row.state === 'done').length;
  const todos = shown.length > 1 && <section className="mtc-todo" aria-label={t('To-dos')}>
    <header><span>{t('To-dos')}</span><span className="mtc-dim">{t('{done} of {length}', { done: done, length: shown.length })}</span></header>
    <PlanList plan={plan} steps={steps} /></section>;
  if (live) return <LiveWork steps={steps} live={live} started={started} thoughts={thoughts} plan={plan} />;
  const count = steps.length, failed = steps.some(step => step.status === 'error');
  if (!count && !children && !thoughts.length && !metrics?.model_calls) return null;
  const head = [thoughts.length || seconds ? `Thought for ${seconds ? `${Math.round(seconds)} s` : 'a moment'}` : 'Details',
    count && `${count} tool${count === 1 ? '' : 's'}`, failed && 'one failed', shown.length > 1 && `${done} of ${shown.length} done`].filter(Boolean).join(' · ');
  return <details className="mtc-work">
    <summary><ChevronRight size={13} aria-hidden="true" className="mtc-chev" />{head}</summary>
    <div className="mtc-work-body">
      {todos}
      {thoughts.length > 0 && <div className="mtc-thoughts">{thoughts.map((row, i) => <ChatMarkdown key={i} text={row.text} />)}</div>}
      {stepsBeyond(plan, steps).length > 0 && <ToolRows steps={stepsBeyond(plan, steps)} />}
      {metrics?.model_calls > 0 && <p className="mtc-metrics">{[metrics.first_word_s != null && `First word ${metrics.first_word_s} s`, `${metrics.model_calls} model call${metrics.model_calls === 1 ? '' : 's'}`,
        metrics.input_tokens > 0 && `${metrics.input_tokens.toLocaleString()} tokens in${metrics.cached_tokens > 0 ? ` (${metrics.cached_tokens.toLocaleString()} cached)` : ''}, ${metrics.output_tokens.toLocaleString()} out`].filter(Boolean).join(' · ')}</p>}
      {children}
    </div></details>;
}
