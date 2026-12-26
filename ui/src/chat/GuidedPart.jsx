import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowRightToLine, Check, RotateCcw, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Eye, Hammer, Loader2, Pencil, PictureInPicture2, TriangleAlert, X } from 'lucide-react';
import { api } from '../model.js';
import * as tasks from './tasks.js';
import { replaceDraft } from './autoApply.js';
import Mark from './Marks.jsx';
import DimensionCheck from './DimensionCheck.jsx';
import { t } from '../i18n/index.js';

/* Guided part creation (docs/harness/16): the assistant plans a part as a spec; the person answers its questions, checks its assumptions,
   then builds it step by step. Each step comes from the server with its measurements, a picture and the MT of the part up to that step.
   Nothing is written until the person puts a step in the draft or saves it as a new part. */

const volume = mm3 => mm3 == null ? '' : Math.abs(mm3) >= 1e6 ? `${(mm3 / 1e6).toLocaleString(undefined, { maximumFractionDigits: 3 })} L`
  : `${(mm3 / 1000).toLocaleString(undefined, { maximumFractionDigits: 2 })} cm³`;
const size = sides => sides ? sides.map(value => Math.round(value * 10) / 10).join(' × ') + ' mm' : '';

/** Create a new part file in the project of `sourcePath` and open it. Returns the new path. */
export async function saveAsNewPart(sourcePath, name, source) {
  const project = String(sourcePath || '').startsWith('User Library/') ? sourcePath.split('/')[1] : '';
  if (!project) throw new Error('Open a model in a User Library project to save a new part beside it.');
  if (!/^[A-Za-z_]\w*$/.test(name)) throw new Error('A part name is letters, digits and _, starting with a letter.');
  const path = `User Library/${project}/${name}.mt`;
  const created = await api('/api/library/create', { method: 'POST', body: JSON.stringify({ source_path: path, source: source.replace(/^(\s*MT\s+)[A-Za-z_]\w*/, `$1${name}`) }) });
  const opened = created.entry?.source_path || path;
  window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: opened } }));
  window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: opened, created: true, view: 'split' } }));   // code and 3D side by side
  return opened;
}

