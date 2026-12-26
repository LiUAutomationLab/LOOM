import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Save } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import MermaidView from '../agentic/MermaidView.jsx';
import useCommand from '../agentic/useCommand.js';
import '../agentic/agentic.css';

// Diagrams (Documents > Diagrams): Mermaid diagrams kept in the project (diagrams/<name>.mmd), so they are versioned with the model. Drawn
// for you (the open model's dependencies, the version history, the agent run states) or written by you or the assistant. It moved here
// from the Agentic workspace (2026-12-08): diagrams are documents of the project, not agent work. Ribbon commands: `docs:diagrams:<name>`.
const projectOf = sourcePath => /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';

function ProjectPicker({ projects, project, onChange }) {
  return <label className="ag-project">Project
    <select value={project} onChange={event => onChange(event.target.value)}>
      {!project && <option value="">Choose…</option>}
      {projects.map(row => <option key={row.name} value={row.name}>{row.name}</option>)}
    </select></label>;
}

const TEMPLATES = {
  state: 'stateDiagram-v2\n  [*] --> Idea\n  Idea --> Sketch: student brief\n  Sketch --> Model: build in MT\n  Model --> Checked: checks pass\n  Checked --> Model: change\n  Checked --> [*]',
  flow: 'flowchart LR\n  brief([Brief]) --> agent[Agent on a branch]\n  agent --> checks{Checks pass?}\n  checks -- yes --> proposal[Proposal]\n  checks -- no --> agent\n  proposal --> merge([Person merges])',
  sequence: 'sequenceDiagram\n  actor You\n  participant Chat\n  participant Agent\n  participant MT as MT compiler\n  You->>Chat: Add a rib in front of Rib 7\n  Chat->>Agent: plan_construction\n  Agent->>MT: preview\n  MT-->>Agent: 4 points, 4 lines\n  Agent-->>You: proposal to review',
};

