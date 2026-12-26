import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BookOpen, Bot, Bug, Boxes, Cable, ClipboardList, Cpu, FileSearch, GitBranch, GitCommitHorizontal, History, Inbox, Network, Plug, Save, Sparkles, Undo2, Workflow, Zap } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { wordOf } from '../mtWords.js';
import { api } from '../model.js';
import MermaidView from './MermaidView.jsx';
import PageHead, { PageActions } from './PageHead.jsx';
import './agentic.css';
import BriefTab from './BriefTab.jsx';
import ProposalsTab from './ProposalsTab.jsx';
import FeedbackTab from './FeedbackTab.jsx';
import DocumentsTrial from './DocumentsTrial.jsx';
import useCommand from './useCommand.js';
import { AgentsList, Models, Skills } from './AgentsPages.jsx';
import ProjectPage from './ProjectPage.jsx';
import AutomationsPage from './AutomationsPage.jsx';
import PluginsSettings from '../PluginsSettings.jsx';
import OutsideAgentsSettings from '../OutsideAgentsSettings.jsx';
import McpServersCard from './McpServersCard.jsx';
import { useActive } from '../Slots.jsx';
import { t } from '../i18n/index.js';

// The Agentic workspace: the harness around LOOM's agents. The chat beside it is one way in; this screen is where runs,
// proposals, versions, diagrams, skills and models are looked after. Tabs not built yet are shown and labelled Soon, with
// what they will do, so the plan is visible to everyone working on it.
export const AGENTIC_TABS = [
  { id: 'brief', label: 'Brief', icon: ClipboardList, text: 'Requirements, and what measures them.', info: 'What the project must achieve, written so a check can pass or fail it: requirements with limits, units and sources, the tools that measure them, and a verdict on the open model.' },
  { id: 'proposals', label: 'Proposals', icon: Inbox, text: 'What agents did, for you to apply or reject.', info: 'What agents and the Chat did in this project, as a list or as a tree of asks. An agent works on a draft and cannot save: you read what it changed and how it measures against the Brief, then apply or reject it.' },
  { id: 'trial', label: 'Documents trial', icon: FileSearch, partial: true, text: 'Drop a document, see its MT file.', info: 'What was kept, what was left out, and what nobody has read yet. Nothing is saved.' },
  { id: 'versions', label: 'Versions', icon: History, text: 'Checkpoints, branches and diffs.' },
  { id: 'feedback', label: 'Feedback', icon: Bug, text: 'Problems, ideas and missing tools, from you and from agents.', info: 'Reports saved on this computer: by you, by the helper, and drafted by agents for you to save. Read and resolve them, start a skill for a missing tool, choose where reports go, and collect the ones others sent.' },
  { id: 'skills', label: 'Skills', icon: Sparkles, text: 'What agents read before they work.', info: 'What a design agent reads before it works: each skill with its worked examples, and evals that build every example and check it. Below them, the tools of the chat assistant.' },
  { id: 'agents', label: 'Agents', icon: Bot, text: 'The assistants and their limits.', info: 'Every assistant LOOM runs: its one job, its model and why, what it may do and its limits. A model with no score on the agent benchmarks is flagged.' },
  { id: 'project', label: 'Project memory', icon: BookOpen, text: 'What every assistant knows about this project.', info: 'What every assistant knows about this project: your instructions and remembered facts, the Brief and your rules. The Chat and agent runs read it before they propose; the rules are enforced on every change.' },
  { id: 'automations', label: 'Automations', icon: Zap, text: 'Checks and commands that run on their own.', info: 'What the harness does on its own in a project: checks and Studio commands run when a model is saved, when you press Run now, or on a schedule, as you or a plugin wrote them. A command never changes a model: it proposes, and you apply.' },
  { id: 'plugins', label: 'Plugins', icon: Plug, text: 'Added classes, buttons and skills.', info: 'Folders that add MT classes, ribbon buttons, commands, agent skills and automations without running code of their own. Each is checked before it is switched on. The same page as Preferences › Plugins.' },
  { id: 'mcp', label: 'Outside agents', icon: Cable, text: 'What agents outside Studio may do here.', info: 'Whether agents outside LOOM (Claude Code, Claude Desktop, other MCP clients on this computer) may reach this Studio, and how far: off, look only, or propose changes you apply on Proposals. The same page as Preferences › Outside agents.' },
  { id: 'models', label: 'Models', icon: Cpu, text: 'Every model: where it runs, what it is used for, and how it did.', info: 'One row for each model the Studio uses, has installed or has measured. Use for gives a model a job. A stuck agent run can be handed to the bigger models marked Stuck runs, when that is on under Proposals.' },
];

