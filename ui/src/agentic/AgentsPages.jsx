import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Check, ChevronDown, FlaskConical, Plug, Plus, RefreshCw, Wrench, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { PageActions } from './PageHead.jsx';
import { api } from '../model.js';
import { getSetting, updateSetting } from '../settings.js';
import BuildsShow from './BuildsShow.jsx';
import { shortText, skillIcon } from './skillCards.js';
import MakerForm, { DraftFiles, Drafts, named } from './MakerForm.jsx';
import useCommand from './useCommand.js';
import { fromMissingTool } from './makerModel.js';
import { agentName, openCodeLabel, pickModel, pickedModel } from '../chat/openCodeChoice.js';
import { USES, modelRows } from './modelTable.js';
import './agents.css';
import './proposals.css';

// The Skills and Models pages of the Agents tab. Skills: the skills a design agent picks up, read from their files (a project's own, then the
// Standard ones), each with its examples and a button that builds them and checks their volume (evals, run as a background job). Models: one
// table of every model, where it runs, what it is used for and what it scored (modelTable.js).
// The runs themselves, as a list or a tree, are on Proposals (ProposalsTab.jsx, RunTree.jsx).

const LIVE = new Set(['queued', 'running']);
const q = value => encodeURIComponent(value || '');

// Which group a skill card is in (audit AW-007): the project's own, the Standard ones a task picks, and the ones only other skills use.
export const skillGroup = skill => skill.scope === 'project' ? 'project' : skill.invocable === false ? 'reference' : 'standard';
const GROUPS = [['project', 'This project'], ['standard', 'Standard'], ['reference', 'Used by other skills']];
export const matchesSkill = (skill, text) => {
  const words = String(text || '').toLowerCase().split(/\s+/).filter(Boolean);
  const hay = [skill.name, skill.description, ...(skill.when || [])].join(' ').toLowerCase();
  return words.every(word => hay.includes(word));
};
const share = cell => cell?.of ? `${cell.passed} of ${cell.of}` : '—';

// What tools/skill_evals.py measured: the tasks in evals/evals.json run with and without the skill, per model (audit AW-006).
function Judged({ skill }) {
  if (!skill.tasks && !skill.judged?.length) return null;
  return <div className="ag-judged">
    <small className="ag-muted" title="tools/skill_evals.py runs each task on a model with the skill and without it, and the harness grades both: the skill helps when with beats without">
      {skill.judged?.length ? `Judged on ${skill.tasks} task${skill.tasks === 1 ? '' : 's'} with and without the skill` : 'Not judged yet'}</small>
    {skill.judged?.length > 0 && <table className="ag-scores ag-judged-table"><thead><tr><th>Model</th><th>With the skill</th><th>Without</th><th>Run</th></tr></thead>
      <tbody>{skill.judged.map(row => <tr key={row.model}><td><code>{row.model}</code></td>
        <td><b className={row.with.of && row.with.passed > row.without.passed ? 'full' : ''}>{share(row.with)}</b></td><td>{share(row.without)}</td><td><small>{row.date}</small></td></tr>)}</tbody></table>}
  </div>;
}

function Evals({ evals }) {
  if (!evals) return null;
  const live = LIVE.has(evals.status);
  return <div className={`ag-evals ${evals.status}`}>
    <p className="ag-muted">{live ? (evals.message || 'Waiting to start') : evals.status === 'failed' ? `The evals could not run: ${evals.error}` : evals.message}{!live && evals.seconds ? ` (${evals.seconds} s)` : ''}
      {evals.saved && evals.finished ? ` · last run ${new Date(evals.finished * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}` : ''}</p>
    {evals.rows?.length > 0 && <ul>{evals.rows.map(row => <li key={row.example} className={row.pass ? 'pass' : 'fail'}>
      {row.pass ? <Check size={12} aria-label="Pass" /> : <X size={12} aria-label="Fail" />}<code>{row.example}</code>
      {!row.pass && <small>{row.error}</small>}</li>)}</ul>}
  </div>;
}

