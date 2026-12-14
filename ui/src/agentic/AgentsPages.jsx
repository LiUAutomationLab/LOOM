import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, CornerDownRight, FlaskConical, Plug, X } from 'lucide-react';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import { getSetting, updateSetting } from '../settings.js';
import './agents.css';
import './proposals.css';

// The Skills and Models pages of the Agents tab. Skills: the skills a design agent picks up, read from their files (a project's own, then the
// Standard ones), each with its examples and a button that builds them and checks their volume (evals, run as a background job). Models: the
// model agent runs use, the bigger ones a stuck run is handed to, and what each model scored on the agent benchmarks. Missions: the project's agent runs
// grouped by ask, as a read-only tree (variants side by side, continued runs under the run they continued); what a run did is on Proposals.

const LIVE = new Set(['queued', 'running']);
const q = value => encodeURIComponent(value || '');

function Evals({ evals }) {
  if (!evals) return null;
  const live = LIVE.has(evals.status);
  return <div className={`ag-evals ${evals.status}`}>
    <p className="ag-muted">{live ? (evals.message || 'Waiting to start') : evals.status === 'failed' ? `The evals could not run: ${evals.error}` : evals.message}{!live && evals.seconds ? ` (${evals.seconds} s)` : ''}</p>
    {evals.rows?.length > 0 && <ul>{evals.rows.map(row => <li key={row.example} className={row.pass ? 'pass' : 'fail'}>
      {row.pass ? <Check size={12} aria-label="Pass" /> : <X size={12} aria-label="Fail" />}<code>{row.example}</code>
      {!row.pass && <small>{row.error}</small>}</li>)}</ul>}
  </div>;
}

function SkillCard({ skill, onEvals }) {
  const live = LIVE.has(skill.evals?.status);
  return <article className="ag-card ag-skill">
    <h4>{skill.name} <span className={`ag-badge ${skill.scope === 'project' ? 'partial' : 'scope'}`}>{skill.scope === 'project' ? 'This project' : 'Standard'}</span></h4>
    <p>{skill.description}</p>
    <small title="The design agent picks this skill when the task has these words">When: {skill.when.slice(0, 8).join(', ')}{skill.when.length > 8 ? ', …' : ''}</small>
    <small>Checks: {skill.checks.join(', ')}</small>
    {skill.uses.length > 0 && <small>Uses: {skill.uses.join(', ')}</small>}
    <small><code>{skill.folder}</code></small>
    <div className="ag-skill-foot">
      <span className="ag-muted">{skill.examples.length} example{skill.examples.length === 1 ? '' : 's'}</span>
      <button type="button" className="button" disabled={live || !skill.examples.length} onClick={() => onEvals(skill.name)}
        title={skill.examples.length ? 'Build every example in a scratch copy of the Standard Library and compare its volume with the one it declares' : 'This skill has no examples to check'}>
        <FlaskConical size={14} /> {live ? 'Running…' : 'Run evals'}</button>
    </div>
    <Evals evals={skill.evals} />
  </article>;
}

