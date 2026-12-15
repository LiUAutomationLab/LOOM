import React, { useState } from 'react';
import { X } from 'lucide-react';

const NEW = '';   // the select's value for a project that is made by the move

// Move a draft, or a project's file, into a project: a new one or one that is there (studio_drafts.move). Its drawings, builds and chats go with it.
export default function MoveDialog({ path, projects, draft, onMove, onClose }) {
  const stem = path.split('/').pop().replace(/\.mt$/, ''), origin = path.split('/')[1];
  const others = projects.filter(name => name !== origin);
  const [project, setProject] = useState(NEW), [projectName, setProjectName] = useState(''), [name, setName] = useState(stem);
  const [working, setWorking] = useState(false), [problem, setProblem] = useState('');
  const submit = async event => {
    event.preventDefault(); setWorking(true); setProblem('');
    try { await onMove({ project: project || projectName.trim() || name.trim(), new_project: project === NEW, new_name: name.trim() }); onClose(); }
    catch (error) { setProblem(error.message); setWorking(false); }
  };
  return <div className="modal-backdrop"><form className="modal move-dialog" role="dialog" aria-modal="true" aria-labelledby="move-title" onSubmit={submit} onKeyDown={event => { if (event.key === 'Escape' && !working) onClose(); }}>
    <div className="modal-heading"><h2 id="move-title">Move {stem} to a project</h2><button type="button" className="icon-button" title="Close" aria-label="Close" disabled={working} onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <label className="field"><span>File name</span><input aria-label="File name" required autoFocus spellCheck={false} pattern="[A-Za-z_][A-Za-z0-9_]*" title="Letters, digits and _, starting with a letter" value={name} onFocus={event => event.target.select()} onChange={event => setName(event.target.value)} /></label>
      <label className="field"><span>Project</span><select aria-label="Project" value={project} onChange={event => setProject(event.target.value)}><option value={NEW}>New project…</option>{others.map(other => <option key={other} value={other}>{other}</option>)}</select></label>
      {project === NEW && <label className="field"><span>Project name</span><input aria-label="New project name" spellCheck={false} pattern="[A-Za-z_][A-Za-z0-9_]*" placeholder={name} title="Empty: the file's name" value={projectName} onChange={event => setProjectName(event.target.value)} /></label>}
      <p className="ask-message">{draft ? 'Its drawings, builds and chats go with it.' : 'Its builds and chats go with it. Models that use it follow the new place.'}</p>
      {problem && <p role="alert" className="three-group-error">{problem}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={working} onClick={onClose}>Cancel</button><button className="button primary" disabled={working}>{working ? 'Moving…' : 'Move'}</button></div>
  </form></div>;
}
