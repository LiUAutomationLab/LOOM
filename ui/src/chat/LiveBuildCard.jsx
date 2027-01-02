import React, { useEffect, useMemo, useRef, useState } from 'react';
import { stateIcon } from './Working.jsx';
import Mark from './Marks.jsx';
import BuildTimeline from './BuildTimeline.jsx';
import { buildView, byAgent, keepBuildView, latestOf, nowOf, planLine, quietMinutes, timelineOf } from './buildTimeline.js';
import { Bot, Check, ChevronDown, CircleStop, Crosshair, ListTodo, Lock, RotateCcw, Ruler, Send, Trash2, TriangleAlert, X } from 'lucide-react';
import { QualityLine } from '../QualityCard.jsx';
import ChatMarkdown from './ChatMarkdown.jsx';
import QuestionCard from './QuestionCard.jsx';
import BugReportCard from './BugReportCard.jsx';
import ProductPlan from './ProductPlan.jsx';
import PartAgents from './PartAgents.jsx';
import MakerDraftCard from '../agentic/MakerDraftCard.jsx';
import { agentName, costText } from './openCodeChoice.js';
import { api } from '../model.js';
import * as tasks from './tasks.js';
import { chime } from './sound.js';
import { liveProduct, partPath } from './livePart.js';
import { liveBuildOf, liveBuildsElsewhere, setLiveBuild } from './liveBuilds.js';
import { t } from '../i18n/index.js';
import { reveal } from '../reveal.js';

/* /live: a design agent builds in this file's unsaved draft (harness/live_build.py). Each edit it makes comes back with the whole file and
   goes into the draft at once, so the part, the tree and the code follow it; the whole build is one Undo. No proposal: the checks at the
   end say what passed or broke. While it works the code is read-only (event mt-live-build), and Stop cuts the model turn and keeps what
   is built. */
const TODO_STATE = { pending: 'pending', in_progress: 'running', done: 'done', dropped: 'pending' };   // the Chat's to-do look (Working.jsx stateIcon)

export const LIVE_EVENT = 'mt-live-build';
export const LIVE_STOP_EVENT = 'mt-live-stop';   // the Chat box's Stop while a build runs (CH-020)

/** The agent's questions (design_agent.ask_person: {questions: [{text, options}], at}) in the Chat's question-card form. The first answer is
    the suggested one, unless the question says not (suggest: false): "build it as read" is a way out, not advice. */
export const liveQuestions = asking => ({ questions: (asking?.questions || []).map((row, at) => ({ id: `q${at}`, text: row.text,
  options: (row.options || []).map((label, index) => ({ label, recommended: index === 0 && row.suggest !== false })) })) });
const showQuestion = box => reveal(box, { block: 'end' });   // a question under a tall picture is easily missed, and the build waits for it
const POLL_MS = 1000;
const LOST_MS = 10000;   // out of touch: ask again this often

/** A model's short name for the card: no account prefix, no ":latest" (the whole name is in the title). */
export const shortModel = name => String(name || '').split('/').pop().replace(/:latest$/, '');
const clock = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
/** What the kernel measured on the finished part: `100 × 60 × 12 mm, 72,000 mm³`. */
export const measuredText = ({ size_mm: size = [], volume_mm3: volume, bodies }) => [`${size.map(v => Math.round(v * 100) / 100).join(' × ')} mm`,
  Number.isFinite(volume) ? `${Math.round(volume).toLocaleString('en-US')} mm³` : '', bodies > 1 ? `${bodies} bodies` : ''].filter(Boolean).join(', ');
/** Many tool calls and no step that changed the part: the build is going round, worth a look (audit LC-03, 2026-12-11). */
export const spinning = (steps, calls) => steps === 0 && calls >= 8;

export { liveBuildOf, liveBuildsElsewhere };
export function liveSignal(sourcePath, running, runId = '', steps = 0, local = true) {
  setLiveBuild(sourcePath, running, runId, local);
  window.dispatchEvent(new CustomEvent(LIVE_EVENT, { detail: { path: sourcePath, running, run: runId, steps } }));
}