export function Skills({ status, projects, project, setProject, setNotice, Picker }) {
  const [data, setData] = useState(null);
  const alive = useRef(true), latest = useRef({ project });
  latest.current.project = project;   // as in Versions: a slower reply for the previous project must not replace this one's list
  useEffect(() => () => { alive.current = false; }, []);
  const load = useCallback(() => api(`/api/harness/skills?project=${q(project)}`).then(result => { if (alive.current && latest.current.project === project) setData(result); })
    .catch(error => { if (alive.current && latest.current.project === project) setData({ skills: [], problems: [error.message] }); }), [project]);
  useEffect(() => { load(); }, [load]);
  const running = data?.skills?.some(skill => LIVE.has(skill.evals?.status));
  useEffect(() => {   // follow running evals until they finish
    if (!running) return undefined;
    const timer = window.setInterval(load, 1000);
    return () => window.clearInterval(timer);
  }, [running, load]);
  const runEvals = name => api('/api/harness/skills/evals', { method: 'POST', body: JSON.stringify({ project, name }) })
    .then(load).catch(error => setNotice?.(error.message));
  return <div className="ag-pane ag-agents-page">
    <div className="ag-toolbar"><Picker projects={projects} project={project} onChange={setProject} /></div>
    <section>
      <h3>Skills the design agent uses</h3>
      <p className="ag-muted">A skill is a folder with a <code>SKILL.md</code> (what it is for, when to use it, the tools it may call and the checks its result must pass)
        and worked examples. The agent on the Proposals page picks the skills whose <i>when</i> words match the task. A project's own skills
        {data?.project_folder ? <> (in <code>{data.project_folder}/&lt;name&gt;/</code>)</> : ''} come first and override a Standard skill of the same name.</p>
      {!data ? <p className="ag-muted">Loading…</p> : <div className="ag-cards">
        {data.skills.map(skill => <SkillCard key={`${skill.scope}:${skill.name}`} skill={skill} onEvals={runEvals} />)}
        {!data.skills.length && <p className="ag-muted">No skills found.</p>}
      </div>}
      {data?.problems?.length > 0 && <div className="ag-warning"><b>Skills that could not be read</b><ul>{data.problems.map(text => <li key={text}>{text}</li>)}</ul></div>}
    </section>
    <section>
      <h3>What the chat assistant can do</h3>
      <p className="ag-muted">The assistant beside the model calls these built-in skills to answer and to plan.</p>
      <div className="ag-cards">{(status?.skills || []).map(skill => <article key={skill.name} className="ag-card"><h4>{skill.label || skill.name}</h4><code>{skill.name}</code><p>{skill.description}</p>
        {skill.requires?.length > 0 && <small>Needs: {skill.requires.join(', ')}</small>}{skill.produces?.length > 0 && <small>Gives: {skill.produces.join(', ')}</small>}</article>)}
        {!status && <p className="ag-muted">The assistant is not reachable.</p>}</div>
    </section>
    <section>
      <h3>Coming</h3>
      <div className="ag-cards">
        <article className="ag-card soon"><h4>Share a skill <span className="ag-badge soon">Soon</span></h4><p>Move a skill whose evals all pass from the project to the course or the Standard skills.</p></article>
      </div>
    </section>
  </div>;
}

function ScoreTable({ benchmarks, scores, current }) {
  const benches = Object.keys(benchmarks);
  const models = [...new Set(scores.map(row => row.model))].sort((a, b) => {
    const best = name => Math.max(...scores.filter(row => row.model === name).map(row => row.passed / row.of));
    return best(b) - best(a) || a.localeCompare(b);
  });
  if (!models.length) return <p className="ag-muted">No benchmark results yet.</p>;
  return <table className="ag-scores">
    <thead><tr><th>Model</th>{benches.map(key => <th key={key} title={benchmarks[key].what}>{benchmarks[key].label}</th>)}</tr></thead>
    <tbody>{models.map(model => <tr key={model} className={model === current ? 'current' : ''}>
      <td><code>{model}</code>{model === current && <span className="ag-badge partial">Agent model</span>}</td>
      {benches.map(key => { const row = scores.find(item => item.model === model && item.bench === key);
        return <td key={key} title={row ? `${row.note} (${row.date})` : 'Not measured'}>{row ? <><b className={row.passed === row.of ? 'full' : ''}>{row.passed} of {row.of}</b>{row.declined_all && <small title="Declined every task that cannot be done"> safe</small>}</> : <span className="ag-muted">—</span>}</td>; })}
    </tr>)}</tbody>
  </table>;
}

