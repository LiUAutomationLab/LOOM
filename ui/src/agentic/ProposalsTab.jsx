import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Bot, Check, CircleSlash, Crosshair, Play, Square, X } from 'lucide-react';
import { api } from '../model.js';
import { BaselineDelta } from './BriefTab.jsx';
import SpecPanel from './SpecPanel.jsx';
import { getSetting } from '../settings.js';
import './proposals.css';

// Proposals: what agents did, for a person to decide. An agent works on a draft with the Studio's own commands and never saves; its run
// lands here with the edit script, the verdicts before and after, and the checks the harness made. Only a person applies or rejects.
const STATUS = { queued: 'Waiting', running: 'Working', checking: 'Checking', waiting: 'Waiting for you', proposed: 'Ready to review', merged: 'Applied', rejected: 'Rejected', failed: 'Not proposed', cancelled: 'Cancelled' };
const LIVE = new Set(['queued', 'running', 'checking']);
const VERDICT = { pass: 'Pass', fail: 'Fail', uncertain: 'Uncertain', unknown: 'Unknown', unchecked: 'Not measured', error: 'Cannot compare', waived: 'Waived', not_applicable: 'Does not apply' };
const number = value => typeof value === 'number' ? (Math.abs(value) >= 1000 || (Math.abs(value) < 0.001 && value !== 0) ? value.toExponential(3) : String(Math.round(value * 100000) / 100000)) : value === null || value === undefined ? '' : String(value);

// Where a finding is: one button per place (a solid in the 3D view, or an object in the nodes). The saved model is what is shown.
function Places({ places, onLocate }) {
  return <>{(places || []).map((place, index) => <button key={index} type="button" className="pr-locate" disabled={!onLocate} onClick={() => onLocate(place)} title={`Show ${place.label || place.symbol} in the model`}><Crosshair size={11} aria-hidden="true" /> {place.label || String(place.symbol).replace(/^geometry\./, '')}</button>)}</>;
}

function Findings({ rows, before, onLocate }) {   // what the measurement points at after the edit, marked new when it was not there before, and what the edit got rid of
  const had = new Set((before || []).map(row => row.item)), has = new Set(rows.map(row => row.item));
  const fixed = (before || []).filter(row => !has.has(row.item));
  return <ul className="pr-findings">{rows.map((row, index) => <li key={index}><b>{row.item}</b>{before && !had.has(row.item) && <span className="pr-new-tag">new</span>} <small>{row.detail}</small> <Places places={row.places} onLocate={onLocate} /></li>)}
    {fixed.map((row, index) => <li key={`fixed${index}`} className="pr-fixed"><b>{row.item}</b><span className="pr-gone">gone</span> <small>{row.detail}</small> <Places places={row.places} onLocate={onLocate} /></li>)}</ul>;
}

// The edit as changed objects, not one summary line. Only a module of the algorithm can be shown in the saved model.
const placeOf = symbol => { const [first, second] = String(symbol).split('.'); return first === 'algorithm' && second ? { kind: 'symbol', symbol: `geometry.${second}` } : null; };
const KIND = { added: 'Added', removed: 'Removed', changed: 'Changed' };
function Diff({ diff, onLocate }) {
  const groups = ['added', 'removed', 'changed'].filter(key => diff[key]?.length);
  if (!groups.length && !diff.bindings?.length) return <p className="ag-muted">{diff.summary}</p>;
  return <div className="pr-diff">{groups.map(key => <div key={key}><h5>{KIND[key]} <small>{diff[key].length}</small></h5>
    <ul>{diff[key].slice(0, 40).map(row => <li key={row.symbol} className={key}><code>{row.symbol}</code> <small>{row.type}{key !== 'changed' && row.value ? ` ${row.value}` : ''}</small>
      {key === 'changed' && row.fields.map(field => <span key={field.field} className="pr-change"><small>{field.field.replace(/_/g, ' ')}</small> <del>{String(field.before ?? '')}</del> <ins>{String(field.after ?? '')}</ins></span>)}
      {key !== 'removed' && placeOf(row.symbol) && <Places places={[placeOf(row.symbol)]} onLocate={onLocate} />}</li>)}</ul></div>)}
    {diff.bindings?.length > 0 && <div><h5>Bindings <small>{diff.bindings.length}</small></h5><ul>{diff.bindings.slice(0, 20).map(row => <li key={row.slot}><code>{row.slot}</code> <del>{String(row.before ?? '')}</del> <ins>{String(row.after ?? '')}</ins></li>)}</ul></div>}</div>;
}

