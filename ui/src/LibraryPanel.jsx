import React, { Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react';
import { BookOpen, Box, ChevronDown, ChevronRight, ChevronsUp, FolderInput, FolderOpen, PanelLeftClose, Clock, Code2, Copy, FileText, Library, Link2, Lock, MoreVertical, MousePointerClick, Package, Pencil, Pin, PinOff, Plus, Search, Star, Trash2 } from 'lucide-react';
import { api, apiLibrary, apiShared } from './model.js';
import { libraryBranch } from './libraryTree.js';
import TablerIcon from './TablerIcon.jsx';
import { startPartWork } from './partWork.js';
import { folderIconFor, libraryIconFor } from './libraryIcons.js';
import { fileTitle, placeFiles } from './libraryFiles.js';
import LibraryDocuments from './documents/LibraryDocuments.jsx';
import { runAction } from './actions.js';
import { openAction, proposalText, waitingIn } from './proposalCounts.js';

const LibraryFileView = lazy(() => import('./LibraryFileView.jsx'));   // read when the first picture or text document is opened

export const MT_METHOD_DRAG = 'application/x-mt-method';
export const MT_CLASS_DRAG = 'application/x-mt-class';   // a part dragged from the library onto an open model: its qualified class name
// A library file that can go into another model as a component: a shipped class with a signature, or any file of the User Library. The
// list loads user files lazily (no signature until opened), so for those the insert panel reads the inputs itself.
const insertable = entry => Boolean(entry.method_signature) || (entry.details === false && entry.source_path.startsWith('User Library/') && !/\/Documents\//.test(entry.source_path));

const EXPANDED_KEY = 'mt-library-expanded';
function readExpanded() {
  try {
    const raw = JSON.parse(localStorage.getItem(EXPANDED_KEY) ?? 'null');
    return new Set(Array.isArray(raw) ? raw.filter(item => typeof item === 'string') : []);
  } catch { return new Set(); }
}

// Favourites and recently used classes of the Standard Library: kept in this browser, shown at the top of that section.
const FAVOURITES_KEY = 'mt-library-favourites', RECENT_KEY = 'mt-library-recent';
const readList = key => { try { const raw = JSON.parse(localStorage.getItem(key) ?? '[]'); return Array.isArray(raw) ? raw.filter(item => typeof item === 'string') : []; } catch { return []; } };
const writeList = (key, list) => { try { localStorage.setItem(key, JSON.stringify(list)); } catch { /* kept for this session only */ } };
const isShipped = path => /^Standard Library\//.test(path || '');
// Purpose tags for the projects in the User Library: a coloured bar and a word under the name. They are kept in each project's own folder (project.json), so they travel with it (right-click a project to change one).
// Until a project is tagged, the first guess is made from what the project is called.
// each colour is a theme variable with the usual value as the fallback (theme-warm.css sets --tag-<name> for the warm theme)
export const TAGS = { product: { label: 'Product', colour: 'var(--tag-product, #3fbf9f)' }, benchmark: { label: 'Benchmark', colour: 'var(--tag-benchmark, #7f8ae0)' }, demo: { label: 'Demo', colour: 'var(--tag-demo, #e0b36a)' }, study: { label: 'Study', colour: 'var(--tag-study, #5fb3d9)' }, tool: { label: 'Tool library', colour: 'var(--tag-tool, #e07fa5)' }, scratch: { label: 'Scratch', colour: 'var(--tag-scratch, #5f6572)' } };
// a new file with no project yet (studio_drafts.py): listed under Drafts, never picked as a tag
const LOOKS = { ...TAGS, draft: { label: 'Draft', colour: 'var(--tag-scratch, #8a9299)' } };
const sectionOf = tag => (tag === 'draft' ? 'drafts' : SAMPLE_TAGS.includes(tag) ? 'samples' : 'projects');
const GUESS = [[/^(B\d|Grasshopper|.*Bench)/i, 'benchmark'], [/(Demo|Showcase)$/i, 'demo'], [/^(CadTools|ToolBox|Tools?)$/i, 'tool'], [/^(new|big|NewModel|Untitled.*|Test.*|Scratch.*)$/i, 'scratch']];
const TAGS_KEY = 'mt-library-tags';
const PINNED_PROJECT = 'NewModel';   // the project new models went in before drafts; pinned until it is unpinned
// Pinned projects are listed first, in the order they were pinned. Only project folders can be pinned, not the models in them.
const readPinned = () => { try { const saved = JSON.parse(localStorage.getItem('mt-pinned-projects') || 'null'); return Array.isArray(saved) ? saved.filter(name => typeof name === 'string') : [PINNED_PROJECT]; } catch { return [PINNED_PROJECT]; } };
const savePinned = list => { try { localStorage.setItem('mt-pinned-projects', JSON.stringify(list)); } catch { /* private window: just not remembered */ } };
const SAMPLE_TAGS = ['benchmark', 'demo', 'study'];   // these projects are listed as Samples; the rest are Projects. A study is finished showcase work (its runs are in Studies/)
// Tags an earlier version kept in this browser: written into the projects once, then dropped from the browser.
const oldBrowserTags = () => { try { const raw = JSON.parse(localStorage.getItem(TAGS_KEY) ?? '{}'); return raw && typeof raw === 'object' ? raw : {}; } catch { return {}; } };
export const tagOf = (project, saved = {}) => (LOOKS[saved[project]] ? saved[project] : (GUESS.find(([pattern]) => pattern.test(project)) || [0, 'product'])[1]);
export const projectFacts = (project, tag, parts) => `${tag === 'product' ? (parts > 1 ? 'Assembly' : 'Part') : LOOKS[tag].label} · ${parts} ${tag === 'tool' ? (parts === 1 ? 'item' : 'items') : (parts === 1 ? 'part' : 'parts')}`;

export default function LibraryPanel({ selectedPath, onSelect, onKeep, onSource, onDelete, onDeleteFolder, onRename, onMove, onDocument, collapsed, onToggle }) {
  const [side, setSideState] = useState(() => { try { return localStorage.getItem('mt-library-side') === 'documents' ? 'documents' : 'models'; } catch { return 'models'; } });   // Models or Documents (2026-12-13)
  const setSide = next => { setSideState(next); setPeek(null); try { localStorage.setItem('mt-library-side', next); } catch { /* not remembered */ } };
  const [foldDocuments, setFoldDocuments] = useState(0);
  const [entries, setEntries] = useState([]);
  const [folders, setFolders] = useState([]);
  const [files, setFiles] = useState([]), [viewed, setViewed] = useState(null);   // the pictures and text documents beside the models, and the one open to look at
  const [query, setQuery] = useState('');
  // Insert design opened the library to put parts in (GAP-044): the + beside each part stays on until the library closes or another file is opened
  const [inserting, setInserting] = useState(false);
  useEffect(() => { const on = event => { if (event.detail?.action === 'app:library-open') setInserting(true); }; window.addEventListener('mt-action', on); return () => window.removeEventListener('mt-action', on); }, []);
  useEffect(() => { setInserting(false); }, [selectedPath]);
  useEffect(() => { if (collapsed) setInserting(false); }, [collapsed]);
  const [expanded, setExpanded] = useState(readExpanded);   // closed the first time; after that, as the user left it
  useEffect(() => { try { localStorage.setItem(EXPANDED_KEY, JSON.stringify([...expanded])); } catch { /* the open folders just are not remembered */ } }, [expanded]);
  const [error, setError] = useState('');
  const [savedTags, setSavedTags] = useState({});
  const [modified, setModified] = useState({});      // when each project last changed: the most recent are listed first
  const SHOWN = 5, MORE = 10;                          // how many projects a section lists to begin with, and how many more each click adds
  const [limits, setLimits] = useState({});
  const limitOf = section => limits[section] ?? SHOWN;
  const showMore = section => setLimits(current => ({ ...current, [section]: (current[section] ?? SHOWN) + MORE }));
  const openFolder = section => api('/api/library/reveal', { method: 'POST', body: JSON.stringify({ section }) })
    .then(result => window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text: `Opened ${result.opened} on this computer. If you do not see it, it is behind this window.` } })))
    .catch(failure => setError(failure.message));
  const setTag = (project, tag) => {
    setSavedTags(current => ({ ...current, [project]: tag }));
    api('/api/library/tag', { method: 'POST', body: JSON.stringify({ project, tag }) }).then(result => setSavedTags(result.tags || {})).catch(failure => setError(failure.message));
  };
  const [favourites, setFavourites] = useState(() => readList(FAVOURITES_KEY)), [recent, setRecent] = useState(() => readList(RECENT_KEY));
  const [references, setReferences] = useState([]);
  useEffect(() => {   // the References section is closed at first: ask when the browser is idle (at the latest after 3 s), not beside the library list, which it slowed (2.5 s against 0.1 s on a cold server)
    let cancelled = false;
    const ask = () => api('/api/docs/list').then(result => { if (!cancelled) setReferences((result.documents || []).filter(row => !row.project)); }).catch(() => {});
    const idle = window.requestIdleCallback ? window.requestIdleCallback(ask, { timeout: 3000 }) : window.setTimeout(ask, 1500);
    return () => { cancelled = true; (window.cancelIdleCallback || window.clearTimeout)(idle); };
  }, []);
  const toggleFavourite = path => setFavourites(current => { const next = current.includes(path) ? current.filter(item => item !== path) : [path, ...current]; writeList(FAVOURITES_KEY, next); return next; });
  const copyProject = project => api('/api/library/project/copy', { method: 'POST', body: JSON.stringify({ project }) })
    .then(result => { window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.name, created_source_path: result.source_path } }));
      if (result.outside?.length) window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text: `${result.name} still uses ${result.outside.length} file${result.outside.length === 1 ? '' : 's'} of other projects: ${result.outside.slice(0, 3).map(path => path.split('/').slice(1).join('/')).join(', ')}${result.outside.length > 3 ? ' and more' : ''}. Pack and go lists them all.` } })); })
    .catch(failure => setError(failure.message));
  // Insert a Standard class into the open model: the ribbon's insert dialog opens for it, or a hint says to open a model first.
  const [ticked, setTicked] = useState([]);      // parts chosen together with Ctrl and a click
  const insertClass = entry => {
    const detail = { class: entry.qualified_name, userComponent: entry.source_path.startsWith('User Library/'), handled: false };
    window.dispatchEvent(new CustomEvent('mt-insert-module', { detail }));
    if (!detail.handled) window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text: 'Open a model in 3D first, then insert from the library.' } }));
  };
  // A card beside the panel that says what a class is for and what goes in and out, after the pointer rests on it.
  const [peek, setPeek] = useState(null), peekTimer = useRef(null);
  const peekStart = (entry, node) => { clearTimeout(peekTimer.current); peekTimer.current = setTimeout(() => { const box = node.getBoundingClientRect(), panel = panelRef.current?.getBoundingClientRect(); setPeek({ entry, x: (panel?.right ?? box.right) + 8, y: box.top }); }, 450); };
  const peekStop = () => { clearTimeout(peekTimer.current); setPeek(null); };
  const choose = entry => { if (isShipped(entry.source_path)) setRecent(current => { const next = [entry.source_path, ...current.filter(item => item !== entry.source_path)].slice(0, 8); writeList(RECENT_KEY, next); return next; }); onSelect(entry); };
  // Proposals that wait for a person, per file. Asked again when a run was decided here, when the window comes back, and now and then.
  const [waiting, setWaiting] = useState({}), [openRun, setOpenRun] = useState(null);
  useEffect(() => {
    if (collapsed) return undefined;
    let cancelled = false;
    const ask = () => { if (!document.hidden) api('/api/harness/runs/waiting').then(result => { if (!cancelled) setWaiting(current => (JSON.stringify(current) === JSON.stringify(result.files || {}) ? current : result.files || {})); }).catch(() => {}); };
    const first = window.setTimeout(ask, 1200), timer = window.setInterval(ask, 20000);   // after the list itself
    const events = ['focus', 'mt-versions-changed', 'mt-library-changed', 'mt-proposal-decided'];
    events.forEach(name => window.addEventListener(name, ask));
    return () => { cancelled = true; window.clearTimeout(first); window.clearInterval(timer); events.forEach(name => window.removeEventListener(name, ask)); };
  }, [collapsed]);
  const openWaiting = entry => { setOpenRun({ path: entry.source_path, action: openAction(waiting[entry.source_path]) }); if (entry.source_path !== selectedPath) choose(entry); };
  useEffect(() => {   // the file first (Proposals shows the open file's project), then its newest proposal
    if (!openRun || openRun.path !== selectedPath) return undefined;
    const timer = window.setTimeout(() => { setOpenRun(null); runAction(openRun.action); }, 60);
    return () => window.clearTimeout(timer);
  }, [openRun, selectedPath]);
  const [filter, setFilter] = useState('all');   // all, or one tag: the User projects shown
  const [revealPath, setRevealPath] = useState('');
  const [contextMenu, setContextMenu] = useState(null);
  const [pinned, setPinnedList] = useState(readPinned);
  const togglePin = name => setPinnedList(current => { const next = current.includes(name) ? current.filter(item => item !== name) : [...current, name]; savePinned(next); return next; });
  const panelRef = useRef(null);
  const projectNames = useMemo(() => folders.map(path => /^User Library\/([^/]+)$/.exec(path)?.[1]).filter(name => name && name !== 'old'), [folders]);
  useEffect(() => {
    let cancelled = false;
    const apply = ({ entries: items, folders: paths, files: others, tags, modified: changed }, event, stale = false) => {
      if (cancelled) return;
      if (!stale) setError('');   // a fresh list means the library answers again: an old failure no longer applies
      setEntries(items);
      setModified(changed || {});
      setSavedTags(tags || {});
      const old = Object.entries(oldBrowserTags()).filter(([project, tag]) => TAGS[tag] && !(tags || {})[project] && (paths || []).includes(`User Library/${project}`));
      if (old.length && !stale) Promise.all(old.map(([project, tag]) => api('/api/library/tag', { method: 'POST', body: JSON.stringify({ project, tag }) }))).then(rows => { setSavedTags(rows[rows.length - 1].tags || {}); try { localStorage.removeItem(TAGS_KEY); } catch { /* nothing to drop */ } }).catch(() => {});
      setFolders(paths || []);
      setFiles(others || []);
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
    };
    // the list kept from the last visit is on screen at once; the fresh one replaces it when it arrives
    const reload = event => apiLibrary(kept => { if (!event) apply(kept, event, true); }, { after: Boolean(event), added: event?.detail?.added }).then(data => apply(data, event))
      .catch((failure) => { if (!cancelled) setError(failure.message); });
    reload(); window.addEventListener('mt-library-changed', reload);
    return () => { cancelled = true; window.removeEventListener('mt-library-changed', reload); };
  }, []);
  // The list is the library's shape (names and places). A folder's models are read (their kind, summary, signature) only when the folder is open on screen.
  const askedFolders = useRef(new Set());
  useEffect(() => {
    const wanted = new Set();
    for (const entry of entries) {
      if (entry.details !== false) continue;
      const folder = (entry.source_path || '').split('/').slice(0, -1).join('/');
      if (askedFolders.current.has(folder) || wanted.has(folder)) continue;
      const parts = libraryBranch(entry, entries);
      if (parts.every((_, index) => expanded.has(parts.slice(0, index + 1).join('.')))) wanted.add(folder);
    }
    wanted.forEach(folder => {
      askedFolders.current.add(folder);
      api(`/api/library/details?folder=${encodeURIComponent(folder)}`).then(({ entries: found }) => {
        const byPath = new Map((found || []).map(row => [row.source_path, row]));
        if (byPath.size) setEntries(current => current.map(row => byPath.get(row.source_path) || row));
      }).catch(() => askedFolders.current.delete(folder));
    });
  }, [entries, expanded]);
  useEffect(() => {
    if (revealPath && !collapsed) panelRef.current?.querySelector(`[data-source-path="${CSS.escape(revealPath)}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [revealPath, expanded, entries, collapsed]);
  const tree = useMemo(() => {
    const root = { children: {}, entries: [] };
    const needle = query.trim().toLowerCase();
    folders.filter(path => !needle || path.toLowerCase().includes(needle)).forEach(path => {
      let branch = root;
      const parts = path.split('/');
      parts.forEach((part, index) => {
        const name = index === 0 ? part : part.replace(/^\d+/, '');
        branch.children[name] ||= { children: {}, entries: [] };
        branch = branch.children[name];
        branch.folderPath = parts.slice(0, index + 1).join('/');
      });
    });
    entries.filter(entry => !needle || `${entry.qualified_name} ${entry.summary}`.toLowerCase().includes(needle)).forEach((entry) => {
      let branch = root;
      libraryBranch(entry, entries).forEach((part) => {
        branch.children[part] ||= { children: {}, entries: [] };
        branch = branch.children[part];
      });
      branch.entries.push(entry);
    });
    placeFiles(root, files, needle);
    root.children['Standard Library'] ||= { children: {}, entries: [] };
    root.children['User Library'] ||= { children: {}, entries: [] };
    return root;
  }, [entries, folders, files, query]);
  const partsIn = useMemo(() => { const counts = {}; for (const entry of entries) { const match = /^User Library\/([^/]+)\//.exec(entry.source_path || ''); if (match) counts[match[1]] = (counts[match[1]] || 0) + 1; } return counts; }, [entries]);
  const tagCounts = useMemo(() => { const counts = {}; for (const project of Object.keys(partsIn)) { const tag = tagOf(project, savedTags); counts[tag] = (counts[tag] || 0) + 1; } return counts; }, [partsIn, savedTags]);
  const sampleCount = Object.entries(tagCounts).filter(([tag]) => SAMPLE_TAGS.includes(tag)).reduce((sum, [, count]) => sum + count, 0), projectCount = Object.entries(tagCounts).filter(([tag]) => sectionOf(tag) === 'projects').reduce((sum, [, count]) => sum + count, 0);
  // A draft is one file, so it is listed as that file; one that has more in it keeps its folder.
  const draftBranch = useMemo(() => {
    const branch = { children: {}, entries: [] };
    for (const [name, child] of Object.entries(tree.children['User Library'].children)) {
      if (tagOf(name, savedTags) !== 'draft') continue;
      if (child.entries.length === 1 && partsIn[name] === 1 && !files.some(file => file.path.startsWith(`User Library/${name}/`))) branch.entries.push(child.entries[0]); else branch.children[name] = child;
    }
    return branch;
  }, [tree, savedTags, partsIn, files]);
  const draftCount = draftBranch.entries.length + Object.keys(draftBranch.children).length, draftsOpen = Boolean(query.trim()) || !expanded.has('Drafts closed');
  const userClassesOpen = Boolean(query.trim()) || expanded.has('User Library'), samplesOpen = Boolean(query.trim()) || expanded.has('Samples'), referencesOpen = Boolean(query.trim()) || expanded.has('References');
  const quick = [...favourites, ...recent.filter(path => !favourites.includes(path))].map(path => entries.find(entry => entry.source_path === path)).filter(Boolean).slice(0, 6);
  const mtClassesOpen = Boolean(query.trim()) || expanded.has('Standard Library');
  const toggleFolder = name => setExpanded(current => {
    const next = new Set(current); next.has(name) ? next.delete(name) : next.add(name); return next;
  });
  const folderCounts = useMemo(() => { const counts = {}; for (const place of [...entries.map(entry => entry.source_path), ...files.map(file => file.path)]) { const parts = (place || '').split('/').slice(0, -1); for (let index = 1; index <= parts.length; index++) { const key = parts.slice(0, index).join('/'); counts[key] = (counts[key] || 0) + 1; } } return counts; }, [entries, files]);
  // The projects a section lists: pinned first, then the most recently changed. Only the first few show (more on request), so a library of
  // hundreds of models stays quick to draw; a search shows every match.
  const listedProjects = (branch, prefix, section) => {
    const all = Object.entries(branch.children).sort(([a], [b]) => (prefix === 'User Library' ? (pinned.includes(a) ? pinned.indexOf(a) : 1e9) - (pinned.includes(b) ? pinned.indexOf(b) : 1e9) || (modified[b] || 0) - (modified[a] || 0) : 0) || a.localeCompare(b));
    if (prefix !== 'User Library' || !section) return { rows: all, hidden: 0 };
    const visible = all.filter(([name, child]) => {
      const project = /^User Library\/[^/]+$/.test(child.folderPath || '');
      if (!project) return true;
      const tag = tagOf(name, savedTags);
      return (filter === 'all' || tag === filter) && section === sectionOf(tag);
    });
    const limit = limitOf(section);
    if (query.trim() || visible.length <= limit) return { rows: visible, hidden: 0 };
    const rows = visible.filter(([, child], index) => index < limit || waitingIn(waiting, child.folderPath) > 0);   // one with a proposal waiting is never behind Show more
    return { rows, hidden: visible.length - rows.length };
  };
  const moreRow = (section, hidden) => hidden > 0 && <div className="library-more" key={`more-${section}`}>
    <button type="button" onClick={() => showMore(section)} title="List more of them here">Show {Math.min(MORE, hidden)} more <span>({hidden} not shown)</span></button>
    <button type="button" className="icon-button" onClick={() => openFolder(section)} aria-label="Open the folder on this computer" title="Open the folder on this computer, to find a model that is not listed"><FolderOpen size={14} /></button>
  </div>;
  const render = (branch, prefix = '', depth = 0, section = '', inside = null) => {
    const { rows, hidden } = listedProjects(branch, prefix, depth === 1 ? section : '');
    return <>
    {rows.map(([name, child]) => {   // NewModel, where new models start, is always the first project
      const path = prefix ? `${prefix}.${name}` : name;
      const open = query.trim() || expanded.has(path);
      const canDelete = child.folderPath?.startsWith('User Library/');
      const project = prefix === 'User Library' && /^User Library\/[^/]+$/.test(child.folderPath || '') ? name : '';
      const tag = project ? tagOf(project, savedTags) : '', parts = project ? partsIn[project] || 0 : 0;
      if (project && filter !== 'all' && tag !== filter) return null;
      if (project && section !== sectionOf(tag)) return null;
      return <React.Fragment key={path}>
        <div className={`library-folder-row${project ? ' project-row' : ''}${inside ? ' in-project' : ''}`} data-folder-path={child.folderPath || ''} data-tag={tag || undefined} style={project ? { '--tag': LOOKS[tag].colour } : inside ? { '--tag': inside.colour } : undefined} onContextMenu={event => {
          if (!canDelete) return;
          event.preventDefault();
          setContextMenu({ x: event.clientX, y: event.clientY, kind: 'folder', path: child.folderPath });
        }}>
          <button className="library-folder" style={{ paddingLeft: 10 + depth * 13 }} aria-expanded={Boolean(open)} onClick={() => setExpanded((current) => {
            const next = new Set(current); next.has(path) ? next.delete(path) : next.add(path); return next;
          })}>{open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={folderIconFor(child.folderPath || path.split('.').join('/'), Boolean(open))} size={14} className="folder-icon" />{project ? <span className="project-name">{name}</span> : <><span>{name}</span>{inside && <span className="project-count" title={`${folderCounts[child.folderPath] || 0} files`}>{folderCounts[child.folderPath] || 0}</span>}</>}</button>
          {!open && waitingIn(waiting, child.folderPath) > 0 && <span className="proposal-pill" title={`${proposalText(waitingIn(waiting, child.folderPath))} in ${name} to apply or reject`}>{waitingIn(waiting, child.folderPath)}</span>}
          {project && <span className="project-count project-count-end" title={projectFacts(project, tag, parts)}>{parts}</span>}
          {project && <button type="button" className={`icon-button pin-toggle${pinned.includes(name) ? ' on' : ''}`} aria-pressed={pinned.includes(name)} aria-label={`${pinned.includes(name) ? 'Unpin' : 'Pin'} ${name}`} title={pinned.includes(name) ? `Unpin ${name}` : `Pin ${name} to the top of the projects`} onClick={event => { event.stopPropagation(); togglePin(name); }}>{pinned.includes(name) ? <Pin size={13} /> : <PinOff size={13} />}</button>}
          {canDelete && <button className="icon-button" title={`Folder options: ${child.folderPath}`} onClick={event => {
            const box = event.currentTarget.getBoundingClientRect();
            setContextMenu({ x: box.right, y: box.bottom, kind: 'folder', path: child.folderPath });
          }}><MoreVertical size={14} /></button>}
        </div>
        {open && render(child, path, depth + 1, section, project ? { colour: LOOKS[tag].colour, project: name } : inside)}
      </React.Fragment>;
    })}
    {branch.entries.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true })).map((entry) => <div className={`library-leaf ${selectedPath === entry.source_path || ticked.includes(entry.qualified_name) ? 'selected' : ''}${inside ? ' in-project' : ''}`} style={inside ? { '--tag': inside.colour } : undefined} onMouseEnter={event => isShipped(entry.source_path) && entry.method_signature && peekStart(entry, event.currentTarget)} onMouseLeave={peekStop} key={entry.source_path} data-source-path={entry.source_path}
      onContextMenu={event => {
        if (!entry.source_path.startsWith('User Library/')) return;
        event.preventDefault();
        setContextMenu({ x: event.clientX, y: event.clientY, kind: 'file', path: entry.source_path, entry });
      }}>
      <button className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} title={entry.source_absolute_path || entry.source_path}
        draggable={insertable(entry)} onDragStart={(event) => {
          event.dataTransfer.setData(MT_METHOD_DRAG, entry.source_path);
          if (entry.qualified_name) event.dataTransfer.setData(MT_CLASS_DRAG, (ticked.includes(entry.qualified_name) ? ticked : [entry.qualified_name]).join(' '));   // all the ticked ones (AS-024)
          event.dataTransfer.effectAllowed = 'copy';
        }} onClick={event => { if ((event.ctrlKey || event.metaKey) && insertable(entry) && entry.qualified_name) setTicked(rows => (rows.includes(entry.qualified_name) ? rows.filter(row => row !== entry.qualified_name) : [...rows, entry.qualified_name])); else { setTicked([]); choose(entry); } }} aria-pressed={ticked.includes(entry.qualified_name) || undefined} onDoubleClick={() => onKeep?.(entry.source_path)}><TablerIcon name={libraryIconFor(entry)} size={14} className="entry-icon" /><span className="entry-name">{entry.name}</span>{inside && entry.name === inside.project && entry.source_path === `User Library/${inside.project}/${entry.name}.mt` && <span className="main-badge" title="The project's main model">main</span>}{inside && Number.isFinite(entry.features) && <span className="project-count" title={`${entry.features} features`}>{entry.features}</span>}</button>
      {waiting[entry.source_path] && <button type="button" className="proposal-pill" title={`${proposalText(waiting[entry.source_path].count)} on ${entry.name} to apply or reject. Click to open the newest in Agentic › Proposals.`} onClick={() => openWaiting(entry)}>{waiting[entry.source_path].count}<span className="proposal-word">{proposalText(waiting[entry.source_path].count).replace(/^\d+/, '')}</span></button>}
      {(isShipped(entry.source_path) || entry.source_path !== selectedPath && entry.source_path.startsWith('User Library/')) && insertable(entry) && <button className="icon-button insert-button" title="Insert into the open model" aria-label={`Insert ${entry.name}`} onClick={() => insertClass(entry)}><Plus size={13} /></button>}
      {isShipped(entry.source_path) && <button className={`icon-button fav-button${favourites.includes(entry.source_path) ? ' on' : ''}`} title={favourites.includes(entry.source_path) ? 'Remove from favourites' : 'Add to favourites'} aria-pressed={favourites.includes(entry.source_path)} onClick={() => toggleFavourite(entry.source_path)}><Star size={13} /></button>}
      <button className="icon-button" title={`View ${entry.name} MT source`} onClick={() => { setContextMenu(null); onSource(entry.source_path); }}><Code2 size={13} /></button>
    </div>)}
    {(branch.files || []).map(file => <div className={`library-leaf library-file${inside ? ' in-project' : ''}`} style={inside ? { '--tag': inside.colour } : undefined} key={file.path} data-file-path={file.path}>
      <button className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} title={`Look at ${file.path}`} onClick={() => setViewed(file)}><TablerIcon name={file.kind === 'picture' ? 'photo' : 'file-text'} size={14} className="entry-icon" /><span className="entry-name">{fileTitle(file)}</span></button>
    </div>)}
    {depth === 1 && moreRow(section, hidden)}
  </>;
  };
  return <aside ref={panelRef} className={`library-panel ${collapsed ? 'collapsed' : ''}${inserting ? ' inserting' : ''}`} aria-label="MT Library">
    {viewed && <Suspense fallback={<div className="library-file-opening" role="status">Opening {fileTitle(viewed)}…</div>}><LibraryFileView file={viewed} files={files} onOpen={setViewed} onClose={() => setViewed(null)} /></Suspense>}
    <div className="library-panel-heading"><Library size={17} />{!collapsed && <strong>Library</strong>}
      {!collapsed && <span className="library-heading-actions">
        <button type="button" className="icon-button" title="Collapse all folders" aria-label="Collapse all folders" onClick={() => side === 'documents' ? setFoldDocuments(Date.now()) : setExpanded(new Set())}><ChevronsUp size={15} /></button>
</span>}</div>   {/* the top bar's Library button opens and closes the panel: a second button here only repeated it */}
    {!collapsed && <div className="library-sides" role="group" aria-label="What the Library shows">{[['models', 'Models', Box], ['documents', 'Documents', FileText]].map(([id, label, Icon]) =>
      <button key={id} type="button" aria-pressed={side === id} onClick={() => setSide(id)}><Icon size={14} aria-hidden="true" />{label}</button>)}</div>}
    {!collapsed && side === 'documents' && <LibraryDocuments names={projectNames} current={/^User Library\/([^/]+)\//.exec(selectedPath || '')?.[1] || ''} sectionOf={name => sectionOf(tagOf(name, savedTags))} onOpen={path => onDocument?.(path)} fold={foldDocuments} />}
    {!collapsed && side === 'models' && <><label className="library-search"><Search size={14} /><input aria-label="Search library" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search library" /></label>
      <div className="library-legend" role="group" aria-label="Show projects by kind">
        <button type="button" className={`legend-all${filter === 'all' ? ' on' : ''}`} aria-pressed={filter === 'all'} title="Show every kind" onClick={() => setFilter('all')}>All</button>
        {Object.entries(TAGS).map(([key, row]) => <button type="button" key={key} className={filter === key ? 'on' : ''} aria-pressed={filter === key} title={`${row.label}: ${tagCounts[key] || 0} projects`} style={{ '--tag': row.colour }} onClick={() => setFilter(filter === key ? 'all' : key)}><i aria-hidden="true" /><span className="legend-text">{row.label === 'Tool library' ? 'Tools' : row.label}<small>{tagCounts[key] || 0}</small></span></button>)}
      </div>
      <div className="library-tree">
        <section data-library-root="Standard Library">
          <button className="library-folder" aria-expanded={mtClassesOpen} onClick={() => toggleFolder('Standard Library')}>
            {mtClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={mtClassesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title="Standard Library: shipped building blocks">Standard</span><Lock size={11} className="section-lock" aria-label="Shipped: read only" /></button>
          {mtClassesOpen && quick.length > 0 && <div className="library-quick" aria-label="Favourites and recent">
            <div className="library-quick-title">Favourites and recent</div>
            {quick.map(entry => <div className="library-leaf" key={entry.source_path}><button className="library-entry" style={{ paddingLeft: 12 }} title={entry.source_path} onClick={() => choose(entry)} onDoubleClick={() => onKeep?.(entry.source_path)}>{favourites.includes(entry.source_path) ? <Star size={12} /> : <Clock size={12} />}<span>{entry.name}</span></button></div>)}
          </div>}
          {mtClassesOpen && render(tree.children['Standard Library'], 'Standard Library', 1)}
        </section>
        <section data-library-root="Samples">
          <button className="library-folder" aria-expanded={samplesOpen} onClick={() => toggleFolder('Samples')}>
            {samplesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={samplesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title="Benchmarks, demos and finished studies that come with the app">Samples</span><span className="section-count">{sampleCount}</span><Lock size={11} className="section-lock" aria-label="Shipped: read only" /></button>
          {samplesOpen && render(tree.children['User Library'], 'User Library', 1, 'samples')}
        </section>
        {filter === 'all' && (draftCount > 0 || !query.trim()) && <section data-library-root="Drafts">
          <button className="library-folder" aria-expanded={draftsOpen} onClick={() => toggleFolder('Drafts closed')}>
            {draftsOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={draftsOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title="New files that are in no project yet. Right-click one to rename it, which makes it a project, or to move it to a project you have">Drafts</span><span className="section-count">{draftCount}</span></button>
          {draftsOpen && render(draftBranch, 'User Library', 1, 'drafts')}
        </section>}
        <section data-library-root="User Library">
          <button className="library-folder" aria-expanded={userClassesOpen} onClick={() => toggleFolder('User Library')}>
            {userClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={userClassesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title="User Library: your own projects">Projects</span><span className="section-count">{projectCount}</span></button>
          {userClassesOpen && render(tree.children['User Library'], 'User Library', 1, 'projects')}
        </section>
        <section data-library-root="References">
          <button className="library-folder" aria-expanded={referencesOpen} onClick={() => toggleFolder('References')}>
            {referencesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={referencesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title="Standards and rules the models use">References</span><span className="section-count">{references.length}</span></button>
          {referencesOpen && references.filter(row => !query.trim() || `${row.id} ${row.title}`.toLowerCase().includes(query.trim().toLowerCase())).slice(0, query.trim() ? undefined : limitOf('references')).map(row => <div className="library-leaf" key={row.path}>
            <button className="library-entry" style={{ paddingLeft: 12 + 13 }} title={`${row.id}: ${row.title}. Opens in Documents.`} onClick={() => onDocument?.(row.path)}><TablerIcon name="file-text" size={14} className="entry-icon" /><span>{row.id}</span></button></div>)}
          {referencesOpen && !query.trim() && moreRow('references', Math.max(0, references.length - limitOf('references')))}
        </section>
        {error && <p role="alert">{error}</p>}
      </div></>}
    {peek && (() => { const sig = peek.entry.method_signature || {}, ins = [...(sig.geometry_inputs || []), ...(sig.value_inputs || [])], outs = sig.outputs || (sig.output ? [sig.output] : []);
      return <div className="library-peek" role="tooltip" style={{ left: peek.x, top: Math.max(8, Math.min(peek.y, window.innerHeight - 250)) }}>
        <strong>{peek.entry.name}</strong><small>{peek.entry.qualified_name}</small>
        {peek.entry.summary && <p>{peek.entry.summary}</p>}
        {ins.length > 0 && <div><span className="peek-label">In</span>{ins.slice(0, 6).map(row => <code key={row.name}>{row.name} <em>{row.type}</em></code>)}{ins.length > 6 && <code>+{ins.length - 6} more</code>}</div>}
        {outs.length > 0 && <div><span className="peek-label">Out</span>{outs.map(row => <code key={row.name}>{row.name} <em>{row.type}</em></code>)}</div>}
      </div>; })()}
    {contextMenu && <><div className="scene-context-shield" onPointerDown={() => setContextMenu(null)} onContextMenu={event => { event.preventDefault(); setContextMenu(null); }} />
      <div className="scene-context-menu" role="menu" style={{ left: Math.max(4, Math.min(contextMenu.x, window.innerWidth - 220)), top: Math.max(4, Math.min(contextMenu.y, window.innerHeight - 60 - (contextMenu.kind === 'folder' ? 200 : 0))) }}>
        {contextMenu.kind === 'folder' && /^User Library\/[^/]+$/.test(contextMenu.path) && (() => { const project = contextMenu.path.split('/')[1], sample = SAMPLE_TAGS.includes(tagOf(project, savedTags)); return <button role="menuitem" onClick={() => { setContextMenu(null); copyProject(project); }}><Copy size={15} />{sample ? 'Make my copy' : 'Duplicate'}</button>; })()}
        {contextMenu.kind === 'folder' && /^User Library\/[^/]+$/.test(contextMenu.path) && <button role="menuitem" onClick={() => { const project = contextMenu.path.split('/')[1]; setContextMenu(null); window.dispatchEvent(new CustomEvent('mt-studies', { detail: { project } })); }}><BookOpen size={15} />Studies…</button>}
        {contextMenu.kind === 'folder' && /^User Library\/[^/]+$/.test(contextMenu.path) && Object.entries(TAGS).map(([key, row]) => <button role="menuitem" key={key} onClick={() => { setTag(contextMenu.path.split('/')[1], key); setContextMenu(null); }}><span className="tag-dot" style={{ background: row.colour }} aria-hidden="true" />Tag as {row.label.toLowerCase()}</button>)}
        {/^User Library\/[^/]+(\/.*\.mt)?$/.test(contextMenu.path) && !/\/(Documents|Drawings)\//.test(contextMenu.path) && <button role="menuitem" onClick={() => { const { path, kind } = contextMenu; setContextMenu(null);
          window.dispatchEvent(new CustomEvent('mt-docs-new', { detail: { project: path.split('/')[1], about: kind === 'folder' ? '' : path } })); }}><FileText size={15} />New document…</button>}
        {contextMenu.kind !== 'folder' && onRename && contextMenu.path.startsWith('User Library/') && <button role="menuitem" onClick={() => { const { path } = contextMenu; setContextMenu(null); onRename(path); }}><Pencil size={15} />Rename…</button>}
        {contextMenu.kind !== 'folder' && onMove && contextMenu.path.startsWith('User Library/') && <button role="menuitem" onClick={() => { const { path } = contextMenu; setContextMenu(null); onMove(path); }}><FolderInput size={15} />Move to project…</button>}
        {contextMenu.kind === 'file' && contextMenu.entry && contextMenu.path !== selectedPath && insertable(contextMenu.entry) && <button role="menuitem" onClick={() => { const { entry } = contextMenu; setContextMenu(null); insertClass(entry); }}><Plus size={15} />Insert into the open model</button>}
        {contextMenu.kind === 'file' && contextMenu.entry?.qualified_name && contextMenu.path !== selectedPath && insertable(contextMenu.entry) && <button role="menuitem" title="Click in the assembly where each one goes" onClick={() => { const name = contextMenu.entry.qualified_name, classes = ticked.includes(name) ? ticked : [name]; setContextMenu(null); setTicked([]); startPartWork({ mode: 'place', classes }); }}><MousePointerClick size={15} />{ticked.length > 1 && ticked.includes(contextMenu.entry.qualified_name) ? `Place ${ticked.length} parts with clicks` : 'Place with clicks'}</button>}
        {contextMenu.kind === 'file' && onSource && <button role="menuitem" onClick={() => { const { path } = contextMenu; setContextMenu(null); onKeep ? onKeep(path) : onSource(path); }}><Code2 size={15} />Open</button>}
        {contextMenu.kind === 'file' && [...(contextMenu.entry?.method_signature?.assembly ? [['manage:open-parts', 'Open with chosen parts…', Package]] : []), ['manage:used-in', 'Used in…', Link2], ['manage:copy-design', 'Copy design…', Copy], ['manage:pack', 'Pack and go…', Package]].map(([action, label, Icon]) => <button role="menuitem" key={action} onClick={() => { const { path } = contextMenu; setContextMenu(null); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action, target: { path } } })); }}><Icon size={15} />{label}</button>)}
        <button role="menuitem" onClick={() => { const { kind, path } = contextMenu; setContextMenu(null); kind === 'folder' ? onDeleteFolder(path) : onDelete(path); }}><Trash2 size={15} />Delete {contextMenu.kind === 'folder' ? 'folder' : 'file'}</button>
      </div></>}
  </aside>;
}