function Diagrams({ projects, project, setProject, sourcePath, source, setNotice, setProblems, command, listed }) {
  const [saved, setSaved] = useState([]), [current, setCurrent] = useState({ kind: 'lifecycle' }), [text, setText] = useState(''), [name, setName] = useState(''), [note, setNote] = useState('');
  const refresh = useCallback(() => { if (project) api(`/api/diagrams?project=${encodeURIComponent(project)}`).then(result => setSaved(result.diagrams)).catch(() => setSaved([])); else setSaved([]); }, [project]);
  useEffect(refresh, [refresh]);
  const asked = useRef(0);
  const open = async next => {
    const mine = ++asked.current;   // only the newest choice may fill the editor
    setCurrent(next); setNote('');
    try {
      if (next.kind === 'lifecycle') { const text = (await api('/api/agentic/lifecycle')).mermaid; if (mine === asked.current) { setText(text); setName('agent-run-states'); } }
      else if (next.kind === 'history') { const text = (await api(`/api/versions/mermaid?project=${encodeURIComponent(project)}`)).mermaid; if (mine === asked.current) { setText(text); setName('version-history'); } }
      else if (next.kind === 'model') {
        const result = await api('/api/agentic/model-diagram', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source }) });
        if (mine !== asked.current) return;
        setText(result.mermaid); setName(`${sourcePath.split('/').pop().replace(/\.mt$/, '')}-dependencies`);
        setNote(`${result.nodes} objects, ${result.edges} links${result.truncated ? ' (the first 60 objects only)' : ''}. Arrows point from what is used to what uses it.`);
      } else if (next.kind === 'saved') { const text = (await api(`/api/diagrams/read?project=${encodeURIComponent(project)}&name=${encodeURIComponent(next.name)}`)).text; if (mine === asked.current) { setText(text); setName(next.name); } }
      else { setText(TEMPLATES[next.kind]); setName(`new-${next.kind}`); }
    } catch (failure) { setProblems([failure.message]); }
  };
  useEffect(() => { open({ kind: 'lifecycle' }); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const save = async () => {
    try { const result = await api('/api/diagrams/save', { method: 'POST', body: JSON.stringify({ project, name, text }) }); setSaved(result.diagrams); setNotice(result.done); }
    catch (failure) { setProblems([failure.message]); }
  };
  useCommand(command, listed, name => {   // the Diagrams ribbon tab
    if (name === 'save') { if (project) save(); else setNotice('Choose a project first.'); }
    else if (name === 'model' && !(sourcePath && source)) setNotice('Open a model first.');
    else if (name === 'history' && !projects.find(row => row.name === project)?.tracking) setNotice('Start a version history for this project first.');
    else if (['model', 'history', 'lifecycle', 'state', 'flow', 'sequence'].includes(name)) open({ kind: name });
  });
  const item = (key, label, next, disabled = false, title = '') => <li key={key}><button type="button" disabled={disabled} title={title} className={current.kind === next.kind && current.name === next.name ? 'selected' : ''} onClick={() => open(next)}>{label}</button></li>;
  return <div className="ag-pane ag-diagrams">
    <header className="ag-bar"><ProjectPicker projects={projects} project={project} onChange={setProject} />
      <form className="ag-inline" onSubmit={event => { event.preventDefault(); save(); }}>
        <input value={name} onChange={event => setName(event.target.value)} aria-label="Diagram name" />
        <button type="submit" className="button" disabled={!project || !text.trim() || !name.trim()} title={project ? `Saved as diagrams/${name}.mmd in ${project}, so it is versioned with the model` : 'Choose a project first'}><Save size={14} /> Save to project</button></form></header>
    <div className="ag-columns">
      <nav className="ag-diagram-list" aria-label="Diagrams">
        <h4>Drawn for you</h4><ul>
          {item('model', 'This model\'s dependencies', { kind: 'model' }, !sourcePath || !source, 'Open a model first')}
          {item('history', 'Version history', { kind: 'history' }, !projects.find(row => row.name === project)?.tracking, 'Start a version history first')}
          {item('lifecycle', 'Agent run states', { kind: 'lifecycle' })}</ul>
        <h4>New <InfoTip about="asking for a diagram">Ask the assistant for a diagram too: a reply with a <code>```mermaid</code> block is drawn in the chat.</InfoTip></h4><ul>{item('state', 'State chart', { kind: 'state' })}{item('flow', 'Flowchart', { kind: 'flow' })}{item('sequence', 'Sequence', { kind: 'sequence' })}</ul>
        <h4>Saved in {project || 'the project'}</h4><ul>{saved.length ? saved.map(row => item(row.name, row.name, { kind: 'saved', name: row.name })) : <li className="ag-muted">None yet</li>}</ul>
      </nav>
      <section className="ag-diagram-editor">
        <textarea value={text} onChange={event => setText(event.target.value)} spellCheck={false} aria-label="Mermaid text" />
        <div className="ag-diagram-preview">{note && <p className="ag-muted">{note}</p>}<MermaidView text={text} /></div>
      </section>
    </div>
  </div>;
}


export default function DiagramsPage({ sourcePath, project: chosen, setNotice, setProblems, command }) {
  const [projects, setProjects] = useState([]), [project, setProject] = useState(chosen || projectOf(sourcePath)), [source, setSource] = useState('');
  const [listed, setListed] = useState(false);   // the projects were asked for: with none, a template still opens (DOC-065)
  useEffect(() => { api('/api/versions').then(result => setProjects(result.projects || [])).catch(() => setProjects([])).finally(() => setListed(true)); }, []);
  useEffect(() => { const next = chosen || projectOf(sourcePath); if (next) setProject(next); }, [sourcePath, chosen]);   // the project chosen in the Documents list first (R2-U18)
  useEffect(() => {   // the saved text of the open model, for "This model's dependencies" (Documents is not handed the editor's text)
    let live = true;
    if (!sourcePath) { setSource(''); return undefined; }
    api('/api/library/source?path=' + encodeURIComponent(sourcePath)).then(file => live && setSource(file?.source || '')).catch(() => live && setSource(''));
    return () => { live = false; };
  }, [sourcePath]);
  return <div className="dc-diagrams ag-main"><Diagrams projects={projects} project={project} setProject={setProject} sourcePath={sourcePath} source={source}
    setNotice={setNotice} setProblems={setProblems} command={command} listed={listed} /></div>;
}
