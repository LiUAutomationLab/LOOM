import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Box, ChevronDown, ChevronRight, Code2, Folder, Library, MoreVertical, PanelLeftClose, PanelLeftOpen, Pencil, Search, Trash2 } from 'lucide-react';
import { api } from './model.js';
import { libraryBranch } from './libraryTree.js';

export const MT_METHOD_DRAG = 'application/x-mt-method';

export default function LibraryPanel({ selectedPath, onSelect, onSource, onDelete, onDeleteFolder, onRename, collapsed, onToggle }) {
  const [entries, setEntries] = useState([]);
  const [folders, setFolders] = useState([]);
  const [projects, setProjects] = useState([]);
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState(new Set(['User Library', 'User Library.GrasshopperBenchmarks',
    'Standard Library', 'Standard Library.Geometry', 'Standard Library.Geometry.Points', 'Standard Library.Geometry.Curves']));
  const [error, setError] = useState('');
  const [revealPath, setRevealPath] = useState('');
  const [contextMenu, setContextMenu] = useState(null);
  const panelRef = useRef(null);
  useEffect(() => {
    let cancelled = false;
    const reload = (event) => api('/api/library').then(({ entries: items, folders: paths, project_entries: projectEntries }) => {
      if (cancelled) return;
      setEntries(items);
      setFolders(paths || []);
      setProjects(projectEntries || []);
      setError('');
      if (event?.detail?.created_project) {
        setExpanded(current => new Set([...current, 'User Library', `User Library.${event.detail.created_project}`]));
      }
      const created = items.find(row => row.source_path === event?.detail?.created_source_path);
      if (created) {
        setQuery('');
        setRevealPath(created.source_path);
        setExpanded(current => {
          const next = new Set(current);
          const parts = libraryBranch(created, items);
          for (let index = 1; index <= parts.length; index++) next.add(parts.slice(0, index).join('.'));
          return next;
        });
      }
    })
      .catch((failure) => { if (!cancelled) setError(failure.message); });
    reload(); window.addEventListener('mt-library-changed', reload);
    return () => { cancelled = true; window.removeEventListener('mt-library-changed', reload); };
  }, []);
  useEffect(() => {
    if (revealPath && !collapsed) panelRef.current?.querySelector(`[data-source-path="${CSS.escape(revealPath)}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [revealPath, expanded, entries, collapsed]);
  const tree = useMemo(() => {
    const root = { children: {}, entries: [] };
    const needle = query.trim().toLowerCase();
    const projectsByPath = new Map(projects.map(project => [project.root_path, project]));
    folders.filter(path => !needle || path.toLowerCase().includes(needle) ||
      projectsByPath.get(path)?.display_name.toLowerCase().includes(needle)).forEach(path => {
      let branch = root;
      const parts = path.split('/');
      parts.forEach((part, index) => {
        const name = index === 0 ? part : part.replace(/^\d+/, '');
        branch.children[name] ||= { children: {}, entries: [] };
        branch = branch.children[name];
        branch.folderPath = parts.slice(0, index + 1).join('/');
        branch.project = projectsByPath.get(branch.folderPath);
      });
    });
    entries.filter(entry => !needle || `${entry.display_name} ${entry.project_display_name} ${entry.qualified_name} ${entry.summary}`.toLowerCase().includes(needle)).forEach((entry) => {
      let branch = root;
      const physical=entry.source_path.split('/').slice(0,-1);
      libraryBranch(entry, entries).forEach((part,index) => {
        branch.children[part] ||= { children: {}, entries: [] };
        branch = branch.children[part];
        branch.folderPath = physical.slice(0,index+1).join('/');
        branch.project = projectsByPath.get(branch.folderPath);
      });
      branch.entries.push(entry);
    });
    root.children['Standard Library'] ||= { children: {}, entries: [] };
    root.children['User Library'] ||= { children: {}, entries: [] };
    return root;
  }, [entries, folders, projects, query]);
  const userClassesOpen = Boolean(query.trim()) || expanded.has('User Library');
  const mtClassesOpen = Boolean(query.trim()) || expanded.has('Standard Library');
  const toggleFolder = name => setExpanded(current => {
    const next = new Set(current); next.has(name) ? next.delete(name) : next.add(name); return next;
  });
  const render = (branch, prefix = '', depth = 0) => <>
    {Object.entries(branch.children).sort(([a], [b]) => a.localeCompare(b)).map(([name, child]) => {
      const path = prefix ? `${prefix}.${name}` : name;
      const open = query.trim() || expanded.has(path);
      const canDelete = child.folderPath?.startsWith('User Library/');
      const project = child.project;
      const duplicate = project && projects.some(other => other !== project && other.display_name === project.display_name);
      const label = project?.display_name || name;
      const menu = { kind: 'folder', path: child.folderPath, projectId: project?.project_id, label };
      return <React.Fragment key={path}>
        <div className="library-folder-row" data-folder-path={child.folderPath || ''} onContextMenu={event => {
          if (!canDelete) return;
          event.preventDefault();
          setContextMenu({ ...menu, x: event.clientX, y: event.clientY });
        }}>
          <button className="library-folder" title={child.folderPath} style={{ paddingLeft: 10 + depth * 13 }} aria-expanded={Boolean(open)} onClick={() => setExpanded((current) => {
            const next = new Set(current); next.has(path) ? next.delete(path) : next.add(path); return next;
          })}>{open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Folder size={14} /><span>{label}{duplicate ? ` · ${project.name}` : ''}</span></button>
          {canDelete && <button className="icon-button" title={`Folder options: ${child.folderPath}`} onClick={event => {
            const box = event.currentTarget.getBoundingClientRect();
            setContextMenu({ ...menu, x: box.right, y: box.bottom });
          }}><MoreVertical size={14} /></button>}
        </div>
        {open && render(child, path, depth + 1)}
      </React.Fragment>;
    })}
    {branch.entries.sort((a, b) => a.display_name.localeCompare(b.display_name)).map((entry) => <div className={`library-leaf ${selectedPath === entry.source_path ? 'selected' : ''}`} key={entry.source_path} data-source-path={entry.source_path}
      onContextMenu={event => {
        if (!entry.source_path.startsWith('User Library/')) return;
        event.preventDefault();
        setContextMenu({ x: event.clientX, y: event.clientY, kind: 'file', path: entry.source_path, canRename: entry.project !== 'old' });
      }}>
      <button className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} title={entry.source_absolute_path || entry.source_path}
        draggable={Boolean(entry.method_signature)} onDragStart={(event) => {
          event.dataTransfer.setData(MT_METHOD_DRAG, entry.source_path);
          event.dataTransfer.effectAllowed = 'copy';
        }} onClick={() => onSelect(entry)}><Box size={14} /><span>{entry.display_name}
          {branch.entries.some(other => other !== entry && other.display_name === entry.display_name) ? ` · ${entry.name}` : ''}</span></button>
      <button className="icon-button" title={`View ${entry.display_name} MT source`} onClick={() => { setContextMenu(null); onSource(entry.source_path); }}><Code2 size={13} /></button>
    </div>)}
  </>;
  return <aside ref={panelRef} className={`library-panel ${collapsed ? 'collapsed' : ''}`} aria-label="MT Library">
    <div className="library-panel-heading"><Library size={17} />{!collapsed && <strong>Model Library</strong>}
      <button className="icon-button" title={collapsed ? 'Open library' : 'Collapse library'} onClick={onToggle}>{collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}</button></div>
    {!collapsed && <><label className="library-search"><Search size={14} /><input aria-label="Search library" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search library" /></label>
      <div className="library-tree">
        <section data-library-root="Standard Library">
          <button className="library-folder" aria-expanded={mtClassesOpen} onClick={() => toggleFolder('Standard Library')}>
            {mtClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Folder size={14} /><span>Standard Library</span></button>
          {mtClassesOpen && render(tree.children['Standard Library'], 'Standard Library', 1)}
        </section>
        <section data-library-root="User Library">
          <button className="library-folder" aria-expanded={userClassesOpen} onClick={() => toggleFolder('User Library')}>
            {userClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Folder size={14} /><span>User Library</span></button>
          {userClassesOpen && render(tree.children['User Library'], 'User Library', 1)}
        </section>
        {error && <p role="alert">{error}</p>}
      </div></>}
    {contextMenu && <><div className="scene-context-shield" onPointerDown={() => setContextMenu(null)} onContextMenu={event => { event.preventDefault(); setContextMenu(null); }} />
      <div className="scene-context-menu" role="menu" style={{ left: Math.max(4, Math.min(contextMenu.x, window.innerWidth - 220)), top: Math.max(4, Math.min(contextMenu.y, window.innerHeight - 110)) }}>
        {(contextMenu.projectId || contextMenu.canRename) && <button role="menuitem" onClick={() => { onRename(contextMenu); setContextMenu(null); }}><Pencil size={15} />Rename</button>}
        <button role="menuitem" onClick={() => { const { kind, path } = contextMenu; setContextMenu(null); kind === 'folder' ? onDeleteFolder(path) : onDelete(path); }}><Trash2 size={15} />Delete {contextMenu.kind === 'folder' ? 'folder' : 'file'}</button>
      </div></>}
  </aside>;
}
