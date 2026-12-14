import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BookOpen, Bot, Bug, Boxes, ClipboardList, GitBranch, GitCommitHorizontal, History, Inbox, Network, Rocket, Save, Sparkles, Undo2, Workflow, Zap } from 'lucide-react';
import { api } from '../model.js';
import MermaidView from './MermaidView.jsx';
import './agentic.css';
import BriefTab from './BriefTab.jsx';
import ProposalsTab from './ProposalsTab.jsx';
import useCommand from './useCommand.js';
import { AgentsList, Missions, Models, Skills } from './AgentsPages.jsx';
import ProjectPage from './ProjectPage.jsx';
import AutomationsPage from './AutomationsPage.jsx';
import { useActive } from '../Slots.jsx';

// The Agentic workspace: the harness around MT Studio's agents. The chat beside it is one way in; this screen is where runs,
// proposals, versions, diagrams, skills and models are looked after. Tabs not built yet are shown and labelled Soon, with
// what they will do, so the plan is visible to everyone working on it.
export const AGENTIC_TABS = [
  { id: 'brief', label: 'Brief', icon: ClipboardList, text: 'What the project must achieve, written so a check can pass or fail it: requirements with limits, units and sources, the tools that measure them, and a verdict on the open model.' },
  { id: 'missions', label: 'Missions', icon: Rocket, partial: true, text: 'Every ask to an agent and the runs it started, as a tree: variants side by side, continued and handed-over runs under the run they continued, with the models, edits and time used. Starting a mission from the Brief, sub-agents and pausing are coming.' },
  { id: 'proposals', label: 'Proposals', icon: Inbox, text: 'Ask an agent to change a model: it works on a draft with the Studio\'s own commands, measures itself against the Brief, and comes back with a proposal: what it did, the requirements before and after, and the checks made. Only you apply or reject it.' },
  { id: 'versions', label: 'Versions', icon: History, text: 'A version history for each project: checkpoints, branches, and diffs that read as model changes.' },
  { id: 'skills', label: 'Skills & agents', icon: Sparkles, partial: true, text: 'The skills a design agent picks up, read from their files with their worked examples, and evals that build every example and check it; then the built-in skills of the chat assistant. Writing agents as files and sharing skills is coming.' },
  { id: 'agents', label: 'Agents', icon: Bot, text: 'Every assistant MT Studio runs, each defined in one place: its job, the model it uses and why, what it may do, its limits, and how that model did on the agent benchmarks.' },
  { id: 'project', label: 'Project memory', icon: BookOpen, text: 'What every assistant knows about this project: your instructions and remembered facts, the Brief and your rules. The Chat and agent runs read it before they propose; the rules are enforced on every change.' },
  { id: 'automations', label: 'Automations', icon: Zap, text: 'What the harness does on its own when something happens in a project: first, checking a saved model against the Brief in the background.' },
  { id: 'models', label: 'Models', icon: Bot, text: 'The model agent runs use, the bigger ones a stuck run is handed to, the chat model, and how each model did on the agent benchmarks.' },
];

export const projectOf = sourcePath => /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
const inProject = (sourcePath, project) => (sourcePath || '').startsWith(`User Library/${project}/`) ? sourcePath.slice(`User Library/${project}/`.length) : '';

function Soon({ tab }) {
  const Icon = tab.icon;
  return <div className="ag-soon"><Icon size={34} /><h2>{tab.label} <span className="ag-badge soon">Soon</span></h2><p>{tab.text}</p>
    <p className="ag-muted">Built on the run states (Documents › Diagrams › Agent run states) and on the branches in Versions.</p></div>;
}

function ProjectPicker({ projects, project, onChange }) {
  return <label className="ag-project">Project
    <select value={project} onChange={event => onChange(event.target.value)}>
      {!project && <option value="">Choose…</option>}
      {projects.map(row => <option key={row.name} value={row.name}>{row.name}{row.tracking ? '' : ' (no history)'}</option>)}
    </select></label>;
}