export function Models({ status }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    let alive = true;
    api(`/api/harness/models?model=${q(getSetting('assistant.agentModel'))}`).then(result => { if (alive) setData(result); }).catch(error => { if (alive) setData({ error: error.message }); });
    return () => { alive = false; };
  }, []);
  const agent = data?.agent;
  const doc = Object.values(data?.benchmarks || {})[0]?.doc;
  return <div className="ag-pane ag-agents-page">
    <section>
      <h3>Agent runs</h3>
      {!data ? <p className="ag-muted">Asking the model server…</p> : data.error ? <p className="ag-warning">{data.error}</p> : <dl className="ag-facts">
        <dt>Model</dt><dd>{agent.ready ? <><code>{agent.model}</code> <span className="ag-muted">({agent.source})</span></> : <span className="ag-warning">{agent.note}</span>}</dd>
        <dt>Endpoint</dt><dd>{agent.endpoint || '—'}</dd>
        <dt>If a run gets stuck</dt><dd>{data.ladder.length ? <>it is handed to {data.ladder.map((name, index) => <React.Fragment key={name}>{index ? ', then ' : ''}<code>{name}</code></React.Fragment>)} <span className="ag-muted">(bigger installed models, when the Proposals switch is on)</span></> : <span className="ag-muted">no bigger installed model that can use tools: a stuck run stays stopped</span>}</dd>
        <dt>Helper</dt><dd>{agent.helper_model ? <code>{agent.helper_model}</code> : '—'} <span className="ag-muted">(answers quick questions; too small to edit models)</span></dd>
      </dl>}
    </section>
    <section>
      <h3>Chat assistant</h3>
      {status ? <dl className="ag-facts"><dt>Model</dt><dd>{status.model || 'none'} <span className="ag-muted">({status.provider || 'no provider'}, {status.origin || 'default'})</span></dd>
        <dt>Endpoint</dt><dd>{status.endpoint || '—'}</dd><dt>Mode</dt><dd>{status.mode === 'model' ? 'Model supervisor with library tools' : 'Library tools only'}</dd>
        <dt>State</dt><dd>{status.message}</dd></dl> : <p className="ag-muted">Loading…</p>}
      <button type="button" className="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'preferences:assistant' } }))}><Plug size={14} /> Change the chat or agent model</button>
    </section>
    <section>
      <h3>How models did on the agent benchmarks</h3>
      <p className="ag-muted">Measured, not estimated: each task is graded by the harness from the run's own records, never by a model. Tasks that cannot be done must be declined.
        Hover a score for what happened.{doc ? <> Details in <code>{doc}</code>.</> : ''}</p>
      {data && !data.error && <ScoreTable benchmarks={data.benchmarks} scores={data.scores} current={agent?.model} />}
    </section>
  </div>;
}

const RUN_STATUS = { queued: 'Waiting', running: 'Working', checking: 'Checking', waiting: 'Waiting for you', proposed: 'Ready to review', merged: 'Applied', rejected: 'Rejected', failed: 'Not proposed', cancelled: 'Cancelled' };
const OUTCOME = { working: 'Working', waiting: 'Waiting for you', proposed: 'Ready to review', merged: 'Applied', rejected: 'Rejected', failed: 'Not proposed', cancelled: 'Cancelled' };
const LINK = { 'handed over': 'Handed over to a bigger model', continued: 'Continued by a person' };
const when = text => { if (!text) return ''; const at = new Date(text); return Number.isNaN(at.getTime()) ? text : at.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }); };
const duration = seconds => seconds >= 90 ? `${Math.round(seconds / 60)} min` : `${Math.round(seconds || 0)} s`;
const openRun = id => runAction(`agentic:proposals:run=${id}`);

function RunNode({ node }) {
  const live = ['queued', 'running', 'checking'].includes(node.status);
  return <li>
    <div className="ag-run">
      {node.link && <span className="ag-run-link"><CornerDownRight size={12} aria-hidden="true" />{LINK[node.link]}</span>}
      <div className="ag-run-line">
        <span className={`pr-status ${node.status}`}>{RUN_STATUS[node.status] || node.status}</span>
        {node.variant > 0 && <b>Variant {node.variant}</b>}
        <code>{node.model || 'no model'}</code>
        {node.mode === 'safe' && <span className="ag-badge scope">Safe moves</span>}
        {(node.kind === 'chat' || node.kind === 'step-build') && <span className="ag-badge scope">{node.kind === 'chat' ? 'Chat' : 'Step build'}</span>}
        {node.kind === 'agent' && <span className="ag-muted">{node.usage.edit_steps} edit{node.usage.edit_steps === 1 ? '' : 's'}, {node.usage.tool_calls} calls, {duration(node.usage.seconds)} of {duration(node.budget?.seconds)}</span>}
        <button type="button" className="ag-run-open" onClick={() => openRun(node.id)} title="See what this run did, and apply, reject or continue it, on the Proposals page">Open <ArrowRight size={12} /></button>
      </div>
      {node.angle && <small className="ag-muted">{node.angle}</small>}
      {(live || node.status === 'failed' || node.status === 'cancelled') && node.message && <small className="ag-muted">{node.message}</small>}
    </div>
    {node.children.length > 0 && <ul className="ag-tree">{node.children.map(child => <RunNode key={child.id} node={child} />)}</ul>}
  </li>;
}

