import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Bot, Check, CircleSlash, Crosshair, ListTree, Play, Plus, Rows3, Square, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { wordOf } from '../mtWords.js';
import { PageActions } from './PageHead.jsx';
import { api } from '../model.js';
import { BaselineDelta } from './BriefTab.jsx';
import SpecPanel from './SpecPanel.jsx';
import ActivityFeed from './ActivityFeed.jsx';
import RunTree from './RunTree.jsx';
import { LIVE, OUTCOME, RUN_STATUS as STATUS, firstRun, optionsSet, runMatches } from './runLists.js';
import BugReportCard from '../chat/BugReportCard.jsx';
import MakerDraftCard from './MakerDraftCard.jsx';
import { QualityLine } from '../QualityCard.jsx';
import ChatMarkdown from '../chat/ChatMarkdown.jsx';
import { getSetting } from '../settings.js';
import { follow, isOpen, pollInterval, watchOpen } from '../runEvents.js';
import './proposals.css';

// Proposals: what agents did, for a person to decide. An agent works on a draft with the Studio's own commands and never saves; its run
// lands here with the edit script, the verdicts before and after, and the checks the harness made. Only a person applies or rejects.
const VERDICT = { pass: 'Pass', fail: 'Fail', uncertain: 'Uncertain', unknown: 'Unknown', unchecked: 'Not measured', error: 'Cannot compare', waived: 'Waived', not_applicable: 'Does not apply' };
const number = value => typeof value === 'number' ? (Math.abs(value) >= 1000 || (Math.abs(value) < 0.001 && value !== 0) ? value.toExponential(3) : String(Math.round(value * 100000) / 100000)) : value === null || value === undefined ? '' : String(value);

// What a project agent changes about the run, shown when it is chosen (audit AW-027).
export const agentLimits = row => [row.model ? `model ${row.model}` : 'the agent model from Preferences', row.steps ? `${row.steps} steps` : '', row.seconds ? `${Math.round(row.seconds / 60)} min` : '',
  row.safe ? 'safe moves only' : '', row.skills?.length ? `skills ${row.skills.join(', ')}` : '', row.tools?.length ? `${row.tools.length} tools` : ''].filter(Boolean).join(' · ');
// A job of the GPU queue holds the GPUs: an agent run started now shares them (audit AW-022).
export const queueNote = queue => !queue ? '' : queue.running?.length ? `The GPU queue is running ${queue.running.join(', ')}${queue.waiting ? ` (${queue.waiting} waiting)` : ''}: a run started now waits until it ends.`
  : queue.waiting ? `${queue.waiting} job${queue.waiting === 1 ? '' : 's'} wait in the GPU queue${queue.paused ? ' (paused)' : ''}.` : '';

// The audit trail of a run's verdict (audit AW-034): what measured it, which harness checks judged it, what the agent checked itself.
export const gradedLines = graded => !graded ? [] : [
  ...(graded.evaluators || []).map(row => ({ kind: 'measured', text: `${row.name}${row.for?.length ? ` (${row.for.join(', ')})` : ''}` })),
  ...(graded.guards || []).map(row => ({ kind: row.level, text: `${row.label}${row.count > 1 ? ` ×${row.count}` : ''}` })),
  ...(graded.validated ? [{ kind: 'measured', text: 'checked against the task once its brief passed (validator)' }] : []),
  ...(graded.agent_checks || []).map(row => ({ kind: 'agent', text: `${row.tool}${row.count > 1 ? ` ×${row.count}` : ''}` })),
];

function GradedBy({ graded }) {
  const lines = gradedLines(graded);
  if (!lines.length) return null;
  const group = kind => lines.filter(line => kind === 'agent' ? line.kind === 'agent' : kind === 'measured' ? line.kind === 'measured' : !['agent', 'measured'].includes(line.kind));
  return <section className="pr-graded"><h4>Graded by <small className="ag-muted">the record of what decided this verdict</small></h4>
    {group('measured').length > 0 && <p><b>Measured by the harness:</b> {group('measured').map(line => line.text).join('; ')}</p>}
    {group('guard').length > 0 && <p><b>Harness checks:</b> {group('guard').map((line, index) => <span key={index} className={`pr-graded-${line.kind}`}>{index ? ', ' : ''}{line.text}</span>)}</p>}
    {group('agent').length > 0 && <p className="ag-muted"><b>The agent checked its own draft with:</b> {group('agent').map(line => line.text).join(', ')} (what it looked at, not evidence)</p>}
  </section>;
}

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

