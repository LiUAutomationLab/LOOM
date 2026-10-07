import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Box, ChevronDown, ChevronRight, Code2, Folder, Library, PanelLeftClose, PanelLeftOpen, Search } from 'lucide-react';
import { api } from './model.js';
import { libraryBranch } from './libraryTree.js';

export const MT_METHOD_DRAG = 'application/x-mt-method';

export default function LibraryPanel({ selectedPath, onSelect, onSource, collapsed, onToggle }) {
  const [entries, setEntries] = useState([]);
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState(new Set(['User classes', 'User classes.DescriptorReview',
    'MT classes', 'MT classes.Geometry', 'MT classes.Geometry.Points', 'MT classes.Geometry.Curves']));
  const [error, setError] = useState('');
  const [revealPath, setRevealPath] = useState('');
  const panelRef = useRef(null);
  useEffect(() => {
    let cancelled = false;
    const reload = (event) => api('/api/library').then(({ entries: items }) => {
      if (cancelled) return;
      setEntries(items);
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
    entries.filter(entry => !needle || `${entry.qualified_name} ${entry.summary}`.toLowerCase().includes(needle)).forEach((entry) => {
      let branch = root;
      libraryBranch(entry, entries).forEach((part) => {
        branch.children[part] ||= { children: {}, entries: [] };
        branch = branch.children[part];
      });
      branch.entries.push(entry);
    });
    return root;
  }, [entries, query]);
  const userClassesOpen = Boolean(query.trim()) || expanded.has('User classes');
  const mtClassesOpen = Boolean(query.trim()) || expanded.has('MT classes');
  const toggleFolder = name => setExpanded(current => {
    const next = new Set(current); next.has(name) ? next.delete(name) : next.add(name); return next;
  });
  const render = (branch, prefix = '', depth = 0) => <>
    {Object.entries(branch.children).sort(([a], [b]) => a.localeCompare(b)).map(([name, child]) => {
      const path = prefix ? `${prefix}.${name}` : name;
      const open = query.trim() || expanded.has(path);
      return <React.Fragment key={path}>
        <button className="library-folder" style={{ paddingLeft: 10 + depth * 13 }} aria-expanded={Boolean(open)} onClick={() => setExpanded((current) => {
          const next = new Set(current); next.has(path) ? next.delete(path) : next.add(path); return next;
        })}>{open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Folder size={14} /><span>{name}</span></button>
        {open && render(child, path, depth + 1)}
      </React.Fragment>;
    })}
    {branch.entries.sort((a, b) => a.name.localeCompare(b.name)).map((entry) => <div className={`library-leaf ${selectedPath === entry.source_path ? 'selected' : ''}`} key={entry.source_path} data-source-path={entry.source_path}>
      <button className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} title={entry.source_absolute_path || entry.source_path}
        draggable={Boolean(entry.method_signature)} onDragStart={(event) => {
          event.dataTransfer.setData(MT_METHOD_DRAG, entry.source_path);
          event.dataTransfer.effectAllowed = 'copy';
        }} onClick={() => onSelect(entry)}><Box size={14} /><span>{entry.name}</span></button>
      <button className="icon-button" title={`View ${entry.name} MT source`} onClick={() => onSource(entry.source_path)}><Code2 size={13} /></button>
    </div>)}
  </>;
  return <aside ref={panelRef} className={`library-panel ${collapsed ? 'collapsed' : ''}`} aria-label="MT Library">
    <div className="library-panel-heading"><Library size={17} />{!collapsed && <strong>Library</strong>}
      <button className="icon-button" title={collapsed ? 'Open library' : 'Collapse library'} onClick={onToggle}>{collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}</button></div>
    {!collapsed && <><label className="library-search"><Search size={14} /><input aria-label="Search library" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search library" /></label>
      <div className="library-tree">
        <section data-library-root="User classes">
          <button className="library-folder" aria-expanded={userClassesOpen} onClick={() => toggleFolder('User classes')}>
            {userClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Folder size={14} /><span>User classes</span></button>
          {userClassesOpen && render(tree.children['User classes'] || { children: {}, entries: [] }, 'User classes', 1)}
        </section>
        <section data-library-root="MT classes">
          <button className="library-folder" aria-expanded={mtClassesOpen} onClick={() => toggleFolder('MT classes')}>
            {mtClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Folder size={14} /><span>MT classes</span></button>
          {mtClassesOpen && render(tree.children['MT classes'] || { children: {}, entries: [] }, 'MT classes', 1)}
        </section>
        {error && <p role="alert">{error}</p>}
      </div></>}
  </aside>;
}