export const projectOf = sourcePath => /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
const inProject = (sourcePath, project) => (sourcePath || '').startsWith(`User Library/${project}/`) ? sourcePath.slice(`User Library/${project}/`.length) : '';

function Soon({ tab }) {
  const Icon = tab.icon;
  return <div className="ag-soon"><Icon size={34} /><h2>{tab.label} <span className="ag-badge soon">{t('Soon')}</span></h2><p>{tab.text}</p>
    <p className="ag-muted">{t('Built on the run states (Documents › Diagrams › Agent run states) and on the branches in Versions.')}</p></div>;
}

function ProjectPicker({ projects, project, onChange }) {
  return <label className="ag-project">{t('Project')}
    <select value={project} onChange={event => onChange(event.target.value)}>
      {!project && <option value="">{t('Choose…')}</option>}
      {projects.map(row => <option key={row.name} value={row.name}>{row.name}{row.tracking ? '' : ' (no history)'}</option>)}
    </select></label>;
}

function ModelDiff({ model }) {
  if (!model) return null;
  const value = item => item === null || item === undefined ? '—' : String(item);
  return <div className="ag-model-diff">
    <p className="ag-summary">{model.summary}</p>
    {Object.entries(model.errors || {}).map(([side, message]) => <p key={side} className="ag-warning">{t('The {side} version could not be read as MT: {message}', { side: side, message: message })}</p>)}
    {[['added', 'Added', model.added], ['removed', 'Removed', model.removed]].map(([key, title, rows]) => rows.length > 0 && <section key={key}><h4 className={`ag-${key}`}>{title}</h4>
      <ul>{rows.map(row => <li key={row.symbol}><code>{wordOf(row.symbol)}</code> <span className="ag-muted">{row.type || row.kind}</span></li>)}</ul></section>)}
    {model.changed.length > 0 && <section><h4 className="ag-changed">{t('Changed')}</h4><ul>{model.changed.map(row => <li key={row.symbol}><code>{wordOf(row.symbol)}</code>
      {row.fields.map(field => <div key={field.field} className="ag-change"><span>{field.field}</span><del>{value(field.before)}</del><ins>{value(field.after)}</ins></div>)}</li>)}</ul></section>}
    {model.bindings.length > 0 && <section><h4 className="ag-changed">{t('Bindings')}</h4><table className="ag-bindings"><tbody>{model.bindings.map(row => <tr key={row.slot}>
      <td><code>{row.slot}</code></td><td><del>{value(row.before)}</del></td><td><ins>{value(row.after)}</ins></td></tr>)}</tbody></table></section>}
  </div>;
}

function TextDiff({ text }) {
  if (!text) return <p className="ag-muted">{t('The text is the same.')}</p>;
  return <pre className="ag-text-diff">{text.split('\n').map((line, index) => <span key={index} className={line.startsWith('+') && !line.startsWith('+++') ? 'add' : line.startsWith('-') && !line.startsWith('---') ? 'del' : line.startsWith('@@') ? 'hunk' : ''}>{line}{'\n'}</span>)}</pre>;
}