export function PlanCard({ result, payload, canSend, onAsk, onInsertDraft, onUndoInsert, onDraftText, answered: answeredLater = false }) {
  const [answers, setAnswers] = useState(() => (result.questions || []).map(() => ''));
  const [assumptions, setAssumptions] = useState(() => (result.assumptions || []).join('\n'));
  const [build, setBuild] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [job, setJob] = useState(''), [sent, setSent] = useState(Boolean(answeredLater));   // answered once: a double click or a reload does not send again
  const startAgent = async () => {   // docs/harness/17: the same part, built one class call at a time by the step agent
    setError('');
    try { setJob((await api('/api/chat/agent/start', { method: 'POST', body: JSON.stringify({ project: payload.project, source_path: payload.source_path, request: result.request || result.title, spec: result.spec, name: (result.title || 'Part').replace(/\W+/g, '') || 'Part' }) })).job); }
    catch (failure) { setError(failure.message); }
  };
  if (!result.spec) return <div className="chat-methods mtc-proposal failed" role="group" aria-label={t('Part plan that could not be made')}>
    <p><X size={13} aria-hidden="true" /> <strong>{t('No plan for this part yet')}</strong></p>
    <ul>{(result.issues || []).map((issue, i) => <li key={i}>{issue}</li>)}</ul></div>;
  const original = (result.assumptions || []).join('\n').trim();
  const changed = assumptions.trim() !== original;
  const answered = answers.some(answer => answer.trim()) || changed;
  const sendAnswers = () => {
    if (sent) return;
    setSent(true);
    const lines = (result.questions || []).map((question, i) => answers[i].trim() ? `- ${question} → ${answers[i].trim()}` : null).filter(Boolean);
    onAsk?.(['Answers to your questions:', ...lines, ...(changed ? ['Use these assumptions instead:', ...assumptions.split('\n').filter(Boolean).map(line => `- ${line}`)] : [])].join('\n'));
  };
  const buildSteps = async () => {
    setBusy(true); setError('');
    try { setBuild(await api('/api/chat/guided/build', { method: 'POST', body: JSON.stringify({ project: payload.project, source_path: payload.source_path, spec: result.spec, name: result.title }) })); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="chat-methods mtc-proposal mtc-card mtc-plan" role="group" aria-label={t('Plan for {title}', { title: result.title })}>
    <div className="mtc-card-head"><strong>{result.title}</strong>
      <span className="mtc-dim">{['Part plan', size(result.size_mm), volume(result.volume_mm3)].filter(Boolean).join(' · ')}</span></div>
    <ol className="mtc-plan-steps">{(result.features || []).map(feature => <li key={feature.id}><span>{feature.label}</span>
      {feature.change_mm3 != null && <small className="mtc-dim">{feature.change_mm3 >= 0 ? '+' : '−'}{volume(Math.abs(feature.change_mm3))}</small>}</li>)}</ol>
    {(result.questions || []).length > 0 && <div className="mtc-plan-questions">
      {result.questions.map((question, i) => <label key={i}><span>{question}</span>
        <input value={answers[i]} placeholder={t('Leave blank to use the assumption')} disabled={!canSend}
          onChange={event => setAnswers(current => current.map((value, j) => j === i ? event.target.value : value))}
          onKeyDown={event => { if (event.key === 'Enter' && answered && canSend && !sent) sendAnswers(); }} /></label>)}</div>}
    {(result.assumptions || []).length > 0 && <details className="mtc-plan-assumptions" open={(result.questions || []).length === 0}>
      <summary>{t('Assumptions (')}{result.assumptions.length}){changed ? ' · edited' : ''}</summary>
      <textarea aria-label={t('Assumptions, one per line')} rows={Math.min(8, result.assumptions.length + 1)} value={assumptions} disabled={!canSend}
        onChange={event => setAssumptions(event.target.value)} /></details>}
    {(result.issues || []).length > 0 && <p className="chat-hint">{t('Still to fix:')} {result.issues.slice(0, 3).join('; ')}</p>}
    {error && <p className="chat-error" role="alert">{error}</p>}
    {/* one primary action: Send answers once something is answered, else Build; once built, the step card's Save is the primary */}
    <div className="mtc-proposal-actions mtc-card-foot mtc-plan-foot">
      <button type="button" className="button" disabled={Boolean(job)} title={t('The model calls one library class per step; each step is built and checked before the next')} onClick={startAgent}>
        <Hammer size={14} /> {t('Step agent')}</button>
      <button type="button" className={`button${answered || build || job ? '' : ' primary'}`} disabled={busy || !result.spec} onClick={buildSteps}>
        {busy ? <><Mark kind="build" /> {t('Building…')}</> : build ? t('Build again') : (result.questions || []).length && !answered ? t('Build with these assumptions') : t('Build step by step')}</button>
      {answered && !sent && <button type="button" className={`button${build || job ? '' : ' primary'}`} disabled={!canSend} onClick={sendAnswers}>{t('Send answers')}</button>}
      {sent && (result.questions || []).length > 0 && <span className="mtc-dim"><Check size={13} aria-hidden="true" /> {t('Answered')}</span>}
    </div>
    {build && <StepsCard build={build} payload={payload} onInsertDraft={onInsertDraft} onUndoInsert={onUndoInsert} onDraftText={onDraftText} />}
    {job && <AgentCard job={job} payload={payload} onInsertDraft={onInsertDraft} onUndoInsert={onUndoInsert} />}
  </div>;
}

/* A built part as a result card in the answer: a head (thumbnail, name, what it is, pop out, fold) over the steps, picture and Save.
   Pop out moves the same card beside the chat, where it stays while the chat scrolls and you edit; pop in puts it back where it was.
   Nothing about the part changes when it moves: one card, two places. */
const POP_EVENT = 'mtc-result-pop';   // one card beside the chat at a time: popping one out pops the others in

function besideRoom(element) {
  const rect = element?.closest('.mt-chat')?.getBoundingClientRect();
  return Boolean(rect && rect.left > 300);
}

function Beside({ anchor, children }) {
  const [box, setBox] = useState(null);
  useEffect(() => {   // to the left of the chat panel, near its top; as tall as its content, never taller than the panel
    const panel = anchor.current?.closest('.mt-chat');
    const place = () => {
      const rect = panel?.getBoundingClientRect();
      if (!rect || !rect.width) { setBox(null); return; }
      const width = Math.max(260, Math.min(340, rect.left - 24));
      setBox({ top: rect.top + 44, left: Math.max(8, rect.left - width - 8), width, maxHeight: rect.height - 60 });
    };
    place();
    const observer = new ResizeObserver(place);
    if (panel) observer.observe(panel);
    window.addEventListener('resize', place);
    return () => { observer.disconnect(); window.removeEventListener('resize', place); };
  }, [anchor]);
  if (!box) return null;
  return createPortal(<section className="mtc-side mtc-float" style={box} role="dialog" aria-label={t('Part beside the chat')}>{children}</section>, document.body);
}

function StepsCard({ build, payload, onInsertDraft, onUndoInsert, onDraftText }) {
  const card = useRef(null);
  const [id] = useState(() => Math.random().toString(36).slice(2));
  const [out, setOut] = useState(false), [folded, setFolded] = useState(false), [room, setRoom] = useState(true);
  const [index, setIndex] = useState(0);
  const [name, setName] = useState(build.name || 'Part');
  const [saved, setSaved] = useState(''), [error, setError] = useState(''), [applied, setApplied] = useState(-1);
  const [checks, setChecks] = useState(null), [checking, setChecking] = useState(false);
  useEffect(() => {
    const measure = () => setRoom(besideRoom(card.current));
    const others = event => { if (event.detail !== id) setOut(false); };
    measure();
    window.addEventListener('resize', measure); window.addEventListener(POP_EVENT, others);
    return () => { window.removeEventListener('resize', measure); window.removeEventListener(POP_EVENT, others); };
  }, [id]);
  useEffect(() => { if (out && !room) setOut(false); }, [out, room]);   // the window got too narrow for it: back in the chat
  const pop = () => setOut(value => { if (!value) window.dispatchEvent(new CustomEvent(POP_EVENT, { detail: id })); return !value; });
  const checkPictures = async () => {   // the vision model's yes or no on each step's picture: what the numbers cannot see
    setChecking(true); setError('');
    try { setChecks((await api('/api/chat/guided/check', { method: 'POST', body: JSON.stringify({ project: payload.project, source_path: payload.source_path, steps: (build.steps || []).map(row => ({ label: row.label, image: row.image })) }) })).checks); }
    catch (failure) { setError(failure.message); }
    finally { setChecking(false); }
  };
  const steps = build.steps || [];
  if (!steps.length) return <p className="chat-error">{t('The part built no steps.')}</p>;
  const step = steps[index], last = index === steps.length - 1, final = steps[steps.length - 1];
  const upTo = steps.length === 1 ? 'the part' : last ? 'all steps' : index === 0 ? 'step 1' : `steps 1–${index + 1}`;
  const save = async () => {
    setError('');
    try { setSaved(await saveAsNewPart(payload.source_path, name.trim(), step.source)); } catch (failure) { setError(failure.message); }
  };
  const summary = saved ? `Saved as ${saved.split('/').pop()}` : applied >= 0 ? 'In this file’s draft'
    : ['Part', `${steps.length} step${steps.length === 1 ? '' : 's'}`, volume(final.volume_mm3), size(final.size_mm)].filter(Boolean).join(' · ');
  const head = where => <div className="mtc-result-head">
    {final.image ? <img src={final.image} alt="" /> : <span className="mtc-result-icon"><Hammer size={14} /></span>}
    <button type="button" className="mtc-result-title" aria-expanded={where === 'beside' || !folded} title={where === 'beside' ? build.name : folded ? t('Show the part') : t('Fold the part')}
      onClick={() => where === 'chat' && !out && setFolded(value => !value)}><strong>{build.name}</strong><small>{summary}</small></button>
    {where === 'chat' && out ? null : <button type="button" className="mtc-tool" disabled={!room && !out} onClick={pop}
      title={out ? t('Pop in: back into the chat') : room ? t('Pop out beside the chat') : t('Widen the window to pop it out beside the chat')} aria-label={out ? t('Pop in') : t('Pop out beside the chat')}>
      {out ? <ArrowRightToLine size={15} /> : <PictureInPicture2 size={15} />}</button>}
    {where === 'chat' && !out && <button type="button" className="mtc-tool" title={folded ? t('Show') : t('Fold')} aria-label={folded ? t('Show the part') : t('Fold the part')} onClick={() => setFolded(value => !value)}>
      {folded ? <ChevronDown size={15} /> : <ChevronUp size={15} />}</button>}
  </div>;
  const body = <div className="mtc-result-body">
    <div className="mtc-step-nav">
      {steps.length > 1 && <button type="button" className="mtc-tool" aria-label={t('Previous step')} disabled={index === 0} onClick={() => setIndex(index - 1)}><ChevronLeft size={15} /></button>}
      <span className="mtc-step-label" title={step.label}>{steps.length > 1 ? `${index + 1}/${steps.length} · ` : ''}{step.label}</span>
      {steps.length > 1 && <button type="button" className="mtc-tool" aria-label={t('Next step')} disabled={last} onClick={() => setIndex(index + 1)}><ChevronRight size={15} /></button>}
      {checks && <span className="mtc-step-dots" aria-label={t('Picture checks')}>{checks.map(row => <i key={row.index} data-ok={row.ok === true ? 'yes' : row.ok === false ? 'no' : 'unknown'}
        title={t('Step {index}: {reason}', { index: row.index, reason: row.reason })} onClick={() => setIndex(row.index - 1)} />)}</span>}
      <span className="mtc-grow" />
      <button type="button" className="mtc-tool" title={t('Change this step')} aria-label={t('Change this step')} onClick={() => onDraftText?.(`Change step ${index + 1} (${step.label}): `)}><Pencil size={14} /></button>
      <button type="button" className="mtc-tool" disabled={checking} title={t('Check the pictures: ask the vision model whether each picture shows its step')} aria-label={t('Check the pictures')} onClick={checkPictures}>
        {checking ? <Mark kind="look" /> : <Eye size={14} />}</button>
    </div>
    {step.image ? <img className="mtc-step-image" src={step.image} alt={`The part after step ${index + 1}: ${step.label}`} /> : <p className="chat-hint">{t('No picture for this step.')}</p>}
    {checks?.[index] && <p className={`mtc-step-check ${checks[index].ok === false ? 'bad' : ''}`}>
      {checks[index].ok === false ? <TriangleAlert size={13} aria-hidden="true" /> : <Eye size={13} aria-hidden="true" />} {checks[index].reason}</p>}
    <p className="mtc-step-measures" aria-label={t('Measurements')}>
      <span title={t('Volume')}>{volume(step.volume_mm3)}{step.change_mm3 != null && index > 0 ? ` (${step.change_mm3 >= 0 ? '+' : '−'}${volume(Math.abs(step.change_mm3))})` : ''}</span>
      <span title={t('Size')}>{size(step.size_mm)}</span>
      <span>{step.bodies ?? ''} solid{step.bodies === 1 ? '' : 's'}</span></p>
    {(build.issues || []).length > 0 && last && <p className="chat-hint">{t('The spec check still says:')} {build.issues.slice(0, 2).join('; ')}</p>}
    {last && <DimensionCheck validation={build.validation} />}
    <label className="mtc-part-name"><span>{t('Part name')}</span><input aria-label={t('New part name')} value={name} spellCheck={false} disabled={Boolean(saved)} onChange={event => { setName(event.target.value); setError(''); }} /></label>
    <div className="mtc-card-foot">
      <button type="button" className="button" disabled={applied === index} title={t('Replace this file’s whole unsaved draft with {upTo}', { upTo: upTo })} onClick={async () => { if (await replaceDraft(payload, onInsertDraft, { proposed_source: step.source, label: `${build.name}, ${upTo}` })) setApplied(index); }}>
        {applied === index ? <><Check size={14} /> {t('In the draft')}</> : t('Replace this file’s draft')}</button>
      {applied === index && onUndoInsert && <button type="button" className="button" title={t('Put the draft back as it was')} onClick={() => { if (onUndoInsert(step.source, `${build.name}, ${upTo}`)) setApplied(-1); }}><RotateCcw size={14} /> {t('Undo')}</button>}
      <button type="button" className="button primary" disabled={Boolean(saved) || !name.trim()} title={t('Save {upTo} as a new part file beside this one', { upTo: upTo })} onClick={save}>
        {saved ? <><Check size={14} /> {t('Saved and opened')}</> : steps.length === 1 || last ? t('Save as new part') : t('Save {upTo} as new part', { upTo: upTo })}</button>
    </div>
    {saved && <p className="chat-hint">{t('Saved as {saved}.', { saved: saved })}</p>}
    {error && <p className="chat-error" role="alert">{error}</p>}
  </div>;
  return <>
    <div ref={card} className={`mtc-result${out ? ' out' : ''}`} role="group" aria-label={t('{name}: the built part', { name: build.name })}>
      {head('chat')}
      {out ? <p className="mtc-result-away"><span className="mtc-dim">{t('Beside the chat')}</span><button type="button" className="mtc-link-btn" onClick={pop}>{t('Pop in')}</button></p>
        : !folded && body}
    </div>
    {out && <Beside anchor={card}>{head('beside')}{body}</Beside>}
  </>;
}

/* The step agent's build, followed while it runs (docs/harness/17): the plan, each step's class and state, a retry, and the finished part. */
const STATE = { done: 'Built and checked', retry: 'Built on the second try', failed: 'Failed twice', now: 'Working…', next: '' };

export function AgentCard({ job, payload, onInsertDraft, onUndoInsert }) {
  const [status, setStatus] = useState(null), [error, setError] = useState('');
  const [name, setName] = useState(''), [saved, setSaved] = useState(''), [applied, setApplied] = useState(false);
  const [lost, setLost] = useState(false), [follow, setFollow] = useState(0);   // lost: the status could not be read three times running
  useEffect(() => {
    let alive = true, timer = 0, failures = 0;
    setLost(false); setError('');
    const poll = async () => {
      try {
        const next = await api('/api/chat/agent/status', { method: 'POST', body: JSON.stringify({ project: payload.project, source_path: payload.source_path, job }) });
        if (!alive) return;
        setStatus(next);
        setName(current => current || next.name || 'Part');
        if (next.status === 'running') {   // shown in the Chat's header while the person keeps chatting
          tasks.report(job, { label: `Building ${next.name || 'the part'}`, detail: `${(next.steps || []).length} of ${next.plan?.steps?.length || '…'} steps` });
          timer = window.setTimeout(poll, 1000);
        } else tasks.finish(job);
        failures = 0;
      } catch (failure) {   // a restart or one slow answer: try again (1 s, 2 s, 4 s), then say so with Retry, and stop the header's spinner
        if (!alive) return;
        failures += 1;
        if (failures < 3) timer = window.setTimeout(poll, 1000 * 2 ** (failures - 1));
        else { setError(failure.message); setLost(true); tasks.finish(job); }
      }
    };
    poll();
    return () => { alive = false; window.clearTimeout(timer); tasks.finish(job); };
  }, [job, payload.project, payload.source_path, follow]);
  if (lost) return <p className="chat-error" role="alert">{t('Lost track of the step agent’s build (')}{error}{t('). It may still finish on the Studio.')}
    <button type="button" className="button" onClick={() => setFollow(n => n + 1)}>{t('Retry')}</button></p>;
  if (error) return <p className="chat-error" role="alert">{error}</p>;
  if (!status) return <p className="chat-hint"><Mark kind="build" size={13} /> {t('Starting the step agent…')}</p>;
  const running = status.status === 'running';
  const byIndex = Object.fromEntries((status.steps || []).map(row => [row.index, row]));
  const rows = status.plan?.steps || [];
  const stateOf = index => {
    const row = byIndex[index];
    if (!row) return running && index === (status.steps || []).length ? 'now' : 'next';
    if (!row.ok) return running && index === (status.steps || []).length - 1 && row.try < 2 ? 'now' : 'failed';
    return row.try > 1 ? 'retry' : 'done';
  };
  const stop = () => api('/api/chat/agent/stop', { method: 'POST', body: JSON.stringify({ project: payload.project, source_path: payload.source_path, job }) }).catch(failure => setError(failure.message));
  const save = async () => { try { setSaved(await saveAsNewPart(payload.source_path, name.trim(), status.source)); } catch (failure) { setError(failure.message); } };
  const short = name => (name || '').split('.').pop();
  return <div className="mtc-steps-card mtc-agent-card" role="group" aria-label={t('Step agent build')} data-task={job}>
    <div className="mtc-step-nav"><strong>{t('Step agent')}</strong>
      <span className="mtc-dim">{running ? `${(status.steps || []).length} of ${rows.length || '…'} steps · ${Math.round(status.seconds)} s` : status.status === 'built' ? t('Built') : status.status === 'asked' ? t('Needs you') : status.status}</span>
      {running && <button type="button" className="button" onClick={stop}><X size={14} /> {t('Stop')}</button>}</div>
    {!rows.length && running && <p className="chat-hint"><Mark kind="think" size={13} /> {t('Writing the plan…')}</p>}
    <ol className="mtc-plan-steps mtc-agent-steps">{rows.map((row, index) => {
      const state = stateOf(index), done = byIndex[index];
      return <li key={index} data-state={state}><span>{state === 'now' ? <Mark kind="build" size={12} /> : state === 'failed' ? <TriangleAlert size={12} /> : state === 'next' ? null : <Check size={12} />} {row.do}</span>
        {done && <small className="mtc-dim">{short(done.class)}{done.volume_mm3 != null ? ` · ${volume(done.volume_mm3)}` : ''}{STATE[state] ? ` · ${STATE[state]}` : ''}</small>}
        {done && !done.ok && done.problems?.length > 0 && <small className="chat-error">{done.problems[0]}</small>}</li>;
    })}</ol>
    {status.message && <p className={status.status === 'built' ? 'chat-hint' : 'chat-error'}>{status.message}</p>}
    {!running && status.source && <>
      <label className="mtc-part-name"><span>{t('Part name')}</span><input aria-label={t('New part name')} value={name} spellCheck={false} disabled={Boolean(saved)} onChange={event => setName(event.target.value)} /></label>
      <div className="mtc-proposal-actions mtc-card-foot">
        <button type="button" className="button" disabled={applied} title={t('Replace this file’s whole unsaved draft with the part')} onClick={async () => { if (await replaceDraft(payload, onInsertDraft, { proposed_source: status.source, label: `${status.name}, built by the step agent` })) { setApplied(true); if (status.run) api('/api/harness/runs/chat-applied', { method: 'POST', body: JSON.stringify({ project: status.run.project, id: status.run.id, by: 'You' }) }).catch(() => {}); } }}>
          {applied ? <><Check size={14} /> {t('In the draft')}</> : t('Replace this file’s draft')}</button>
        {applied && onUndoInsert && <button type="button" className="button" title={t('Put the draft back as it was')} onClick={() => { if (onUndoInsert(status.source, `${status.name}, built by the step agent`)) setApplied(false); }}><RotateCcw size={14} /> {t('Undo')}</button>}
        <button type="button" className="button primary" disabled={Boolean(saved) || !name.trim()} title={t('Save the part as a new part file beside this one')} onClick={save}>{saved ? <><Check size={14} /> {t('Saved and opened')}</> : t('Save as new part')}</button></div>
      {saved && <p className="chat-hint">{t('Saved as {saved}.', { saved: saved })}</p>}</>}
    <p className="chat-hint">{status.calls} {t('model calls')}{status.tokens ? ` · ${status.tokens.toLocaleString()} tokens` : ''}</p>
  </div>;
}

/* Stages 1-2 (docs/harness/23): what the assistant read the request as, and its questions before anything is built. Each question is
   answered by picking an option (or typing a number for a size or a count); the answers go back as one chat message the server reads by
   index, so only the person's choice settles a size. */
const STATUS_WORDS = { stated: 'you said', guessed: 'guessed', answered: 'you chose', 'from library': 'from the library' };

function treeRows(nodes, parent = '', depth = 0) {
  return (nodes || []).filter(node => node.parent === parent).flatMap(node => [{ node, depth }, ...treeRows(nodes, node.id, depth + 1)]);
}

function joinWords(row) {
  const where = row.b_face ? `${row.a}.${row.a_face} ${row.relation} ${row.b}.${row.b_face}` : `${row.a} ${row.relation} on ${row.b} along ${row.a_face}`;
  return `${where}${row.mm ? ` ${row.mm} mm` : ''}`;
}

function AssemblyResult({ built, change, payload }) {
  const [name, setName] = useState(built.name || 'Assembly'), [saved, setSaved] = useState(''), [error, setError] = useState('');
  const save = async () => {
    setError('');
    try { setSaved(await saveAsNewPart(payload?.source_path, name, built.source)); } catch (failure) { setError(failure.message); }
  };
  const check = built.check || {};
  return <div className="mtc-request-assembly">
    {change && <p className="chat-hint">{t('Changed:')} {change.changed.join(', ') || t('a joint')} {t('· moved:')} {change.moved.join(', ') || 'nothing'} {t('· stayed:')} {change.stayed.join(', ') || 'nothing'}</p>}
    <p>{check.ok ? <><Check size={13} aria-hidden="true" /> {t('Builds; every piece is where its interfaces put it; nothing overlaps.')}</>
      : <><TriangleAlert size={13} aria-hidden="true" /> {[...(check.issues || []), ...(check.clashes || []).map(([a, b]) => `${a} and ${b} overlap`),
        ...(check.moved || []).map(([piece, off]) => `${piece} is ${off} mm off`)].slice(0, 4).join('; ')}</>}</p>
    {(built.bolts || []).length > 0 && <p className="mtc-dim">{t('Bolts:')} {built.bolts.join(', ')} {t('with nuts ·')} {built.holes} holes</p>}
    {built.welds > 0 && <p className="mtc-dim">{built.welds} weld{built.welds > 1 ? 's' : ''} {t('recorded; the parts stay apart')}</p>}
    <details><summary>{t('MT of the assembly')}</summary><pre className="mtc-request-source">{built.source}</pre></details>
    <div className="mtc-proposal-actions mtc-proposal-new">
      <label><span>{t('New assembly')}</span><input aria-label={t('New assembly name')} value={name} spellCheck={false} disabled={Boolean(saved)} onChange={event => setName(event.target.value)} /></label>
      <button type="button" className="button primary" disabled={Boolean(saved) || !name.trim()} onClick={save}>{saved ? <><Check size={14} /> {t('Saved and opened')}</> : t('Save as new assembly')}</button>
    </div>
    {error && <p className="chat-error" role="alert">{error}</p>}
  </div>;
}

/* Stage 4 from the Chat: the plans of an assembly's new parts on one card. Build all and place writes each part into the project's
   library and places, builds and checks the assembly (no model); the result shows as for an assembly of library parts. */
function PartPlans({ result, payload, canSend }) {
  const plans = result.parts || [];
  const [busy, setBusy] = useState(false), [done, setDone] = useState(null), [error, setError] = useState('');
  const ready = plans.every(part => part.plan?.spec && part.plan.ok !== false);   // a plan whose checks fail is not built
  const buildAll = async () => {
    setBusy(true); setError('');
    try {
      const built = await api('/api/chat/assembly/build', { method: 'POST', body: JSON.stringify({ project: payload?.project, source_path: payload?.source_path,
        result: { record: result.record, tree: result.tree, interfaces: result.interfaces, parts: plans.map(part => ({ node: part.node, name: part.name, plan: { spec: part.plan?.spec } })) } }) });
      setDone(built);
      if ((built.parts || []).length) window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: {} }));
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  const saved = Object.fromEntries((done?.parts || []).map(part => [part.node, part]));
  return <div className="mtc-request-tree mtc-part-plans" aria-label={t('Plans of the new parts')}><strong>{t('New parts')}</strong>
    <ul>{plans.map(part => { const plan = part.plan || {}; const made = saved[part.node];
      return <li key={part.node}><details><summary>
        {made ? <Check size={13} aria-hidden="true" /> : !plan.spec || plan.ok === false ? <TriangleAlert size={13} aria-hidden="true" /> : null}
        {part.name} <small className="mtc-dim">{plan.spec ? [`${(plan.features || []).length} steps`, size(plan.size_mm)].filter(Boolean).join(' · ') : t('no plan')}{made ? ` · saved as ${made.path.split('/').pop()}` : ''}</small></summary>
        {plan.spec ? <ol className="mtc-dim">{(plan.features || []).map(row => <li key={row.id}>{row.label}</li>)}</ol>
          : <p className="mtc-dim">{(plan.issues || []).slice(0, 2).join('; ') || t('The plan did not come back.')}</p>}
        {plan.spec && plan.ok === false && (plan.issues || []).length > 0 && <p className="chat-error">{t('Does not pass its checks:')} {plan.issues.slice(0, 2).join('; ')}</p>}
        {(plan.assumptions || []).length > 0 && <p className="mtc-dim">{t('Assumed:')} {plan.assumptions.join('; ')}</p>}
        {(plan.questions || []).length > 0 && <p className="mtc-dim">{t('Open:')} {plan.questions.join('; ')} {t('(built with the assumptions)')}</p>}
      </details></li>; })}</ul>
    {done?.assembly?.built ? <AssemblyResult built={done.assembly} payload={payload} />
      : done?.assembly && <p className="chat-error" role="alert">{[...(done.assembly.problems || []), ...(done.assembly.questions || []).map(row => row.words)].slice(0, 3).join('; ') || t('The assembly did not build.')}</p>}
    {!done?.assembly?.built && <div className="mtc-card-foot">
      <span className="mtc-dim">{ready ? t('Saved in this project’s library') : t('A plan does not pass its checks: ask for that part again')}</span>
      <button type="button" className="button primary" disabled={!ready || busy || !canSend} onClick={buildAll}>
        {busy ? <><Loader2 size={14} className="spin" aria-hidden="true" /> {t('Building…')}</> : t('Build all and place')}</button></div>}
    {error && <p className="chat-error" role="alert">{error}</p>}
  </div>;
}

