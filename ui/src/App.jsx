import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Box, Code2, GitBranch, Plus, Wrench, X } from 'lucide-react';
import LibraryPanel from './LibraryPanel.jsx';
import LibraryWorkspace from './LibraryWorkspace.jsx';
import { api } from './model.js';

const INITIAL_SOURCE = `MT NewModel {
  descriptor { version "0.4"; usage Instance; }
  configuration { parameter Length length default 1 m; }
  geometryObjects {
    object Point start { origin Derived; }
    object Point end { origin Derived; }
    object Line axis { origin Derived; }
  }
  geometryMethods {
    geometryObjects.start = module Geometry.Points.PointXYZ { x = 0 m; y = 0 m; z = 0 m; };
    geometryObjects.end = module Geometry.Points.PointXYZ { x = configuration.length; y = 0 m; z = 0 m; };
    geometryObjects.axis = module Geometry.Curves.TwoPointLine { startPoint = geometryObjects.start; endPoint = geometryObjects.end; };
  }
}`;

export default function App() {
  const [sourcePath, setSourcePath] = useState('Sandbox/DescriptorReview/ThreeSectionWing.mt');
  const [tab, setTab] = useState('recipe'), [rightPanel, setRightPanel] = useState('inspector');
  const [collapsed, setCollapsed] = useState(false), [notice, setNotice] = useState(''), [problems, setProblems] = useState([]);
  const [createOpen, setCreateOpen] = useState(false), [creating, setCreating] = useState(false);
  const [newPath, setNewPath] = useState('UserClasses/NewModel.mt'), [newSource, setNewSource] = useState(INITIAL_SOURCE);
  const dirtyRef = useRef(false);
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
  const open = (path, mode = 'recipe') => {
    if (path !== sourcePath && dirtyRef.current && !window.confirm('Discard unsaved MT changes?')) return;
    if (path !== sourcePath) dirtyRef.current = false;
    setSourcePath(path); setTab(mode); setNotice(''); setProblems([]);
    if (window.innerWidth < 680) setCollapsed(true);
  };
  const create = async event => {
    event.preventDefault();
    if (dirtyRef.current && !window.confirm('Discard unsaved MT changes?')) return;
    setCreating(true); setProblems([]);
    try {
      const result = await api('/api/library/create', { method: 'POST', body: JSON.stringify({ source_path: newPath, source: newSource }) });
      dirtyRef.current = false;
      open(result.entry.source_path); setCreateOpen(false);
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: result.entry.source_path } }));
      setNotice('Created ' + result.entry.source_path + '.');
    } catch (error) { setProblems(error.problems || [error.message]); }
    finally { setCreating(false); }
  };
  return <div className="app-shell">
    <header className="topbar">
      <div className="brand"><GitBranch size={20} /><span>MT Studio</span></div>
      <div className="current-product"><strong title={sourcePath}>{sourcePath.split('/').pop()?.replace(/\.mt$/, '') || 'MT Studio'}</strong></div>
      <button className="button secondary" onClick={() => setCreateOpen(true)}><Plus size={16} />New MT file</button>
    </header>
    <nav className="tabs">{[['recipe', 'Node modeller', Wrench], ['three', '3D', Box], ['source', 'MT source', Code2]].map(([mode, label, Icon]) =>
      <button key={mode} className={tab === mode ? 'active' : ''} onClick={() => setTab(mode)}><Icon size={16} />{label}</button>)}</nav>
    <div className={`studio-body mt-workspace ${collapsed ? 'library-collapsed' : ''}`}>
      <LibraryPanel selectedPath={sourcePath} collapsed={collapsed} onToggle={() => setCollapsed(value => !value)}
        onSelect={entry => open(entry.source_path)} onSource={path => open(path, 'source')} />
      <div className="studio-content"><LibraryWorkspace key={sourcePath} sourcePath={sourcePath} mode={tab}
        rightPanel={rightPanel} onRightPanelChange={setRightPanel} setNotice={setNotice} setProblems={setProblems}
        onDirtyChange={onDirtyChange} onShowSource={() => setTab('source')} /></div>
    </div>
    {createOpen && <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="new-mt-title" onSubmit={create}>
      <div className="modal-heading"><h2 id="new-mt-title">New MT file</h2><button type="button" className="icon-button" title="Close" disabled={creating} onClick={() => setCreateOpen(false)}><X size={16} /></button></div>
      <div className="modal-body">
        <label className="field"><span>MT file</span><input type="file" accept=".mt,text/plain" aria-label="Open MT file" onChange={async event => {
          const file = event.target.files?.[0]; if (!file) return;
          setNewSource(await file.text()); setNewPath('UserClasses/' + file.name);
        }} /></label>
        <label className="field"><span>Library path</span><input aria-label="New MT library path" required value={newPath} onChange={event => setNewPath(event.target.value)} /></label>
        <label className="field"><span>MT source</span><textarea className="product-mt-editor" aria-label="New MT source" required spellCheck={false} value={newSource} onChange={event => setNewSource(event.target.value)} /></label>
      </div>
      <div className="modal-actions"><button type="button" className="button" disabled={creating} onClick={() => setCreateOpen(false)}>Cancel</button><button className="button primary" disabled={creating}>{creating ? 'Creating...' : 'Create MT file'}</button></div>
    </form></div>}
    {(notice || problems.length > 0) && <div className={`toast ${problems.length ? 'error' : 'success'}`}>{problems.length ? problems.map(problem => <div key={problem}>{problem}</div>) : notice}</div>}
  </div>;
}