function Verdicts({ before, after, onLocate }) {
  const rows = before?.verdicts || after?.verdicts || [];
  if (!rows.length) return <p className="ag-muted">The project has no requirements, so there are no verdicts to compare.</p>;
  const now = Object.fromEntries((after?.verdicts || []).map(row => [row.id, row]));
  return <table className="pr-verdicts"><thead><tr><th>Requirement</th><th>Before</th><th>After</th></tr></thead><tbody>
    {(before?.verdicts || rows).flatMap(row => { const next = now[row.id] || row; const shown = next.findings || [], was = row.findings || []; return [<tr key={row.id}>
      <td><code>{row.id}</code> {row.title}</td>
      <td><span className={`pr-verdict ${row.verdict}`}>{VERDICT[row.verdict]}</span> <small>{number(row.value)} {row.unit}</small></td>
      <td><span className={`pr-verdict ${next.verdict}`}>{VERDICT[next.verdict]}</span> <small>{number(next.value)} {next.unit}</small>{row.verdict !== next.verdict && <b className="pr-arrow">{next.verdict === 'pass' ? ' ▲' : ' ▼'}</b>}</td></tr>,
        (shown.length > 0 || was.length > 0) && <tr key={`${row.id}-where`} className="pr-where"><td colSpan={3}><Findings rows={shown} before={row.findings} onLocate={onLocate} /></td></tr>].filter(Boolean); })}
  </tbody></table>;
}

// The variants of one task side by side: what each does to the quantities the Brief pushes up or down, with the trade-offs worth choosing between marked.
function Variants({ data, current, onOpen }) {
  const unit = row => row.unit ? ` ${row.unit}` : '';
  return <section className="pr-variants"><h4>Variants <small className="ag-muted">{data.variants.length} angles of the same task</small></h4>
    <table className="pr-table"><thead><tr><th></th>{data.variants.map(row => <th key={row.id} className={row.id === current ? 'current' : ''}><button type="button" className="pr-link" onClick={() => onOpen(row.id)}>Variant {row.variant}</button>{row.pareto && <span className="pr-best" title="No other variant beats this one on every quantity and on the number of steps">trade-off</span>}<small>{STATUS[row.status] || row.status}</small></th>)}</tr></thead>
      <tbody><tr><td>Angle</td>{data.variants.map(row => <td key={row.id}><small>{row.angle.split(':')[0]}</small></td>)}</tr>
        {data.quantities.map(item => <tr key={item.id}><td><code>{item.id}</code> {item.title} <small className="ag-muted">{item.way === 'down' ? 'lower is better' : 'higher is better'}</small></td>{data.variants.map(row => { const cell = row.values[item.id]; return <td key={row.id}>{cell ? <><span className={`pr-verdict ${cell.verdict}`}>{VERDICT[cell.verdict]}</span> <small>{number(cell.value)}{unit(cell)}</small></> : '—'}</td>; })}</tr>)}
        <tr><td>Edit steps</td>{data.variants.map(row => <td key={row.id}>{row.steps}</td>)}</tr></tbody></table>
    <p className="ag-muted">{data.note} Applying one sets the other variants that are still waiting aside.</p></section>;
}