// A short card: the name and what it is for; a click on it shows the rest over the full width, so a long list can be read at a glance.
// Its header is a band in the colour of its group on the page (the user's pick B, 2026-12-13), and the whole band is the button.
function ShortCard({ className = '', title, badges, text, all, children, footer, group = '', Icon = null }) {
  const [own, setOwn] = useState(null);   // null: as the page says (Expand all / Collapse all)
  useEffect(() => { setOwn(null); }, [all]);
  const open = own ?? all.open;
  return <article className={`ag-card ag-short ${open ? 'open' : ''} ${className}`} data-group={group || undefined}>
    <h4><button type="button" className="ag-short-head" aria-expanded={open} onClick={() => setOwn(!open)} title={open ? 'Show less' : 'Show the whole card'}>
      {Icon && <Icon size={16} className="ag-short-icon" aria-hidden="true" />}<span>{title}</span>{badges}
      <ChevronDown size={14} className="ag-short-fold" aria-hidden="true" /></button></h4>
    <div className="ag-short-body"><p className={open ? '' : 'ag-short-text'}>{open ? text : shortText(text)}</p>
      {open && children}
      {footer}</div>
  </article>;
}

function SkillCard({ skill, onEvals, all }) {
  const live = LIVE.has(skill.evals?.status);
  return <ShortCard className="ag-skill" group={skillGroup(skill)} Icon={skillIcon(skill)} title={skill.name} text={skill.description} all={all} footer={live && <Evals evals={skill.evals} />}
    badges={skill.placeholder && <span className="ag-badge soon" title="Written to be revised: its own text says it is a placeholder">Placeholder</span>}>
    <small title="The design agent picks this skill when the task has these words">When: {skill.when.slice(0, 8).join(', ')}{skill.when.length > 8 ? ', …' : ''}</small>
    <small>Checks: {skill.checks.join(', ')}</small>
    {skill.tools?.length > 0 && <small title="The tools the skill expects the agent to use">Tools: {skill.tools.join(', ')}</small>}
    {skill.uses.length > 0 && <small>Uses: {skill.uses.join(', ')}</small>}
    {skill.references?.length > 0 && <small title="Read one at a time when needed (skill_read with reference=)">References: {skill.references.join(', ')}</small>}
    <small><code>{skill.folder}</code></small>
    <Judged skill={skill} />
    <div className="ag-skill-foot">
      <span className="ag-muted">{skill.examples.length} example{skill.examples.length === 1 ? '' : 's'} to build</span>
      <button type="button" className="button" disabled={live || !skill.examples.length} onClick={() => onEvals(skill.name)}
        title={skill.examples.length ? 'Build every example in a scratch copy of the Standard Library and compare its volume with the one it declares'
          : skill.tasks ? 'No worked examples to build. Its tasks are judged with tools/skill_evals.py, a model run (above)' : 'This skill has no examples to check'}>
        <FlaskConical size={14} /> {live ? 'Running…' : 'Run evals'}</button>
    </div>
    {!live && <Evals evals={skill.evals} />}
  </ShortCard>;
}

// Make a skill from runs: the person picks 2 to 5 applied proposals; the server drafts a skill folder from what they had in common
// (harness/skill_from_runs.py, no model). The draft is only text here until Save writes it to the project's skills: nothing is used before.
const MIN_RUNS = 2, MAX_RUNS = 5;