export function RequestCard({ result, canSend, onAsk, payload, answered = false }) {
  const record = result.record || {}, questions = result.questions || [];
  const [picked, setPicked] = useState(() => questions.map(() => ''));
  const [sent, setSent] = useState(Boolean(answered));   // a later turn answered it (also after a reload): its answers are not sent again
  const choose = (i, value) => setPicked(current => current.map((old, j) => j === i ? value : old));
  const ready = questions.length > 0 && picked.every(value => String(value).trim());
  const send = () => {
    if (sent) return;
    setSent(true);
    onAsk?.(['Answers to your questions:', ...questions.map((question, i) => `- [${i}] ${question.words || question.about} → ${String(picked[i]).trim()}`)].join('\n'));
  };
  const rows = treeRows(result.tree?.nodes);
  const kind = (record.deliverables || []).join(' and ') || 'question';
  const done = picked.filter(value => String(value).trim()).length;
  const groups = Object.entries((record.sizes || []).reduce((all, row) => ({ ...all, [row.status]: [...(all[row.status] || []), row] }), {}));
  return <div className="chat-methods mtc-proposal mtc-card mtc-request" role="group" aria-label={t('What the request asks for')}>
    <div className="mtc-card-head"><strong>{record.subject || kind}</strong>
      <span className="mtc-dim">{[kind[0]?.toUpperCase() + kind.slice(1), questions.length ? `${questions.length} question${questions.length > 1 ? 's' : ''}` : ''].filter(Boolean).join(' · ')}</span></div>
    {groups.length > 0 && <div className="mtc-card-facts" aria-label={t('Sizes')}>{groups.map(([status, list]) => <p key={status}>
      <span className="mtc-dim">{(STATUS_WORDS[status] || status).replace(/^./, c => c.toUpperCase())}</span>
      {list.map((row, i) => <span key={i}>{row.name} <b>{row.value} {row.unit}</b></span>)}</p>)}</div>}
    {questions.length > 0 && <ol className="mtc-card-questions">{questions.map((question, i) =>
      <li key={i}><fieldset disabled={!canSend || sent}><legend>{question.words || question.about}</legend>
        <div className="mtc-choices">{question.options.map(option =>
          <button type="button" key={option} className="mtc-choice" aria-pressed={picked[i] === option} onClick={() => choose(i, option)}>
            {picked[i] === option && <Check size={13} aria-hidden="true" />}{option}{question.topic === 'size' ? ' mm' : ''}</button>)}
          {question.other === 'number' && <input type="number" min="0" step="any" className="mtc-choice-other" aria-label={t('Another value for {about}', { about: question.about })} placeholder={t('Other…')}
            value={question.options.includes(picked[i]) ? '' : picked[i]} onChange={event => choose(i, event.target.value)}
            onKeyDown={event => { if (event.key === 'Enter' && ready) send(); }} />}</div>
      </fieldset></li>)}</ol>}
    {rows.length > 0 && <div className="mtc-request-tree" aria-label={t('Product tree')}><strong>{t('Product tree')}</strong>
      <ul>{rows.map(({ node, depth }) => <li key={node.id} style={{ paddingLeft: depth * 14 }}>
        {node.name}{node.count > 1 ? ` × ${node.count}` : ''} <small className="mtc-dim">{node.kind}{node.source !== 'new' ? ` · ${node.source} ${node.library}` : ' · new'}</small></li>)}</ul></div>}
    {(result.interfaces?.interfaces || []).length > 0 && <div className="mtc-request-tree" aria-label={t('How the pieces meet')}><strong>{t('How the pieces meet')}</strong>
      <ul>{result.interfaces.interfaces.map((row, i) => <li key={i}>{joinWords(row)} <small className="mtc-dim">{row.joint}{row.size ? ` ${row.size}` : ''}</small></li>)}</ul></div>}
    {result.assembly?.built && <AssemblyResult built={result.assembly} change={result.change} payload={payload} />}
    {!result.assembly?.built && (result.parts || []).length > 0 && <PartPlans result={result} payload={payload} canSend={canSend} />}
    {questions.length > 0 && <div className="mtc-card-foot">
      <span className="mtc-dim">{sent ? t('Sent') : t('{done} of {length} answered', { done: done, length: questions.length })}</span>
      <button type="button" className="button primary" disabled={!ready || !canSend || sent} onClick={send}>
        {sent ? <><Check size={14} /> {t('Sent')}</> : t('Send answers')}</button></div>}
  </div>;
}
