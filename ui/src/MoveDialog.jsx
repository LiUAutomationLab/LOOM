import React, { useState } from 'react';
import { X } from 'lucide-react';
import { t } from './i18n/index.js';
import { foldersFor } from './projectFolders.js';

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
    <div className="modal-heading"><h2 id="move-title">{t('Move {stem} to a project', { stem: stem })}</h2><button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} disabled={working} onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <label className="field"><span>{t('File name')}</span><input aria-label={t('File name')} required autoFocus spellCheck={false} pattern="[A-Za-z_][A-Za-z0-9_]*" title={t('Letters, digits and _, starting with a letter')} value={name} onFocus={event => event.target.select()} onChange={event => setName(event.target.value)} /></label>
      <label className="field"><span>{t('Project')}</span><select aria-label={t('Project')} value={project} onChange={event => setProject(event.target.value)}><option value={NEW}>{t('New project…')}</option>{others.map(other => <option key={other} value={other}>{other}</option>)}</select></label>
      {project === NEW && <label className="field"><span>{t('Project name')}</span><input aria-label={t('New project name')} spellCheck={false} pattern="[A-Za-z_][A-Za-z0-9_]*" placeholder={name} title={t('Empty: the file\'s name')} value={projectName} onChange={event => setProjectName(event.target.value)} /></label>}
      <p className="ask-message">{draft ? t('Its drawings, builds and chats go with it.') : t('Its builds and chats go with it. Models that use it follow the new place.')}</p>
      {problem && <p role="alert" className="three-group-error">{problem}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={working} onClick={onClose}>{t('Cancel')}</button><button className="button primary" disabled={working}>{working ? t('Moving…') : t('Move')}</button></div>
  </form></div>;
}

/** Move a file to another folder of its own project (onMove takes the folder, '' for the top). */
export function MoveToFolder({ path, folders, onMove, onClose }) {
  const stem = path.split('/').pop().replace(/\.mt$/, ''), project = path.split('/')[1], choices = foldersFor(path, folders);
  const [folder, setFolder] = useState(choices[0]), [working, setWorking] = useState(false), [problem, setProblem] = useState('');
  const submit = async event => {
    event.preventDefault(); setWorking(true); setProblem('');
    try { await onMove(folder); onClose(); } catch (error) { setProblem(error.message); setWorking(false); }
  };
  return <div className="modal-backdrop"><form className="modal move-dialog" role="dialog" aria-modal="true" aria-labelledby="move-title" onSubmit={submit} onKeyDown={event => { if (event.key === 'Escape' && !working) onClose(); }}>
    <div className="modal-heading"><h2 id="move-title">{t('Move {stem} to a folder', { stem })}</h2><button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} disabled={working} onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <label className="field"><span>{t('Folder')}</span><select aria-label={t('Folder')} autoFocus value={folder} onChange={event => setFolder(event.target.value)}>{choices.map(name => <option key={name} value={name}>{name || t('{project} (top of the project)', { project })}</option>)}</select></label>
      <p className="ask-message">{t('Its builds and chats go with it. Models that use it follow the new place.')}</p>
      {problem && <p role="alert" className="three-group-error">{problem}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={working} onClick={onClose}>{t('Cancel')}</button><button className="button primary" disabled={working}>{working ? t('Moving…') : t('Move')}</button></div>
  </form></div>;
}