function SkillFromRuns({ project, onSaved, setNotice }) {
  const [open, setOpen] = useState(false);
  const [runs, setRuns] = useState(null);
  const [picked, setPicked] = useState([]);
  const [draft, setDraft] = useState(null);
  const [name, setName] = useState('');
  const [files, setFiles] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => { setOpen(false); setRuns(null); setPicked([]); setDraft(null); setError(''); }, [project]);
  const start = () => {
    setOpen(true); setError(''); setRuns(null);
    api(`/api/harness/skills/from-runs?project=${q(project)}`).then(result => setRuns(result.runs || [])).catch(failure => { setRuns([]); setError(failure.message); });
  };
  const toggle = id => setPicked(list => list.includes(id) ? list.filter(item => item !== id) : list.length >= MAX_RUNS ? list : [...list, id]);
  const makeDraft = () => {
    setBusy(true); setError('');
    api('/api/harness/skills/from-runs/draft', { method: 'POST', body: JSON.stringify({ project, runs: picked }) })
      .then(result => { setDraft(result); setName(result.name); setFiles(result.files); })
      .catch(failure => setError(failure.message)).finally(() => setBusy(false));
  };
  const save = () => {
    setBusy(true); setError('');
    api('/api/harness/skills/from-runs/save', { method: 'POST', body: JSON.stringify({ project, name, files: named(files, name) }) })
      .then(result => { setNotice?.(`Saved the skill ${result.name} in ${result.folder}`); setDraft(null); setOpen(false); setPicked([]); onSaved?.(); })
      .catch(failure => setError(failure.message)).finally(() => setBusy(false));
  };
  if (!project) return null;
  if (!open) return <button type="button" className="button" onClick={start}
    title="Pick 2 to 5 applied proposals of this project and draft a skill from the steps they had in common">Make a skill from runs</button>;
  return <div className="ag-from-runs ag-card">
    <h4>Make a skill from runs</h4>
    {!draft ? <>
      <p className="ag-muted">Pick the runs to learn from, {MIN_RUNS} to {MAX_RUNS}. <InfoTip about="the draft">The draft takes its <i>when</i> words from their tasks, its Method from the steps they all took, and keeps each run as a worked example and an eval. Nothing is saved until you press Save.</InfoTip></p>
      {runs === null ? <p className="ag-muted">Loading…</p> : !runs.length ? <p className="ag-muted">This project has no applied runs yet.</p> :
        <ul className="ag-from-runs-list">{runs.map(run => <li key={run.id}><label>
          <input type="checkbox" checked={picked.includes(run.id)} disabled={!picked.includes(run.id) && picked.length >= MAX_RUNS} onChange={() => toggle(run.id)} />
          <span>{run.task}</span> <small className="ag-muted">{run.date} · {run.kind} · {run.steps} step{run.steps === 1 ? '' : 's'}</small></label></li>)}</ul>}
      <div className="pr-row">
        <button type="button" className="button" disabled={busy || picked.length < MIN_RUNS || picked.length > MAX_RUNS} onClick={makeDraft}>{busy ? 'Drafting…' : `Draft from ${picked.length} run${picked.length === 1 ? '' : 's'}`}</button>
        <button type="button" className="button" onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </> : <>
      <p className="ag-muted">Draft: no agent uses it until you save. <InfoTip about="the draft">A draft from {draft.runs.length} runs, for <code>{draft.folder.replace(/[^/]+$/, name)}</code>. After saving, its Run evals button builds the examples.</InfoTip></p>
      <DraftFiles name={name} setName={setName} files={files} setFiles={setFiles} main="SKILL.md" />
      <div className="pr-row">
        <button type="button" className="button primary" disabled={busy || !name} onClick={save}>{busy ? 'Saving…' : 'Save skill'}</button>
        <button type="button" className="button" disabled={busy} onClick={() => setDraft(null)}>Back to the runs</button>
        <button type="button" className="button" disabled={busy} onClick={() => { setDraft(null); setOpen(false); setPicked([]); }}>Discard</button>
      </div>
    </>}
    {error && <p className="ag-warning">{error}</p>}
  </div>;
}

// Missing tools a person saved from the Chat or the helper (feedback kind 'tool', skill report-a-bug): each can start a skill.
function MissingTools({ rows, onDescribe }) {
  if (!rows.length) return null;
  return <div className="ag-missing"><h4 className="ag-group">Missing tools noted <small className="ag-muted">{rows.length}</small> <InfoTip about="missing tools">Jobs no tool did. A skill helps when the tools there are can do it in the right order; otherwise the note waits for a new tool.</InfoTip></h4>
    <ul>{rows.map(row => <li key={row.id}><Wrench size={13} aria-hidden="true" /><span>{row.title} <small className="ag-muted">{String(row.created).slice(0, 10)}</small></span>
      {onDescribe && <button type="button" className="button" onClick={() => onDescribe(row.id)}>Make a skill for it</button>}</li>)}</ul>
    {!onDescribe && <p className="ag-muted">Choose a project above to make a skill for one.</p>}</div>;
}