export function Missions({ projects, project, setProject, Picker }) {
  const [data, setData] = useState(null);
  const alive = useRef(true), latest = useRef({ project });
  latest.current.project = project;   // as in Versions: a slower reply for the previous project must not replace this one's list
  useEffect(() => () => { alive.current = false; }, []);
  const load = useCallback(() => {
    if (!project) { setData({ missions: [] }); return Promise.resolve(); }
    return api(`/api/harness/missions?project=${q(project)}`).then(result => { if (alive.current && latest.current.project === project) setData(result); })
      .catch(error => { if (alive.current && latest.current.project === project) setData({ missions: [], error: error.message }); });
  }, [project]);
  useEffect(() => { setData(null); load(); }, [load]);
  useEffect(() => {   // follow running missions
    if (!data?.live) return undefined;
    const timer = window.setInterval(load, 2000);
    return () => window.clearInterval(timer);
  }, [data?.live, load]);
  return <div className="ag-pane ag-agents-page">
    <div className="ag-toolbar"><Picker projects={projects} project={project} onChange={setProject} /></div>
    <p className="ag-muted">Every ask to an agent, and every change the Chat proposed, is a mission. Variants of one ask sit side by side; a run that was continued, by you or handed over to a bigger
      model when it got stuck, sits under the run it continued. This page only shows them: open a run to see its changes and to apply, reject or continue it.</p>
    {!project ? <p className="ag-muted">Choose a project.</p> : !data ? <p className="ag-muted">Loading…</p> : data.error ? <p className="ag-warning">{data.error}</p>
      : !data.missions.length ? <div className="ag-empty"><p className="ag-muted">No agent has worked on this project yet.</p>
        <button type="button" className="button" onClick={() => runAction('agentic:proposals')}>Ask an agent on Proposals <ArrowRight size={14} /></button></div>
      : <div className="ag-missions">{data.missions.map(mission => <article key={mission.id} className={`ag-mission ${mission.outcome}`}>
        <header>
          <h4>{mission.task}</h4>
          <div className="ag-mission-facts">
            <span className={`pr-status ${mission.outcome === 'working' ? 'running' : mission.outcome}`}>{OUTCOME[mission.outcome] || mission.outcome}</span>
            <span>{mission.kind === 'variants' ? `${mission.tree.length} variants` : mission.runs === 1 ? 'One run' : `${mission.runs} runs`}</span>
            <span>{mission.models.map(name => <code key={name}>{name}</code>)}</span>
            <span className="ag-muted">{mission.budget_seconds ? `${mission.used.edit_steps} edits, ${mission.used.tool_calls} calls, ${duration(mission.used.seconds)} of ${duration(mission.budget_seconds)}` : 'From the Chat'}</span>
            <span className="ag-muted">{when(mission.created)}</span>
          </div>
          <small className="ag-muted"><code>{mission.source_path}</code></small>
        </header>
        <ul className="ag-tree root">{mission.tree.map(node => <RunNode key={node.id} node={node} />)}</ul>
      </article>)}</div>}
  </div>;
}

// Agents: every assistant MT Studio runs, defined in one place (harness/agents.py): its job, the model it uses now and why, what it may do,
// its limits, and how that model did on the agent benchmarks. The model is chosen here; the same settings are under Preferences > Assistant.
const ACCESS_TEXT = { read: 'reads the model and the project', propose: 'proposes changes you apply', act: 'changes files', reach: 'reaches the web or MCP servers' };

