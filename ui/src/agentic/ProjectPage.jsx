import React, { useEffect, useState } from 'react';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import ProjectNotes from '../chat/ProjectNotes.jsx';
import { limitText } from './BriefTab.jsx';

// The Project page: what every assistant knows about this project, in one place (harness/project_memory.py). The standing instructions and
// remembered facts are the Chat's notes (edited here or in the Chat); the Brief and the rules are read here and edited on the Brief page.
// The Chat and the design agent both read all of it before they propose; harness/guards.py refuses a change that breaks a rule.
export default function ProjectPage({ projects, project, setProject, Picker, setProblems }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    if (!project) { setData(null); return undefined; }
    let live = true;
    setData(null);
    api(`/api/harness/project-memory?project=${encodeURIComponent(project)}`).then(result => live && setData(result)).catch(failure => live && setProblems([failure.message]));
    return () => { live = false; };
  }, [project, setProblems]);
  const openBrief = () => runAction('agentic:brief');
  if (!project) return <div className="ag-pane"><Picker projects={projects} project={project} onChange={setProject} /><p className="ag-muted">Open a model from a User Library project, or choose a project.</p></div>;
  return <div className="ag-pane ag-project">
    <header className="ag-bar"><Picker projects={projects} project={project} onChange={setProject} /></header>
    <p className="ag-muted">Everything here is read by the Chat and by agent runs before they propose a change in {project}. The rules are also enforced: a change that touches a protected value is refused, whichever assistant made it.</p>
    <section>
      <ProjectNotes project={project} onError={message => setProblems([message])} />
    </section>
    {!data ? <p className="ag-muted">Reading the Brief and the rules…</p> : <>
      {data.problems?.length > 0 && <p className="ag-warning">{data.problems.join(' ')}</p>}
      <section>
        <h3>Brief <small className="ag-muted">{data.requirements.length} requirement{data.requirements.length === 1 ? '' : 's'}</small> <button type="button" className="pr-link" onClick={openBrief}>Edit on the Brief page</button></h3>
        {data.requirements.length === 0 ? <p className="ag-muted">No requirements yet.</p>
          : <ul className="br-notes">{data.requirements.map(row => <li key={row.id}><span><b>{row.id}</b> {row.title}: {row.quantity} {limitText(row)} <small className="ag-muted">{row.priority}</small></span></li>)}</ul>}
      </section>
      <section>
        <h3>Rules <button type="button" className="pr-link" onClick={openBrief}>Edit on the Brief page</button></h3>
        <h4>Protected values</h4>
        {data.protected.length === 0 ? <p className="ag-muted">None. Any value can be changed by an assistant's proposal.</p>
          : <ul className="br-notes">{data.protected.map((row, index) => <li key={index}><span><code>{row.pattern}</code>{row.forbid ? ` (only ${row.forbid.join(', ')})` : ''}{row.reason ? ` — ${row.reason}` : ''}</span></li>)}</ul>}
        <h4>Allowed engagements</h4>
        {data.allow.length === 0 ? <p className="ag-muted">None.</p>
          : <ul className="br-notes">{data.allow.map((row, index) => <li key={index}><span><code>{row.a}</code> with <code>{row.b}</code>{row.reason ? ` — ${row.reason}` : ''}</span></li>)}</ul>}
        <h4>Rejected before</h4>
        {data.lessons.length === 0 ? <p className="ag-muted">Nothing yet. When you reject a proposal you can ask for it to be remembered.</p>
          : <ul className="br-notes">{data.lessons.map(row => <li key={row.id}><span>{row.pattern}{row.reason ? ` — because ${row.reason}` : ''}</span></li>)}</ul>}
      </section>
    </>}
  </div>;
}