export function Skills({ status, projects, project, setProject, setNotice, Picker, command }) {
  const [data, setData] = useState(null);
  const alive = useRef(true), latest = useRef({ project });
  latest.current.project = project;   // as in Versions: a slower reply for the previous project must not replace this one's list
  useEffect(() => () => { alive.current = false; }, []);
  const load = useCallback(() => api(`/api/harness/skills?project=${q(project)}`).then(result => { if (alive.current && latest.current.project === project) setData(result); })
    .catch(error => { if (alive.current && latest.current.project === project) setData({ skills: [], problems: [error.message] }); }), [project]);
  useEffect(() => { setData(null); load(); }, [load]);   // another project's cards are not shown while this one's load (audit AW-033)
  const running = (data?.skills || []).filter(skill => LIVE.has(skill.evals?.status)).map(skill => skill.name).join(',');
  useEffect(() => {   // follow running evals until they finish: only those skills are read again, not every SKILL.md (audit AW-033)
    if (!running) return undefined;
    const timer = window.setInterval(() => running.split(',').forEach(name => api(`/api/harness/skills/evals?project=${q(project)}&name=${q(name)}`)
      .then(result => { if (alive.current && latest.current.project === project) setData(current => current && { ...current, skills: current.skills.map(skill => skill.name === name ? { ...skill, evals: result.evals } : skill) }); })
      .catch(() => {})), 1000);
    return () => window.clearInterval(timer);
  }, [running, project]);
  const [filter, setFilter] = useState(''), [all, setAll] = useState({ open: false });
  const shown = (data?.skills || []).filter(skill => matchesSkill(skill, filter));
  const [noted, setNoted] = useState([]);
  const [making, setMaking] = useState(null), [draftsAt, setDraftsAt] = useState(0);   // making: the New skill form, { at, report?, draftId? }
  const draftsChanged = useCallback(id => { setDraftsAt(value => value + 1); if (id) setMaking(current => current && { ...current, shown: id }); }, []);
  useEffect(() => { setMaking(current => current?.draftId ? current : null); }, [project]);   // a description belongs to the project it was begun for; a draft knows its own
  const newSkill = () => project ? setMaking({ at: Date.now() }) : setNotice?.('Choose a project first, at the top of the page: the skill is saved in it.');
  useCommand(command, true, name => { if (name === 'new') newSkill(); else if (name.startsWith('draft=')) setMaking({ at: Date.now(), draftId: name.slice(6) }); });
  const loadNoted = useCallback(() => api('/api/feedback?kind=tool&status=open').then(result => { if (alive.current) setNoted(result.reports || []); }).catch(() => {}), []);
  useEffect(() => { loadNoted(); window.addEventListener('mt-feedback-changed', loadNoted); return () => window.removeEventListener('mt-feedback-changed', loadNoted); }, [loadNoted]);
  const describe = id => api(`/api/feedback/read?id=${q(id)}`).then(report => setMaking({ report, at: Date.now() })).catch(error => setNotice?.(error.message));
  const runEvals = name => api('/api/harness/skills/evals', { method: 'POST', body: JSON.stringify({ project, name }) })
    .then(load).catch(error => setNotice?.(error.message));
  return <div className="ag-pane ag-agents-page">
    <PageActions><Picker projects={projects} project={project} onChange={setProject} />
      <button type="button" className="button primary" onClick={newSkill} title="Say what a skill should do and have a model write the draft"><Plus size={14} aria-hidden="true" /> New skill</button></PageActions>
    <section>
      {making && <MakerForm key={making.at} kind="skill" project={project} draftId={making.draftId} missingTool={making.report} words={making.report ? fromMissingTool(making.report) : ''}
        onClose={() => setMaking(null)} onDrafts={draftsChanged} onSaved={() => { load(); loadNoted(); draftsChanged(); }} />}
      <Drafts kind="skill" project={project} version={draftsAt} open={making?.shown || making?.draftId} onOpen={draftId => setMaking({ at: Date.now(), draftId })} />
      <h3>Skills the design agent uses <InfoTip about="skills">A skill is a folder with a <code>SKILL.md</code> (what it is for, when to use it, the tools it may call and the checks its result must pass) and worked examples. The agent on the Proposals page picks the skills whose <i>when</i> words match the task. A project's own skills {data?.project_folder ? <> (in <code>{data.project_folder}/&lt;name&gt;/</code>)</> : ''} come first and override a Standard skill of the same name.</InfoTip></h3>
      {data?.skills?.length > 0 && <div className="ag-toolbar"><input type="search" className="ag-filter" aria-label="Find a skill" placeholder="Find a skill: name, purpose or when words" value={filter} onChange={event => setFilter(event.target.value)} />
        <span className="ag-muted">{shown.length} of {data.skills.length}{data.skills.some(skill => skill.placeholder) ? ` · ${data.skills.filter(skill => skill.placeholder).length} placeholders` : ''}</span>
        <button type="button" className="pr-link" onClick={() => setAll(now => ({ open: !now.open }))}>{all.open ? 'Collapse all' : 'Expand all'}</button></div>}
      {!data ? <p className="ag-muted">Loading…</p> : !data.skills.length ? <p className="ag-muted">No skills found.</p>
        : GROUPS.map(([group, label]) => { const rows = shown.filter(skill => skillGroup(skill) === group); return rows.length > 0 && <React.Fragment key={group}>
          <h4 className="ag-group" data-group={group}>{label} <small className="ag-muted">{rows.length}</small></h4>
          <div className="ag-cards">{rows.map(skill => <SkillCard key={`${skill.scope}:${skill.name}`} skill={skill} onEvals={runEvals} all={all} />)}</div></React.Fragment>; })}
      {data?.skills?.length > 0 && !shown.length && <p className="ag-muted">No skill matches “{filter}”.</p>}
      <MissingTools rows={noted} onDescribe={project ? describe : null} />
      {project && <div className="ag-new-skill"><SkillFromRuns project={project} onSaved={load} setNotice={setNotice} /></div>}
      {data?.problems?.length > 0 && <div className="ag-warning"><b>Skills that could not be read</b><ul>{data.problems.map(text => <li key={text}>{text}</li>)}</ul></div>}
    </section>
    <BuildsShow setNotice={setNotice} />
    <section>
      <h3>What the chat assistant can do</h3>
      <p className="ag-muted">Chat tools: none changes a file. <InfoTip about="the chat tools">The Chat beside the model calls these tools to answer, measure and plan. A change the Chat writes is a proposal you apply.</InfoTip></p>
      <div className="ag-cards">{(status?.skills || []).map(skill => <ShortCard key={skill.name} group="chat" title={skill.label || skill.name} text={skill.description} all={all}><code>{skill.name}</code>
        {skill.requires?.length > 0 && <small>Needs: {skill.requires.join(', ')}</small>}{skill.produces?.length > 0 && <small>Gives: {skill.produces.join(', ')}</small>}</ShortCard>)}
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

// Models: one table (modelTable.js). What a model is used for is chosen here too; the same settings are under Preferences > Assistant.
const openPreferences = () => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'preferences:assistant' } }));