function Versions({ projects, project, setProject, refreshProjects, sourcePath, setNotice, setProblems, onRestoreDraft, command }) {
  const [state, setState] = useState(null), [log, setLog] = useState([]), [selected, setSelected] = useState('working');
  const [file, setFile] = useState(''), [diff, setDiff] = useState(null), [view, setView] = useState('model'), [graph, setGraph] = useState(false), [chart, setChart] = useState('');
  const [message, setMessage] = useState(''), [branch, setBranch] = useState(''), [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState('');   // the history could not be read: say so, never "Reading…" for ever (PG-011)
  const [more, setMore] = useState(false), [branchMenu, setBranchMenu] = useState(false), [compared, setCompared] = useState(null);   // PG-020, PG-021
  const older = async () => {   // the next 60 versions
    try { const page = await api(`/api/versions/history?project=${encodeURIComponent(project)}&skip=${log.length}`); setLog(current => [...current, ...(page.commits || []).filter(row => !current.some(have => have.hash === row.hash))]); setMore(Boolean(page.more)); }
    catch (failure) { setProblems([failure.message]); }
  };
  const messageRef = useRef(null), branchRef = useRef(null), latest = useRef({ project });
  latest.current.project = project;
  const load = useCallback(async () => {
    if (!project) return;
    try {
      const [status, history] = await Promise.all([api(`/api/versions/status?project=${encodeURIComponent(project)}`), api(`/api/versions/history?project=${encodeURIComponent(project)}`)]);
      if (latest.current.project !== project) return;   // the answer for a project that is no longer the one on screen
      setState(status); setLog(history.commits || []); setMore(Boolean(history.more)); setFailed('');
    } catch (failure) { if (latest.current.project === project) setFailed(failure.message); setProblems([failure.message]); }
  }, [project, setProblems]);
  useEffect(() => { setState(null); setLog([]); setSelected('working'); setDiff(null); setFile(''); setFailed(''); load(); }, [load]);
  const branchRef2 = useRef(null);
  useEffect(() => {   // the branch menu closes on Escape and on a click outside it (UI audit 2026-12-19)
    if (!branchMenu) return undefined;
    const key = event => { if (event.key === 'Escape') setBranchMenu(false); };
    const away = event => { if (!branchRef2.current?.contains(event.target)) setBranchMenu(false); };
    document.addEventListener('keydown', key); document.addEventListener('pointerdown', away);
    return () => { document.removeEventListener('keydown', key); document.removeEventListener('pointerdown', away); };
  }, [branchMenu]);
  const compare = async name => {   // read only: no notice, no reload of the page
    try { setCompared(await api('/api/versions/branch-compare', { method: 'POST', body: JSON.stringify({ project, name }) })); setBranchMenu(false); }
    catch (failure) { setProblems([failure.message]); }
  };
  useEffect(() => {   // a save elsewhere in the app may have recorded a version
    const refresh = () => load();
    window.addEventListener('mt-versions-changed', refresh);
    return () => window.removeEventListener('mt-versions-changed', refresh);
  }, [load]);
  const commit = log.find(row => row.hash === selected);
  const files = selected === 'working' ? (state?.changes || []) : (commit?.files || []);
  useEffect(() => {   // pick the open model's file when it is in the list, else the first
    if (!files.length) { setFile(''); return; }
    const open = inProject(sourcePath, project);
    setFile(current => files.some(row => row.path === current) ? current : files.some(row => row.path === open) ? open : files[0].path);
  }, [selected, state, log]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!file || !project) { setDiff(null); return; }
    const before = selected === 'working' ? 'HEAD' : commit?.parents?.[0] || 'none';   // the first version is compared with nothing
    const after = selected === 'working' ? 'working' : selected;
    let current = true;   // a slower answer for an earlier choice must not replace the diff of the one now selected
    api(`/api/versions/diff?project=${encodeURIComponent(project)}&path=${encodeURIComponent(file)}&before=${before}&after=${after}`).then(result => current && setDiff(result)).catch(failure => current && setProblems([failure.message]));
    return () => { current = false; };
  }, [file, selected, project]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!graph || !project) return;
    api(`/api/versions/mermaid?project=${encodeURIComponent(project)}`).then(result => setChart(result.mermaid)).catch(() => setChart(''));
  }, [graph, project, log]);
  const post = async (path, body, done) => {
    setBusy(true);
    try { const result = await api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) }); setNotice(result.done || done || ''); await load(); refreshProjects(); return result; }
    catch (failure) { setProblems([failure.message]); return null; }
    finally { setBusy(false); }
  };
  useCommand(command, Boolean(state) || !project, name => {   // the Versions ribbon tab
    if (!project) { setNotice('Choose a project first, at the top of the page.'); return; }
    if (name === 'start') { if (!state.tracking) post('/api/versions/start', {}); else setNotice(`${project} already keeps a version history.`); }
    else if (name === 'graph') { if (state.tracking) setGraph(value => !value); else setNotice('Start a version history for this project first.'); }
    else if (name === 'refresh') load();
    else if (name === 'save') messageRef.current ? messageRef.current.focus() : setNotice('Start a version history for this project first.');
    else if (name === 'branch') branchRef.current ? branchRef.current.focus() : setNotice('Start a version history for this project first.');
  });
  const restore = async () => {
    const result = await post('/api/versions/restore', { path: file, revision: selected }, '');
    if (result) onRestoreDraft(`User Library/${project}/${result.path}`, result.source, commit?.short);
  };
  if (!project) return <div className="ag-pane"><PageActions><ProjectPicker projects={projects} project={project} onChange={setProject} /></PageActions><p className="ag-muted">{t('Open a model from a User Library project, or choose a project.')}</p></div>;
  if (!state) return <div className="ag-pane"><PageActions><ProjectPicker projects={projects} project={project} onChange={setProject} /></PageActions>{failed ? <p className="ag-warning">{t('The history could not be read:')} {failed} <button type="button" className="button" onClick={() => { setFailed(''); load(); }}>{t('Try again')}</button></p> : <p className="ag-muted">{t('Reading the history…')}</p>}</div>;
  if (!state.tracking) return <div className="ag-pane"><PageActions><ProjectPicker projects={projects} project={project} onChange={setProject} /></PageActions>
    <div className="ag-start"><History size={30} /><h3>{t('Start a version history for {project}', { project: project })}</h3>
      <p>{t('Keeps a version at every save, so you can compare and go back.')}</p>
      <button type="button" className="button primary" disabled={busy} onClick={() => post('/api/versions/start', {})}><GitBranch size={15} /> {t('Start history')}</button> <InfoTip about={t('the history')}>{t('It is kept in')} <code>output/versions</code>{t(', outside the library, so the Studio\'s own Git folder is not affected. Agents work on drafts: their changes wait on Proposals until you apply them, and each change you apply is saved here as a version.')}</InfoTip></div></div>;
  return <div className="ag-pane ag-versions">
    <PageActions><ProjectPicker projects={projects} project={project} onChange={setProject} />
      <button type="button" className={`button ${graph ? 'active' : ''}`} aria-pressed={graph} onClick={() => setGraph(value => !value)}><Workflow size={14} /> {t('Graph')}</button></PageActions>
    <div className="ag-bar">
      {state && <span className="ag-branch-menu" ref={branchRef2}><button type="button" className="ag-chip" aria-haspopup="menu" aria-expanded={branchMenu} onClick={() => setBranchMenu(value => !value)} title={t('Branches: switch, compare, merge or delete')}><GitBranch size={13} /> {state.branch} · {state.head} ▾</button>
        {branchMenu && <div className="ag-branch-pop" role="menu">{(state.branches || []).length < 2 && <p className="ag-muted ag-branch-hint">{t('Only {branch} so far. Type a name in the box beside Branch to make one at the selected version.', { branch: state.branch })}</p>}
          {(state.branches || []).map(row => <div key={row.name} className={`ag-branch-row${row.agent ? ' agent' : ''}`} role="none">
          <span>{row.current ? '✓ ' : ''}<b>{row.name}</b> <code>{row.head}</code></span>
          {!row.current && <span className="ag-branch-actions">
            <button type="button" role="menuitem" className="mtc-link-btn" disabled={busy} onClick={() => { if (state.changes?.length && !window.confirm('There are changes not saved as a version. Save a version first: switching is refused until then.')) return; post('/api/versions/branch-switch', { name: row.name }).then(() => setBranchMenu(false)); }}>{t('Switch')}</button>
            <button type="button" role="menuitem" className="mtc-link-btn" disabled={busy} onClick={() => compare(row.name)}>{t('Compare')}</button>
            <button type="button" role="menuitem" className="mtc-link-btn" disabled={busy} onClick={() => { if (window.confirm(`Merge ${row.name} into ${state.branch}?`)) post('/api/versions/branch-merge', { name: row.name }).then(() => setBranchMenu(false)); }}>{t('Merge in')}</button>
            <button type="button" role="menuitem" className="mtc-link-btn" disabled={busy} onClick={() => { if (window.confirm(`Delete the branch ${row.name}?`)) post('/api/versions/branch-delete', { name: row.name }); }}>{t('Delete')}</button></span>}
        </div>)}</div>}</span>}
      <span className="ag-chip">{state?.changes?.length || 0} {t('unsaved change')}{state?.changes?.length === 1 ? '' : 's'} {t('to the history')}</span>
      <form className="ag-inline" onSubmit={event => { event.preventDefault(); post('/api/versions/checkpoint', { message }).then(result => result && setMessage('')); }}>
        <input ref={messageRef} value={message} onChange={event => setMessage(event.target.value)} placeholder={t('Describe this version…')} aria-label={t('Version message')} />
        <button type="submit" className="button" disabled={busy || !state?.changes?.length}><Save size={14} /> {t('Save version')}</button></form>
      <form className="ag-inline" onSubmit={event => { event.preventDefault(); post('/api/versions/branch', { name: branch, at: selected === 'working' ? 'HEAD' : selected }).then(result => result && setBranch('')); }}>
        <input ref={branchRef} value={branch} onChange={event => setBranch(event.target.value)} placeholder="concept-b" aria-label={t('New branch name')} />
        <button type="submit" className="button" disabled={busy || !branch.trim()} title={t('Create a branch at the selected version without switching to it')}><GitBranch size={14} /> {t('Branch')}</button></form>
    </div>
    {graph && <div className="ag-graph"><MermaidView text={chart} /></div>}
    {compared && <div className="ag-compare" role="region" aria-label={t('What {branch} changed', { branch: compared.branch })}><b>{compared.branch}</b> has {compared.ahead} version{compared.ahead === 1 ? '' : 's'} {t('not in')} {state?.branch}{compared.ahead ? <>{t('; since they parted it changed')} {compared.files.length ? compared.files.map(row => `${row.path} (${row.change})`).join(', ') : t('no file')}.
        {' '}<button type="button" className="mtc-link-btn" disabled={busy} onClick={() => { if (window.confirm(`Merge ${compared.branch} into ${state.branch}?`)) post('/api/versions/branch-merge', { name: compared.branch }).then(result => result && setCompared(null)); }}>{t('Merge it in')}</button></> : t(': there is nothing to merge.')}
      {' '}<button type="button" className="mtc-link-btn" onClick={() => setCompared(null)}>{t('Close')}</button></div>}
    <div className="ag-columns">
      <ol className="ag-timeline" aria-label={t('Versions')}>
        <li><button type="button" className={selected === 'working' ? 'selected' : ''} onClick={() => setSelected('working')}><span className="ag-dot working" />
          <b>{t('Not yet a version')}</b><small>{state?.changes?.length ? `${state.changes.length} changed file${state.changes.length === 1 ? '' : 's'} on disk` : t('Everything is saved as a version')}</small></button></li>
        {log.map(row => <li key={row.hash}><button type="button" className={selected === row.hash ? 'selected' : ''} onClick={() => setSelected(row.hash)}>
          <span className={`ag-dot ${row.agent ? 'agent' : ''}`} /><b>{row.subject}</b>
          <small><code>{row.short}</code> · {row.author} · {row.ago}</small>
          {row.refs.length > 0 && <span className="ag-refs">{row.refs.map(ref => <em key={ref}>{ref.replace('HEAD -> ', '')}</em>)}</span>}</button></li>)}
        {more && <li><button type="button" className="mtc-link-btn" onClick={older}>{t('Older versions')}</button></li>}
      </ol>
      <section className="ag-detail">
        {files.length === 0 ? <p className="ag-muted">{selected === 'working' ? t('Nothing has changed since the last version.') : t('This version changed no files.')}</p> : <>
          <div className="ag-files" role="tablist" aria-label={t('Changed files')}>{files.map(row => <button key={row.path} type="button" role="tab" aria-selected={file === row.path} className={`ag-file ${row.change}`} onClick={() => setFile(row.path)}>{row.path}</button>)}</div>
          {diff && <>
            <div className="ag-view-switch">
              {diff.model && <button type="button" className={view === 'model' ? 'active' : ''} onClick={() => setView('model')}><Boxes size={14} /> {t('Model')}</button>}
              <button type="button" className={view === 'text' || !diff.model ? 'active' : ''} onClick={() => setView('text')}><GitCommitHorizontal size={14} /> {t('Text')}</button>
              {selected !== 'working' && file.endsWith('.mt') && diff.exists?.after && <button type="button" className="ag-restore" disabled={busy || !inProject(sourcePath, project) || inProject(sourcePath, project) !== file}
                title={inProject(sourcePath, project) === file ? t('Open this version in the editor as an unsaved draft. Nothing is written until you save.') : t('Open this file first to load an older version of it.')}
                onClick={restore}><Undo2 size={14} /> {t('Open this version as a draft')}</button>}
            </div>
            {view === 'model' && diff.model ? <ModelDiff model={diff.model} /> : <TextDiff text={diff.text} />}
          </>}
        </>}
      </section>
    </div>
  </div>;
}