function ModelDiff({ model }) {
  if (!model) return null;
  const value = item => item === null || item === undefined ? '—' : String(item);
  return <div className="ag-model-diff">
    <p className="ag-summary">{model.summary}</p>
    {Object.entries(model.errors || {}).map(([side, message]) => <p key={side} className="ag-warning">The {side} version could not be read as MT: {message}</p>)}
    {[['added', 'Added', model.added], ['removed', 'Removed', model.removed]].map(([key, title, rows]) => rows.length > 0 && <section key={key}><h4 className={`ag-${key}`}>{title}</h4>
      <ul>{rows.map(row => <li key={row.symbol}><code>{row.symbol}</code> <span className="ag-muted">{row.type || row.kind}</span></li>)}</ul></section>)}
    {model.changed.length > 0 && <section><h4 className="ag-changed">Changed</h4><ul>{model.changed.map(row => <li key={row.symbol}><code>{row.symbol}</code>
      {row.fields.map(field => <div key={field.field} className="ag-change"><span>{field.field}</span><del>{value(field.before)}</del><ins>{value(field.after)}</ins></div>)}</li>)}</ul></section>}
    {model.bindings.length > 0 && <section><h4 className="ag-changed">Bindings</h4><table className="ag-bindings"><tbody>{model.bindings.map(row => <tr key={row.slot}>
      <td><code>{row.slot}</code></td><td><del>{value(row.before)}</del></td><td><ins>{value(row.after)}</ins></td></tr>)}</tbody></table></section>}
  </div>;
}

function TextDiff({ text }) {
  if (!text) return <p className="ag-muted">The text is the same.</p>;
  return <pre className="ag-text-diff">{text.split('\n').map((line, index) => <span key={index} className={line.startsWith('+') && !line.startsWith('+++') ? 'add' : line.startsWith('-') && !line.startsWith('---') ? 'del' : line.startsWith('@@') ? 'hunk' : ''}>{line}{'\n'}</span>)}</pre>;
}