export function Models({ status: given, setNotice }) {
  const [data, setData] = useState(null), [agents, setAgents] = useState(null), [installed, setInstalled] = useState(null), [status, setStatus] = useState(given);
  const [problem, setProblem] = useState(''), [busy, setBusy] = useState('');
  const endpoint = agents?.find(row => row.id === 'design')?.endpoint || data?.agent?.endpoint || '';
  const load = useCallback(async () => {
    const query = ['assistant.agentModel', 'assistant.readerModel', 'assistant.helperModel'].map(key => `${key}=${q(getSetting(key))}`).join('&');
    try {
      const [scores, roles, chat] = await Promise.all([api(`/api/harness/models?model=${q(getSetting('assistant.agentModel'))}`), api(`/api/harness/agents?${query}`), api('/api/chat/status')]);
      setData(scores); setAgents(roles.agents); setStatus(chat); setProblem('');
    } catch (failure) { setProblem(failure.message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!agents) return;
    api(`/api/chat/model/models?base_url=${q(endpoint || 'http://127.0.0.1:11434')}`).then(result => setInstalled(result.models || [])).catch(() => setInstalled([]));
  }, [endpoint, Boolean(agents)]);   // eslint-disable-line react-hooks/exhaustive-deps
  const use = async (row, job) => {
    setBusy(row.name); setProblem('');
    try {
      if (job === 'chat') {
        await api('/api/chat/model', { method: 'POST', body: JSON.stringify({ provider: 'ollama', model: row.name, base_url: endpoint || 'http://127.0.0.1:11434', include_source: status?.include_source !== false }) });
        pickModel('');
        window.dispatchEvent(new Event('mt-chat-model-changed'));
      } else updateSetting(job, row.name);
      await load();
      setNotice?.(`${row.name} is now used for: ${USES.find(([key]) => key === job)[1]}.`);
    } catch (failure) { setProblem(failure.message); } finally { setBusy(''); }
  };
  const automatic = used => { const job = USES.find(([, label]) => label === used.job); updateSetting(job[0], ''); load(); };
  const chosen = pickedModel();
  const rows = agents ? modelRows({ agents, installed, endpoint, data, status, picked: chosen ? { name: chosen, label: `${agentName(chosen)}: ${openCodeLabel(chosen)}`, online: !/ollama|lmstudio|local/i.test(chosen) } : null }) : [];
  const doc = Object.values(data?.benchmarks || {})[0]?.doc;
  return <div className="ag-pane ag-agents-page">
    <PageActions><button type="button" className="button" onClick={load}><RefreshCw size={14} /> Refresh</button>
      <button type="button" className="button" onClick={openPreferences}><Plug size={14} /> Model settings</button></PageActions>
    {problem && <p className="ag-warning" role="alert">{problem}</p>}
    {!agents && !problem && <p className="ag-muted">Asking the model server…</p>}
    {data?.agent && !data.agent.ready && <p className="ag-warning">{data.agent.note}</p>}
    {agents && <table className="ag-scores ag-models">
      <thead><tr><th>Model</th><th>Where it runs</th><th>Used for</th><th>Score <InfoTip about="the scores">Measured, not estimated: each task is graded by the harness from the run's own records, never by a model. A score older than {data?.old_days || 30} days is marked old.{doc ? <> Details in <code>{doc}</code>.</> : ''}</InfoTip></th><th>State</th><th>Action</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.name} className={row.used.length ? 'current' : ''}>
        <td><code>{row.label}</code>{row.size ? <small> {row.size} GB</small> : ''}{row.sees && <small> · sees pictures</small>}</td>
        <td>{row.place}</td>
        <td>{row.used.length ? <ul>{row.used.map(used => <li key={used.job} title={used.why}>{used.job}{used.auto && <small> automatic</small>}{used.off && <small> {used.off}</small>}
          {!used.auto && USES.some(([key, label]) => label === used.job && key !== 'chat') && <button type="button" className="pr-link" title="Let the Studio choose the model for this again" onClick={() => automatic(used)}>Automatic</button>}</li>)}</ul> : <span className="ag-muted">Nothing</span>}</td>
        <td>{row.score ? <details><summary><b className={row.score.passed === row.score.of ? 'full' : ''}>{row.score.passed} of {row.score.of}</b> <small>{row.score.kind}{row.score.old ? ', old' : ''}</small></summary>
          <ul>{row.score.lines.map(line => <li key={line.key} title={line.note}>{line.text}</li>)}</ul></details> : <span className="ag-muted">Not measured</span>}</td>
        <td><span className={row.stateKind === 'bad' ? 'ag-warning' : ''}>{row.state}</span></td>
        <td>{row.can ? <select aria-label={`Use ${row.name} for`} value="" disabled={Boolean(busy)} onChange={event => event.target.value && use(row, event.target.value)}>
          <option value="">{busy === row.name ? 'Changing…' : 'Use for…'}</option>{USES.filter(([, label]) => !row.used.some(used => used.job === label && !used.auto)).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
          : row.used.some(used => used.job === 'Chat') ? <button type="button" className="pr-link" onClick={openPreferences}>Change</button> : ''}</td>
      </tr>)}</tbody></table>}
  </div>;
}