export default function LiveBuildCard({ live, sourcePath, onStep, onDone, onUndo }) {
  const [state, setState] = useState(null), [steps, setSteps] = useState([]), [error, setError] = useState('');
  const [undone, setUndone] = useState(false), [stopping, setStopping] = useState(false);
  const [dropped, setDropped] = useState(null);   // Undo, the part files too (CH-015)
  const [lost, setLost] = useState(''), pollNow = useRef(null);   // the status calls fail: the build may still be working, so the card keeps trying and keeps Stop (CH-002)
  const [started] = useState(() => Date.now()), [now, setNow] = useState(() => Date.now());
  const [fold, setFold] = useState(null), card = useRef(null);   // null: folded once done, open while it runs; a click decides from then on
  const [events, setEvents] = useState([]), heard = useRef(0);   // its thinking, words and tool calls (harness/run_activity.py)
  useEffect(() => { reveal(card.current, { block: 'nearest', behavior: 'smooth' }); }, []);   // the chat follows a build that starts (review 9)
  const partAt = useRef(0), after = useRef(0), last = useRef(null), finished = useRef(false), labels = useRef([]), stopAsked = useRef(false);
  useEffect(() => {
    let alive = true, timer = 0, failures = 0;
    liveSignal(sourcePath, true, live.id, 0, !live.agent);   // OpenCode's own model is not this PC's GPU (CH-017)
    const beside = () => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'app:view:split' } }));
    if (!live.agent) beside();   // OpenCode may only be answering a question: then the view changes with its first edit
    // code changing on one side, the part on the other (the user, 2026-12-11)
    window.dispatchEvent(new CustomEvent('mt-chat-follow', { detail: { on: true } }));   // the 3D view follows the agent's looks and shares the person's picks
    const poll = async () => {
      try {
        let next = await api('/api/harness/live/status', { method: 'POST', body: JSON.stringify({ project: live.project, id: live.id, after: after.current, events_after: heard.current, part_after: partAt.current }) });
        if (!alive) return;
        failures = 0; setLost('');
        if (next.events?.length) setEvents(current => [...current, ...next.events]);
        heard.current = next.events_next ?? heard.current;
        partAt.current = next.part_at ?? partAt.current;
        // a product of many parts: its parts, and the one being drawn in a file of its own, go under and into the 3D view (PartStrip.jsx)
        if (next.done || finished.current) liveProduct(sourcePath, next.product?.approved ? { finished: true, drawing: [], part: null, parts: next.product.parts.map(({ name, state, size, count, form }) => ({ name, state, size, count, form })) } : null);   // the strip stays to look at (CH-016)
        else if (next.product?.approved) liveProduct(sourcePath, { project: live.project, parts: next.product.parts.map(({ name, state, size, count, form }) => ({ name, state, size, count, form })), ...('drawing' in next ? { drawing: next.drawing } : {}) });
        if (finished.current) next = { ...next, steps: [] };   // the draft is the person's again: an edit that ends after Stop stays out of it
        for (const step of next.steps || []) {   // each edit straight into the draft, in order
          if (['product_finish', 'product_build'].includes(step.tool)) {   // a part was saved as a file: the library list shows it, and the same assembly text is drawn again with it
            window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: {} }));
            if (last.current === step.source) window.dispatchEvent(new CustomEvent('mt-refresh-model'));
          }
          after.current = step.index;
          last.current = step.source;
          onStep?.(step, live.id);
        }
        labels.current.push(...(next.steps || []).map(step => step.label));
        if (live.agent && (next.steps || []).length && after.current === next.steps.length) beside();
        if ((next.steps || []).length) setSteps(current => [...current, ...next.steps.map(({ index, label, tool }) => ({ index, label, tool }))].slice(-200));
        // the Studio has the Stop: the draft and the next message are free now, not when the agent has wound down (the user, 2026-12-17)
        if (stopAsked.current && !next.done) next = { ...next, done: true, status: 'cancelled' };
        setState(next);
        if (next.done) {
          if (!finished.current) { finished.current = true; if (!stopAsked.current) chime(['failed', 'error'].includes(next.status) ? 'error' : 'done', (Date.now() - started) / 1000); liveSignal(sourcePath, false, '', after.current); window.dispatchEvent(new CustomEvent('mt-chat-follow', { detail: { on: false } })); tasks.finish(live.id); onDone?.(last.current, { ...next, labels: labels.current.slice(-20) }); timer = window.setTimeout(poll, POLL_MS); }   // once more: its last words may be written just after it ends
          return;
        }
        tasks.report(live.id, { label: 'Live build', detail: `${after.current} step${after.current === 1 ? '' : 's'}` });
        timer = window.setTimeout(poll, POLL_MS);
      } catch (failure) {   // a slow answer or a restart: try again, never give up while the build may be working (CH-002)
        if (!alive) return;
        failures += 1;
        if (failures >= 4) setLost(failure.message || 'no answer');
        timer = window.setTimeout(poll, failures < 4 ? POLL_MS * 2 ** failures : LOST_MS);
      }
    };
    pollNow.current = () => { window.clearTimeout(timer); poll(); };
    poll();
    return () => { alive = false; window.clearTimeout(timer); if (!finished.current) liveProduct(sourcePath, null); if (!finished.current) { liveSignal(sourcePath, false); tasks.finish(live.id); window.dispatchEvent(new CustomEvent('mt-chat-follow', { detail: { on: false } })); } };
  }, [live.id]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // Stop from the Chat box (CH-020)
    const asked = event => { if (event.detail?.path === sourcePath && !finished.current && !stopAsked.current) stopRef.current?.(); };
    window.addEventListener(LIVE_STOP_EVENT, asked);
    return () => window.removeEventListener(LIVE_STOP_EVENT, asked);
  }, [sourcePath]);
  const stopRef = useRef(null);
  const stop = async () => {
    setStopping(true);
    try { await api('/api/harness/runs/cancel', { method: 'POST', body: JSON.stringify({ project: live.project, id: live.id }) }); stopAsked.current = true; }
    catch (failure) { setError(failure.message); setStopping(false); }
  };
  stopRef.current = stop;
  // hybrid building: the person tells the working agent something, with what they point at in 3D (runs.tell; read before its next turn)
  const [say, setSay] = useState(''), [picked, setPicked] = useState([]), [aiming, setAiming] = useState(false), [told, setTold] = useState('');
  useEffect(() => {
    if (!aiming) return undefined;
    window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: true } }));
    const got = event => {
      const detail = event.detail || {};
      if (!['face', 'edge', 'vertex'].includes(detail.kind) || !Array.isArray(detail.point)) return;
      setPicked(current => [...current, { kind: detail.kind === 'vertex' ? 'point' : detail.kind, at_mm: detail.point.map(v => Math.round(v * 1e6) / 1000),
        ...(Array.isArray(detail.direction) ? { normal: detail.direction } : {}) }].slice(-6));
      setAiming(false);
    };
    const key = event => { if (event.key === 'Escape') setAiming(false); };
    window.addEventListener('mt-point-picked', got); window.addEventListener('keydown', key);
    return () => { window.removeEventListener('mt-point-picked', got); window.removeEventListener('keydown', key); window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: false } })); };
  }, [aiming]);
  const tell = async () => {
    if (!say.trim() && !picked.length) return;
    try {
      await api('/api/harness/live/tell', { method: 'POST', body: JSON.stringify({ project: live.project, id: live.id, text: say, picks: picked }) });
      setTold(say.trim() || `${picked.length} pick${picked.length === 1 ? '' : 's'}`); setSay(''); setPicked([]);
    } catch (failure) { setError(failure.message); }
  };
  const [stoppedHelpers, setStoppedHelpers] = useState([]);
  const stopHelper = async runId => {
    setStoppedHelpers(current => [...current, runId]);
    try { await api('/api/harness/runs/cancel', { method: 'POST', body: JSON.stringify({ project: live.project, id: runId }) }); }
    catch (failure) { setError(failure.message); setStoppedHelpers(current => current.filter(id => id !== runId)); }
  };
  const waiting = !state?.done && state?.asking?.questions?.length ? state.asking.at : '';
  useEffect(() => { if (waiting) chime('ask'); }, [waiting]);
  const done = Boolean(state?.done), merged = state?.status === 'merged';
  useEffect(() => { if (done || error) return undefined; const timer = window.setInterval(() => setNow(Date.now()), 1000); return () => window.clearInterval(timer); }, [done, error]);
  const failed = (state?.checks || []).filter(row => row.level === 'fail');
  const empty = (state?.checks || []).some(row => row.code === 'nothing-built');   // steps made, but no solid at the end
  const stopped = done && (state?.status === 'cancelled');
  const calls = (state?.usage?.tool_calls || 0) + (state?.usage?.team_calls || 0), count = after.current;
  const who = live.agent === 'opencode' ? agentName(live.model || state?.model) : '', answered = state?.status === 'answered';
  const title = done && state?.start_new ? 'Goes on in a new file' : done && !count && state?.documents?.length ? `Document${state.documents.length > 1 ? 's' : ''} written` : who && answered ? `${who} answered` : who && !done ? (count ? `${who} is building in this file` : `${who} is working`) : done ? (stopped ? 'Stopped' : who && !count ? `${who} could not answer` : !count || empty ? 'Nothing was built' : failed.length ? 'Built, but a check failed' : merged ? 'Built in this file' : 'Finished') : 'Building in this file';
  const modelAt = state?.model ? 1 : 0;   // the last fact is the model's name
  const facts = [answered && !count ? 'model not changed' : `${count} step${count === 1 ? '' : 's'}`, calls ? `${calls} call${calls === 1 ? '' : 's'}` : '', costText(state?.usage),
    state?.usage?.model_seconds ? `${clock(state.usage.model_seconds)} model time` : '',   // the GPU's share of the wall clock (CH-026)
    (state?.usage?.tokens_in || state?.usage?.tokens_out) ? `${Math.round(((state.usage.tokens_in || 0) + (state.usage.tokens_out || 0)) / 1000)}k tokens` : '', state?.model ? shortModel(state.model) : ''].filter(Boolean);
  // Live card option A (user, 2026-12-11): one header line (dot, title, time, Stop), a grey facts line, then the steps; the tell box one row.
  // It folds to its header line (Chat look review 8): by hand while it runs, by itself once it is done (the summary stays below)
  const folded = fold ?? done;
  const agents = useMemo(() => byAgent(events), [events]);   // the lead's own rows, and those of the agents that each draw a part
  const rows = useMemo(() => timelineOf(agents.own, steps, done ? state?.summary : ''), [agents, steps, done, state?.summary]), doing = nowOf(rows, state?.message);
  const [view, setView] = useState(buildView), brief = view === 'latest' && !done, recent = latestOf(rows);   // All, or only the newest rows while it works
  const choose = next => { keepBuildView(next); setView(next); };
  const [plansOpen, setPlansOpen] = useState(false);   // the to-do list: one line, opened by a click
  const news = `${events.length} ${steps.length} ${state?.message || ''}`, heardAt = useRef({ news, at: started });
  if (heardAt.current.news !== news) heardAt.current = { news, at: Date.now() };
  const quiet = quietMinutes({ last: heardAt.current.at, now, running: doing.look !== 'think', asking: Boolean(waiting) });   // a model that hangs looked like one that thinks (2026-12-17)
  return <div ref={card} className={`chat-live-build ${done ? 'is-done' : 'is-running'} ${folded ? 'is-folded' : ''}`} aria-live="polite" data-task={live.id}>   {/* the header's running chip scrolls here (CH-007) */}
    <div className="chat-live-head">
      {!done && <span className="chat-live-dot" aria-hidden="true" />}
      {done && ((count || answered) && !failed.length && !stopped ? <Check size={14} className="chat-live-ok" aria-hidden="true" /> : <TriangleAlert size={14} className="chat-live-warn" aria-hidden="true" />)}
      <strong title={title}>{title}</strong>
      {!done && <span className="chat-live-time" title={t('Time since the build started')}>{clock((now - started) / 1000)}</span>}
      {!done && !error && !folded && <span className="chat-live-views" role="group" aria-label={t('What to show while it works')}>{[['all', t('All'), t('Show every step')], ['latest', t('Latest'), t('Show only the newest steps')]].map(([id, name, what]) =>
        <button key={id} type="button" className={view === id ? 'on' : ''} aria-pressed={view === id} title={what} onClick={() => choose(id)}>{name}</button>)}</span>}
      <button type="button" className="mtc-tool chat-live-fold" aria-expanded={!folded} title={folded ? t('Show the steps') : t('Fold to one line')}
        aria-label={folded ? t('Show the steps') : t('Fold the build card')} onClick={() => setFold(!folded)}><ChevronDown size={15} /></button>
      {!done && <button type="button" className="mtc-tool chat-live-stop" disabled={stopping} title={stopping ? t('Stopping…') : t('Stop: keeps what is built')} aria-label={t('Stop the build')} onClick={stop}><CircleStop size={15} /></button>}
    </div>
    <p className="chat-live-facts">
      {facts.map((fact, i) => modelAt && i === facts.length - 1 ? <span key={i} className="chat-live-model" title={t('Built with {model}', { model: state.model })}><Bot size={11} aria-hidden="true" />{fact}</span> : <span key={i} className="chat-live-count">{fact}</span>)}
      {!done && <span className="chat-live-lock" title={t('The code is read-only until the build finishes')}><Lock size={11} aria-hidden="true" /> {t('code locked')}</span>}
    </p>
    {state?.product && (!folded || state.asking) && <ProductPlan plan={state.product} project={live.project} />}
    {!folded && (state?.todos || []).length > 0 && <button type="button" className="mtc-link-btn chat-live-plan-line" aria-expanded={plansOpen} onClick={() => setPlansOpen(open => !open)}
      title={plansOpen ? t('Fold the to-do list') : t('Show the to-do list')}><ListTodo size={12} aria-hidden="true" /> {(plan => plan.text ? t('To-do {at} of {all}: {text}', plan) : t('To-do: all {all} done', plan))(planLine(state.todos))}</button>}   {/* one line: the list changing height moved the steps under it */}
    {!folded && plansOpen && (state?.todos || []).length > 0 && <ol className="mtc-plan-list chat-live-todos" aria-label={t('The agent\'s to-do list')}>{state.todos.map((item, index) => { const mark = TODO_STATE[item.status] || 'pending'; return <li key={index} data-state={mark} className={`is-${item.status}`}>{stateIcon(mark)}<span>{item.text}</span></li>; })}</ol>}
    {!folded && (state?.helpers || []).map(helper => <p key={helper.run} className="chat-live-helper"><span className="chat-live-dot" aria-hidden="true" /> {t('A helper builds a piece on a copy:')} {helper.task}
      <button type="button" className="mtc-link-btn" disabled={stoppedHelpers.includes(helper.run)} title={t('Stop this helper only: what it built so far goes back to the agent, which carries on')}
        onClick={() => stopHelper(helper.run)}>{stoppedHelpers.includes(helper.run) ? t('Stopping…') : t('Stop helper')}</button></p>)}
    {!folded && agents.beside.size > 0 && <PartAgents beside={agents.beside} working={state?.builders || []} parts={state?.product?.parts || []} />}
    {!folded && brief && recent.earlier > 0 && <button type="button" className="mtc-link-btn chat-live-earlier" title={t('Show every step')} onClick={() => choose('all')}>
      {recent.earlier === 1 ? t('1 earlier step') : t('{count} earlier steps', { count: recent.earlier })}</button>}
    {!folded && (brief ? recent.shown.length > 0 && <BuildTimeline rows={recent.shown} latest /> : rows.length > 0 && <BuildTimeline rows={rows} />)}
    {/* what it does now: one line under the steps, where new things come, so it never moves the steps above it (was above the list) */}
    {!folded && !done && <p className={`chat-live-now is-status ${spinning(count, calls) || quiet > 0 ? 'is-spinning' : ''}`}>{quiet > 0 && !error ? <>{t('No word from')} {state?.model ? shortModel(state.model) : t('the model')} for {quiet} {t('minutes. It may be busy or stuck: wait, or Stop and send it again.')}</> : spinning(count, calls) ? t('{calls} calls and no step yet: it may be stuck. Tell it what to do, or Stop.', { calls: calls }) : <><Mark kind={doing.look === 'look' ? 'look' : doing.look === 'build' || doing.look === 'check' ? 'build' : doing.look === 'think' ? 'think' : 'tool'} size={14} /><span className="mtc-shimmer" key={doing.text}>{doing.text}…</span></>}</p>}
    {!folded && state?.squeezes > 0 && <p className="chat-live-facts">{t('Squeezed the conversation')} {state.squeezes} time{state.squeezes === 1 ? '' : 's'} {t('to fit the model.')}</p>}
    {done && (stopped ? <p className="chat-live-report">{t('You stopped it: what it built so far stays in the draft.')}</p> : state.summary && <div className="chat-live-report"><ChatMarkdown text={state.summary} /></div>)}
    {done && failed.map(row => <p key={row.message} className="chat-error"><TriangleAlert size={13} aria-hidden="true" /> {row.message}</p>)}
    {done && !stopped && state.status === 'failed' && !failed.length && state.message && <p className="chat-error"><TriangleAlert size={13} aria-hidden="true" /> {t('It stopped on an error:')} {state.message}</p>}
    {done && state.measured && <p className="chat-live-facts chat-live-measured" title={t('Measured by LOOM on the finished part')}><Ruler size={12} aria-hidden="true" /><span>{t('Measured')} <b>{measuredText(state.measured)}</b></span></p>}
    {done && state.drawing_check && <p className="chat-live-facts"><span>{state.drawing_check}</span></p>}
    {done && !stopped && state.assumed?.length > 0 && <p className="chat-live-facts chat-live-assumed" title={t('Sizes the agent chose itself: nobody gave them')}>
      <span>{t('Sizes it chose:')} {state.assumed.map((row, i) => <span key={row.name} title={row.why}>{i > 0 && ', '}{row.name} <b>{row.value}</b></span>)}</span>
      <button type="button" className="mtc-link-btn" onClick={() => window.dispatchEvent(new CustomEvent('mt-open-parameters'))}>{t('Change them')}</button></p>}
    {done && <QualityLine card={state.quality} path={live.path} className="chat-live-facts" />}
    {done && state.documents?.length > 0 && <p className="chat-live-facts"><span>{t('Written:')} {state.documents.map((row, i) => <span key={row.path}>{i > 0 && ', '}<button type="button" className="mtc-link-btn"
      title={t('Open {value}', { value: row.path.split('/').pop() })} onClick={() => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: row.path, created: true } }))}>{row.title}</button></span>)}</span></p>}
    {done && state.start_new && <p className="chat-live-facts"><span>{t('Goes on in a new {kind} file, {name}', { kind: state.start_new.kind, name: state.start_new.name })}</span>{state.start_new.project && <span>{t(state.start_new.new_project ? 'In the new project {project}' : 'In the project {project}', { project: state.start_new.project })}</span>}</p>}
    {done && state.bug_report && <BugReportCard draft={state.bug_report} />}
    {done && state.maker_draft && <MakerDraftCard draft={state.maker_draft} />}
    {done && state.web_pages?.length > 0 && <p className="chat-live-facts chat-live-pages" title={t('The web pages the agent opened for sizes')}><span>{t('Looked up:')} {state.web_pages.map((page, i) => <span key={page.url}>{i > 0 && ', '}<a href={page.url} target="_blank" rel="noreferrer noopener">{page.title || page.url}</a></span>)}</span></p>}
    {done && state.product?.approved && state.part_files && state.product.parts.some(row => row.state !== 'done') && <p className="chat-live-facts"><span>{t('{length} of {length2} parts of the plan are in. Ask it to go on to build the rest.', { length: state.product.parts.filter(row => !row.form && row.state === 'done').length, length2: state.product.parts.filter(row => !row.form).length })}</span></p>}
    {done && state.part_files?.length > 0 && <p className="chat-live-facts"><span>{t('Saved as files in the project:')} {state.part_files.map((row, at) => <React.Fragment key={row.name}>{at > 0 && ', '}<button type="button" className="mtc-link-btn" title={t('Open {name}', { name: row.name })} onClick={() => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: partPath(live.project, row.name) } }))}>{row.name}</button></React.Fragment>)}. Undo takes them out of the assembly and leaves the files.</span></p>}
    {done && !answered && <p className="chat-live-facts">{count ? t('It is in the unsaved draft: save the file to keep it, or Undo.') : t('Nothing was changed.')}</p>}
    {!done && state?.asking?.questions?.length > 0 && <div className="chat-live-asking" key={state.asking.at} ref={showQuestion}>   {/* the build waits on these (ask_person); the answers go back as a tell */}
      {state.asking.picture && <img className="chat-live-overlay" src={state.asking.picture} alt={t('The drawing with the part as read laid over it: green edges fit, red edges have no line under them')} onLoad={event => showQuestion(event.target.parentElement)} />}
      <QuestionCard key={state.asking.at} result={liveQuestions(state.asking)} canSend fresh
        onAsk={text => api('/api/harness/live/tell', { method: 'POST', body: JSON.stringify({ project: live.project, id: live.id, text, picks: [] }) })} />
      {state.asking.until && <p className="chat-hint">{t('The build waits for you. With no answer by')} {new Date(state.asking.until).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} {t('it goes on as it thinks best.')}</p>}</div>}
    {!done && lost && <p className="chat-error" role="status"><TriangleAlert size={13} aria-hidden="true" /> {t('Lost touch with the build (')}{lost}{t('). It may still be working: trying again every')} {LOST_MS / 1000} s.
      <button type="button" className="mtc-link-btn" onClick={() => pollNow.current?.()}>{t('Try now')}</button></p>}
    {!folded && !done && !error && <div className="chat-live-tell">
      <input type="text" value={say} placeholder={t('Tell the agent…')} title={t('It reads this before its next step')} aria-label={t('Tell the agent')} maxLength={1200}
        onChange={event => setSay(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); tell(); } }} />
      <button type="button" className={`mtc-tool ${aiming ? 'on' : ''}`} title={t('Point at a face, edge or corner in 3D to go with your words (Esc cancels)')} aria-pressed={aiming} onClick={() => setAiming(on => !on)}><Crosshair size={14} /></button>
      <button type="button" className="mtc-tool" title={t('Send to the agent')} aria-label={t('Send to the agent')} disabled={!say.trim() && !picked.length} onClick={tell}><Send size={14} /></button>
    </div>}
    {!folded && !done && picked.length > 0 && <p className="chat-live-picks">{picked.map((item, index) => <span key={index} className="mtc-chip">{item.kind} at {item.at_mm.map(v => Math.round(v * 10) / 10).join(', ')} mm
      <button type="button" className="mtc-link-btn" aria-label={t('Remove this pick')} onClick={() => setPicked(current => current.filter((_, i) => i !== index))}><X size={11} /></button></span>)}</p>}
    {!folded && !done && aiming && <p className="chat-hint">{t('Click a face, edge or corner in the 3D view.')}</p>}
    {!folded && !done && told && <p className="chat-hint">{t('Sent: “{told}”. The agent reads it before its next step.', { told: told })}</p>}
    {!done && !live.agent && (!state || ['queued', 'waiting'].includes(state.status)) && liveBuildsElsewhere(sourcePath).some(row => row.local) && <p className="chat-hint">
      {t('Another build (')}{liveBuildsElsewhere(sourcePath).filter(row => row.local).map(row => row.path.split('/').pop()).join(', ')}{t(') uses the local model: this one starts when it is free.')}</p>}
    {error && <p className="chat-error" role="alert">{error}</p>}
    <div className="chat-actions">
      {done && after.current > 0 && !undone && <button type="button" className="button" title={t('Put the draft back as it was before the live build')} onClick={() => { if (onUndo?.(last.current)) setUndone(true); }}><RotateCcw size={14} /> {t('Undo')}</button>}
      {undone && <span className="chat-hint">{t('Undone: the draft is as it was before.')}</span>}
      {undone && (state?.made_files || []).length > 0 && !dropped && <button type="button" className="button" title={t('Delete {value}: only files still as the build made them, and that no saved file uses', { value: state.made_files.join(', ') })}
        onClick={async () => { try { setDropped(await api('/api/harness/live/drop-files', { method: 'POST', body: JSON.stringify({ project: live.project, id: live.id }) })); } catch (failure) { setError(failure.message); } }}>
        <Trash2 size={14} /> {t('Also remove the')} {state.made_files.length} {t('part file')}{state.made_files.length === 1 ? '' : 's'} {t('it made')}</button>}
      {dropped && <span className="chat-hint">{dropped.removed.length ? t('Removed {value}.', { value: dropped.removed.map(path => path.split('/').pop()).join(', ') }) : t('No file removed.')}{dropped.kept.length ? ` Kept ${dropped.kept.map(path => path.split('/').pop()).join(', ')}: changed since, or used by another file.` : ''}</span>}
    </div>
  </div>;
}