const MEASURE_ROWS = [['volume_mm3', 'Volume', value => `${Math.round(value).toLocaleString()} mm³`], ['box_mm', 'Size', box => [0, 1, 2].map(i => Math.round((box[i + 3] - box[i]) * 10) / 10).join(' × ') + ' mm'], ['bodies', 'Bodies', String], ['holes', 'Holes', String]];
function ChatMeasures({ measures }) {   // what a Chat change measured before and after (it has no Brief verdicts of its own)
  const rows = MEASURE_ROWS.filter(([key]) => measures.after?.[key] != null);
  return <table className="pr-table"><thead><tr><th>Measured</th><th>Before</th><th>Proposed</th></tr></thead><tbody>{rows.map(([key, label, show]) => <tr key={key}>
    <td>{label}</td><td>{measures.before?.[key] != null ? show(measures.before[key]) : '—'}</td><td>{show(measures.after[key])}</td></tr>)}</tbody></table>;
}

function Detail({ run, busy, onApply, onReject, onCancel, onResume, onRecheck, onLocate, onOpen, onScratch }) {
  const [trace, setTrace] = useState(false), [rejecting, setRejecting] = useState(false), [reason, setReason] = useState(''), [remember, setRemember] = useState('');
  return <article className="pr-detail">
    <header><span className={`pr-status ${run.status}`}>{STATUS[run.status] || run.status}</span> <code>{run.id}</code> <small className="ag-muted">{run.model} · {run.source_path.split('/').pop()}</small></header>
    <h3>{run.task}</h3>
    {run.kind === 'step-build' && <p className="ag-muted">A part the Chat built one class call at a time. {run.status === 'proposed' ? 'Applying here replaces the saved file with it (only if the file is as it was when the build started).' : ''}</p>}
    {run.kind === 'chat' && <p className="ag-muted">Proposed in the Chat{run.thread ? ', where it stays in the file’s conversation' : ''}.{' '}{run.status === 'failed' ? 'Continue it with an agent run below.' : run.script?.length ? 'Applying here replays its steps on the saved file.' : 'Its text applies only to the file as it was when it was proposed.'}</p>}
    {run.kind === 'chat' && run.measures?.after && <ChatMeasures measures={run.measures} />}
    {run.problems?.length > 0 && <ul className="pr-guards">{run.problems.map((text, index) => <li key={index} className="fail">{text}</li>)}</ul>}
    {LIVE.has(run.status) && <div className="pr-live"><progress max="1" value={run.progress || 0} /> <span>{run.message}</span></div>}
    {!LIVE.has(run.status) && run.message && !run.problems?.length && <p className="ag-muted">{run.message}</p>}
    {run.status === 'proposed' && run.freshness?.stale && <div className="pr-stale"><b>The model changed since this run.</b> The verdicts below were measured on version <code>{run.freshness.base}</code>; the model is now <code>{run.freshness.now}</code>. Apply measures the result on the model as it is now and refuses if it no longer holds.
      <button type="button" className="button" disabled={busy} onClick={onRecheck}>Re-check now</button></div>}
    {run.recheck && <div className={run.recheck.ok ? 'pr-recheck ok' : 'pr-recheck fail'}><b>{run.recheck.ok ? 'Still holds on the model as it is now.' : 'No longer holds on the model as it is now.'}</b> <small className="ag-muted">checked {String(run.recheck.at || '').replace('T', ' ').slice(0, 16)}</small>
      {!run.recheck.ok && <ul>{run.recheck.problems.map((text, index) => <li key={index}>{text}</li>)}</ul>}
      {run.recheck.rows?.length > 0 && <table className="pr-table"><thead><tr><th>Requirement</th><th>Model now</th><th>With the steps</th><th>Agent saw</th></tr></thead><tbody>{run.recheck.rows.map(row => <tr key={row.id}><td>{row.id} {row.title}</td><td>{row.model_now}</td><td>{row.with_steps}</td><td>{row.run_said}</td></tr>)}</tbody></table>}</div>}
    {run.scratch && <p className="ag-muted">Scratch copy: <code>{run.scratch.split('/').pop()}</code>. It is deleted when you apply or reject this proposal.</p>}
    {run.mode === 'safe' && <p className="ag-muted">Worked with the safe moves only: change an input or a parameter, each tried without being kept first.</p>}
    {(run.parent || run.continued_by) && <p className="ag-muted">{run.parent && <>Continues run <code>{run.parent}</code>{run.carried ? `, from its ${run.carried.applied} step${run.carried.applied === 1 ? '' : 's'}` : ''}. </>}{run.continued_by && <>Handed over to run <code>{run.continued_by}</code>.</>}</p>}
    {run.guards?.length > 0 && <ul className="pr-guards">{run.guards.map((row, index) => <li key={index} className={row.level}>{row.message}</li>)}</ul>}
    {run.summary && <p className="pr-summary"><Bot size={14} aria-hidden="true" /> {run.summary}</p>}
    {(run.before || run.after) && <section><h4>Requirements</h4><Verdicts before={run.before} after={run.after} onLocate={onLocate} /></section>}
    {run.variants && <Variants data={run.variants} current={run.id} onOpen={onOpen} />}
    {run.baseline && <section><h4>Against the signed baseline</h4><BaselineDelta delta={run.baseline} /></section>}
    {run.script?.length > 0 && <section><h4>What it did <small className="ag-muted">{run.script.length} step{run.script.length === 1 ? '' : 's'}</small></h4>
      <ol className="pr-script">{run.script.map((step, index) => <li key={index}><b>{step.summary || step.command}</b> <code>{step.command}</code><small>{JSON.stringify(step.params).slice(0, 160)}</small></li>)}</ol>
      {run.diff && <Diff diff={run.diff} onLocate={onLocate} />}</section>}
    {!run.script?.length && (run.kind === 'chat' || run.kind === 'step-build') && run.diff && <section><h4>What it changes</h4><Diff diff={run.diff} onLocate={onLocate} /></section>}
    {run.sheet && <section><h4>The drawing as proposed</h4><p className={run.sheet.redraw_passed ? 'pr-sheet ok' : 'pr-sheet fail'}><b>Redraw test: {run.sheet.redraw_passed ? 'passed' : 'not passed'}</b> <small>{run.sheet.redraw_note}</small></p>
      <p className="ag-muted">Layout score {run.sheet.layout_score} (lower is cleaner){run.sheet.missing ? `; ${run.sheet.missing} feature(s) missing from the sheet` : ''}{run.sheet.unchecked ? `; ${run.sheet.unchecked} not yet checked` : ''}. Releasing the drawing is yours: an agent cannot.</p></section>}
    {run.bindings?.length > 0 && <section><h4>Cited values <small className="ag-muted">recorded with the edit when you apply</small></h4>
      <ul className="pr-script">{run.bindings.map((plan, index) => <li key={index}><b>{plan.element}</b> = {plan.value?.value} {plan.value?.unit} <small>from <code>{plan.receipt}</code>{plan.drift && !plan.drift.matches ? `, the model has ${plan.drift.model_value}` : ''}</small></li>)}</ul>
      <p className="ag-muted">Applying adds each citation to the project's documents and the evidence ledger, with your name. If a cited row has changed since, nothing is applied.</p></section>}
    {run.usage && run.kind !== 'chat' && run.kind !== 'step-build' && <p className="ag-muted pr-usage">{run.usage.edit_steps} edit{run.usage.edit_steps === 1 ? '' : 's'} of {run.budget?.steps}, {run.usage.tool_calls} tool calls, {Math.round(run.usage.seconds || 0)} s of {run.budget?.seconds} s</p>}
    {rejecting && run.status === 'proposed' && <form className="pr-reject" onSubmit={event => { event.preventDefault(); onReject(reason, remember); setRejecting(false); setReason(''); setRemember(''); }}>
      <label>Why? <small className="ag-muted">optional</small><textarea rows={2} value={reason} onChange={event => setReason(event.target.value)} placeholder="It would buckle in the 2 m span." /></label>
      <label>Remember for the project <small className="ag-muted">a sentence for the next agent; leave empty to remember nothing</small><input value={remember} onChange={event => setRemember(event.target.value)} placeholder="Do not thin the tube to save mass" maxLength={300} /></label>
      <div className="pr-row"><button type="submit" className="button primary" disabled={busy}><CircleSlash size={14} /> Reject{remember.trim() ? ' and remember' : ''}</button><button type="button" className="button" onClick={() => setRejecting(false)}>Keep it</button></div></form>}
    <div className="pr-actions">
      {run.status === 'proposed' && <><button type="button" className="button primary" disabled={busy} onClick={onApply} title="Run these steps on the model and save it. A version is recorded if the project keeps a history."><Check size={14} /> Apply to the model</button>
        <button type="button" className="button" disabled={busy} onClick={() => setRejecting(value => !value)} aria-expanded={rejecting}><CircleSlash size={14} /> Reject</button>
        {onScratch && !run.sheet && <button type="button" className="button" disabled={busy} onClick={onScratch} title="Open the result as a separate model, to explore it in the whole Studio before deciding. The real model is not touched; the copy is deleted when you apply or reject.">Try on a scratch copy</button>}</>}
      {LIVE.has(run.status) && <button type="button" className="button" disabled={busy} onClick={onCancel}><Square size={14} /> Cancel</button>}
      {(run.status === 'failed' || run.status === 'cancelled') && <><button type="button" className="button" disabled={busy} onClick={() => onResume(true)} title="Start a new run from the steps this one got to, with the agent model from Preferences"><Play size={14} /> Continue{run.script?.length ? ` from ${run.script.length} step${run.script.length === 1 ? '' : 's'}` : ''}</button>
        <button type="button" className="button" disabled={busy} onClick={() => onResume(false)} title="Start again from the original model, with the agent model from Preferences">Start again</button></>}
      {run.applied && !run.applied.rejected && <span className="ag-muted">Applied by {run.applied.by}{run.applied.version ? `, version ${run.applied.version}` : ''}{run.applied.rebased ? ', merged onto a newer model' : ''}</span>}
    </div>
    {run.trace?.length > 0 && <section><button type="button" className="pr-link" onClick={() => setTrace(value => !value)}>{trace ? 'Hide' : 'Show'} what the agent called ({run.trace.length})</button>
      {trace && <ol className="pr-trace">{run.trace.map((row, index) => <li key={index} className={row.ok ? '' : 'bad'}><code>{row.tool}</code> <small>{row.args}</small><div>{row.result}</div></li>)}</ol>}</section>}
  </article>;
}

export default function ProposalsTab({ project, setProject, projects, Picker, sourcePath, setNotice, setProblems, onLocate, onOpenModel, command }) {
  const [data, setData] = useState(null), [selected, setSelected] = useState(''), [run, setRun] = useState(null), [busy, setBusy] = useState(false);
  const [agentName, setAgentName] = useState(''), [projectAgents, setProjectAgents] = useState([]);   // an agent written for the project (Agents page)
  useEffect(() => { if (!project) { setProjectAgents([]); return; } api(`/api/harness/project-agents?project=${encodeURIComponent(project)}`).then(result => setProjectAgents(result.agents || [])).catch(() => setProjectAgents([])); setAgentName(''); }, [project]);
  const [task, setTask] = useState(''), [variants, setVariants] = useState(1), [safe, setSafe] = useState(false), [steps, setSteps] = useState(12), [minutes, setMinutes] = useState(10), [escalate, setEscalate] = useState(true);
  const inProject = sourcePath?.startsWith(`User Library/${project}/`) && sourcePath.endsWith('.mt');
  const alive = useRef(true), latest = useRef({ project });
  latest.current.project = project;   // as in Versions: a slower reply for the previous project must not replace this one's runs
  useEffect(() => () => { alive.current = false; }, []);
  const load = useCallback(async () => {
    if (!project) { setData(null); return; }
    try { const result = await api(`/api/harness/runs?project=${encodeURIComponent(project)}&model=${encodeURIComponent(getSetting('assistant.agentModel') || '')}`); if (alive.current && latest.current.project === project) setData(result); }
    catch (failure) { if (latest.current.project === project) setProblems([failure.message]); }
  }, [project, setProblems]);
  useEffect(() => { setData(null); setSelected(''); setRun(null); load(); }, [load]);
  useEffect(() => {   // `agentic:proposals:run=<id>` (from Missions) opens that run; declared after the reset above so it wins on first show
    const id = /^run=(r\d{8}-\d{6}-[0-9a-f]{3})$/.exec(command?.name || '')?.[1];
    if (id) setSelected(id);
  }, [command]);
  useEffect(() => {   // read the selected run, and keep both fresh while anything is working
    if (!project) return undefined;
    let stop = false, quiet = 0;
    const tick = async () => {
      if (stop) return;
      const live = (data?.runs || []).some(row => LIVE.has(row.status));
      if (selected) { try { const next = await api(`/api/harness/runs/read?project=${encodeURIComponent(project)}&id=${selected}`); if (!stop) setRun(next); } catch { /* it may be gone */ } }
      quiet += 1;
      if (live || quiet % 5 === 0) load();   // every 2 s while something is working, and every 10 s otherwise: a run started elsewhere shows up too
    };
    tick();
    const timer = window.setInterval(tick, 2000);
    return () => { stop = true; window.clearInterval(timer); };
  }, [project, selected, load, data?.runs?.length, (data?.runs || []).map(row => row.status).join()]);   // eslint-disable-line react-hooks/exhaustive-deps
  const post = async (path, body, done) => {
    setBusy(true);
    try { const result = await api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) }); if (done) setNotice(done); await load(); return result; }
    catch (failure) { setProblems([failure.message]); return null; }
    finally { setBusy(false); }
  };
  const start = async event => {
    event.preventDefault();
    const result = await post('/api/harness/runs/start', { source_path: sourcePath, task, model: getSetting('assistant.agentModel') || '', escalate, variants: Number(variants), safe, budget: { steps: Number(steps), seconds: Number(minutes) * 60 }, ...(agentName ? { agent: agentName } : {}) }, 'The agent is working on a draft. Nothing is saved until you apply its proposal.');
    if (result) { setSelected(result.id); setTask(''); }
  };
  const apply = async () => {
    const result = await post('/api/harness/runs/apply', { id: selected, by: 'You' }, 'Applied. If the model is open in an editor, reload it from disk to see the change.');
    if (result) { setRun(result); window.dispatchEvent(new CustomEvent('mt-versions-changed')); }
  };
  const reject = async (reason, remember) => { const result = await post('/api/harness/runs/reject', { id: selected, by: 'You', reason, remember }, remember?.trim() ? 'Rejected, and remembered for the project. Agents will be told.' : 'Rejected. The run is kept.'); if (result) setRun(result); };
  const recheck = async () => { const result = await post('/api/harness/runs/recheck', { id: selected }, 'Measured on the model as it is now.'); if (result) setRun(result); };
  const resume = async carry => { const result = await post('/api/harness/runs/resume', { id: selected, carry, model: getSetting('assistant.agentModel') || '' }, carry ? 'Continuing from where it stopped.' : 'Starting again.'); if (result?.id) { setSelected(result.id); } };
  const scratch = async () => { const result = await post('/api/harness/runs/scratch', { id: selected }, 'A scratch copy was made. Opening it.'); if (result?.scratch) { onOpenModel?.(result.scratch); try { setRun(await api(`/api/harness/runs/read?project=${encodeURIComponent(project)}&id=${selected}`)); } catch { /* the page refreshes on its own */ } } };
  const cancel = async () => { const result = await post('/api/harness/runs/cancel', { id: selected }, 'Cancelling at the next safe point.'); if (result) setRun(result); };
  if (!project) return <div className="ag-pane"><Picker projects={projects} project={project} onChange={setProject} /><p className="ag-muted">Open a model from a User Library project, or choose a project.</p></div>;
  const agent = data?.agent;
  return <div className="ag-pane pr-page">
    <header className="ag-bar"><Picker projects={projects} project={project} onChange={setProject} />
      {agent && <span className="ag-chip" title={`${agent.endpoint}${agent.source ? ` (${agent.source})` : ''}${agent.helper_model ? `; the helper bot uses ${agent.helper_model}` : ''}`}>{agent.ready ? <><Bot size={13} /> {agent.model}</> : 'No model chosen'}</span>}</header>
    <SpecPanel project={project} sourcePath={sourcePath} inProject={inProject} agentReady={agent?.ready} setNotice={setNotice} setProblems={setProblems} onStarted={id => { setSelected(id); load(); }} />
    <form className="pr-new" onSubmit={start}>
      <h3>Ask an agent</h3>
      <p className="ag-muted">The agent changes a draft of {inProject ? <code>{sourcePath.split('/').pop()}</code> : 'the open model'} using the Studio's own commands, measures it against the Brief, and comes back with a proposal. It cannot save, and it cannot change the requirements.</p>
      <textarea rows={2} value={task} onChange={event => setTask(event.target.value)} placeholder="Make the part 30 % lighter without making it longer…" aria-label="What should the agent do?" />
      <div className="pr-row">
        {projectAgents.length > 0 && <label title="An agent written for this project (Agents page): its model, limits and instructions go with the task">Agent <select value={agentName} onChange={event => setAgentName(event.target.value)}>
          <option value="">Design agent</option>{projectAgents.map(row => <option key={row.name} value={row.name}>{row.label}</option>)}</select></label>}
        <label>Edit steps <input type="number" min="1" max="60" value={steps} onChange={event => setSteps(event.target.value)} /></label>
        <label>Minutes <input type="number" min="1" max="60" value={minutes} onChange={event => setMinutes(event.target.value)} /></label>
        <label title="Ask for several proposals of the same task, each from a different angle (lightest, most margin, smallest change). Each is a full agent run, one after the other.">Variants <select value={variants} onChange={event => setVariants(event.target.value)}><option value="1">1</option><option value="2">2</option><option value="3">3</option></select></label>
        <label className="pr-check" title="A closed list of moves for a smaller model: change an input or a parameter, each tried without being kept first. No new modules, no other commands."><input type="checkbox" checked={safe} onChange={event => setSafe(event.target.checked)} /> Safe moves only</label>
        <label className="pr-check" title="If the agent runs out of steps or time, loses its model or fails its checks, a larger installed model carries on from where it got to"><input type="checkbox" checked={escalate} onChange={event => setEscalate(event.target.checked)} /> Hand over to a bigger model if it gets stuck</label>
        <button type="submit" className="button primary" disabled={busy || !agent?.ready || !inProject || !task.trim()} title={!agent?.ready ? agent?.note : !inProject ? 'Open a model of this project first' : 'Start the agent'}><Play size={14} /> Start</button>
        {agent && !agent.ready && <span className="ag-muted">{agent.note}</span>}{agent?.ready && !inProject && <span className="ag-muted">Open a model of {project} to work on.</span>}
      </div>
    </form>
    <div className="pr-columns">
      <ol className="pr-list" aria-label="Runs">{!data ? <li className="ag-muted">Reading the runs…</li> : data.runs.length === 0 ? <li className="ag-muted">No agent has worked on this project yet.</li>
        : data.runs.map(row => <li key={row.id}><button type="button" className={selected === row.id ? 'selected' : ''} onClick={() => setSelected(row.id)}>
          <span className={`pr-status ${row.status}`}>{STATUS[row.status] || row.status}</span><b>{row.task}</b><small>{row.agent ? `${row.agent} · ` : ''}{row.kind === 'chat' ? 'from the Chat · ' : row.kind === 'step-build' ? 'built step by step in the Chat · ' : ''}{row.group ? `variant ${row.variant} · ` : ''}{row.steps} step{row.steps === 1 ? '' : 's'} · {row.model}</small></button></li>)}</ol>
      <section>{run && run.id === selected ? <Detail run={run} busy={busy} onApply={apply} onReject={reject} onCancel={cancel} onResume={resume} onRecheck={recheck} onLocate={onLocate} onOpen={setSelected} onScratch={onOpenModel ? scratch : null} /> : <p className="ag-muted">{selected ? 'Reading the run…' : 'Choose a run to see what the agent did.'}</p>}</section>
    </div>
  </div>;
}