// Agents: every assistant LOOM runs, defined in one place (harness/agents.py): its job, the model it uses now and why, what it may do,
// its limits, and how that model did on the agent benchmarks. The model is chosen here; the same settings are under Preferences > Assistant.
const ACCESS_TEXT = { read: 'reads the model and the project', propose: 'proposes changes you apply', act: 'changes files', reach: 'reaches the web or MCP servers' };

export function AgentsList({ projects, project, setProject, Picker }) {
  const [data, setData] = useState(null), [models, setModels] = useState([]), [problem, setProblem] = useState('');
  const load = useCallback(() => {
    const query = ['assistant.agentModel', 'assistant.readerModel', 'assistant.helperModel'].map(key => `${key}=${encodeURIComponent(getSetting(key) || '')}`).join('&');
    setProblem('');
    api(`/api/harness/agents?${query}`).then(result => { setData(result); setProblem(''); }).catch(failure => setProblem(failure.message || 'The agents could not be read.'));
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {   // the models installed where the agents run, for the pickers
    const endpoint = data?.agents?.find(row => row.id === 'design')?.endpoint;
    if (!endpoint) return;
    api(`/api/chat/model/models?base_url=${encodeURIComponent(endpoint)}`).then(result => setModels((result.models || []).map(row => row.name))).catch(() => setModels([]));
  }, [data?.agents?.find(row => row.id === 'design')?.endpoint]);   // eslint-disable-line react-hooks/exhaustive-deps
  const choose = (setting, value) => { updateSetting(setting, value); load(); }, chatWith = pickedModel();   // OpenCode or the Claude Agent answers instead of the Studio assistant
  return <div className="ag-pane ag-agents-list">
    {problem && <p className="ag-warning">{problem} <button type="button" className="button" onClick={load}>Retry</button></p>}
    {!data ? (!problem && <p className="ag-muted">Asking the model server…</p>) : <div className="ag-cards">{data.agents.map(agent => <article key={agent.id} className={`ag-card ag-agent${agent.warning && !(agent.setting === 'chat' && chatWith) ? ' warn' : ''}`}>
      <h4>{agent.label}</h4>
      <p>{agent.job}</p>
      <dl className="ag-facts">
        <dt>Model</dt><dd>{agent.setting === 'caller' ? <><code>{agent.model || 'none'}</code> <span className="ag-muted">the model of the agent that asks</span></> : agent.setting === 'chat'
          ? <><code>{chatWith || agent.model || 'none'}</code> <button type="button" className="pr-link" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'preferences:assistant' } }))}>Change</button></>
          : <select aria-label={`Model for the ${agent.label}`} value={agent.chosen || ''} onChange={event => choose(agent.setting, event.target.value)}>
            <option value="">Automatic{!agent.chosen && agent.model ? ` (${agent.model})` : ''}</option>
            {[...new Set([...(agent.chosen ? [agent.chosen] : []), ...models])].map(name => <option key={name} value={name}>{name}</option>)}
          </select>}</dd>
        <dt>Why this one</dt><dd>{agent.setting === 'chat' && chatWith ? `picked in the Chat's model menu: ${agentName(chatWith)} answers` : agent.source || '—'}</dd>
        <dt>May</dt><dd>{agent.access.map(level => ACCESS_TEXT[level] || level).join('; ')}</dd>
        <dt>Skills</dt><dd>{agent.skills}</dd>
        <dt>Limits</dt><dd>{agent.limits}</dd>
        {agent.benchmarked && <><dt>Benchmarks</dt><dd>{agent.scores.length ? agent.scores.map(row => <span key={row.bench} className="ag-bench" title={row.note || ''}>{row.label || row.bench}: <b>{row.passed} of {row.of}</b> <small className="ag-muted">({row.date})</small></span>) : 'not measured'}</dd></>}
      </dl>
      {agent.warning && !(agent.setting === 'chat' && chatWith) && <p className="ag-warning">{agent.warning}</p>}
    </article>)}</div>}
    {Picker && <PageActions><Picker projects={projects} project={project} onChange={setProject} /></PageActions>}
    {project && <ProjectAgents project={project} models={models} />}
    {project && <Usage project={project} />}
  </div>;
}

