import React, { useCallback, useEffect, useRef, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { PageActions } from './PageHead.jsx';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import ProjectNotes from '../chat/ProjectNotes.jsx';
import SuggestedFacts, { FactUpkeep } from './SuggestedFacts.jsx';
import { limitText } from './BriefTab.jsx';
import { t } from '../i18n/index.js';

// The Project page: what every assistant knows about this project, in one place (harness/project_memory.py). The standing instructions and
// remembered facts are the Chat's notes (edited here or in the Chat); the Brief and the rules are read here and edited on the Brief page.
// The Chat and the design agent both read all of it before they propose; harness/guards.py refuses a change that breaks a rule.
export default function ProjectPage({ projects, project, setProject, Picker, setProblems }) {
  const [data, setData] = useState(null);
  const [notesVersion, setNotesVersion] = useState(0);   // an accepted suggestion, a merge or a forget changes the remembered facts: read again
  const onError = useCallback(message => setProblems([message]), [setProblems]);   // one function for the page's life: an inline one re-ran the children's loads and wiped a PROJECT.md edit (audit AW-004)
  useEffect(() => {
    if (!project) { setData(null); return undefined; }
    let live = true;
    setData(null);
    api(`/api/harness/project-memory?project=${encodeURIComponent(project)}`).then(result => live && setData(result)).catch(failure => live && setProblems([failure.message]));
    return () => { live = false; };
  }, [project, setProblems]);
  const openBrief = () => runAction('agentic:brief');
  if (!project) return <div className="ag-pane"><PageActions><Picker projects={projects} project={project} onChange={setProject} /></PageActions><p className="ag-muted">{t('Open a model from a User Library project, or choose a project.')}</p></div>;
  return <div className="ag-pane ag-project-page">
    <PageActions><Picker projects={projects} project={project} onChange={setProject} /></PageActions>
    <section>
      <ProjectFile project={project} onError={onError} />
    </section>
    <section>
      <ProjectNotes project={project} version={notesVersion} onError={onError} />
      <FactUpkeep project={project} version={notesVersion} onChanged={() => setNotesVersion(version => version + 1)} onError={onError} />
    </section>
    <SuggestedFacts project={project} onAccepted={() => setNotesVersion(version => version + 1)} onError={onError} />
    {!data ? <p className="ag-muted">{t('Reading the Brief and the rules…')}</p> : <>
      {data.problems?.length > 0 && <p className="ag-warning">{data.problems.join(' ')}</p>}
      <section>
        <h3>{t('Brief')} <small className="ag-muted">{data.requirements.length} requirement{data.requirements.length === 1 ? '' : 's'}</small> <button type="button" className="pr-link" onClick={openBrief}>{t('Edit on the Brief page')}</button></h3>
        {data.requirements.length === 0 ? <p className="ag-muted">{t('No requirements yet.')}</p>
          : <ul className="br-notes">{data.requirements.map(row => <li key={row.id}><span><b>{row.id}</b> {row.title}: {row.quantity} {limitText(row)} <small className="ag-muted">{row.priority}</small></span></li>)}</ul>}
      </section>
      <section>
        <h3>{t('Rules')} <button type="button" className="pr-link" onClick={openBrief}>{t('Edit on the Brief page')}</button></h3>
        <h4>{t('Protected values')}</h4>
        {data.protected.length === 0 ? <p className="ag-muted">{t('None. Any value can be changed by an assistant\'s proposal.')}</p>
          : <ul className="br-notes">{data.protected.map((row, index) => <li key={index}><span><code>{row.pattern}</code>{row.forbid ? ` (only ${row.forbid.join(', ')})` : ''}{row.reason ? ` — ${row.reason}` : ''}</span></li>)}</ul>}
        <h4>{t('Allowed engagements')}</h4>
        {data.allow.length === 0 ? <p className="ag-muted">{t('None.')}</p>
          : <ul className="br-notes">{data.allow.map((row, index) => <li key={index}><span><code>{row.a}</code> with <code>{row.b}</code>{row.reason ? ` — ${row.reason}` : ''}</span></li>)}</ul>}
        <h4>{t('Rejected before')}</h4>
        {data.lessons.length === 0 ? <p className="ag-muted">{t('Nothing yet. When you reject a proposal you can ask for it to be remembered.')}</p>
          : <ul className="br-notes">{data.lessons.map(row => <li key={row.id}><span>{row.pattern}{row.reason ? ` — because ${row.reason}` : ''}</span></li>)}</ul>}
      </section>
    </>}
  </div>;
}

// The project's PROJECT.md (harness/project_file.py): standing rules in a plain file beside the model, read by the Chat, agent runs and
// the drawing reader on every turn. Only a person writes it, here; no agent tool does. It sits beside the Chat's standing instructions.
export function ProjectFile({ project, onError }) {
  const [file, setFile] = useState(null);
  const [draft, setDraft] = useState(null);   // the text being edited, or null when only shown
  const [saving, setSaving] = useState(false);
  const report = useRef(onError);
  report.current = onError;
  useEffect(() => {   // read on a project change only: the draft being edited survives a re-render of the page
    let live = true;
    setFile(null); setDraft(null);
    api(`/api/harness/project-file?project=${encodeURIComponent(project)}`).then(value => live && setFile(value)).catch(failure => live && report.current(failure.message));
    return () => { live = false; };
  }, [project]);
  const save = async () => {
    setSaving(true);
    try { setFile(await api('/api/harness/project-file/save', { method: 'POST', body: JSON.stringify({ project, text: draft, base: file.hash ?? '' }) })); setDraft(null); }
    catch (failure) { onError(failure.message); }
    finally { setSaving(false); }
  };
  if (!file) return <><h3>PROJECT.md</h3><p className="ag-muted">Reading PROJECT.md…</p></>;
  return <>
    <h3>PROJECT.md <small className="ag-muted">harness/PROJECT.md</small>{draft === null && file.exists && <button type="button" className="pr-link" onClick={() => setDraft(file.text)}>{t('Edit')}</button>}</h3>
    {draft !== null ? <>
      <textarea aria-label={`PROJECT.md for ${project}`} className="ag-project-file" rows={14} value={draft} onChange={event => setDraft(event.target.value)} spellCheck />
      <p className="ag-muted">{t('{length} characters; assistants read the first {limit}.', { length: draft.length, limit: file.limit })}</p>
      <button type="button" className="button" disabled={saving} onClick={save}>{saving ? t('Saving…') : 'Save PROJECT.md'}</button>{' '}
      <button type="button" className="pr-link" disabled={saving} onClick={() => setDraft(null)}>{t('Cancel')}</button>
    </> : file.exists ? <>
      <pre className="ag-project-file">{file.text}</pre>
      {file.cut && <p className="ag-warning">{t('Longer than {limit} characters: assistants read only the first {limit2}.', { limit: file.limit, limit2: file.limit })}</p>}
    </> : <>
      <p className="ag-muted">No PROJECT.md yet. <InfoTip about="PROJECT.md">It holds standing rules for this project in a plain file (like AGENTS.md for coding agents), read by every assistant on every turn and kept in Versions with the project.</InfoTip></p>
      <button type="button" className="pr-link" onClick={() => setDraft(file.template)}>Create PROJECT.md</button>
    </>}
  </>;
}