const PAGE_OF_TAB = { ag_brief: 'brief', ag_versions: 'versions', ag_trial: 'trial', ag_feedback: 'feedback', ag_agents: 'proposals' };   // Diagrams moved to Documents (2026-12-08)   // Agents opens on Proposals: the agent runs
const AGENT_PAGES = ['proposals', 'skills', 'models', 'automations', 'agents', 'project', 'plugins', 'mcp'];
const tabOfPage = page => AGENT_PAGES.includes(page) ? 'ag_agents' : `ag_${page}`;

// A command for this workspace that arrived while no copy of it was on screen (actions.js keeps it): taken once, and only while fresh.
export function takePending(now = Date.now()) {
  const pending = typeof window === 'undefined' ? null : window.__mtAgenticPending;
  if (!pending) return null;
  window.__mtAgenticPending = null;
  return now - (pending.at || 0) < 30000 && AGENTIC_TABS.some(row => row.id === pending.tab) ? pending : null;
}

// Outside agents in three tabs (PG-031): agents that connect to Studio, tools Studio agents may use (MCP servers), other agents in the Chat
const OUTSIDE_TABS = [['connect', 'Agents that connect to Studio'], ['tools', 'Tools Studio agents may use'], ['chat', 'Other agents in the Chat']];
function OutsidePage({ shared, Picker, onError }) {
  const [tab, setTab] = useState(() => sessionStorage.getItem('mt-outside-tab') || 'connect');
  const pick = id => { setTab(id); sessionStorage.setItem('mt-outside-tab', id); };
  return <div className="ag-pane ag-extend">
    <div className="ag-view-switch" role="tablist" aria-label={t('Outside agents')}>{OUTSIDE_TABS.map(([id, label]) =>
      <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => pick(id)}>{label}</button>)}</div>
    {tab === 'tools' ? <McpServersCard {...shared} Picker={Picker} onError={onError} /> : <OutsideAgentsSettings onError={onError} part={tab} />}
  </div>;
}