// Agents written for one project (harness/agents/<name>.md): a design agent with its own model, limits and instructions, offered on Proposals.
const EMPTY_AGENT = { name: '', label: '', model: '', skills: '', steps: '', seconds: '', safe: false, tools: '', instructions: '' };

function ProjectAgents({ project, models }) {
  const [data, setData] = useState(null), [form, setForm] = useState(null), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (project) { setProblem(''); api(`/api/harness/project-agents?project=${encodeURIComponent(project)}`).then(setData).catch(failure => setProblem(failure.message || 'The agents could not be read.')); } }, [project]);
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
    <p className="ag-muted">Your own agents for this project. <InfoTip about="your own agents">A design agent with its own model, limits, instructions and, if you list them, fewer tools, kept as a file in the project (<code>harness/agents/&lt;name&gt;.md</code>). Proposals offers it beside the default one. Its run still ends in a proposal you apply or reject: an agent that only reads is better written as a prompt command.</InfoTip></p>
    {problem && <p className="ag-warning">{problem}{!data && <> <button type="button" className="button" onClick={load}>Retry</button></>}</p>}
    {!data && !problem && <p className="ag-muted">Reading the project's agents…</p>}
    {data?.problems?.length > 0 && <p className="ag-warning">{data.problems.join(' ')}</p>}
    {data && <div className="ag-cards">{data.agents.map(agent => <article key={agent.name} className="ag-card">
      <h4>{agent.label} <code>{agent.name}</code></h4>
      <dl className="ag-facts"><dt>Model</dt><dd>{agent.model || 'the design agent’s'}</dd><dt>Limits</dt><dd>{agent.steps || 'default'} steps, {agent.seconds ? `${Math.round(agent.seconds / 60)} min` : 'default time'}{agent.safe ? ', safe moves only' : ''}</dd>
        {agent.skills.length > 0 && <><dt>Skills</dt><dd>{agent.skills.join(', ')}</dd></>}
        {agent.tools?.length > 0 && <><dt>Tools</dt><dd>only {agent.tools.join(', ')}</dd></>}</dl>
      {agent.instructions && <p>{agent.instructions}</p>}
      {agent.plugin ? <small>From the plugin {agent.plugin_name}: turn the plugin off in Agentic › Plugins to remove it.</small>
        : <div className="pr-row"><button type="button" className="button" disabled={busy} onClick={() => setForm({ ...EMPTY_AGENT, ...agent, skills: agent.skills.join(', '), tools: (agent.tools || []).join(', '), steps: agent.steps || '', seconds: agent.seconds || '', editing: true })}>Edit</button>
        <button type="button" className="button" disabled={busy} onClick={() => { if (window.confirm(`Delete the agent ${agent.label} (harness/agents/${agent.name}.md)? Its instructions are lost unless the project keeps versions.`)) post('/api/harness/project-agents/remove', { name: agent.name }); }}>Delete</button></div>}
    </article>)}</div>}
    {!form ? <button type="button" className="button" onClick={() => setForm({ ...EMPTY_AGENT })}>Write an agent</button>
      : <form className="ag-agent-form" onSubmit={event => { event.preventDefault(); const { name, editing, ...agent } = form; post('/api/harness/project-agents/save', { name, agent }); }}>
        <label>Name <input value={form.name} disabled={form.editing} onChange={event => set('name', event.target.value.toLowerCase())} placeholder="light-weighting" required /></label>
        <label>Label <input value={form.label} onChange={event => set('label', event.target.value)} placeholder="Light-weighting" /></label>
        <label>Model <select value={form.model} onChange={event => set('model', event.target.value)}><option value="">The design agent’s</option>{models.map(name => <option key={name} value={name}>{name}</option>)}</select></label>
        <label>Skills <input value={form.skills} onChange={event => set('skills', event.target.value)} placeholder="machined-part, design-intent" /></label>
        <label>Edit steps <input type="number" min="1" max="1000" value={form.steps} onChange={event => set('steps', event.target.value)} placeholder="no limit" /></label>
        <label>Seconds <input type="number" min="10" max="86400" value={form.seconds} onChange={event => set('seconds', event.target.value)} placeholder="no limit" /></label>
        <label title="Only these design-agent tools, such as draft.state, draft.measure, draft.set_parameter, agent.delegate (the helper). It can only narrow the route's list; a name no route offers is named above and left out. Empty: all of them">Tools <input value={form.tools} onChange={event => set('tools', event.target.value)} placeholder="draft.state, draft.measure, draft.set_parameter" /></label>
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
  const KIND = { agent: 'Agent runs', chat: 'Chat changes', 'step-build': 'Step builds', helper: 'Helper questions' };
  const row = (label, value) => <tr key={label}><td>{label}</td><td>{value.runs}</td><td>{value.merged}</td><td>{value.rejected}</td><td>{value.failed}</td><td>{value.edit_steps}</td><td>{value.tool_calls}</td><td>{value.minutes}</td></tr>;
  return <section>
    <h3>What the runs in {project} have cost</h3>
    <table className="pr-table"><thead><tr><th></th><th>Runs</th><th>Applied</th><th>Rejected</th><th>Failed</th><th>Edit steps</th><th>Tool calls</th><th>Minutes</th></tr></thead>
      <tbody>{row('All', data.all)}{Object.entries(data.by_kind).map(([kind, value]) => row(KIND[kind] || kind, value))}{Object.entries(data.by_model).map(([model, value]) => row(model, value))}</tbody></table>
  </section>;
}