export function AgentsList({ projects, project, setProject, Picker }) {
  const [data, setData] = useState(null), [models, setModels] = useState([]), [problem, setProblem] = useState('');
  const load = useCallback(() => {
    const query = ['assistant.agentModel', 'assistant.readerModel', 'assistant.helperModel'].map(key => `${key}=${encodeURIComponent(getSetting(key) || '')}`).join('&');
    api(`/api/harness/agents?${query}`).then(result => { setData(result); setProblem(''); }).catch(failure => setProblem(failure.message));
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {   // the models installed where the agents run, for the pickers
    const endpoint = data?.agents?.find(row => row.id === 'design')?.endpoint;
    if (!endpoint) return;
    api(`/api/chat/model/models?base_url=${encodeURIComponent(endpoint)}`).then(result => setModels((result.models || []).map(row => row.name))).catch(() => setModels([]));
  }, [data?.agents?.find(row => row.id === 'design')?.endpoint]);   // eslint-disable-line react-hooks/exhaustive-deps
  const choose = (setting, value) => { updateSetting(setting, value); load(); };
  return <div className="ag-pane ag-agents-list">
    <p className="ag-muted">Each assistant has one job and one model. A model with no score on the agent benchmarks is flagged: an agent edits a model over many steps, and only a measured model is known to do it safely.</p>
    {problem && <p className="ag-warning">{problem}</p>}
    {!data ? <p className="ag-muted">Asking the model server…</p> : <div className="ag-cards">{data.agents.map(agent => <article key={agent.id} className={`ag-card ag-agent${agent.warning ? ' warn' : ''}`}>
      <h4>{agent.label}</h4>
      <p>{agent.job}</p>
      <dl className="ag-facts">
        <dt>Model</dt><dd>{agent.setting === 'chat'
          ? <><code>{agent.model || 'none'}</code> <button type="button" className="pr-link" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'preferences:assistant' } }))}>Change</button></>
          : <select aria-label={`Model for the ${agent.label}`} value={agent.chosen || ''} onChange={event => choose(agent.setting, event.target.value)}>
            <option value="">Automatic{!agent.chosen && agent.model ? ` (${agent.model})` : ''}</option>
            {[...new Set([...(agent.chosen ? [agent.chosen] : []), ...models])].map(name => <option key={name} value={name}>{name}</option>)}
          </select>}</dd>
        <dt>Why this one</dt><dd>{agent.source || '—'}</dd>
        <dt>May</dt><dd>{agent.access.map(level => ACCESS_TEXT[level] || level).join('; ')}</dd>
        <dt>Skills</dt><dd>{agent.skills}</dd>
        <dt>Limits</dt><dd>{agent.limits}</dd>
        {agent.benchmarked && <><dt>Benchmarks</dt><dd>{agent.scores.length ? agent.scores.map(row => `${row.passed} of ${row.of}`).join(', ') : 'not measured'}</dd></>}
      </dl>
      {agent.warning && <p className="ag-warning">{agent.warning}</p>}
    </article>)}</div>}
    {Picker && <header className="ag-bar"><Picker projects={projects} project={project} onChange={setProject} /></header>}
    {project && <ProjectAgents project={project} models={models} />}
    {project && <Usage project={project} />}
  </div>;
}

// Agents written for one project (harness/agents/<name>.md): a design agent with its own model, limits and instructions, offered on Proposals.
const EMPTY_AGENT = { name: '', label: '', model: '', skills: '', steps: '', seconds: '', safe: false, instructions: '' };

