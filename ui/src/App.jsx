import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Box, Code2, ExternalLink, FileInput, FilePlus2, FolderPlus, Network, PanelTopClose, SlidersHorizontal, Trash2, Wrench, X } from 'lucide-react';
import LibraryPanel from './LibraryPanel.jsx';
import { canonicalSourcePath } from './libraryTree.js';
import LibraryWorkspace from './LibraryWorkspace.jsx';
import VersionBadge from './VersionBadge.jsx';
import ReleaseHistory from './ReleaseHistory.jsx';
import { api } from './model.js';
import usePopoutWindows from './usePopoutWindows.js';

const INITIAL_SOURCE = `MT NewModel {
  descriptor { usage Template; }
  methodSignature {
    value Length length source configuration.length;
    output Line line source algorithm.baseline.line;
  }
  configuration { parameter Length length default 1 m; }
  algorithm {
    module Geometry.Curves.LineAlongX baseline;
    baseline.length = inputs.length;
  }
}`;

const projectOptions = projects => projects.map(project => <option key={project.project_id} value={project.project_id}>
  {project.display_name}{projects.some(other => other !== project && other.display_name === project.display_name) ? ` · ${project.name}` : ''}
</option>);

export default function App() {
  const popouts = usePopoutWindows();
  const [sourcePath, setSourcePath] = useState('User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt');
  const [tab, setTab] = useState('recipe'), [rightPanel, setRightPanel] = useState('inspector');
  const [collapsed, setCollapsed] = useState(false), [notice, setNotice] = useState(''), [problems, setProblems] = useState([]);
  const [createOpen, setCreateOpen] = useState(false), [creating, setCreating] = useState(false);
  const [projectOpen, setProjectOpen] = useState(false), [projectCreating, setProjectCreating] = useState(false);
  const [importOpen, setImportOpen] = useState(false), [importing, setImporting] = useState(false);
  const [projects, setProjects] = useState([]), [newProject, setNewProject] = useState('');
  const [entries, setEntries] = useState([]), [sourceReload, setSourceReload] = useState(0);
  const [fileProject, setFileProject] = useState(''), [newFileName, setNewFileName] = useState('NewModel.mt');
  const [newSource, setNewSource] = useState(INITIAL_SOURCE);
  const [importProject, setImportProject] = useState(''), [importName, setImportName] = useState('ImportedAircraft');
  const [importFile, setImportFile] = useState(null);
  const [deleteDialog, setDeleteDialog] = useState(null), [deleting, setDeleting] = useState(false), [deleteError, setDeleteError] = useState('');
  const [folderConfirmation, setFolderConfirmation] = useState('');
  const [renameDialog, setRenameDialog] = useState(null), [renaming, setRenaming] = useState(false);
  const [renameError, setRenameError] = useState('');
  const dirtyRef = useRef(false);
  const libraryBeforeKnowledge = useRef(null);
  useEffect(() => {
    const mobile = window.matchMedia('(max-width: 680px)');
    const resize = event => { if (event.matches) setCollapsed(true); };
    mobile.addEventListener('change', resize);
    return () => mobile.removeEventListener('change', resize);
  }, []);
  useEffect(() => {
    const refresh = () => api('/api/library').then(data => {
      setProjects(data.project_entries || []);
      setEntries(data.entries || []);
      setSourcePath(current=>canonicalSourcePath(current,data.project_entries||[]));
    }).catch(error => setProblems([error.message]));
    refresh(); window.addEventListener('mt-library-changed', refresh);
    return () => window.removeEventListener('mt-library-changed', refresh);
  }, []);
  const onDirtyChange = useCallback(value => { dirtyRef.current = value; }, []);
  useEffect(() => {
    const warn = event => {
      if (!dirtyRef.current) return;
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, []);
  const changeTab = next => {
    if (next === 'knowledge' && tab !== 'knowledge') {
      libraryBeforeKnowledge.current = collapsed;
      setCollapsed(true);
    } else if (tab === 'knowledge' && next !== 'knowledge' && libraryBeforeKnowledge.current !== null) {
      setCollapsed(libraryBeforeKnowledge.current);
      libraryBeforeKnowledge.current = null;
    }
    setTab(next);
  };
  const activateTab = next => {
    if (popouts.targets[`view:${next}`]) popouts.focus(`view:${next}`);
    else changeTab(next);
  };
  const toggleViewPopout = (mode, label) => {
    const id = `view:${mode}`;
    if (popouts.targets[id]) { popouts.close(id); changeTab(mode); return; }
    if (!popouts.open(id, label)) { setProblems(['Your browser blocked the pop-out window. Allow pop-ups for this local app and try again.']); return; }
    if (tab === mode) changeTab(['recipe', 'three', 'source', 'configure', 'knowledge'].find(item => item !== mode && !popouts.targets[`view:${item}`]) || mode);
  };
  const toggleDockPopout = () => {
    if (popouts.targets.dock) popouts.close('dock');
    else if (!popouts.open('dock', 'Workspace panels')) setProblems(['Your browser blocked the pop-out window. Allow pop-ups for this local app and try again.']);
  };
  const togglePanelPopout = (panel, label) => {
    const id = `panel:${panel}`;
    if (popouts.targets[id]) { popouts.close(id); setRightPanel(panel); return; }
    if (popouts.targets.dock) popouts.close('dock');
    if (!popouts.open(id, label)) { setProblems(['Your browser blocked the pop-out window. Allow pop-ups for this local app and try again.']); return; }
    if (rightPanel === panel) setRightPanel(panel === 'inspector' ? 'product' : 'inspector');
  };
  const open = (path, mode = tab) => {
    path=canonicalSourcePath(path,projects);
    if (path !== sourcePath && dirtyRef.current && !window.confirm('Discard unsaved MT changes?')) return;
    if (path !== sourcePath) dirtyRef.current = false;
    setSourcePath(path); changeTab(mode); setNotice(''); setProblems([]);
    if (window.innerWidth < 680) setCollapsed(true);
  };
  const create = async event => {
    event.preventDefault();
    if (dirtyRef.current && !window.confirm('Discard unsaved MT changes?')) return;
    setCreating(true); setProblems([]);
    try {
      if (!/^[A-Za-z_]\w*\.mt$/.test(newFileName)) throw new Error('Choose a valid .mt filename');
      const destination = projects.find(row => row.project_id === fileProject);
      if (fileProject && !destination) throw new Error('Choose an existing destination project');
      const project = destination?.name || newFileName.slice(0, -3);
      const path = `User Library/${project}/${newFileName}`;
      const result = await api('/api/library/create', { method: 'POST', body: JSON.stringify({
        source_path: path, source: newSource, create_project: !fileProject, allow_duplicate: true,
      }) });
      dirtyRef.current = false;
      open(result.entry.source_path); setCreateOpen(false); setFileProject('');
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: fileProject ? null : result.entry.project, created_source_path: result.entry.source_path } }));
      setNotice('Created ' + result.entry.source_path + '.');
    } catch (error) { setProblems(error.problems || [error.message]); }
    finally { setCreating(false); }
  };
  const createProject = async event => {
    event.preventDefault(); setProjectCreating(true); setProblems([]);
    try {
      const result = await api('/api/library/projects', { method: 'POST', body: JSON.stringify({ name: newProject.trim() }) });
      setProjects(rows => [...rows.filter(row => row.project_id !== result.project_id), result]);
      setProjectOpen(false); setNewProject(''); setFileProject(result.project_id); setImportProject(result.project_id);
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.name } }));
      setNotice('Created project ' + result.display_name + '.');
      setCreateOpen(true);
    } catch (error) { setProblems(error.problems || [error.message]); }
    finally { setProjectCreating(false); }
  };
  const importCpacs = async event => {
    event.preventDefault();
    if (dirtyRef.current && !window.confirm('Discard unsaved MT changes?')) return;
    if (!importFile) { setProblems(['Choose a CPACS XML file']); return; }
    setImporting(true); setProblems([]);
    try {
      if (importFile.size > 6_000_000) throw new Error('CPACS file must be smaller than 6 MB');
      const result = await api('/api/library/import/cpacs', { method: 'POST', body: JSON.stringify({
        project_id: importProject, class_name: importName.trim(), source_name: importFile.name, xml: await importFile.text(), allow_duplicate: true,
      }) });
      dirtyRef.current = false;
      open(result.source_path); setImportOpen(false); setImportFile(null); setImportProject('');
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.created_project, created_source_path: result.source_path } }));
      setNotice(`Imported ${result.counts.wings} wing(s), ${result.counts.fuselages} fuselage(s), ${result.counts.points} points, ${result.counts.lines} lines.${result.warnings.length ? ' ' + result.warnings.join(' ') : ''}`);
    } catch (error) { setProblems(error.problems || [error.message]); }
    finally { setImporting(false); }
  };
  const requestRename = async target => {
    setRenameError('');
    try {
      if (target.projectId) {
        setRenameDialog(target);
      } else {
        if (target.path === sourcePath && dirtyRef.current) throw new Error('Save or discard the MT draft before renaming it.');
        const file = await api('/api/library/source?path=' + encodeURIComponent(target.path));
        setRenameDialog({ ...target, label: file.entry.display_name, contentHash: file.content_hash });
      }
    } catch (error) { setProblems([error.message]); }
  };
  const rename = async event => {
    event.preventDefault();
    const { path, projectId, label, contentHash } = renameDialog;
    if (!projectId && path === sourcePath && dirtyRef.current) {
      setRenameError('Save or discard the MT draft before renaming it.');
      return;
    }
    setRenaming(true); setRenameError('');
    try {
      await api('/api/library/rename', { method: 'POST', body: JSON.stringify({
        display_name: label, ...(projectId ? { project_id: projectId } : { source_path: path, content_hash: contentHash }),
      }) });
      if (!projectId && path === sourcePath) setSourceReload(value => value + 1);
      window.dispatchEvent(new CustomEvent('mt-library-changed'));
      setRenameDialog(null); setProblems([]); setNotice(`Renamed to ${label.trim()}.`);
    } catch (error) { setRenameError(error.message); }
    finally { setRenaming(false); }
  };
  const requestDelete = async path => {
    setDeleteError('');
    try {
      const file = await api('/api/library/source?path=' + encodeURIComponent(path));
      setDeleteDialog({ kind: 'file', path, name: file.entry.name, contentHash: file.content_hash });
    } catch (error) { setProblems([error.message]); }
  };
  const requestDeleteFolder = async path => {
    setDeleteError(''); setFolderConfirmation('');
    try {
      const folder = await api('/api/library/folder?path=' + encodeURIComponent(path));
      setDeleteDialog({ kind: 'folder', path: folder.source_path, name: folder.name, contentHash: folder.content_hash,
        mtFileCount: folder.mt_file_count, otherFileCount: folder.other_file_count, directoryCount: folder.directory_count });
    } catch (error) { setProblems([error.message]); }
  };
  const deleteItem = async event => {
    event.preventDefault();
    if (!deleteDialog) return;
    setDeleting(true); setDeleteError('');
    try {
      const { kind, path } = deleteDialog;
      await api(kind === 'folder' ? '/api/library/folder/delete' : '/api/library/delete', { method: 'POST', body: JSON.stringify({
        source_path: path, content_hash: deleteDialog.contentHash, ...(kind === 'folder' ? { confirm_name: folderConfirmation } : {}),
      }) });
      setDeleteDialog(null);
      if (sourcePath === path || (kind === 'folder' && sourcePath.startsWith(path + '/'))) {
        dirtyRef.current = false;
        setSourcePath('');
        const { entries } = await api('/api/library').catch(() => ({ entries: [] }));
        const project = path.split('/')[1];
        const next = entries.find(row => row.source_path !== path && row.project === project)
          || entries.find(row => row.source_path !== path && row.library_group === 'User Library')
          || entries.find(row => row.source_path !== path);
        setSourcePath(next?.source_path || '');
      }
      window.dispatchEvent(new CustomEvent('mt-library-changed'));
      setProblems([]); setNotice(`Deleted ${kind === 'folder' ? 'folder ' : ''}${path}.`);
    } catch (error) { setDeleteError(error.message); }
    finally { setDeleting(false); }
  };
  const selectedEntry = entries.find(entry => entry.source_path === sourcePath);
  return <div className="app-shell">
    <header className="topbar">
      <div className="brand" title="LOOM — Language for Object-Oriented Modelling"><picture>
        <source media="(max-width: 900px)" srcSet="/loom-icon.svg" />
        <img src="/loom-logo.svg" alt="LOOM — Language for Object-Oriented Modelling" />
      </picture></div>
      <div className="current-product versioned-product"><strong title={sourcePath}>{selectedEntry?.display_name || sourcePath.split('/').pop()?.replace(/\.mt$/, '') || 'LOOM'}</strong><VersionBadge /></div>
      <div className="topbar-actions">
        <ReleaseHistory />
        {popouts.targets.dock && <button className="button secondary" onClick={() => popouts.close('dock')} title="Dock workspace panels"><PanelTopClose size={16} /><span>Dock panels</span></button>}
        <button className="button secondary" onClick={() => setProjectOpen(true)} title="New project"><FolderPlus size={16} /><span>New project</span></button>
        <button className="button" onClick={() => setCreateOpen(true)} title="New MT file"><FilePlus2 size={16} /><span>New MT file</span></button>
        <button className="button" onClick={() => setImportOpen(true)} title="Import CPACS"><FileInput size={16} /><span>Import CPACS</span></button>
      </div>
    </header>
    <nav className="tabs" aria-label="Modelling views">{[['recipe', 'Node modeller', Wrench], ['three', '3D', Box], ['source', 'MT source', Code2], ['configure', 'Configure', SlidersHorizontal], ['knowledge', 'Knowledge graph', Network]].map(([mode, label, Icon]) =>
      <div className="tab-slot" key={mode}><button className={tab === mode ? 'active' : ''} onClick={() => activateTab(mode)}><Icon size={16} />{label}</button>
        <button className="tab-popout" title={popouts.targets[`view:${mode}`] ? `Dock ${label}` : `Pop out ${label}`} aria-label={popouts.targets[`view:${mode}`] ? `Dock ${label}` : `Pop out ${label}`} onClick={() => toggleViewPopout(mode, label)}>
          {popouts.targets[`view:${mode}`] ? <PanelTopClose size={13} /> : <ExternalLink size={13} />}</button></div>)}</nav>
    <div className={`studio-body mt-workspace ${collapsed ? 'library-collapsed' : ''}`}>
      <LibraryPanel selectedPath={sourcePath} collapsed={collapsed} onToggle={() => setCollapsed(value => !value)}
        onSelect={entry => open(entry.source_path)} onSource={path => open(path, 'source')} onDelete={requestDelete} onDeleteFolder={requestDeleteFolder} onRename={requestRename} />
      <div className="studio-content">{sourcePath ? <LibraryWorkspace key={`${sourcePath}:${sourceReload}`} sourcePath={sourcePath} mode={tab} popoutTargets={popouts.targets} onDockPopout={toggleDockPopout} onPanelPopout={togglePanelPopout} onPanelDock={panel => { popouts.close(`panel:${panel}`); setRightPanel(panel); }} onViewDock={mode => { popouts.close(`view:${mode}`); changeTab(mode); }} onViewFocus={mode => popouts.focus(`view:${mode}`)}
        rightPanel={rightPanel} onRightPanelChange={panel => popouts.targets[`panel:${panel}`] ? popouts.focus(`panel:${panel}`) : setRightPanel(panel)} setNotice={setNotice} setProblems={setProblems}
        onDirtyChange={onDirtyChange} onShowSource={() => changeTab('source')} onShowNode={() => changeTab('recipe')} onOpenSource={path => open(path)} onDelete={requestDelete} /> : <div className="library-message">No MT files in the library.</div>}</div>
    </div>
    {projectOpen && <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="new-project-title" onSubmit={createProject}>
      <div className="modal-heading"><h2 id="new-project-title">New project</h2><button type="button" className="icon-button" title="Close" disabled={projectCreating} onClick={() => setProjectOpen(false)}><X size={16} /></button></div>
      <div className="modal-body"><label className="field"><span>Project name</span><input aria-label="Project name" required maxLength={120} value={newProject} onChange={event => setNewProject(event.target.value)} /></label></div>
      <div className="modal-actions"><button type="button" className="button" disabled={projectCreating} onClick={() => setProjectOpen(false)}>Cancel</button><button className="button primary" disabled={projectCreating}>{projectCreating ? 'Creating...' : 'Create project'}</button></div>
    </form></div>}
    {createOpen && <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="new-mt-title" onSubmit={create}>
      <div className="modal-heading"><h2 id="new-mt-title">New MT file</h2><button type="button" className="icon-button" title="Close" disabled={creating} onClick={() => setCreateOpen(false)}><X size={16} /></button></div>
      <div className="modal-body">
        <label className="field"><span>MT file</span><input type="file" accept=".mt,text/plain" aria-label="Open MT file" onChange={async event => {
          const file = event.target.files?.[0]; if (!file) return;
          setNewSource(await file.text()); setNewFileName(file.name);
        }} /></label>
        <label className="field"><span>Destination</span><select aria-label="MT file project" value={fileProject} onChange={event => setFileProject(event.target.value)}><option value="">New project</option>{projectOptions(projects)}</select></label>
        <label className="field"><span>Filename</span><input aria-label="New MT filename" required pattern="[A-Za-z_][A-Za-z0-9_]*\.mt" value={newFileName} onChange={event => {
          const name = event.target.value; setNewFileName(name);
          if (/^[A-Za-z_]\w*\.mt$/.test(name)) setNewSource(source => source.replace(/^MT\s+[A-Za-z_]\w*/, `MT ${name.slice(0, -3)}`));
        }} /></label>
        <label className="field"><span>MT source</span><textarea className="product-mt-editor" aria-label="New MT source" required spellCheck={false} value={newSource} onChange={event => setNewSource(event.target.value)} /></label>
      </div>
      <div className="modal-actions"><button type="button" className="button" disabled={creating} onClick={() => setCreateOpen(false)}>Cancel</button><button className="button primary" disabled={creating}>{creating ? 'Creating...' : 'Create MT file'}</button></div>
    </form></div>}
    {importOpen && <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="import-cpacs-title" onSubmit={importCpacs}>
      <div className="modal-heading"><h2 id="import-cpacs-title">Import CPACS</h2><button type="button" className="icon-button" title="Close" disabled={importing} onClick={() => setImportOpen(false)}><X size={16} /></button></div>
      <div className="modal-body">
        <label className="field"><span>Destination</span><select aria-label="Import project" value={importProject} onChange={event => setImportProject(event.target.value)}><option value="">New project</option>{projectOptions(projects)}</select></label>
        <label className="field"><span>CPACS XML</span><input type="file" accept=".xml,text/xml,application/xml" aria-label="CPACS XML file" required onChange={event => setImportFile(event.target.files?.[0] || null)} /></label>
        <label className="field"><span>MT class name</span><input aria-label="Imported MT class name" required pattern="[A-Za-z_][A-Za-z0-9_]*" value={importName} onChange={event => setImportName(event.target.value)} /></label>
      </div>
      <div className="modal-actions"><button type="button" className="button" disabled={importing} onClick={() => setImportOpen(false)}>Cancel</button><button className="button primary" disabled={importing}>{importing ? 'Importing...' : 'Import wireframe'}</button></div>
    </form></div>}
    {renameDialog && <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="rename-title" onSubmit={rename}>
      <div className="modal-heading"><h2 id="rename-title">Rename {renameDialog.projectId ? 'project' : 'MT'}</h2><button type="button" className="icon-button" title="Close" disabled={renaming} onClick={() => setRenameDialog(null)}><X size={16} /></button></div>
      <div className="modal-body">
        <label className="field"><span>Display name</span><input autoFocus required maxLength={120} value={renameDialog.label} onChange={event => setRenameDialog({ ...renameDialog, label: event.target.value })} /></label>
        <div className="library-path">{renameDialog.path}</div>
        {renameError && <p role="alert" className="three-group-error">{renameError}</p>}
      </div>
      <div className="modal-actions"><button type="button" className="button" disabled={renaming} onClick={() => setRenameDialog(null)}>Cancel</button><button className="button primary" disabled={renaming}>Rename</button></div>
    </form></div>}
    {deleteDialog && <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="delete-mt-title" onSubmit={deleteItem}>
      <div className="modal-heading"><h2 id="delete-mt-title">Delete {deleteDialog.kind === 'folder' ? `folder ${deleteDialog.name}` : `${deleteDialog.name}.mt` }?</h2><button type="button" className="icon-button" title="Close" disabled={deleting} onClick={() => setDeleteDialog(null)}><X size={16} /></button></div>
      <div className="modal-body"><div className="library-path">{deleteDialog.path}</div>
        {deleteDialog.kind === 'folder' && <><p>{deleteDialog.mtFileCount} MT files, {deleteDialog.otherFileCount} other files, {deleteDialog.directoryCount} subfolders will be removed.</p>
          <label className="field"><span>Type {deleteDialog.name} to confirm</span><input aria-label="Confirm folder name" required value={folderConfirmation} onChange={event => setFolderConfirmation(event.target.value)} /></label></>}
        {(sourcePath === deleteDialog.path || (deleteDialog.kind === 'folder' && sourcePath.startsWith(deleteDialog.path + '/'))) && dirtyRef.current && <p>Unsaved changes in the open file will be lost.</p>}
        {deleteError && <p role="alert" className="three-group-error">{deleteError}</p>}</div>
      <div className="modal-actions"><button type="button" className="button" disabled={deleting} onClick={() => setDeleteDialog(null)}>Cancel</button><button className="button primary" disabled={deleting || (deleteDialog.kind === 'folder' && folderConfirmation !== deleteDialog.name)}><Trash2 size={15} />{deleting ? 'Deleting...' : `Delete ${deleteDialog.kind}`}</button></div>
    </form></div>}
    {(notice || problems.length > 0) && <div className={`toast ${problems.length ? 'error' : 'success'}`}>{problems.length ? problems.map(problem => <div key={problem}>{problem}</div>) : notice}</div>}
  </div>;
}
