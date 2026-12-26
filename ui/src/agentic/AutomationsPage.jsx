import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowUp, Check, CircleAlert, Pencil, Play, Plus, Square, Trash2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { PageActions } from './PageHead.jsx';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import { t } from '../i18n/index.js';

// Automations: what the harness does on its own when something happens in a project (harness/automations.py). Built in: check a saved
// model against the Brief. Besides it, workflows a person writes here (a trigger and ordered steps, each a check or one of the Studio's
// editing commands) and ones an enabled plugin brings (plugin.json "automations", off in a project until switched on here).
// An automation never changes a model: its commands edit a draft, and a changed draft becomes a proposal on Agents > Proposals that
// only a person applies, held to the project's rules like any assistant's change.
const BUILT_IN = [
  { id: 'verify_on_save', label: 'Check the Brief when a model is saved', text: 'Measures the model against the Brief after each save.', info: 'It runs in the background. The verdicts go to the evidence ledger and the list below. Nothing in the model changes.' },
];
const MISSION_STEP = { mission: 'tonight', task: '', model: '', steps: 12, minutes: 10 };   // an agent run the server queues for the night (the GPU queue with --night, harness/run_cli.py)
const QUEUE_STATE = { waiting: 'waiting for tonight', running: 'running now', done: 'done', failed: 'failed', cancelled: 'cancelled', gone: 'gone (its queue process ended)' };
const TRIGGER_SHORT = { save: 'on save', manual: 'Run now only', schedule: 'on a schedule', before_apply: 'hook before apply', after_save: 'hook after save', after_run: 'hook after a run' };
// Hooks (2026-12-09): before_apply runs checks on a Chat change or a proposal about to go in; on_fail says whether a failed check warns or
// blocks (a check that errors or runs out of time only warns). after_save and after_run take the usual steps.
export const ON_FAIL = { warn: 'Warn: it goes ahead, a notice names the check', block: 'Block: it is refused with the reason' };
export const checksOnly = trigger => trigger === 'before_apply';
// What the form sends: on_fail only for a before_apply hook, whose steps are checks only.
export function hookFields(form) {
  return checksOnly(form.trigger) ? { on_fail: form.on_fail === 'block' ? 'block' : 'warn', steps: form.steps.filter(step => step.check !== undefined) } : { steps: form.steps };
}
const EMPTY = { id: '', name: '', description: '', trigger: 'save', model: '', every_minutes: 60, enabled: true, steps: [{ check: 'brief.verify', args: {} }], isNew: true };
export const slug = text => String(text || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').replace(/^[^a-z]+/, '').slice(0, 40);
const inProject = (sourcePath, project) => (sourcePath || '').startsWith(`User Library/${project}/`) ? sourcePath.slice(`User Library/${project}/`.length) : '';
let nextUid = 1;
const withUid = step => ({ ...step, uid: nextUid++ });
// Open that run on Proposals, selected (audit AW-014), not only the page.
export const openRun = id => runAction(id ? `agentic:proposals:run=${id}` : 'agentic:proposals');
// One log row's key: when and what, so an opened row stays open when newer results arrive above it (audit AW-015).
export const logKey = row => `${row.at}|${row.what}|${row.source_path || ''}|${row.run || ''}`;
// How long to wait before reading the page again: 5 s, doubling after each failure up to a minute (audit AW-013).
export const pollDelay = failures => Math.min(60000, 5000 * 2 ** Math.min(failures, 4));

// One step as the person reads it: "Check: Mass and size" or "Command: parameter.edit (name, default)".
export function stepText(step, catalog) {
  if (step.mission) return `Mission tonight: “${step.task || ''}” on ${step.model || 'the agent model'} (${step.steps || 12} steps, ${step.minutes || 10} min)`;
  if (step.check) {
    const found = catalog?.checks?.find(row => row.id === step.check);
    const args = Object.entries(step.args || {}).map(([key, value]) => `${key} ${value}`).join(', ');
    return `Check: ${found?.label || step.check}${args ? ` (${args})` : ''}`;
  }
  const params = Object.entries(step.params || {}).map(([key, value]) => `${key} ${typeof value === 'object' ? JSON.stringify(value) : value}`).join(', ');
  return `Command: ${step.command}${params ? ` (${params})` : ''}`;
}

function StepEditor({ step, index, count, catalog, onChange, onMove, onRemove, checkOnly = false }) {
  const kind = step.mission !== undefined ? 'mission' : step.command !== undefined ? 'command' : 'check';
  const setMission = (key, value) => onChange({ ...MISSION_STEP, ...step, [key]: value });
  const check = catalog.checks.find(row => row.id === step.check), command = catalog.commands.find(row => row.id === step.command);
  const [text, setText] = useState(() => JSON.stringify(step.params || {}, null, 0));
  const [bad, setBad] = useState(false);
  useEffect(() => { setText(JSON.stringify(step.params || {}, null, 0)); setBad(false); }, [step.command]);   // eslint-disable-line react-hooks/exhaustive-deps
  const setArg = (name, spec, value) => {
    const args = { ...(step.args || {}) };
    if (value === '' || value === undefined) delete args[name];
    else args[name] = spec?.type === 'number' ? Number(value) : spec?.type === 'bool' ? value === 'true' : value;
    onChange({ check: step.check, args });
  };
  return <li className="au-step">
    <span className="au-step-number">{index + 1}</span>
    <select aria-label={`Step ${index + 1} kind`} value={kind} onChange={event => onChange(event.target.value === 'check' ? { check: 'brief.verify', args: {} } : event.target.value === 'mission' ? { ...MISSION_STEP } : { command: catalog.commands[0]?.id || '', params: {} })}>
      <option value="check">{t('Check')}</option>{!checkOnly && <><option value="command">{t('Command (proposes)')}</option><option value="mission">{t('Mission tonight (queues an agent run)')}</option></>}</select>
    {kind === 'mission' ? <input aria-label={`Step ${index + 1} task`} className="au-mission-task" value={step.task || ''} maxLength={2000} placeholder={t('What the agent should do tonight')} onChange={event => setMission('task', event.target.value)} />
    : kind === 'check'
      ? <select aria-label={`Step ${index + 1} check`} value={step.check} onChange={event => onChange({ check: event.target.value, args: {} })}>
          {catalog.checks.map(row => <option key={row.id} value={row.id}>{row.label} ({row.id})</option>)}</select>
      : <select aria-label={`Step ${index + 1} command`} value={step.command} onChange={event => onChange({ command: event.target.value, params: {} })}>
          {catalog.commands.map(row => <option key={row.id} value={row.id}>{row.id}</option>)}</select>}
    <span className="au-step-tools">
      <button type="button" className="button" disabled={index === 0} onClick={() => onMove(-1)} aria-label={`Move step ${index + 1} up`}><ArrowUp size={13} /></button>
      <button type="button" className="button" disabled={index === count - 1} onClick={() => onMove(1)} aria-label={`Move step ${index + 1} down`}><ArrowDown size={13} /></button>
      <button type="button" className="button" disabled={count === 1} onClick={onRemove} aria-label={`Remove step ${index + 1}`}><Trash2 size={13} /></button>
    </span>
    {kind === 'check' && check && <div className="au-step-detail">
      <small className="ag-muted">{check.description}</small>
      {Object.entries(check.args || {}).map(([name, spec]) => <label key={name}>{name} <small className="ag-muted">{spec.description || spec.type}</small>
        {spec.type === 'bool' ? <select value={step.args?.[name] === undefined ? '' : String(step.args[name])} onChange={event => setArg(name, spec, event.target.value)}><option value="">default</option><option value="true">yes</option><option value="false">no</option></select>
          : <input type={spec.type === 'number' ? 'number' : 'text'} value={step.args?.[name] ?? ''} placeholder={spec.default !== undefined && spec.default !== null ? String(spec.default) : ''} onChange={event => setArg(name, spec, event.target.value)} />}</label>)}
    </div>}
    {kind === 'mission' && <div className="au-step-detail">
      <small className="ag-muted">{t('Runs tonight; ends as a proposal.')} <InfoTip about={t('the mission')}>{t('Queues one design-agent run on the automation’s model through the GPU queue’s night window (23:00–07:00, when the GPUs are free). It ends as a proposal on Agents › Proposals that only you apply. While one waits, it is not queued again.')}</InfoTip></small>
      <label>{t('Model')} <input value={step.model || ''} placeholder={t('the agent model')} onChange={event => setMission('model', event.target.value.trim())} /></label>
      <label>{t('Edit steps')} <input type="number" min="1" max="1000" placeholder={t('no limit')} value={step.steps || ''} onChange={event => setMission('steps', Number(event.target.value) || 0)} /></label>
      <label>{t('Minutes')} <input type="number" min="1" max="1440" placeholder={t('no limit')} value={step.minutes || ''} onChange={event => setMission('minutes', Number(event.target.value) || 0)} /></label>
    </div>}
    {kind === 'command' && <div className="au-step-detail">
      {command && <small className="ag-muted">{command.summary}. Parameters: {command.params || 'none'}</small>}
      <label>{t('Parameters (JSON)')} <input className={bad ? 'au-bad' : ''} value={text} aria-invalid={bad} placeholder='{"name": "width", "default": "40 mm"}'
        onChange={event => { setText(event.target.value); try { const value = JSON.parse(event.target.value || '{}'); if (value && typeof value === 'object' && !Array.isArray(value)) { setBad(false); onChange({ command: step.command, params: value }); } else setBad(true); } catch { setBad(true); } }} /></label>
    </div>}
  </li>;
}

function WorkflowForm({ initial, catalog, openModel, busy, onSave, onCancel }) {
  const [form, setForm] = useState(() => ({ ...initial, steps: initial.steps.map(withUid) }));   // a step keeps its uid through moves, so its fields stay with it
  const set = (key, value) => setForm(current => ({ ...current, [key]: value }));
  const setStep = (index, step) => setForm(current => ({ ...current, steps: current.steps.map((row, at) => at === index ? { ...step, uid: row.uid } : row) }));
  const move = (index, by) => setForm(current => { const steps = [...current.steps]; const [row] = steps.splice(index, 1); steps.splice(index + by, 0, row); return { ...current, steps }; });
  const edits = form.steps.some(step => step.command !== undefined), missions = form.steps.some(step => step.mission !== undefined);
  const submit = event => {
    event.preventDefault();
    const { isNew, key, source, plugin, plugin_name: pluginName, edits: _edits, problem, on_fail: _onFail, outcome: _outcome, ...rest } = form;
    const workflow = { ...rest, ...hookFields(form) };   // a before_apply hook: on_fail, and its checks only
    onSave({ ...workflow, id: workflow.id || slug(workflow.name), every_minutes: Number(workflow.every_minutes) || 0, steps: workflow.steps.map(step => step.mission !== undefined ? { mission: 'tonight', task: step.task || '', model: step.model || '', steps: Number(step.steps) || 12, minutes: Number(step.minutes) || 10 } : step.command !== undefined ? { command: step.command, params: step.params || {} } : { check: step.check, args: step.args || {} }) });
  };
  return <form className="ag-agent-form au-form" onSubmit={submit} aria-label={t('Automation')}>
    <label>{t('Name')} <input value={form.name} required maxLength={80} onChange={event => set('name', event.target.value)} placeholder={t('Lint on save')} /></label>
    <label>{t('Id')} <input value={form.isNew ? (form.id || slug(form.name)) : form.id} disabled={!form.isNew} onChange={event => set('id', slug(event.target.value))} placeholder="lint-on-save" /></label>
    <label>{t('When')} <select value={form.trigger} onChange={event => { const trigger = event.target.value; setForm(current => ({ ...current, trigger, ...(trigger === 'schedule' && !current.model && openModel ? { model: openModel } : {}) })); }}>{Object.entries(catalog.triggers).map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>
    <label>{t('Model')}{form.trigger === 'schedule' ? ' (needed for a schedule)' : ''} <input value={form.model} list="au-models" required={form.trigger === 'schedule'} onChange={event => set('model', event.target.value)} placeholder={form.trigger === 'schedule' ? 'Block.mt' : t('any model of the project')} />
      <datalist id="au-models">{openModel && <option value={openModel} />}</datalist></label>
    {checksOnly(form.trigger) && <label>{t('When a check fails')} <select aria-label={t('When a check fails')} value={form.on_fail === 'block' ? 'block' : 'warn'} onChange={event => set('on_fail', event.target.value)}>{Object.entries(ON_FAIL).map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>}
    {form.trigger === 'schedule' && <label>{t('Every (minutes)')} <input type="number" min="5" max="10080" value={form.every_minutes} onChange={event => set('every_minutes', event.target.value)} /></label>}
    <label className="pr-check"><input type="checkbox" checked={form.enabled} onChange={event => set('enabled', event.target.checked)} /> {t('Switched on')}</label>
    <label className="ag-agent-wide">{t('Description')} <input value={form.description} maxLength={400} onChange={event => set('description', event.target.value)} placeholder={t('What it is for')} /></label>
    <div className="ag-agent-wide"><b>{t('Steps')}</b> <InfoTip about={t('the steps')}>{t('They run in order. A check after a command measures the changed draft.')}</InfoTip>
      <ol className="au-steps">{form.steps.map((step, index) => <StepEditor key={step.uid} step={step} index={index} count={form.steps.length} catalog={catalog} checkOnly={checksOnly(form.trigger)}
        onChange={value => setStep(index, value)} onMove={by => move(index, by)} onRemove={() => setForm(current => ({ ...current, steps: current.steps.filter((_, at) => at !== index) }))} />)}</ol>
      <button type="button" className="button" disabled={form.steps.length >= 20} onClick={() => set('steps', [...form.steps, withUid({ check: 'model.builds', args: {} })])}><Plus size={13} /> {t('Add step')}</button>
      {checksOnly(form.trigger) && <p className="ag-muted au-note">{t('Checks only.')} <InfoTip about="before-apply hooks">{t('A before-apply hook measures a Chat change or a proposal before it goes in, checks only (other steps are dropped when you save). All hooks of one change get 20 s together; a check that errors or runs out of time only warns, even when the hook blocks.')}</InfoTip></p>}
      {edits && !checksOnly(form.trigger) && <p className="ag-muted au-note">{t('Commands propose; only you apply.')} <InfoTip about={t('the commands')}>{t('They change a draft, never the file: when the model would change, it puts a proposal on Agents › Proposals, checked against the project’s rules, and only you apply it.')}</InfoTip></p>}
    </div>
    <div className="pr-row"><button type="submit" className="button primary" disabled={busy || !form.name.trim()}>{t('Save automation')}</button><button type="button" className="button" onClick={onCancel}>{t('Cancel')}</button></div>
  </form>;
}

// A queued mission as the GPU queue has it now: its queue id and state, and the run once it has one.
function QueueState({ queue, onCancel, busy }) {
  return <small className="ag-muted au-queue"> {t('· GPU queue')} {queue.id ? <code>{queue.id}</code> : t('(starting)')} {QUEUE_STATE[queue.state] || queue.state || ''}{queue.model ? ` on ${queue.model}` : ''}
    {queue.run && <> {t('· run')} <button type="button" className="button au-link" onClick={() => openRun(queue.run)}>{queue.run}</button>{queue.run_state ? ` ${queue.run_state}` : ''}</>}
    {queue.id && queue.state === 'waiting' && onCancel && <> <button type="button" className="button au-link" disabled={busy} onClick={() => onCancel(queue)}
      title={t('Take this run out of the GPU queue before it starts')}>{t('Cancel')}</button></>}</small>;
}

function LogRow({ row, names, onCancelMission, busy }) {
  const [open, setOpen] = useState(false);
  const icon = !row.ok ? <X size={13} aria-label={t('Failing')} /> : row.overall === 'at_risk' ? <CircleAlert size={13} aria-label={t('Needs a look')} /> : <Check size={13} aria-label={t('Passing')} />;
  const what = row.what === 'verify_on_save' ? 'Brief check' : row.name || names[row.what] || row.what;
  return <li className="au-log-row"><span>{icon}{' '}
    <b>{String(row.source_path || '').split('/').pop()}</b> <span className="ag-chip">{what}{row.trigger ? ` · ${TRIGGER_SHORT[row.trigger] === 'Run now only' ? 'run now' : TRIGGER_SHORT[row.trigger] || row.trigger}` : ''}{row.outcome && row.outcome !== 'passed' ? ` · ${row.outcome}` : ''}{row.on === 'proposal' ? ' · on the proposal' : row.trigger === 'after_run' && row.on ? ' · on the saved model' : ''}</span>{' '}
    {typeof row.summary === 'string' ? row.summary : row.summary?.explanation || ''}{row.failing?.length && row.what === 'verify_on_save' ? `: ${row.failing.join(', ')}` : ''}
    {row.proposal && <> <button type="button" className="button au-link" onClick={() => openRun(row.proposal)}>{t('Open the proposal')}</button></>}
    {row.steps?.length > 0 && <> <button type="button" className="button au-link" aria-expanded={open} onClick={() => setOpen(value => !value)}>{open ? t('Hide steps') : t('Steps')}</button></>}
    {' '}<small className="ag-muted">{Object.entries(row.counts || {}).filter(([, value]) => value).map(([name, value]) => `${value} ${name.replace('_', ' ')}`).join(', ')} · {String(row.at).replace('T', ' ').slice(0, 16)}</small>
    {open && <ol className="au-log-steps">{row.steps.map(step => <li key={step.step} className={`au-level-${step.level}`}>{step.level === 'ok' ? '✓' : step.level === 'warn' ? '!' : '✗'} {step.id}: {step.summary}{step.queue && <QueueState queue={step.queue} onCancel={onCancelMission} busy={busy} />}</li>)}</ol>}
    {!open && row.steps?.filter(step => step.queue).map(step => <QueueState key={step.step} queue={step.queue} onCancel={onCancelMission} busy={busy} />)}
  </span></li>;
}

// Under a scheduled automation (PG-026): when it last ran and how, and about when it runs next
const clock = stamp => { const at = new Date(stamp); return Number.isNaN(at.getTime()) ? '' : at.toLocaleString(undefined, { weekday: 'short', hour: '2-digit', minute: '2-digit' }); };
export function scheduleText(row, paused) {
  if (!row) return '';
  const last = row.last ? `Last run ${clock(row.last)}${row.ok === true ? ' (passed)' : row.ok === false ? ` (${row.overall || 'failed'})` : ''}` : 'Not run yet';
  const next = paused ? 'paused' : row.next ? `next about ${clock(row.next)}` : 'off';
  return `${last} · ${next}`;
}
function ScheduleLine({ row, paused }) {
  const text = scheduleText(row, paused);
  return text ? <small className="ag-muted au-schedule">{text}</small> : null;
}

export default function AutomationsPage({ projects, project, setProject, Picker, setProblems, setNotice, sourcePath, visible = true }) {
  const [data, setData] = useState(null), [busy, setBusy] = useState(false), [form, setForm] = useState(null);
  const latest = useRef(project), failures = useRef(0);
  latest.current = project;   // a slower reply for the project before must not be merged into this one's (audit AW-013)
  const load = useCallback((again = false) => {   // again: the list and log only; the steps on offer (catalog) are read once per project
    if (!project) { setData(null); return Promise.resolve(); }
    return api(`/api/harness/automations?project=${encodeURIComponent(project)}${again ? '&catalog=0' : ''}`)
      .then(result => { if (latest.current !== project) return; failures.current = 0; setData(current => again && current ? { ...current, ...result } : result); })
      .catch(failure => { if (latest.current !== project) return; failures.current += 1; if (failures.current === 1) setProblems([failure.message]); });   // said once, not every 5 s
  }, [project, setProblems]);
  useEffect(() => { setData(null); failures.current = 0; load(); setForm(null); }, [load]);
  useEffect(() => {   // a check runs after a save: read the list again now and then while the page is on screen, slower after errors
    if (!visible) return undefined;
    let timer = 0, stopped = false;
    const next = () => { timer = window.setTimeout(() => { if (stopped) return; if (document.visibilityState === 'hidden') { next(); return; } load(true).finally(() => { if (!stopped) next(); }); }, pollDelay(failures.current)); };
    next();
    return () => { stopped = true; window.clearTimeout(timer); };
  }, [load, visible]);
  const post = async (path, body, done) => {
    setBusy(true);
    try { const result = await api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) }); if (latest.current === project) setData(current => ({ ...current, ...result })); if (done) setNotice?.(typeof done === 'function' ? done(result) : done); return result; }
    catch (failure) { setProblems([failure.message]); return null; }
    finally { setBusy(false); }
  };
  const toggle = (id, on) => post('/api/harness/automations/save', { settings: { ...data.settings, problem: undefined, [id]: on } });
  const openModel = inProject(sourcePath, project);
  const runNow = row => post('/api/harness/automations/run', { key: row.key || row.id, source_path: sourcePath || '' },
    `${row.name || row.label} is queued${row.model ? ` on ${row.model}` : openModel ? ` on ${openModel}` : ''}; what it finds shows under What it did.`);
  const save = async workflow => { if (await post('/api/harness/automations/workflow', { workflow }, `Saved ${workflow.name}.`)) setForm(null); };
  const remove = row => { if (window.confirm(`Delete the automation ${row.name}? Its past results stay in the list.`)) post('/api/harness/automations/remove', { id: row.id }, `Deleted ${row.name}.`); };
  const cancelJob = job => post('/api/harness/automations/cancel', { job: job.id }, result => result.done);   // audit AW-012
  const cancelMission = queue => { if (window.confirm(`Take the mission ${queue.id} out of the GPU queue? It has not started; nothing was changed.`)) post('/api/harness/automations/cancel', { queue: queue.id }, result => result.done); };
  if (!project) return <div className="ag-pane"><PageActions><Picker projects={projects} project={project} onChange={setProject} /></PageActions><p className="ag-muted">{t('Open a model from a User Library project, or choose a project.')}</p></div>;
  const names = Object.fromEntries((data?.workflows || []).map(row => [row.key, row.name]));
  return <div className="ag-pane ag-project-page">
    <PageActions><Picker projects={projects} project={project} onChange={setProject} />
      {data && !form && <button type="button" className="button" onClick={() => setForm({ ...EMPTY, model: '' })}><Plus size={14} /> {t('New automation')}</button>}</PageActions>
    {!data ? <p className="ag-muted">{t('Reading…')}</p> : <>
      {data.settings.problem && <p className="ag-warning">{data.settings.problem}</p>}
      {form && data.catalog && <section><h3>{form.isNew ? t('New automation') : t('Edit {name}', { name: form.name })}</h3>
        <WorkflowForm initial={form} catalog={data.catalog} openModel={openModel} busy={busy} onSave={save} onCancel={() => setForm(null)} /></section>}
      <section>
        <h3>{t('Automations')}</h3>
        {(data.workflows || []).some(row => row.trigger === 'schedule') && <label className="au-pause" title={t('Hold every schedule of this project; each one\'s own switch stays as it is')}>
          <input type="checkbox" checked={Boolean(data.schedules?.paused)} disabled={busy} onChange={event => post('/api/harness/automations/pause', { paused: event.target.checked })} /> {t('Pause all schedules')}</label>}
        {BUILT_IN.map(row => <div key={row.id} className="ag-automation">
          <input type="checkbox" aria-label={row.label} checked={Boolean(data.settings[row.id])} disabled={busy} onChange={event => toggle(row.id, event.target.checked)} />
          <span><b>{row.label}</b> <span className="ag-chip">{t('built in · on save')}</span><small className="ag-muted">{row.text} <InfoTip about={row.label}>{row.info}</InfoTip></small></span>
          <span className="au-actions"><button type="button" className="button" disabled={busy || !openModel} title={openModel ? t('Check {openModel} now', { openModel: openModel }) : t('Open a model of this project first')} onClick={() => runNow({ ...row, key: row.id })}><Play size={13} /> {t('Run now')}</button></span>
        </div>)}
        {(data.workflows || []).map(row => <div key={row.key || row.id} className="ag-automation">
          <input type="checkbox" aria-label={`${row.name}: ${row.enabled ? 'on' : 'off'}`} checked={Boolean(row.enabled)} disabled={busy || Boolean(row.problem)} onChange={event => post('/api/harness/automations/enable', { key: row.key, on: event.target.checked })} />
          <span><b>{row.name}</b> <span className="ag-chip">{row.source === 'plugin' ? t('plugin {plugin_name}', { plugin_name: row.plugin_name }) : t('this project')} · {row.trigger === 'schedule' ? t('every {every_minutes} min', { every_minutes: row.every_minutes }) : TRIGGER_SHORT[row.trigger]}{checksOnly(row.trigger) ? ` · ${row.on_fail === 'block' ? 'blocks' : 'warns'}` : ''}{row.model ? ` · ${row.model}` : ''}</span>
            {row.edits && <span className="ag-chip" title={t('Its commands change a draft; a change becomes a proposal you apply or reject')}>{t('proposes changes')}</span>}
            {row.description && <small className="ag-muted">{row.description}</small>}
            {row.problem ? <small className="ag-warning">{row.problem}</small> : <small className="ag-muted">{row.steps.map(step => stepText(step, data.catalog)).join(' → ')}</small>}
            {row.missing && <small className="ag-warning">{row.missing}</small>}
            {row.trigger === 'schedule' && <ScheduleLine row={data.schedules?.rows?.[row.key]} paused={data.schedules?.paused} />}</span>
          <span className="au-actions">
            <button type="button" className="button" disabled={busy || Boolean(row.problem) || (!row.model && !openModel)} title={row.model || openModel ? `Run it now on ${row.model || openModel}` : t('Open a model of this project first')} onClick={() => runNow(row)}><Play size={13} /> {t('Run now')}</button>
            {row.source === 'project' && !row.problem && <button type="button" className="button" disabled={busy || Boolean(form)} onClick={() => setForm({ ...row, isNew: false })}><Pencil size={13} /> {t('Edit')}</button>}
            {row.source === 'plugin' && <button type="button" className="button" disabled={busy || Boolean(form)} title={t('Make an editable copy in this project')} onClick={() => setForm({ ...row, id: `${row.id}-copy`, name: `${row.name} (copy)`, enabled: false, isNew: true })}>{t('Copy')}</button>}
            {row.source === 'project' && <button type="button" className="button" disabled={busy} onClick={() => remove(row)} aria-label={t('Delete {name}', { name: row.name })}><Trash2 size={13} /></button>}
          </span>
        </div>)}
        {(data.workflows || []).length === 0 && <p className="ag-muted">{t('No automations yet. Press New automation to make one.')} <InfoTip about="automations">{t('It can run checks, or Studio commands that propose a change: when a model is saved, on demand or on a schedule. Plugins can bring their own (Agentic › Plugins).')}</InfoTip></p>}
      </section>
      {data.running?.length > 0 && <section>
        <h3>{t('Running now')}</h3>
        <ul className="br-notes">{data.running.map(job => <li key={job.id} className="au-log-row"><span><b>{job.label}</b> <span className="ag-chip">{job.status === 'queued' ? 'waiting' : 'running'}</span>{' '}
          <small className="ag-muted">{job.status === 'queued' && job.waiting_for?.length ? t('waiting for {value}', { value: job.waiting_for.join(', ') }) : job.message || ''}</small>{' '}
          <button type="button" className="button au-link" disabled={busy || job.cancel_requested} onClick={() => cancelJob(job)}><Square size={11} /> {job.cancel_requested ? t('Cancelling…') : t('Cancel')}</button></span></li>)}</ul>
      </section>}
      <section>
        <h3>{t('What it did')} <small className="ag-muted">{t('newest first')}</small></h3>
        {data.log.length === 0 ? <p className="ag-muted">{t('Nothing yet. Switch an automation on and save a model of {project}, or press Run now.', { project: project })}</p>
          : <ul className="br-notes">{data.log.map(row => <LogRow key={logKey(row)} row={row} names={names} onCancelMission={cancelMission} busy={busy} />)}</ul>}
      </section>
    </>}
  </div>;
}