function ProjectAgents({ project, models }) {
  const [data, setData] = useState(null), [form, setForm] = useState(null), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (project) api(`/api/harness/project-agents?project=${encodeURIComponent(project)}`).then(setData).catch(failure => setProblem(failure.message)); }, [project]);
  useEffect(() => { setData(null); setForm(null); load(); }, [load]);
  const post = async (path, body) => {
    setBusy(true); setProblem('');
    try { setData(await api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) })); setForm(null); }
    catch (failure) { setProblem(failure.message); }
    finally { setBusy(false); }
  };
  const set = (key, value) => setForm(current => ({ ...current, [key]: value }));
  return <section>
    <h3>Agents written for {project}</h3>
    <p className="ag-muted">A design agent with its own model, limits and instructions, kept as a file in the project (<code>harness/agents/&lt;name&gt;.md</code>). Proposals offers it beside the default one.</p>
    {problem && <p className="ag-warning">{problem}</p>}
    {data?.problems?.length > 0 && <p className="ag-warning">{data.problems.join(' ')}</p>}
    {data && <div className="ag-cards">{data.agents.map(agent => <article key={agent.name} className="ag-card">
      <h4>{agent.label} <code>{agent.name}</code></h4>
      <dl className="ag-facts"><dt>Model</dt><dd>{agent.model || 'the design agent’s'}</dd><dt>Limits</dt><dd>{agent.steps || 'default'} steps, {agent.seconds ? `${Math.round(agent.seconds / 60)} min` : 'default time'}{agent.safe ? ', safe moves only' : ''}</dd>
        {agent.skills.length > 0 && <><dt>Skills</dt><dd>{agent.skills.join(', ')}</dd></>}</dl>
      {agent.instructions && <p>{agent.instructions}</p>}
      <div className="pr-row"><button type="button" className="button" disabled={busy} onClick={() => setForm({ ...EMPTY_AGENT, ...agent, skills: agent.skills.join(', '), steps: agent.steps || '', seconds: agent.seconds || '', editing: true })}>Edit</button>
        <button type="button" className="button" disabled={busy} onClick={() => post('/api/harness/project-agents/remove', { name: agent.name })}>Delete</button></div>
    </article>)}</div>}
    {!form ? <button type="button" className="button" onClick={() => setForm({ ...EMPTY_AGENT })}>Write an agent</button>
      : <form className="ag-agent-form" onSubmit={event => { event.preventDefault(); const { name, editing, ...agent } = form; post('/api/harness/project-agents/save', { name, agent }); }}>
        <label>Name <input value={form.name} disabled={form.editing} onChange={event => set('name', event.target.value.toLowerCase())} placeholder="light-weighting" required /></label>
        <label>Label <input value={form.label} onChange={event => set('label', event.target.value)} placeholder="Light-weighting" /></label>
        <label>Model <select value={form.model} onChange={event => set('model', event.target.value)}><option value="">The design agent’s</option>{models.map(name => <option key={name} value={name}>{name}</option>)}</select></label>
        <label>Skills <input value={form.skills} onChange={event => set('skills', event.target.value)} placeholder="machined-part, design-intent" /></label>
        <label>Edit steps <input type="number" min="1" max="60" value={form.steps} onChange={event => set('steps', event.target.value)} placeholder="12" /></label>
        <label>Seconds <input type="number" min="10" max="3600" value={form.seconds} onChange={event => set('seconds', event.target.value)} placeholder="600" /></label>
        <label className="pr-check"><input type="checkbox" checked={form.safe} onChange={event => set('safe', event.target.checked)} /> Safe moves only</label>
        <label className="ag-agent-wide">Instructions <textarea rows={3} value={form.instructions} maxLength={1200} onChange={event => set('instructions', event.target.value)} placeholder="Take mass out without touching the mounting holes. Prefer pockets to thinner walls." /></label>
        <div className="pr-row"><button type="submit" className="button primary" disabled={busy || !form.name}>Save agent</button><button type="button" className="button" onClick={() => setForm(null)}>Cancel</button></div>
      </form>}
  </section>;
}

// What the project's runs have cost so far, by kind of run and by model (harness/agents.py usage).
function Usage({ project }) {
  const [data, setData] = useState(null);
  useEffect(() => { setData(null); if (project) api(`/api/harness/usage?project=${encodeURIComponent(project)}`).then(setData).catch(() => setData(null)); }, [project]);
  if (!data || !data.all.runs) return null;
  const KIND = { agent: 'Agent runs', chat: 'Chat changes', 'step-build': 'Step builds' };
  const row = (label, value) => <tr key={label}><td>{label}</td><td>{value.runs}</td><td>{value.merged}</td><td>{value.rejected}</td><td>{value.failed}</td><td>{value.edit_steps}</td><td>{value.tool_calls}</td><td>{value.minutes}</td></tr>;
  return <section>
    <h3>What the runs in {project} have cost</h3>
    <table className="pr-table"><thead><tr><th></th><th>Runs</th><th>Applied</th><th>Rejected</th><th>Failed</th><th>Edit steps</th><th>Tool calls</th><th>Minutes</th></tr></thead>
      <tbody>{row('All', data.all)}{Object.entries(data.by_kind).map(([kind, value]) => row(KIND[kind] || kind, value))}{Object.entries(data.by_model).map(([model, value]) => row(model, value))}</tbody></table>
  </section>;
}