function Versions({ projects, project, setProject, refreshProjects, sourcePath, setNotice, setProblems, onRestoreDraft, command }) {
  const [state, setState] = useState(null), [log, setLog] = useState([]), [selected, setSelected] = useState('working');
  const [file, setFile] = useState(''), [diff, setDiff] = useState(null), [view, setView] = useState('model'), [graph, setGraph] = useState(false), [chart, setChart] = useState('');
  const [message, setMessage] = useState(''), [branch, setBranch] = useState(''), [busy, setBusy] = useState(false);
  const messageRef = useRef(null), branchRef = useRef(null), latest = useRef({ project });
  latest.current.project = project;
  const load = useCallback(async () => {
    if (!project) return;
    try {
      const [status, history] = await Promise.all([api(`/api/versions/status?project=${encodeURIComponent(project)}`), api(`/api/versions/history?project=${encodeURIComponent(project)}`)]);
      if (latest.current.project !== project) return;   // the answer for a project that is no longer the one on screen
      setState(status); setLog(history.commits || []);
    } catch (failure) { setProblems([failure.message]); }
  }, [project, setProblems]);
  useEffect(() => { setState(null); setLog([]); setSelected('working'); setDiff(null); setFile(''); load(); }, [load]);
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
  if (!project) return <div className="ag-pane"><ProjectPicker projects={projects} project={project} onChange={setProject} /><p className="ag-muted">Open a model from a User Library project, or choose a project.</p></div>;
  if (!state) return <div className="ag-pane"><ProjectPicker projects={projects} project={project} onChange={setProject} /><p className="ag-muted">Reading the history…</p></div>;
  if (!state.tracking) return <div className="ag-pane"><ProjectPicker projects={projects} project={project} onChange={setProject} />
    <div className="ag-start"><History size={30} /><h3>Start a version history for {project}</h3>
      <p>Every save of a file in this project will then be recorded as a version you can compare and go back to. The history is kept in <code>output/versions</code>, outside the library, so the Studio's own Git folder is not affected.</p>
      <p>Agents will work on their own branches of this history, so nothing they do reaches your files until you merge it.</p>
      <button type="button" className="button primary" disabled={busy} onClick={() => post('/api/versions/start', {})}><GitBranch size={15} /> Start history</button></div></div>;
  return <div className="ag-pane ag-versions">
    <header className="ag-bar">
      <ProjectPicker projects={projects} project={project} onChange={setProject} />
      {state && <span className="ag-chip"><GitBranch size={13} /> {state.branch} · {state.head}</span>}
      <span className="ag-chip">{state?.changes?.length || 0} unsaved change{state?.changes?.length === 1 ? '' : 's'} to the history</span>
      <form className="ag-inline" onSubmit={event => { event.preventDefault(); post('/api/versions/checkpoint', { message }).then(result => result && setMessage('')); }}>
        <input ref={messageRef} value={message} onChange={event => setMessage(event.target.value)} placeholder="Describe this version…" aria-label="Version message" />
        <button type="submit" className="button" disabled={busy || !state?.changes?.length}><Save size={14} /> Save version</button></form>
      <form className="ag-inline" onSubmit={event => { event.preventDefault(); post('/api/versions/branch', { name: branch, at: selected === 'working' ? 'HEAD' : selected }).then(result => result && setBranch('')); }}>
        <input ref={branchRef} value={branch} onChange={event => setBranch(event.target.value)} placeholder="concept-b" aria-label="New branch name" />
        <button type="submit" className="button" disabled={busy || !branch.trim()} title="Create a branch at the selected version without switching to it"><GitBranch size={14} /> Branch</button></form>
      <button type="button" className={`button ${graph ? 'active' : ''}`} aria-pressed={graph} onClick={() => setGraph(value => !value)}><Workflow size={14} /> Graph</button>
    </header>
    {graph && <div className="ag-graph"><MermaidView text={chart} /></div>}
    <div className="ag-columns">
      <ol className="ag-timeline" aria-label="Versions">
        <li><button type="button" className={selected === 'working' ? 'selected' : ''} onClick={() => setSelected('working')}><span className="ag-dot working" />
          <b>Not yet a version</b><small>{state?.changes?.length ? `${state.changes.length} changed file${state.changes.length === 1 ? '' : 's'} on disk` : 'Everything is saved as a version'}</small></button></li>
        {log.map(row => <li key={row.hash}><button type="button" className={selected === row.hash ? 'selected' : ''} onClick={() => setSelected(row.hash)}>
          <span className={`ag-dot ${row.agent ? 'agent' : ''}`} /><b>{row.subject}</b>
          <small><code>{row.short}</code> · {row.author} · {row.ago}</small>
          {row.refs.length > 0 && <span className="ag-refs">{row.refs.map(ref => <em key={ref}>{ref.replace('HEAD -> ', '')}</em>)}</span>}</button></li>)}
      </ol>
      <section className="ag-detail">
        {files.length === 0 ? <p className="ag-muted">{selected === 'working' ? 'Nothing has changed since the last version.' : 'This version changed no files.'}</p> : <>
          <div className="ag-files" role="tablist" aria-label="Changed files">{files.map(row => <button key={row.path} type="button" role="tab" aria-selected={file === row.path} className={`ag-file ${row.change}`} onClick={() => setFile(row.path)}>{row.path}</button>)}</div>
          {diff && <>
            <div className="ag-view-switch">
              {diff.model && <button type="button" className={view === 'model' ? 'active' : ''} onClick={() => setView('model')}><Boxes size={14} /> Model</button>}
              <button type="button" className={view === 'text' || !diff.model ? 'active' : ''} onClick={() => setView('text')}><GitCommitHorizontal size={14} /> Text</button>
              {selected !== 'working' && file.endsWith('.mt') && diff.exists?.after && <button type="button" className="ag-restore" disabled={busy || !inProject(sourcePath, project) || inProject(sourcePath, project) !== file}
                title={inProject(sourcePath, project) === file ? 'Open this version in the editor as an unsaved draft. Nothing is written until you save.' : 'Open this file first to load an older version of it.'}
                onClick={restore}><Undo2 size={14} /> Open this version as a draft</button>}
            </div>
            {view === 'model' && diff.model ? <ModelDiff model={diff.model} /> : <TextDiff text={diff.text} />}
          </>}
        </>}
      </section>
    </div>
  </div>;
}