export default function AgenticWorkspace({ sourcePath, source, setNotice: notify, setProblems: problems, onRestoreDraft, onLocate, onOpenModel }) {
  const callbacks = useRef({ notify, problems });   // the app hands new functions on every render; keep effects from re-running on them
  callbacks.current = { notify, problems };
  const setNotice = useCallback(text => callbacks.current.notify?.(text), []), setProblems = useCallback(list => callbacks.current.problems?.(list), []);
  const [tab, setTab] = useState(() => { try { const kept = window.localStorage.getItem('mt-agentic.tab'); return kept && kept !== 'missions' ? kept : 'proposals'; } catch { return 'proposals'; } });
  const [command, setCommand] = useState(null);
  const visible = useActive(), visibleRef = useRef(visible);   // every open model has its own copy of this screen: only the one on screen acts
  visibleRef.current = visible;
  const [projects, setProjects] = useState([]), [project, setProject] = useState(projectOf(sourcePath)), [status, setStatus] = useState(null);
  const choose = useCallback(id => setTab(id), []);
  useEffect(() => { try { window.localStorage.setItem('mt-agentic.tab', tab); } catch { /* not remembered */ } }, [tab]);
  const refreshProjects = useCallback(() => api('/api/versions').then(result => setProjects(result.projects || [])).catch(() => setProjects([])), []);
  useEffect(() => { refreshProjects(); api('/api/chat/status').then(setStatus).catch(() => setStatus(null)); }, [refreshProjects]);
  useEffect(() => { const next = projectOf(sourcePath); if (next) setProject(next); }, [sourcePath]);
  useEffect(() => {   // ribbon commands (`agentic:<page>[:<command>]`) and the ribbon tabs themselves choose the page
    const onCommand = event => {
      if (!visibleRef.current) return;   // hidden: the command waits in window.__mtAgenticPending for the screen that shows (audit AW-016)
      const { tab: page, command: name, at, text, project: wanted } = event.detail || {};
      if (!AGENTIC_TABS.some(row => row.id === page)) return;
      if (window.__mtAgenticPending?.at === at) window.__mtAgenticPending = null;
      choose(page);
      if (wanted) setProject(wanted);   // Outside agents: open Proposals on the project the hand-ins are in, not the open model's
      if (name) setCommand({ page, name, at: at || Date.now(), ...(text ? { text } : {}) });   // text: /brief <words> in the Chat
    };
    const onTab = event => {
      if (!visibleRef.current) return;
      const page = PAGE_OF_TAB[event.detail?.tab];
      if (page) setTab(current => (page === 'proposals' && AGENT_PAGES.includes(current)) ? current : page);   // Agents keeps whichever agent page was open
    };
    window.addEventListener('mt-agentic', onCommand); window.addEventListener('mt-ribbon-tab', onTab);
    return () => { window.removeEventListener('mt-agentic', onCommand); window.removeEventListener('mt-ribbon-tab', onTab); };
  }, [choose]);
  useEffect(() => {   // a command sent while this screen was hidden (Open the run from the Chat): taken when it shows, once (audit AW-016)
    if (!visible) return;
    const pending = takePending();
    if (!pending) return;
    choose(pending.tab);
    if (pending.command) setCommand({ page: pending.tab, name: pending.command, at: pending.at, ...(pending.text ? { text: pending.text } : {}) });
  }, [visible, choose]);
  useEffect(() => {   // a page's command is used once: leaving the page drops it, so coming back does not run it again (audit AW-017)
    setCommand(current => (current && current.page !== tab ? null : current));
  }, [tab]);
  useEffect(() => {   // keep the ribbon on the tab of the page shown
    if (!visible) return undefined;
    const timer = window.setTimeout(() => {
      window.dispatchEvent(new CustomEvent('mt-ribbon-select', { detail: { tab: tabOfPage(tab) } }));
      window.dispatchEvent(new CustomEvent('mt-agentic-page', { detail: { page: tab } }));   // its button stays marked
    }, 0);
    return () => window.clearTimeout(timer);
  }, [tab, visible]);
  const active = useMemo(() => AGENTIC_TABS.find(row => row.id === tab) || AGENTIC_TABS.find(row => row.id === 'versions'), [tab]);
  const pageCommand = command?.page === active.id ? command : null;
  const shared = { projects, project, setProject, refreshProjects, sourcePath, source, setNotice, setProblems, command: pageCommand, visible };
  const reportError = useCallback(message => { if (message) setProblems([message]); }, [setProblems]);   // the Preferences pages report '' when all is well again
  return <div className="agentic-workspace-body">
    <PageHead key={active.id} icon={active.icon} title={active.label} text={active.text} info={active.info}
      badge={active.soon ? <span className="ag-badge soon">{t('Soon')}</span> : active.partial ? <span className="ag-badge partial">{t('Partly built')}</span> : null}>
    <div className="ag-main">
      {active.id === 'versions' ? <Versions {...shared} onRestoreDraft={onRestoreDraft} />
          : active.id === 'trial' ? <DocumentsTrial {...shared} />
          : active.id === 'brief' ? <BriefTab {...shared} Picker={ProjectPicker} />
          : active.id === 'proposals' ? <ProposalsTab {...shared} Picker={ProjectPicker} onLocate={onLocate} onOpenModel={onOpenModel} />
            : active.id === 'feedback' ? <FeedbackTab setNotice={setNotice} setProblems={setProblems} command={pageCommand} />
            : active.id === 'skills' ? <Skills {...shared} status={status} Picker={ProjectPicker} />
              : active.id === 'models' ? <Models status={status} setNotice={setNotice} />
              : active.id === 'agents' ? <AgentsList {...shared} Picker={ProjectPicker} />
              : active.id === 'project' ? <ProjectPage {...shared} Picker={ProjectPicker} />
              : active.id === 'automations' ? <AutomationsPage {...shared} Picker={ProjectPicker} />
              : active.id === 'plugins' ? <div className="ag-pane ag-extend"><PluginsSettings onError={reportError} command={pageCommand} /></div>
              : active.id === 'mcp' ? <OutsidePage shared={shared} Picker={ProjectPicker} onError={reportError} />
                : <Soon tab={active} />}
    </div></PageHead>
  </div>;
}