// The edit as changed objects, not one summary line. Only a module of the steps can be shown in the saved model.
const placeOf = symbol => { const [first, second] = String(symbol).split('.'); return first === 'algorithm' && second ? { kind: 'symbol', symbol: `geometry.${second}` } : null; };
const KIND = { added: 'Added', removed: 'Removed', changed: 'Changed' };
function Diff({ diff, onLocate }) {
  const groups = ['added', 'removed', 'changed'].filter(key => diff[key]?.length);
  if (!groups.length && !diff.bindings?.length) return <p className="ag-muted">{diff.summary}</p>;
  return <div className="pr-diff">{groups.map(key => <div key={key}><h5>{KIND[key]} <small>{diff[key].length}</small></h5>
    <ul>{diff[key].slice(0, 40).map(row => <li key={row.symbol} className={key}><code>{wordOf(row.symbol)}</code> <small>{row.type}{key !== 'changed' && row.value ? ` ${row.value}` : ''}</small>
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
        {new Set(data.variants.map(row => row.model)).size > 1 && <tr><td>Model <small className="ag-muted">the Arena</small></td>{data.variants.map(row => <td key={row.id}><code>{row.model}</code></td>)}</tr>}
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

// Plan first: the plan a run stopped with, for a person to edit (one step per line) and build, or discard. Once built it is shown as the run's guide.
function PlanCard({ run, busy, onBuild, onDiscard }) {
  const [text, setText] = useState(run.plan?.text || '');
  if (run.status !== 'planned') return <section className="pr-plan"><h4>{run.plan.approved ? 'The plan it followed' : 'The plan'} <small className="ag-muted">{!run.plan.approved ? 'not built' : run.plan.edited ? `edited and approved by ${run.plan.by}` : `approved by ${run.plan.by}`}</small></h4>
    <ol className="pr-script">{run.plan.steps.map((step, index) => <li key={index}>{step}</li>)}</ol></section>;
  return <section className="pr-plan"><h4>The plan <small className="ag-muted">nothing has been changed yet: edit it if you like, one step per line</small></h4>
    <textarea rows={Math.min(14, Math.max(4, text.split('\n').length + 1))} value={text} onChange={event => setText(event.target.value)} aria-label="The agent's plan, one step per line" maxLength={4000} />
    <div className="pr-row"><button type="button" className="button primary" disabled={busy || !text.trim()} onClick={() => onBuild(text)} title="The same run carries on and builds the model on a draft, with this plan as its guide"><Play size={14} /> Build it</button>
      <button type="button" className="button" disabled={busy} onClick={onDiscard} title="End the run; nothing was changed"><X size={14} /> Discard</button></div></section>;
}

// Another run, by what it is to this one; its id is in the tooltip.
const RunRef = ({ id, onOpen, children }) => <button type="button" className="pr-link" title={`Run ${id}`} onClick={() => onOpen(id)}>{children}</button>;
const shortTime = text => { const at = new Date(text || ''); return Number.isNaN(at.getTime()) ? '' : at.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); };

function Detail({ run, busy, onApply, onReject, onCancel, onResume, onRecheck, onLocate, onOpen, onScratch, onBuildPlan, onDiscardPlan }) {
  const [trace, setTrace] = useState(false), [rejecting, setRejecting] = useState(false), [reason, setReason] = useState(''), [remember, setRemember] = useState('');
  useEffect(() => setTrace(run.status === 'failed'), [run.id, run.status]);   // a run that was not proposed shows what it called, without a click (audit AW-034)
  const [fed, setFed] = useState(false);   // the run has a live activity feed (run_activity): the old list of calls is then not needed
  useEffect(() => setFed(false), [run.id]);
  const onFeed = useCallback(result => { if (result.next > 0) setFed(true); }, []);
  const feed = !['chat', 'step-build', 'automation'].includes(run.kind) && <ActivityFeed key={run.id} project={run.project} id={run.id} live={LIVE.has(run.status)} outside={run.via === 'mcp'} onRead={onFeed} />;
  return <article className="pr-detail">
    <header><span className={`pr-status ${run.status}`}>{STATUS[run.status] || run.status}</span> <small className="ag-muted" title={`Run ${run.id}`}>{[run.source_path.split('/').pop(), run.model, run.variant ? `variant ${run.variant}` : '', shortTime(run.created)].filter(Boolean).join(' · ')}</small></header>
    <h3 title={`Run ${run.id}`}>{run.task}</h3>
    {run.kind === 'step-build' && <p className="ag-muted">Built in the Chat.{run.status === 'proposed' ? ' Applying replaces the saved file.' : ''} <InfoTip about="this build">The Chat built the part one class call at a time.{run.status === 'proposed' ? ' It can only be applied if the file is as it was when the build started.' : ''}</InfoTip></p>}
    {run.kind === 'chat' && <p className="ag-muted">Proposed in the Chat. <InfoTip about="this proposal">{run.thread ? 'It stays in the file’s conversation. ' : ''}{run.status === 'failed' ? 'Continue it with an agent run.' : run.script?.length ? 'Applying here replays its steps on the saved file.' : 'Its text applies only to the file as it was when it was proposed.'}</InfoTip></p>}
    {run.kind === 'chat' && run.measures?.after && <ChatMeasures measures={run.measures} />}
    {run.kind === 'automation' && <p className="ag-muted">Proposed by the automation {run.automation}. <InfoTip about="this proposal">Its command steps ran on a draft (Agentic › Automations).{run.status === 'proposed' ? ' Applying here replays them on the saved file. Nothing was saved before.' : ''}</InfoTip></p>}
    {run.maker_draft && <MakerDraftCard draft={run.maker_draft} />}
    {run.bug_report && <BugReportCard draft={run.bug_report} />}   {/* a fault of Studio the agent met while it worked (harness/feedback_tools.py) */}
    {run.problems?.length > 0 && <ul className="pr-guards">{run.problems.map((text, index) => <li key={index} className="fail">{text}</li>)}</ul>}
    {LIVE.has(run.status) && <div className="pr-live"><progress max="1" value={run.progress || 0} /> <span>{run.message}</span>
      {!run.cancel_requested && run.status === 'running' && run.budget?.seconds > 0 && <small className="ag-muted"> · at most {Math.max(1, Math.round((run.budget.seconds - (run.usage?.seconds || 0)) / 60))} min left of its budget</small>}</div>}
    {LIVE.has(run.status) && feed}
    {!LIVE.has(run.status) && run.message && !run.problems?.length && <p className="ag-muted">{run.message}</p>}
    {run.status === 'proposed' && run.freshness?.stale && <div className="pr-stale"><span><b>The model changed since this run.</b> Apply measures it again first. <InfoTip about="the change">The verdicts below were measured on version <code>{run.freshness.base}</code>; the model is now <code>{run.freshness.now}</code>. Apply refuses if the result no longer holds.</InfoTip></span>
      <button type="button" className="button" disabled={busy} onClick={onRecheck}>Re-check now</button></div>}
    {run.recheck && <div className={run.recheck.ok ? 'pr-recheck ok' : 'pr-recheck fail'}><b>{run.recheck.ok ? 'Still holds on the model as it is now.' : 'No longer holds on the model as it is now.'}</b> <small className="ag-muted">checked {String(run.recheck.at || '').replace('T', ' ').slice(0, 16)}</small>
      {!run.recheck.ok && <ul>{run.recheck.problems.map((text, index) => <li key={index}>{text}</li>)}</ul>}
      {run.recheck.rows?.length > 0 && <table className="pr-table"><thead><tr><th>Requirement</th><th>Model now</th><th>With the steps</th><th>Agent saw</th></tr></thead><tbody>{run.recheck.rows.map(row => <tr key={row.id}><td>{row.id} {row.title}</td><td>{row.model_now}</td><td>{row.with_steps}</td><td>{row.run_said}</td></tr>)}</tbody></table>}</div>}
    {run.scratch && <p className="ag-muted">Scratch copy: <code>{run.scratch.split('/').pop()}</code>. It is deleted when you apply or reject this proposal.</p>}
    {run.plan?.steps?.length > 0 && <PlanCard key={`${run.id}-${run.status === 'planned'}`} run={run} busy={busy} onBuild={onBuildPlan} onDiscard={onDiscardPlan} />}
    {run.mode === 'safe' && <p className="ag-muted">Safe moves only <InfoTip about="safe moves">Change an input or a parameter, each tried without being kept first.</InfoTip></p>}
    {run.via === 'studio' && run.parent && <p className="ag-muted">Another file of <RunRef id={run.parent} onOpen={onOpen}>an earlier run</RunRef>. <InfoTip about="this file">The agent of that run changed or made it, so it is proposed on its own.{run.brief_measured === false ? ' It is not measured against the brief, which is about the project\'s model.' : ''}</InfoTip></p>}
    {run.moved_from && <p className="ag-muted">The agent saved {run.moved_from.split('/').pop()} as {run.source_path.split('/').pop()} and changed the copy; {run.moved_from.split('/').pop()} is unchanged.</p>}
    {run.files?.length > 0 && <p className="ag-muted">Also proposed by this run: {run.files.map((row, index) => <span key={index}>{index ? ', ' : ''}{row.run ? <RunRef id={row.run} onOpen={onOpen}>{row.source_path.split('/').pop()}</RunRef> : row.source_path.split('/').pop()} ({STATUS[row.status] || row.status})</span>)}.</p>}
    {run.made_files?.length > 0 && <p className="ag-muted">Files the agent made: {run.made_files.map(row => row.path.split('/').pop()).join(', ')}. Reject takes them back if no one has changed or used them since.</p>}
    {run.files_dropped?.length > 0 && <p className="ag-muted">Made and left empty, so taken back: {run.files_dropped.map(path => path.split('/').pop()).join(', ')}.</p>}
    {(run.todos || []).length > 0 && <details className="ag-todos" open={run.status === 'running'}><summary>Its to-do list: {run.todos.filter(item => item.status === 'done').length} of {run.todos.length} done</summary><ul>{run.todos.map((item, index) => <li key={index} className={`is-${item.status}`}>{{ pending: '○', in_progress: '◐', done: '●', dropped: '⊘' }[item.status]} {item.text}</li>)}</ul></details>}
    {((run.parent && run.via !== 'studio') || run.continued_by) && <p className="ag-muted">{run.parent && run.via !== 'studio' && <>Continues <RunRef id={run.parent} onOpen={onOpen}>an earlier run</RunRef>{run.carried ? `, from its ${run.carried.applied} step${run.carried.applied === 1 ? '' : 's'}` : ''}. </>}{run.continued_by && <>Handed over to <RunRef id={run.continued_by} onOpen={onOpen}>a later run</RunRef>.</>}</p>}
    {run.guards?.length > 0 && <ul className="pr-guards">{run.guards.map((row, index) => <li key={index} className={row.level}>{row.message}</li>)}</ul>}
    {run.summary && <div className="pr-summary"><Bot size={14} aria-hidden="true" /><ChatMarkdown text={run.summary} /></div>}
    {run.web_pages?.length > 0 && <p className="muted" title="The web pages the agent opened for sizes">Looked up: {run.web_pages.map((page, i) => <span key={page.url}>{i > 0 && ', '}<a href={page.url} target="_blank" rel="noreferrer noopener">{page.title || page.url}</a></span>)}</p>}
    {(run.before || run.after) && <section><h4>Requirements <small className="ag-muted" title="Measured by the harness on the built model, not reported by the agent">graded by the harness</small></h4><Verdicts before={run.before} after={run.after} onLocate={onLocate} /></section>}
    <QualityLine card={run.quality} />
    {run.graded_by && <GradedBy graded={run.graded_by} />}
    {run.variants && <Variants data={run.variants} current={run.id} onOpen={onOpen} />}
    {run.baseline && <section><h4>Against the signed baseline</h4><BaselineDelta delta={run.baseline} /></section>}
    {run.script?.length > 0 && <section><h4>What it did <small className="ag-muted">{run.script.length} step{run.script.length === 1 ? '' : 's'}</small></h4>
      <ol className="pr-script">{run.script.map((step, index) => <li key={index}><b>{step.summary || step.command}</b> <code>{step.command}</code><small>{JSON.stringify(step.params).slice(0, 160)}</small></li>)}</ol>
      {run.diff && <Diff diff={run.diff} onLocate={onLocate} />}</section>}
    {!run.script?.length && (run.kind === 'chat' || run.kind === 'step-build') && run.diff && <section><h4>What it changes</h4><Diff diff={run.diff} onLocate={onLocate} /></section>}
    {run.sheet && <section><h4>The drawing as proposed</h4><p className={run.sheet.redraw_passed ? 'pr-sheet ok' : 'pr-sheet fail'}><b>Redraw test: {run.sheet.redraw_passed ? 'passed' : 'not passed'}</b> <small>{run.sheet.redraw_note}</small></p>
      <p className="ag-muted">Layout {run.sheet.layout_score}{run.sheet.missing ? ` · ${run.sheet.missing} missing` : ''}{run.sheet.unchecked ? ` · ${run.sheet.unchecked} unchecked` : ''} <InfoTip about="the sheet">A lower layout score is cleaner. Missing features are not on the sheet. Only you can release the drawing, not an agent.</InfoTip></p></section>}
    {run.bindings?.length > 0 && <section><h4>Cited values <small className="ag-muted">recorded with the edit when you apply</small></h4>
      <ul className="pr-script">{run.bindings.map((plan, index) => <li key={index}><b>{plan.element}</b> = {plan.value?.value} {plan.value?.unit} <small>from <code>{plan.receipt}</code>{plan.drift && !plan.drift.matches ? `, the model has ${plan.drift.model_value}` : ''}</small></li>)}</ul>
      <p className="ag-muted">Applying also records the citations. <InfoTip about="the citations">Each one goes into the project's documents and the evidence ledger, with your name. If a cited row has changed since, nothing is applied.</InfoTip></p></section>}
    {run.usage && run.kind !== 'chat' && run.kind !== 'step-build' && <p className="ag-muted pr-usage">{run.usage.edit_steps} edit{run.usage.edit_steps === 1 ? '' : 's'}{run.budget?.steps ? ` of ${run.budget.steps}` : ''}, {run.usage.tool_calls} tool calls, {Math.round(run.usage.seconds || 0)} s{run.budget?.seconds ? ` of ${run.budget.seconds} s` : ''}
      {(run.squeezes || []).length > 0 && <> <InfoTip about="this run">The conversation was squeezed {run.squeezes.length} time{run.squeezes.length === 1 ? '' : 's'} to fit the model's context.</InfoTip></>}</p>}
    {rejecting && run.status === 'proposed' && <form className="pr-reject" onSubmit={event => { event.preventDefault(); onReject(reason, remember); setRejecting(false); setReason(''); setRemember(''); }}>
      <label>Why? <small className="ag-muted">optional</small><textarea rows={2} value={reason} onChange={event => setReason(event.target.value)} placeholder="It would buckle in the 2 m span." /></label>
      <label>Remember for the project <small className="ag-muted">a sentence for the next agent; leave empty to remember nothing</small><input value={remember} onChange={event => setRemember(event.target.value)} placeholder="Do not thin the tube to save mass" maxLength={300} /></label>
      <div className="pr-row"><button type="submit" className="button primary" disabled={busy}><CircleSlash size={14} /> Reject{remember.trim() ? ' and remember' : ''}</button><button type="button" className="button" onClick={() => setRejecting(false)}>Keep it</button></div></form>}
    <div className="pr-actions">
      {run.status === 'proposed' && <><button type="button" className="button primary" disabled={busy} onClick={onApply} title="Run these steps on the model and save it. A version is recorded if the project keeps a history."><Check size={14} /> Apply to the model</button>
        <button type="button" className="button" disabled={busy} onClick={() => setRejecting(value => !value)} aria-expanded={rejecting}><CircleSlash size={14} /> Reject</button>
        {onScratch && !run.sheet && <button type="button" className="button" disabled={busy} onClick={onScratch} title="Open the result as a separate model named after the agent (in the project's scratch folder), to explore it or compare it with other agents' proposals before deciding. The real model is not touched; the copy is deleted when you apply or reject this proposal.">Open as a copy to compare</button>}</>}
      {run.status === 'merged' && onScratch && !run.sheet && run.base_source && <button type="button" className="button" disabled={busy} onClick={onScratch}
        title="Open this applied result as a separate model named after the agent, made from what the agent started on, to compare it with other agents' proposals">Open as a copy to compare</button>}
      {LIVE.has(run.status) && <button type="button" className="button" disabled={busy || run.cancel_requested} onClick={() => onCancel(false)}
        title={run.group ? 'Stop this variant only: the other variants of the ask carry on' : 'Stop the run after the model turn it is in'}><Square size={14} /> {run.cancel_requested ? 'Cancel requested' : run.group ? 'Cancel this variant' : 'Cancel'}</button>}
      {LIVE.has(run.status) && run.group && <button type="button" className="button" disabled={busy} onClick={() => onCancel(true)} title="Stop every variant of this ask">Cancel all variants</button>}
      {(run.status === 'failed' || run.status === 'cancelled') && <><button type="button" className="button" disabled={busy} onClick={() => onResume(true)} title="Start a new run from the steps this one got to, with the agent model from Preferences"><Play size={14} /> Continue{run.script?.length ? ` from ${run.script.length} step${run.script.length === 1 ? '' : 's'}` : ''}</button>
        <button type="button" className="button" disabled={busy} onClick={() => onResume(false)} title="Start again from the original model, with the agent model from Preferences">Start again</button></>}
      {run.applied && !run.applied.rejected && (run.applied.undone ? <span className="ag-muted pr-undone">Applied by {run.applied.by}, then taken back out of the draft in the Chat by {run.applied.undone.by} ({String(run.applied.undone.at || '').replace('T', ' ').slice(0, 16)})</span>
        : <span className="ag-muted">Applied by {run.applied.by}{run.applied.version ? `, version ${run.applied.version}` : ''}{run.applied.rebased ? ', merged onto a newer model' : ''}</span>)}
    </div>
    {!LIVE.has(run.status) && feed}
    {run.trace?.length > 0 && !fed && <section><button type="button" className="pr-link" onClick={() => setTrace(value => !value)}>{trace ? 'Hide' : 'Show'} what the agent called ({run.trace.length})</button>
      {trace && <ol className="pr-trace">{run.trace.map((row, index) => <li key={index} className={row.ok ? '' : 'bad'}><code>{row.tool}</code> <small>{row.args}</small><div>{row.result}</div></li>)}</ol>}</section>}
  </article>;
}

// An outside agent (Claude Code, OpenCode ... over Studio's MCP) at work on the project, before it hands in: its calls and notes as they come.
function LiveSession({ project, id, session, onOpen }) {
  const [meta, setMeta] = useState(null);
  const onRead = useCallback(result => setMeta(result.meta || null), []);
  const handed = meta?.runs?.length ? meta.runs[meta.runs.length - 1] : '';
  const working = !!session;
  return <article className="pr-detail">
    <header><span className="pr-status running">{working ? 'Working' : 'Handed in'}</span> <small className="ag-muted">{(session || meta)?.client || 'outside agent'} · over MCP{(session || meta)?.source_path ? ` · ${String((session || meta).source_path).split('/').pop()}` : ''}</small></header>
    <h3>An outside agent at work</h3>
    <p className="ag-muted">Works on a draft. You apply it here.
      {handed && <> Its latest hand-in: <button type="button" className="pr-link" title={`Run ${handed}`} onClick={() => onOpen(handed)}>open it</button>.</>}</p>
    <ActivityFeed project={project} id={id} live={working} outside onRead={onRead} />
  </article>;
}

// The models installed where the agent runs (the list the Agents page offers), read once the variant controls need it.
function InstalledModels({ endpoint, onList }) {
  useEffect(() => {
    if (!endpoint) return undefined;
    let alive = true;
    api(`/api/chat/model/models?base_url=${encodeURIComponent(endpoint)}`).then(result => { if (alive) onList((result.models || []).map(row => row.name)); }).catch(() => { if (alive) onList([]); });
    return () => { alive = false; };
  }, [endpoint, onList]);
  return null;
}

export default function ProposalsTab({ project, setProject, projects, Picker, sourcePath, setNotice, setProblems, onLocate, onOpenModel, command }) {
  const [data, setData] = useState(null), [selected, setSelected] = useState(''), [run, setRun] = useState(null), [busy, setBusy] = useState(false);
  const [readError, setReadError] = useState('');   // the selected run could not be read (deleted, damaged): said, never 'Reading…' for ever (audit AW-018)
  useEffect(() => setReadError(''), [selected]);
  const [agentName, setAgentName] = useState(''), [projectAgents, setProjectAgents] = useState([]);   // an agent written for the project (Agents page)
  const chosenAgent = projectAgents.find(row => row.name === agentName);
  useEffect(() => { if (!project) { setProjectAgents([]); return; } api(`/api/harness/project-agents?project=${encodeURIComponent(project)}`).then(result => setProjectAgents(result.agents || [])).catch(() => setProjectAgents([])); setAgentName(''); }, [project]);
  const [task, setTask] = useState(''), [variants, setVariants] = useState(1), [safe, setSafe] = useState(false), [steps, setSteps] = useState(''), [minutes, setMinutes] = useState(''), [escalate, setEscalate] = useState(true), [planFirst, setPlanFirst] = useState(false), [showThinking, setShowThinking] = useState(false);
  const [variantModels, setVariantModels] = useState(['', '', '']), [installed, setInstalled] = useState([]);   // the Arena: a model per variant ('' = the agent model)
  const [view, setView] = useState(() => { try { return window.localStorage.getItem('mt-proposals.view') === 'tree' ? 'tree' : 'list'; } catch { return 'list'; } });
  const show = useCallback(next => { setView(next); try { window.localStorage.setItem('mt-proposals.view', next); } catch { /* not remembered */ } }, []);
  const [filters, setFilters] = useState({ state: '', text: '' });
  const [asking, setAsking] = useState(null), taskRef = useRef(null), picked = useRef(false);   // the ask form: null = open by itself only while the project has no runs
  const openAsk = useCallback(() => { setAsking(true); window.setTimeout(() => taskRef.current?.focus(), 0); }, []);
  const inProject = sourcePath?.startsWith(`User Library/${project}/`) && sourcePath.endsWith('.mt');
  const alive = useRef(true), latest = useRef({ project });
  latest.current.project = project;   // as in Versions: a slower reply for the previous project must not replace this one's runs
  useEffect(() => () => { alive.current = false; }, []);
  const load = useCallback(async () => {
    if (!project) { setData(null); return; }
    try { const result = await api(`/api/harness/runs?project=${encodeURIComponent(project)}&model=${encodeURIComponent(getSetting('assistant.agentModel') || '')}`); if (alive.current && latest.current.project === project) setData({ ...result, runs: (result.runs || []).filter(row => row.kind !== 'helper') }); }   // a helper's answer has nothing to review: the tree shows it under the run that asked
    catch (failure) { if (latest.current.project === project) setProblems([failure.message]); }
  }, [project, setProblems]);
  const [sessions, setSessions] = useState([]);   // outside agents working on the project now (run_activity.live_sessions)
  const loadLive = useCallback(async () => {
    if (!project) { setSessions([]); return; }
    try { const result = await api(`/api/harness/runs/live?project=${encodeURIComponent(project)}`); if (alive.current && latest.current.project === project) setSessions(result.sessions || []); } catch { /* an older server: no live list */ }
  }, [project]);
  useEffect(() => { setData(null); setSelected(''); setRun(null); setSessions([]); setAsking(null); setFilters({ state: '', text: '' }); picked.current = false; load(); loadLive(); }, [load, loadLive]);
  useEffect(() => (project ? follow(loadLive, { match: event => event.project === project && (String(event.id).startsWith('live-') || !('activity' in event)), delay: 1500 }) : undefined), [project, loadLive]);
  useEffect(() => { if (!project) return undefined; const timer = window.setInterval(() => { if (!document.hidden) loadLive(); }, pollInterval(5000, 20000)); return () => window.clearInterval(timer); }, [project, loadLive]);
  useEffect(() => {   // `agentic:proposals:run=<id>` opens that run; declared after the reset above so it wins on first show
    const id = /^run=(r\d{8}-\d{6}-[0-9a-f]{3})$/.exec(command?.name || '')?.[1];
    if (id) { setSelected(id); setFilters({ state: '', text: '' }); }
    if (command?.name === 'tree') show('tree');   // the old Missions page
    if (command?.name === 'ask') openAsk();
  }, [command, show, openAsk]);
  useEffect(() => {   // one run is shown from the start, once per project: what waits for a decision first
    if (!data?.runs || picked.current) return;
    picked.current = true;
    setSelected(current => current || firstRun(data.runs));
  }, [data]);
  const [streaming, setStreaming] = useState(isOpen);
  useEffect(() => watchOpen(setStreaming), []);
  useEffect(() => {   // read the selected run, and keep both fresh while anything is working
    if (!project) return undefined;
    let stop = false, quiet = 0;
    const readSelected = async () => { if (selected && !selected.startsWith('live-')) { try { const next = await api(`/api/harness/runs/read?project=${encodeURIComponent(project)}&id=${selected}`); if (!stop) { setRun(next); setReadError(''); } } catch (failure) { if (!stop) setReadError(failure.message || 'The run could not be read.'); } } };
    const tick = async () => {
      if (stop) return;
      const live = (data?.runs || []).some(row => LIVE.has(row.status));
      await readSelected();
      quiet += 1;
      if (streaming || live || quiet % 5 === 0) load();   // every 2 s while something is working, and every 10 s otherwise: a run started elsewhere shows up too
    };
    tick();
    const timer = window.setInterval(tick, pollInterval(2000));   // with the live stream (runEvents.js) this is only a slow fallback
    const unfollow = follow(() => { if (!stop) { readSelected(); load(); } }, { match: event => event.project === project && !('activity' in event) });   // a run of this project changed: read it now (its feed reads its own events)
    return () => { stop = true; window.clearInterval(timer); unfollow(); };
  }, [project, selected, load, streaming, data?.runs?.length, (data?.runs || []).map(row => row.status).join()]);   // eslint-disable-line react-hooks/exhaustive-deps
  const post = async (path, body, done) => {
    setBusy(true);
    try { const result = await api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) }); if (done) setNotice(done); await load(); window.dispatchEvent(new CustomEvent('mt-proposal-decided')); return result; }
    catch (failure) { setProblems([failure.message]); return null; }
    finally { setBusy(false); }
  };
  const arena = !planFirst && Number(variants) > 1 ? variantModels.slice(0, Number(variants)) : [];
  const start = async event => {
    event.preventDefault();
    const result = await post('/api/harness/runs/start', { source_path: sourcePath, task, model: getSetting('assistant.agentModel') || '', escalate, variants: planFirst ? 1 : Number(variants), safe, plan_first: planFirst, ...(showThinking ? { show_thinking: true } : {}), budget: { steps: Number(steps) || 0, seconds: (Number(minutes) || 0) * 60 }, ...(agentName ? { agent: agentName } : {}), ...(arena.some(Boolean) ? { variant_models: arena } : {}) },
      planFirst ? 'The agent is writing its plan. It stops there for you to read it before anything is changed.' : 'The agent is working on a draft. Nothing is saved until you apply its proposal.');
    if (result) { setSelected(result.id); setTask(''); setAsking(false); setFilters({ state: '', text: '' }); }
  };
  const apply = async () => {
    const result = await post('/api/harness/runs/apply', { id: selected, by: 'You' }, 'Applied and saved. The open model is reloaded from disk; if it had unsaved edits it is left as it is: use File > Reload from disk before you save it.');
    if (result) { setRun(result); window.dispatchEvent(new CustomEvent('mt-versions-changed')); window.dispatchEvent(new CustomEvent('mt-file-changed-on-disk', { detail: { path: result.source_path } })); }   // audit AW-019
  };
  const reject = async (reason, remember) => { const result = await post('/api/harness/runs/reject', { id: selected, by: 'You', reason, remember }, remember?.trim() ? 'Rejected, and remembered for the project. Agents will be told.' : 'Rejected. The run is kept.'); if (result) setRun(result); };
  const recheck = async () => { const result = await post('/api/harness/runs/recheck', { id: selected }, 'Measured on the model as it is now.'); if (result) setRun(result); };
  const resume = async carry => { const result = await post('/api/harness/runs/resume', { id: selected, carry, model: getSetting('assistant.agentModel') || '' }, carry ? 'Continuing from where it stopped.' : 'Starting again.'); if (result?.id) { setSelected(result.id); } };
  const scratch = async () => { const result = await post('/api/harness/runs/scratch', { id: selected }, 'A scratch copy was made. Opening it.'); if (result?.scratch) { onOpenModel?.(result.scratch); try { setRun(await api(`/api/harness/runs/read?project=${encodeURIComponent(project)}&id=${selected}`)); } catch { /* the page refreshes on its own */ } } };
  const buildPlan = async plan => { const result = await post('/api/harness/runs/build-plan', { id: selected, plan, by: 'You', model: getSetting('assistant.agentModel') || '' }, 'Building with the plan. Nothing is saved until you apply its proposal.'); if (result) { try { setRun(await api(`/api/harness/runs/read?project=${encodeURIComponent(project)}&id=${selected}`)); } catch { /* the page refreshes on its own */ } } };
  const discardPlan = async () => { const result = await post('/api/harness/runs/discard-plan', { id: selected, by: 'You' }, 'Plan discarded. Nothing was changed.'); if (result) setRun(result); };
  const cancel = async (all = false) => { const result = await post('/api/harness/runs/cancel', { id: selected, ...(all ? { all: true } : {}) }, all ? 'Cancelling every variant of this ask after the model turn each is in.' : 'Cancel requested: it stops after the model turn it is in.'); if (result) setRun(current => ({ ...current, ...result })); };
  if (!project) return <div className="ag-pane"><PageActions><Picker projects={projects} project={project} onChange={setProject} /></PageActions><p className="ag-muted">Open a model from a User Library project, or choose a project.</p></div>;
  const agent = data?.agent, empty = data && !data.runs.length && !sessions.length, askOpen = asking ?? Boolean(empty);
  const shown = (data?.runs || []).filter(row => runMatches(row, filters)), working = sessions.filter(() => !filters.state || filters.state === 'working');
  const options = optionsSet({ steps, minutes, variants, planFirst, safe, escalate, showThinking });
  return <div className="ag-pane pr-page">
    <InstalledModels endpoint={Number(variants) > 1 && !planFirst ? agent?.endpoint : ''} onList={setInstalled} />
    <PageActions><Picker projects={projects} project={project} onChange={setProject} />
      {agent && <span className="ag-chip" title={`${agent.endpoint}${agent.source ? ` (${agent.source})` : ''}${agent.helper_model ? `; the helper bot uses ${agent.helper_model}` : ''}`}>{agent.ready ? <><Bot size={13} /> {agent.model}</> : 'No model chosen'}</span>}
      <button type="button" className={`button pr-ask-button ${askOpen ? '' : 'primary'}`} aria-expanded={askOpen} aria-controls="pr-ask-panel" onClick={() => (askOpen ? setAsking(false) : openAsk())} title={askOpen ? 'Close the form; what you typed is kept' : 'Ask an agent to change the open model on a draft, or start from a drawing'}>{askOpen ? <><X size={14} /> Close</> : <><Plus size={14} /> Ask an agent</>}</button></PageActions>
    <div id="pr-ask-panel" className="pr-ask-panel" hidden={!askOpen}>
    <form className="pr-new" onSubmit={start}>
      <h3>Ask an agent</h3>
      <p className="ag-muted">The agent works on a draft and brings back a proposal. <InfoTip about="the agent">The agent changes a draft of {inProject ? <code>{sourcePath.split('/').pop()}</code> : 'the open model'} using the Studio's own commands, measures it against the Brief, and comes back with a proposal. It cannot save, and it cannot change the requirements.</InfoTip></p>
      <textarea ref={taskRef} rows={2} value={task} onChange={event => setTask(event.target.value)} placeholder="Make the part 30 % lighter without making it longer…" aria-label="What should the agent do?" />
      <div className="pr-row">
        {projectAgents.length > 0 && <label title="An agent written for this project (Agents page): its model, limits and instructions go with the task">Agent <select value={agentName} onChange={event => setAgentName(event.target.value)}>
          <option value="">Design agent</option>{projectAgents.map(row => <option key={row.name} value={row.name}>{row.label}</option>)}</select></label>}
        {chosenAgent && <span className="ag-muted pr-agent-limits" title={chosenAgent.instructions || ''}>{agentLimits(chosenAgent)}</span>}
        <button type="submit" className="button primary" disabled={busy || !agent?.ready || !inProject || !task.trim()} title={!agent?.ready ? agent?.note : !inProject ? 'Open a model of this project first' : 'Start the agent'}><Play size={14} /> Start</button>
        {queueNote(data?.gpu_queue) && <span className="ag-warning pr-queue-note" title="The GPU queue (tools/gpu_queue.py) runs one job at a time; an agent run started here on this PC's model waits while it runs a job, then holds it until the run ends">{queueNote(data.gpu_queue)}</span>}
        {agent && !agent.ready && <span className="ag-muted">{agent.note}</span>}{agent?.ready && !inProject && <span className="ag-muted">Open a model of {project} to work on.</span>}
      </div>
      <details className="pr-options"><summary>Options{options && <small className="ag-muted">{options}</small>}</summary>
      <div className="pr-row">
        <label title="Leave empty for no limit: the run ends when the agent is done, when you press Cancel, or when it goes round in circles">Edit steps <input type="number" min="1" max="1000" placeholder="no limit" value={steps} onChange={event => setSteps(event.target.value)} /></label>
        <label title="Leave empty for no limit">Minutes <input type="number" min="1" max="1440" placeholder="no limit" value={minutes} onChange={event => setMinutes(event.target.value)} /></label>
        <label title="Ask for several proposals of the same task, each from a different angle (lightest, most margin, smallest change). Each is a full agent run, one after the other.">Variants <select value={planFirst ? '1' : variants} disabled={planFirst} onChange={event => setVariants(event.target.value)}><option value="1">1</option><option value="2">2</option><option value="3">3</option></select></label>
        {arena.map((name, index) => <label key={index} title="The Arena: this variant works on its own model, so the variants compare models as well as angles. The tree shows the model of each.">Variant {index + 1} model <select aria-label={`Variant ${index + 1} model`} value={name} onChange={event => setVariantModels(current => current.map((value, at) => at === index ? event.target.value : value))}>
          <option value="">{agent?.model ? `Agent model (${agent.model})` : 'Agent model'}</option>{installed.filter(row => row !== agent?.model).map(row => <option key={row} value={row}>{row}</option>)}</select></label>)}
        <label className="pr-check" title="A closed list of moves for a smaller model: change an input or a parameter, each tried without being kept first. No new modules, no other commands."><input type="checkbox" checked={safe} onChange={event => setSafe(event.target.checked)} /> Safe moves only</label>
        <label className="pr-check" title="If the agent runs out of steps or time, loses its model or fails its checks, a larger installed model carries on from where it got to"><input type="checkbox" checked={escalate} onChange={event => setEscalate(event.target.checked)} /> Hand over to a bigger model if it gets stuck</label>
        <label className="pr-check" title="The agent first writes its plan (the features, sizes and checks it intends) and stops before changing anything. You read it, edit it if you like, then build it or discard it. One variant only."><input type="checkbox" checked={planFirst} onChange={event => setPlanFirst(event.target.checked)} /> Plan first</label>
        <label className="pr-check" title="Also put the model's own thinking (what a thinking model writes before it answers) in the run's live activity, beside its notes. Off: only what it says."><input type="checkbox" checked={showThinking} onChange={event => setShowThinking(event.target.checked)} /> Show thinking</label>
      </div></details>
    </form>
    <SpecPanel project={project} sourcePath={sourcePath} inProject={inProject} agentReady={agent?.ready} setNotice={setNotice} setProblems={setProblems} onStarted={id => { setSelected(id); setAsking(false); load(); }} />
    </div>
    {empty ? <p className="ag-muted">No agent has worked on this project yet. What one did will show here, for you to apply or reject.</p> : <div className="pr-columns">
      <div className="pr-side">
        <div className="pr-view-bar">
          <div className="ag-view-switch" role="group" aria-label="Show the runs as">{[['list', 'List', Rows3, 'Every run, newest first'], ['tree', 'Tree', ListTree, 'One entry per ask: variants side by side, continued and handed-over runs under the run they continued, helpers under the run that asked them']].map(([id, label, Icon, title]) =>
            <button key={id} type="button" className={view === id ? 'active' : ''} aria-pressed={view === id} title={title} onClick={() => show(id)}><Icon size={13} /> {label}</button>)}</div>
          <select aria-label="Outcome" value={filters.state} onChange={event => setFilters(current => ({ ...current, state: event.target.value }))}><option value="">Every outcome</option>
            {Object.entries(OUTCOME).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
          <input type="search" aria-label="Find a run" placeholder="Find: task, file or model" value={filters.text} onChange={event => setFilters(current => ({ ...current, text: event.target.value }))} /></div>
        <div className="pr-scroll">
        {working.length > 0 && <ol className="pr-list" aria-label="Outside agents at work">{working.map(row => <li key={row.id}><button type="button" className={selected === row.id ? 'selected' : ''} onClick={() => setSelected(row.id)}>
          <span className="pr-status running">Working</span><b>An outside agent at work</b><small>{row.client} · over MCP · {row.calls} call{row.calls === 1 ? '' : 's'}{row.source_path ? ` · ${row.source_path.split('/').pop()}` : ''}</small></button></li>)}</ol>}
        {!data ? <p className="ag-muted">Reading the runs…</p> : !data.runs.length ? null
          : view === 'tree' ? <RunTree project={project} filters={filters} selected={selected} onSelect={setSelected} setNotice={setNotice} setProblems={setProblems} />
          : !shown.length ? <p className="ag-muted">No run matches what you are looking for.</p>
          : <ol className="pr-list" aria-label="Runs">{shown.map(row => <li key={row.id}><button type="button" className={selected === row.id ? 'selected' : ''} aria-current={selected === row.id || undefined} onClick={() => setSelected(row.id)}>
            <span className="pr-run-line"><span className={`pr-status ${row.status}`}>{row.undone ? 'Undone' : STATUS[row.status] || row.status}</span><small>{shortTime(row.created)}</small></span><b>{row.task}</b>
            <small>{[(row.source_path || '').split('/').pop(), row.agent || row.model, row.kind === 'chat' ? 'from the Chat' : row.kind === 'step-build' ? 'built step by step in the Chat' : row.kind === 'automation' ? 'from an automation' : '', row.group ? `variant ${row.variant}` : '', `${row.steps} step${row.steps === 1 ? '' : 's'}`].filter(Boolean).join(' · ')}</small></button></li>)}</ol>}
        </div></div>
      <section>{selected.startsWith('live-') ? <LiveSession key={selected} project={project} id={selected} session={sessions.find(row => row.id === selected)} onOpen={setSelected} />
        : run && run.id === selected ? <Detail run={run} busy={busy} onApply={apply} onReject={reject} onCancel={cancel} onResume={resume} onRecheck={recheck} onLocate={onLocate} onOpen={setSelected} onScratch={onOpenModel ? scratch : null} onBuildPlan={buildPlan} onDiscardPlan={discardPlan} /> : selected && readError ? <div className="ag-warning" role="alert"><p>Run <code>{selected}</code> could not be read: {readError}</p>
        <button type="button" className="button" onClick={() => { setSelected(''); setRun(null); }}>Clear the selection</button></div>
        : <p className="ag-muted">{selected ? 'Reading the run…' : 'Choose a run to see what the agent did.'}</p>}</section>
    </div>}
  </div>;
}