const PAGE_OF_TAB = { ag_brief: 'brief', ag_versions: 'versions', ag_agents: 'proposals' };   // Diagrams moved to Documents, Feedback to Learn (2026-12-08)   // Agents opens on Proposals: the agent runs
const AGENT_PAGES = ['proposals', 'skills', 'models', 'missions', 'automations', 'agents', 'project'];
const tabOfPage = page => AGENT_PAGES.includes(page) ? 'ag_agents' : `ag_${page}`;

export default function AgenticWorkspace({ sourcePath, source, setNotice: notify, setProblems: problems, onRestoreDraft, onLocate, onOpenModel }) {
  const callbacks = useRef({ notify, problems });   // the app hands new functions on every render; keep effects from re-running on them
  callbacks.current = { notify, problems };
  const setNotice = useCallback(text => callbacks.current.notify?.(text), []), setProblems = useCallback(list => callbacks.current.problems?.(list), []);
  const [tab, setTab] = useState(() => { try { return window.localStorage.getItem('mt-agentic.tab') || 'proposals'; } catch { return 'proposals'; } });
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
      if (!visibleRef.current) return;
      const { tab: page, command: name, at } = event.detail || {};
      if (!AGENTIC_TABS.some(row => row.id === page)) return;
      choose(page);
      if (name) setCommand({ page, name, at: at || Date.now() });
    };
    const onTab = event => {
      if (!visibleRef.current) return;
      const page = PAGE_OF_TAB[event.detail?.tab];
      if (page) setTab(current => (page === 'proposals' && AGENT_PAGES.includes(current)) ? current : page);   // Agents keeps whichever agent page was open
    };
    window.addEventListener('mt-agentic', onCommand); window.addEventListener('mt-ribbon-tab', onTab);
    return () => { window.removeEventListener('mt-agentic', onCommand); window.removeEventListener('mt-ribbon-tab', onTab); };
  }, [choose]);
  useEffect(() => {   // keep the ribbon on the tab of the page shown
    if (!visible) return undefined;
    const timer = window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-ribbon-select', { detail: { tab: tabOfPage(tab) } })), 0);
    return () => window.clearTimeout(timer);
  }, [tab, visible]);
  const active = useMemo(() => AGENTIC_TABS.find(row => row.id === tab) || AGENTIC_TABS.find(row => row.id === 'versions'), [tab]);
  const pageCommand = command?.page === active.id ? command : null;
  const shared = { projects, project, setProject, refreshProjects, sourcePath, source, setNotice, setProblems, command: pageCommand };
  const Icon = active.icon;
  return <div className="agentic-workspace-body">
    <header className="ag-page-head"><Icon size={16} aria-hidden="true" /><h2>{active.label}</h2>{active.soon && <span className="ag-badge soon">Soon</span>}{active.partial && <span className="ag-badge partial">Partly built</span>}
      <p className="ag-muted">{active.text}</p></header>
    <div className="ag-main">
      {active.id === 'versions' ? <Versions {...shared} onRestoreDraft={onRestoreDraft} />
          : active.id === 'brief' ? <BriefTab {...shared} Picker={ProjectPicker} />
          : active.id === 'proposals' ? <ProposalsTab {...shared} Picker={ProjectPicker} onLocate={onLocate} onOpenModel={onOpenModel} />
            : active.id === 'skills' ? <Skills {...shared} status={status} Picker={ProjectPicker} />
              : active.id === 'models' ? <Models status={status} />
              : active.id === 'agents' ? <AgentsList {...shared} Picker={ProjectPicker} />
              : active.id === 'project' ? <ProjectPage {...shared} Picker={ProjectPicker} />
              : active.id === 'automations' ? <AutomationsPage {...shared} Picker={ProjectPicker} />
              : active.id === 'missions' ? <Missions {...shared} Picker={ProjectPicker} />
                : <Soon tab={active} />}
    </div>
  </div>;
}
