import React, { Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react';
import { BookOpen, Box, ChevronDown, ChevronRight, ChevronsUp, Check, FolderInput, FolderOpen, FolderPlus, FolderX, ListChecks, PanelLeftClose, Clock, Code2, Copy, FileText, Library, Link2, Lock, MoreVertical, MousePointerClick, Package, Pencil, Pin, PinOff, Plus, Search, Star, Trash2, Undo2 } from 'lucide-react';
import { api, apiLibrary, apiShared } from './model.js';
import { libraryBranch } from './libraryTree.js';
import TablerIcon from './TablerIcon.jsx';
import { startPartWork } from './partWork.js';
import { folderIconFor, isMain, libraryIconFor } from './libraryIcons.js';
import { countElsewhere, fileTitle, placeFiles } from './libraryFiles.js';
import { isProject, renamedIn } from './libraryTrash.js';
import { MT_PROJECT_DRAG, groupIndex, groupKey, groupMatches, inSection, renamedKey } from './libraryGroups.js';
import { holdsModels } from './projectFolders.js';
import { documentIcon, documentKind, placeDocuments } from './documents/libraryDocuments.js';
import { runAction } from './actions.js';
import { openAction, proposalText, waitingIn } from './proposalCounts.js';
import { t } from './i18n/index.js';
import { reveal } from './reveal.js';

const LibraryFileView = lazy(() => import('./LibraryFileView.jsx'));   // read when the first picture or text document is opened

export const MT_METHOD_DRAG = 'application/x-mt-method';
export const MT_CLASS_DRAG = 'application/x-mt-class';   // a part dragged from the library onto an open model: its qualified class name
// A library file that can go into another model as a component: a shipped class with a signature, or any file of the User Library. The
// list loads user files lazily (no signature until opened), so for those the insert panel reads the inputs itself.
const insertable = entry => Boolean(entry.method_signature) || (entry.details === false && entry.source_path.startsWith('User Library/') && !/\/Documents\//.test(entry.source_path));

const SHOWS = [['all', 'Everything'], ['models', 'Models'], ['documents', 'Documents']];
const folderAt = path => path.split('/').slice(0, -1).join('/');

// Only the documents are asked for: a folder without any is left out.
const keepDocuments = branch => { for (const [name, child] of Object.entries(branch.children)) if (!keepDocuments(child) && !/^(Standard|User) Library$/.test(name)) delete branch.children[name]; return Boolean(branch.documents?.length || Object.keys(branch.children).length); };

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
const GUESS = [[/^(B\d|Grasshopper|.*Bench)/i, 'benchmark'], [/(Demo|Showcase)$/i, 'demo'], [/^(CadTools|CADToolsExample|ToolBox|Tools?)$/i, 'tool'], [/^(new|big|NewModel|Untitled.*|Test.*|Scratch.*)$/i, 'scratch']];
const TAGS_KEY = 'mt-library-tags';
const PINNED_PROJECT = 'NewModel';   // the project new models went in before drafts; pinned until it is unpinned
// Pinned projects are listed first, in the order they were pinned. Only project folders can be pinned, not the models in them.
const readPinned = () => { try { const saved = JSON.parse(localStorage.getItem('mt-pinned-projects') || 'null'); return Array.isArray(saved) ? saved.filter(name => typeof name === 'string') : [PINNED_PROJECT]; } catch { return [PINNED_PROJECT]; } };
const savePinned = list => { try { localStorage.setItem('mt-pinned-projects', JSON.stringify(list)); } catch { /* private window: just not remembered */ } };
const SAMPLE_TAGS = ['benchmark', 'demo', 'study'];   // these projects are listed as Samples; the rest are Projects. A study is finished showcase work (its runs are in Studies/)
// Tags an earlier version kept in this browser: written into the projects once, then dropped from the browser.
const oldBrowserTags = () => { try { const raw = JSON.parse(localStorage.getItem(TAGS_KEY) ?? '{}'); return raw && typeof raw === 'object' ? raw : {}; } catch { return {}; } };
export const tagOf = (project, saved = {}) => (LOOKS[saved[project]] ? saved[project] : (GUESS.find(([pattern]) => pattern.test(project)) || [0, 'product'])[1]);
// What a project is, for its tooltip: what its main model is, not how many files it has. `kind`: Assembly, Part, or '' without a main model.
export const projectFacts = (tag, files, kind = '', all = 0) => `${tag === 'product' && kind ? kind : LOOKS[tag].label} · ${files || !all ? `${files} ${files === 1 ? 'model' : 'models'}` : `${all} ${all === 1 ? 'document' : 'documents'}`}`;

// A menu opened low in the list moves up by what would not fit: its last row is Delete.
const keepInWindow = node => { const over = node ? node.getBoundingClientRect().bottom - (window.innerHeight - 4) : 0; if (over > 0) node.style.top = `${Math.max(4, node.offsetTop - over)}px`; };

export default function LibraryPanel({ selectedPath, onSelect, onKeep, onSource, onDelete, onDeleteFolder, onDeleteProjects, onRestore, onEmptyTrash, onRename, onMove, onMoveInside, onDocument, collapsed, onToggle, docked, onDocked }) {
  const [documents, setDocuments] = useState([]), [shownDocument, setShownDocument] = useState(() => { try { return localStorage.getItem('mt-docs.path') || ''; } catch { return ''; } });
  const [show, setShowState] = useState(() => { try { const kept = localStorage.getItem('mt-library-show'); return SHOWS.some(([id]) => id === kept) ? kept : 'all'; } catch { return 'all'; } });   // everything, only models, or only documents
  const setShow = next => { setShowState(next); try { localStorage.setItem('mt-library-show', next); } catch { /* not remembered */ } };
  const [entries, setEntries] = useState([]);
  const [folders, setFolders] = useState([]);
  const [files, setFiles] = useState([]), [viewed, setViewed] = useState(null);   // the pictures and text documents beside the models, and the one open to look at
  const [elsewhere, setElsewhere] = useState({}), hiddenCounts = useMemo(() => countElsewhere(elsewhere), [elsewhere]);   // what stands in a folder and is not in this list: its documents, and files only the computer opens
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
  const [mains, setMains] = useState({}), [assembled, setAssembled] = useState(() => new Set());      // each project's main model, and which models are assemblies (library_main.py)
  const setMain = path => api('/api/library/main', { method: 'POST', body: JSON.stringify({ source_path: path }) })
    .then(result => { setMains(result.mains || {}); setAssembled(new Set(result.assemblies || [])); setError(''); }).catch(failure => setError(failure.message));
  const [modified, setModified] = useState({});      // when each project last changed: the most recent are listed first
  const SHOWN = 5, MORE = 10;                          // how many projects a section lists to begin with, and how many more each click adds
  const [limits, setLimits] = useState({});
  // Choosing several projects or drafts to delete together: which section is being chosen from ('' for none), and the names ticked.
  const [picking, setPicking] = useState(''), [picked, setPicked] = useState([]);
  const pickFrom = section => { setPicking(section); setPicked([]); };
  const togglePick = name => setPicked(current => (current.includes(name) ? current.filter(item => item !== name) : [...current, name]));
  const [trash, setTrash] = useState([]);
  useEffect(() => {   // what was deleted: asked after the list itself, and again when something changed
    let cancelled = false;
    const ask = () => api('/api/library/trash').then(result => { if (!cancelled) setTrash(result.trash || []); }).catch(() => {});
    const changed = event => {
      ask();
      if (event.detail?.deleted) { setPicking(''); setPicked([]); }
      const { from, to } = event.detail?.renamed || {};      // what is remembered under the old name follows
      if (!from) return;
      if (isProject(from)) setPinnedList(current => { const next = renamedIn(current, from.split('/')[1], to.split('/')[1]); savePinned(next); return next; });
      const old = from.replaceAll('/', '.'), now = to.replaceAll('/', '.');
      setExpanded(current => new Set([...current].map(key => (key === old || key.startsWith(`${old}.`) ? now + key.slice(old.length) : key))));
    };
    const first = window.setTimeout(ask, 1000);
    window.addEventListener('mt-library-changed', changed);
    return () => { cancelled = true; window.clearTimeout(first); window.removeEventListener('mt-library-changed', changed); };
  }, []);
  const limitOf = section => (picking === section ? Infinity : limits[section] ?? SHOWN);
  const showMore = section => setLimits(current => ({ ...current, [section]: (current[section] ?? SHOWN) + MORE }));
  const openFolder = section => api('/api/library/reveal', { method: 'POST', body: JSON.stringify({ section }) })
    .then(result => window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text: `Opened ${result.opened} on this computer. If you do not see it, it is behind this window.` } })))
    .catch(failure => setError(failure.message));
  const setTag = (project, tag) => {
    setSavedTags(current => ({ ...current, [project]: tag }));
    api('/api/library/tag', { method: 'POST', body: JSON.stringify({ project, tag }) }).then(result => setSavedTags(result.tags || {})).catch(failure => setError(failure.message));
  };
  // Folders that group projects: the library keeps the list, no file moves. A project is dragged in, or sent there from its menu.
  const [groups, setGroups] = useState([]), [naming, setNaming] = useState(null), [dropOn, setDropOn] = useState(null);   // naming: { from: '' for a new one, project }; dropOn: the folder under a dragged project ('' = out of folders)
  const grouped = useMemo(() => groupIndex(groups), [groups]);
  const changeGroups = change => api('/api/library/groups', { method: 'POST', body: JSON.stringify(change) }).then(result => { setGroups(result.groups || []); setError(''); return true; }).catch(failure => { setError(failure.message); return false; });
  const openGroup = name => setExpanded(current => new Set([...current, 'User Library', groupKey(name)]));
  const putIn = (project, name) => { if ((grouped[project] || '') !== name) changeGroups({ action: 'put', project, name }).then(done => { if (done && name) openGroup(name); }); };
  const nameGroup = text => {
    const given = text.trim().replace(/\s+/g, ' '), { from, project } = naming;
    setNaming(null);
    if (!given || given === from) return;
    changeGroups(from ? { action: 'rename', name: from, to: given } : { action: 'add', name: given, project }).then(done => { if (done) from ? setExpanded(current => renamedKey(current, from, given)) : openGroup(given); });
  };
  const dropZone = name => ({   // a folder, or a section ('' takes the project out of its folder)
    onDragOver: event => { if (!event.dataTransfer.types.includes(MT_PROJECT_DRAG)) return; event.preventDefault(); event.stopPropagation(); event.dataTransfer.dropEffect = 'move'; if (dropOn !== name) setDropOn(name); },
    onDragLeave: event => { if (!event.currentTarget.contains(event.relatedTarget)) setDropOn(null); },
    onDrop: event => { const project = event.dataTransfer.getData(MT_PROJECT_DRAG); if (!project) return; event.preventDefault(); event.stopPropagation(); setDropOn(null); putIn(project, name); },
  });
  // A file of a project is dragged to another folder of the same project. What is dragged is kept here too: the browser hides it until the drop.
  const dragged = useRef(''), [dropFolder, setDropFolder] = useState('');
  const movable = path => { const parts = (path || '').split('/'); return Boolean(onMoveInside) && parts[0] === 'User Library' && parts.length > 2 && tagOf(parts[1], savedTags) !== 'draft' && parts.slice(2).join('/') !== `${parts[1]}.mt`; };
  const takes = folder => { const parts = (folder || '').split('/'), from = dragged.current; return Boolean(from) && parts[0] === 'User Library' && parts[1] === from.split('/')[1] && folder !== folderAt(from) && holdsModels(parts.slice(2).join('/')); };
  const folderZone = folder => ({
    onDragOver: event => { if (!takes(folder)) return; event.preventDefault(); event.stopPropagation(); event.dataTransfer.dropEffect = 'move'; if (dropFolder !== folder) setDropFolder(folder); },
    onDragLeave: event => { if (!event.currentTarget.contains(event.relatedTarget)) setDropFolder(current => (current === folder ? '' : current)); },
    onDrop: event => { if (!takes(folder)) return; event.preventDefault(); event.stopPropagation(); const path = dragged.current; dragged.current = ''; setDropFolder(''); onMoveInside(path, folder.split('/').slice(2).join('/')); },
  });
  const [favourites, setFavourites] = useState(() => readList(FAVOURITES_KEY)), [recent, setRecent] = useState(() => readList(RECENT_KEY));
  const references = useMemo(() => documents.filter(row => !row.project), [documents]);
  useEffect(() => {   // every document of the library. Reading them all is slower than the list itself: asked when the browser is idle, at the latest after a second
    let live = true, last = 0;
    const read = () => { last = Date.now(); return api('/api/docs/list').then(result => { if (live) setDocuments(result.documents || []); }).catch(() => { /* the folders still count them */ }); };
    const back = () => { if (Date.now() - last > 60000) read(); };   // back in the window (DOC-072); a change in the app says so by its own event
    const opened = event => { if (event.detail?.path) setShownDocument(event.detail.path); };
    const idle = window.requestIdleCallback ? window.requestIdleCallback(read, { timeout: 1000 }) : window.setTimeout(read, 500);
    const again = ['mt-library-changed', 'mt-docs-changed'], open = ['mt-docs-open', 'mt-docs-show'];
    again.forEach(name => window.addEventListener(name, read)); open.forEach(name => window.addEventListener(name, opened)); window.addEventListener('focus', back);
    return () => { live = false; (window.cancelIdleCallback || window.clearTimeout)(idle); again.forEach(name => window.removeEventListener(name, read)); open.forEach(name => window.removeEventListener(name, opened)); window.removeEventListener('focus', back); };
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
    const apply = ({ entries: items, folders: paths, files: others, elsewhere: rest, tags, mains: firsts, assemblies, groups: kept, modified: changed }, event, stale = false) => {
      if (cancelled) return;
      if (!stale) setError('');   // a fresh list means the library answers again: an old failure no longer applies
      setEntries(items);
      setModified(changed || {});
      setSavedTags(tags || {});
      setMains(firsts || {});
      setAssembled(new Set(assemblies || []));
      setGroups(kept || []);
      const old = Object.entries(oldBrowserTags()).filter(([project, tag]) => TAGS[tag] && !(tags || {})[project] && (paths || []).includes(`User Library/${project}`));
      if (old.length && !stale) Promise.all(old.map(([project, tag]) => api('/api/library/tag', { method: 'POST', body: JSON.stringify({ project, tag }) }))).then(rows => { setSavedTags(rows[rows.length - 1].tags || {}); try { localStorage.removeItem(TAGS_KEY); } catch { /* nothing to drop */ } }).catch(() => {});
      setFolders(paths || []);
      setFiles(others || []);
      setElsewhere(rest || {});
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
          const group = groupIndex(kept)[parts[1]];
          if (group) next.add(groupKey(group));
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
    if (revealPath && !collapsed) reveal(panelRef.current?.querySelector(`[data-source-path="${CSS.escape(revealPath)}"]`), { block: 'nearest' });
  }, [revealPath, expanded, entries, collapsed]);
  const tree = useMemo(() => {
    const root = { children: {}, entries: [] };
    const needle = query.trim().toLowerCase();
    folders.filter(path => !needle || path.toLowerCase().includes(needle) || groupMatches(path, needle, grouped)).forEach(path => {
      let branch = root;
      const parts = path.split('/');
      parts.forEach((part, index) => {
        const name = index === 0 ? part : part.replace(/^\d+/, '');
        branch.children[name] ||= { children: {}, entries: [] };
        branch = branch.children[name];
        branch.folderPath = parts.slice(0, index + 1).join('/');
      });
    });
    if (show !== 'documents') entries.filter(entry => !needle || `${entry.qualified_name} ${entry.summary}`.toLowerCase().includes(needle) || groupMatches(entry.source_path, needle, grouped)).forEach((entry) => {
      let branch = root;
      const places = (entry.source_path || '').split('/');
      libraryBranch(entry, entries).forEach((part, index) => {
        branch.children[part] ||= { children: {}, entries: [] };
        branch = branch.children[part];
        if (places[0] === 'User Library') branch.folderPath ||= places.slice(0, index + 1).join('/');   // a search left it out, and the project then stood in every section
      });
      branch.entries.push(entry);
    });
    if (show === 'all') placeFiles(root, files, needle);
    if (show !== 'models') placeDocuments(root, documents, needle);
    if (show === 'documents') keepDocuments(root);
    root.children['Standard Library'] ||= { children: {}, entries: [] };
    root.children['User Library'] ||= { children: {}, entries: [] };
    return root;
  }, [entries, folders, files, documents, show, query, grouped]);
  const partsIn = useMemo(() => { const counts = Object.fromEntries(projectNames.map(name => [name, 0])); for (const entry of entries) { const match = /^User Library\/([^/]+)\//.exec(entry.source_path || ''); if (match) counts[match[1]] = (counts[match[1]] || 0) + 1; } return counts; }, [entries, projectNames]);      // 0: a project with only documents
  const tagCounts = useMemo(() => { const counts = {}; for (const project of Object.keys(partsIn)) { const tag = tagOf(project, savedTags); counts[tag] = (counts[tag] || 0) + 1; } return counts; }, [partsIn, savedTags]);
  const sectionHas = (project, section) => inSection(project, sectionOf(tagOf(project, savedTags)), section, grouped);
  const sampleCount = Object.keys(partsIn).filter(project => sectionHas(project, 'samples')).length, draftProjects = Object.keys(partsIn).filter(project => sectionHas(project, 'drafts')).length;
  const projectCount = Object.keys(partsIn).length - sampleCount - draftProjects;   // the ones in folders too: the folders stand under Projects
  // A draft is one file, so it is listed as that file; one that has more in it keeps its folder.
  const draftBranch = useMemo(() => {
    const branch = { children: {}, entries: [] };
    for (const [name, child] of Object.entries(tree.children['User Library'].children)) {
      if (tagOf(name, savedTags) !== 'draft') continue;
      if (child.entries.length === 1 && partsIn[name] === 1 && ![...files, ...documents].some(file => file.path.startsWith(`User Library/${name}/`))) branch.entries.push(child.entries[0]); else branch.children[name] = child;
    }
    return branch;
  }, [tree, savedTags, partsIn, files, documents]);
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
      return (filter === 'all' || tag === filter) && sectionHas(name, section);
    });
    const limit = section.startsWith('folder:') ? Infinity : limitOf(section);   // a folder is short because the person made it so
    if (query.trim() || visible.length <= limit) return { rows: visible, hidden: 0 };
    const rows = visible.filter(([, child], index) => index < limit || waitingIn(waiting, child.folderPath) > 0);   // one with a proposal waiting is never behind Show more
    return { rows, hidden: visible.length - rows.length };
  };
  const moreRow = (section, hidden) => hidden > 0 && <div className="library-more" key={`more-${section}`}>
    <button type="button" onClick={() => showMore(section)} title={t('List more of them here')}>{t('Show')} {Math.min(MORE, hidden)} more <span>{t('({hidden} not shown)', { hidden: hidden })}</span></button>
    <button type="button" className="icon-button" onClick={() => openFolder(section)} aria-label={t('Open the folder on this computer')} title={t('Open the folder on this computer, to find a model that is not listed')}><FolderOpen size={14} /></button>
  </div>;
  const filesIn = folder => (folderCounts[folder] || 0) + (hiddenCounts[folder] || 0);
  const revealInside = folder => api('/api/library/reveal', { method: 'POST', body: JSON.stringify({ folder }) }).catch(failure => setError(failure.message));
  const elsewhereRow = (folder, depth) => { const { other = 0 } = elsewhere[folder] || {}; return other > 0 && <div className="library-elsewhere" data-elsewhere={folder} style={{ paddingLeft: 12 + depth * 13 }}>
    <button type="button" title={t('LOOM does not open these files, such as PDF, Word and STEP')} onClick={() => revealInside(folder)}>{other === 1 ? t('Open folder: 1 other file') : t('Open folder: {count} other files', { count: other })}</button>
  </div>; };
  const documentRow = (row, depth, inside) => <div key={row.path} data-document-path={row.path} className={`library-leaf library-document${shownDocument === row.path ? ' selected' : ''}${inside ? ' in-project' : ''}`} style={inside ? { '--tag': inside.colour } : undefined}>
    <button type="button" className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} title={row.error ? `${row.name}: ${row.error}` : [row.id, row.title || row.name, row.revision !== 'snapshot' && row.revision, row.status].filter(Boolean).join(' · ')}
      onClick={() => { setShownDocument(row.path); onDocument?.(row.path); }}><span className="entry-kind" title={t(documentKind(row))}><TablerIcon name={documentIcon(row)} size={14} className="entry-icon" /></span><span className="entry-name">{row.title || row.name}</span></button></div>;
  const pickBox = name => <input type="checkbox" className="library-pick" checked={picked.includes(name)} aria-label={t('Choose {name}', { name })} onChange={() => togglePick(name)} />;
  const draftPick = (entry, section, depth) => picking === 'drafts' && section === 'drafts' && depth === 1;   // a draft listed as its one file
  const pickBar = (section, all) => picking === section && <div className="library-pick-bar" role="group" aria-label={t('Delete several')}>
    <span>{t('{count} chosen', { count: picked.length })}</span>
    {all && <button type="button" onClick={() => setPicked(picked.length === all.length ? [] : all)}>{picked.length === all.length ? t('Choose none') : t('Choose all')}</button>}
    <button type="button" className="danger" disabled={!picked.length} onClick={() => onDeleteProjects(picked)}><Trash2 size={13} />{t('Delete')}</button>
    <button type="button" onClick={() => pickFrom('')}>{t('Cancel')}</button>
  </div>;
  const pickButton = section => <button type="button" className="icon-button library-pick-several" aria-pressed={picking === section} title={t('Choose several to delete')} aria-label={section === 'drafts' ? t('Choose several drafts') : t('Choose several projects')} onClick={() => { if (picking !== section && section === 'projects') setExpanded(current => new Set([...current, 'User Library'])); if (picking !== section && section === 'drafts') setExpanded(current => { const next = new Set(current); next.delete('Drafts closed'); return next; }); pickFrom(picking === section ? '' : section); }}><ListChecks size={14} /></button>;
  const render = (branch, prefix = '', depth = 0, section = '', inside = null) => {
    const { rows, hidden } = listedProjects(branch, prefix, depth === 1 ? section : '');
    const models = [...branch.entries].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    const first = models.find(entry => isMain(entry, mains)), others = models.filter(entry => entry !== first);      // a project's main model stands above its folders
    const leaf = entry => <div className={`library-leaf ${draftPick(entry, section, depth) ? 'picking ' : ''}${selectedPath === entry.source_path || ticked.includes(entry.qualified_name) ? 'selected' : ''}${inside ? ' in-project' : ''}`} style={inside ? { '--tag': inside.colour } : undefined} onMouseEnter={event => isShipped(entry.source_path) && entry.method_signature && peekStart(entry, event.currentTarget)} onMouseLeave={peekStop} key={entry.source_path} data-source-path={entry.source_path}
      onContextMenu={event => {
        if (!entry.source_path.startsWith('User Library/')) return;
        event.preventDefault();
        setContextMenu({ x: event.clientX, y: event.clientY, kind: 'file', path: entry.source_path, entry });
      }}>
      {draftPick(entry, section, depth) && pickBox(entry.source_path.split('/')[1])}
      <button className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} title={entry.source_absolute_path || entry.source_path}
        draggable={insertable(entry) || movable(entry.source_path)} onDragEnd={() => { dragged.current = ''; setDropFolder(''); }} onDragStart={(event) => {
          dragged.current = movable(entry.source_path) ? entry.source_path : '';
          event.dataTransfer.setData(MT_METHOD_DRAG, entry.source_path);
          if (entry.qualified_name) event.dataTransfer.setData(MT_CLASS_DRAG, (ticked.includes(entry.qualified_name) ? ticked : [entry.qualified_name]).join(' '));   // all the ticked ones (AS-024)
          event.dataTransfer.effectAllowed = dragged.current ? 'copyMove' : 'copy';
        }} onClick={event => { if ((event.ctrlKey || event.metaKey) && insertable(entry) && entry.qualified_name) setTicked(rows => (rows.includes(entry.qualified_name) ? rows.filter(row => row !== entry.qualified_name) : [...rows, entry.qualified_name])); else { setTicked([]); choose(entry); } }} aria-pressed={ticked.includes(entry.qualified_name) || undefined} onDoubleClick={() => onKeep?.(entry.source_path)}><span className="entry-kind" title={entry.source_path.startsWith('User Library/') ? assembled.has(entry.source_path) ? t('Assembly') : t('Part') : undefined}><TablerIcon name={libraryIconFor({ ...entry, main: isMain(entry, mains), assembly: assembled.has(entry.source_path) })} size={14} className="entry-icon" /></span><span className="entry-name">{entry.name}</span>{inside && isMain(entry, mains) && <span className="main-badge" title={t('The project\'s main model')}>main</span>}{inside && Number.isFinite(entry.features) && <span className="project-count" title={t('{features} features', { features: entry.features })}>{entry.features}</span>}</button>
      {waiting[entry.source_path] && <button type="button" className="proposal-pill" title={t('{value} on {name} to apply or reject. Click to open the newest in Agentic › Proposals.', { value: proposalText(waiting[entry.source_path].count), name: entry.name })} onClick={() => openWaiting(entry)}>{waiting[entry.source_path].count}<span className="proposal-word">{proposalText(waiting[entry.source_path].count).replace(/^\d+/, '')}</span></button>}
      {(isShipped(entry.source_path) || entry.source_path !== selectedPath && entry.source_path.startsWith('User Library/')) && insertable(entry) && <button className="icon-button insert-button" title={t('Insert into the open model')} aria-label={t('Insert {name}', { name: entry.name })} onClick={() => insertClass(entry)}><Plus size={13} /></button>}
      {isShipped(entry.source_path) && <button className={`icon-button fav-button${favourites.includes(entry.source_path) ? ' on' : ''}`} title={favourites.includes(entry.source_path) ? t('Remove from favourites') : t('Add to favourites')} aria-pressed={favourites.includes(entry.source_path)} onClick={() => toggleFavourite(entry.source_path)}><Star size={13} /></button>}
      <button className="icon-button" title={t('View {name} MT source', { name: entry.name })} onClick={() => { setContextMenu(null); onSource(entry.source_path); }}><Code2 size={13} /></button>
    </div>;
    return <>
    {first && leaf(first)}
    {rows.map(([name, child]) => {   // NewModel, where new models start, is always the first project
      const path = prefix ? `${prefix}.${name}` : name;
      const open = query.trim() || expanded.has(path);
      const canDelete = child.folderPath?.startsWith('User Library/');
      const project = prefix === 'User Library' && /^User Library\/[^/]+$/.test(child.folderPath || '') ? name : '';
      const tag = project ? tagOf(project, savedTags) : '', parts = project ? partsIn[project] || 0 : 0;
      if (project && filter !== 'all' && tag !== filter) return null;
      if (project && !sectionHas(project, section)) return null;
      const pick = project && (picking === 'drafts' ? section === 'drafts' : picking === 'projects' && section !== 'drafts' && section !== 'samples');
      return <React.Fragment key={path}>
        <div className={`library-folder-row${pick ? ' picking' : ''}${project ? ' project-row' : ''}${inside ? ' in-project' : ''}${dropFolder && dropFolder === child.folderPath ? ' drop-here' : ''}`} {...folderZone(child.folderPath)} data-folder-path={child.folderPath || ''} data-tag={tag || undefined} style={project ? { '--tag': LOOKS[tag].colour } : inside ? { '--tag': inside.colour } : undefined} onContextMenu={event => {
          if (!canDelete) return;
          event.preventDefault();
          setContextMenu({ x: event.clientX, y: event.clientY, kind: 'folder', path: child.folderPath });
        }}>
          {pick && pickBox(name)}
          <button className="library-folder" style={{ paddingLeft: 10 + depth * 13 }} aria-expanded={Boolean(open)} draggable={Boolean(project) && tag !== 'draft'} onDragStart={event => { event.dataTransfer.setData(MT_PROJECT_DRAG, project); event.dataTransfer.effectAllowed = 'move'; }} onDragEnd={() => setDropOn(null)} onClick={() => setExpanded((current) => {
            const next = new Set(current); next.has(path) ? next.delete(path) : next.add(path); return next;
          })}>{open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={folderIconFor(child.folderPath || path.split('.').join('/'), Boolean(open))} size={14} className="folder-icon" />{project ? <span className="project-name">{name}</span> : <><span>{name}</span>{inside && <span className="project-count" title={`${filesIn(child.folderPath)} files`}>{filesIn(child.folderPath)}</span>}</>}</button>
          {!open && waitingIn(waiting, child.folderPath) > 0 && <span className="proposal-pill" title={t('{value} in {name} to apply or reject', { value: proposalText(waitingIn(waiting, child.folderPath)), name: name })}>{waitingIn(waiting, child.folderPath)}</span>}
          {project && <span className="project-count project-count-end" title={projectFacts(tag, parts, mains[project] ? assembled.has(mains[project]) ? 'Assembly' : 'Part' : '', filesIn(child.folderPath))}>{parts || filesIn(child.folderPath)}</span>}
          {project && <button type="button" className={`icon-button pin-toggle${pinned.includes(name) ? ' on' : ''}`} aria-pressed={pinned.includes(name)} aria-label={`${pinned.includes(name) ? 'Unpin' : 'Pin'} ${name}`} title={pinned.includes(name) ? t('Unpin {name}', { name: name }) : t('Pin {name} to the top of the projects', { name: name })} onClick={event => { event.stopPropagation(); togglePin(name); }}>{pinned.includes(name) ? <Pin size={13} /> : <PinOff size={13} />}</button>}
          {canDelete && <button className="icon-button" title={t('Folder options: {folderPath}', { folderPath: child.folderPath })} onClick={event => {
            const box = event.currentTarget.getBoundingClientRect();
            setContextMenu({ x: box.right, y: box.bottom, kind: 'folder', path: child.folderPath });
          }}><MoreVertical size={14} /></button>}
        </div>
        {open && inside && !query.trim() && elsewhereRow(child.folderPath, depth + 1)}
        {open && render(child, path, depth + 1, section, project ? { colour: LOOKS[tag].colour, project: name } : inside)}
      </React.Fragment>;
    })}
    {others.map(leaf)}
    {(branch.documents || []).map(row => documentRow(row, depth, inside))}
    {(branch.files || []).map(file => <div className={`library-leaf library-file${inside ? ' in-project' : ''}`} style={inside ? { '--tag': inside.colour } : undefined} key={file.path} data-file-path={file.path}>
      <button className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} title={t('Look at {path}', { path: file.path })} onClick={() => setViewed(file)}><TablerIcon name={file.kind === 'picture' ? 'photo' : 'file-text'} size={14} className="entry-icon" /><span className="entry-name">{fileTitle(file)}</span></button>
    </div>)}
    {depth === 1 && moreRow(section, hidden)}
  </>;
  };
  const nameRow = () => <form className="library-name-row" onSubmit={event => { event.preventDefault(); event.currentTarget.elements.folder.blur(); }}>
    <TablerIcon name="folder" size={14} className="folder-icon" />
    <input name="folder" autoFocus maxLength={60} aria-label={naming.from ? t('New name for the folder {from}', { from: naming.from }) : t('Name of the new folder')} placeholder={t('Folder name')} defaultValue={naming.from} onFocus={event => event.currentTarget.select()}
      onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); event.currentTarget.value = naming.from; event.currentTarget.blur(); } }} onBlur={event => nameGroup(event.currentTarget.value)} />
  </form>;
  const groupRow = group => {
    const key = groupKey(group.name), branch = tree.children['User Library'], shown = group.projects.filter(project => sectionHas(project, key));
    const searching = Boolean(query.trim()), open = searching || expanded.has(key);
    if ((searching || filter !== 'all') && !listedProjects(branch, 'User Library', key).rows.length) return null;
    const menu = (x, y) => setContextMenu({ x, y, kind: 'group', name: group.name, count: shown.length });
    const waits = shown.reduce((sum, project) => sum + waitingIn(waiting, `User Library/${project}`), 0);
    return <div className={`library-group${dropOn === group.name ? ' drop-here' : ''}`} key={key} data-library-group={group.name} {...dropZone(group.name)}>
      {naming?.from === group.name ? nameRow() : <div className="library-folder-row" onContextMenu={event => { event.preventDefault(); menu(event.clientX, event.clientY); }}>
        <button className="library-folder" style={{ paddingLeft: 23 }} aria-expanded={open} title={t('{name}: a folder of the Library. Drag projects onto it; their files stay where they are.', { name: group.name })} onClick={() => toggleFolder(key)}>{open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={open ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span className="project-name">{group.name}</span></button>
        {!open && waits > 0 && <span className="proposal-pill" title={t('{value} in {name} to apply or reject', { value: proposalText(waits), name: group.name })}>{waits}</span>}
        <span className="project-count project-count-end" title={`${shown.length} ${shown.length === 1 ? 'project' : 'projects'}`}>{shown.length}</span>
        <button className="icon-button" title={t('Folder options: {name}', { name: group.name })} onClick={event => { const box = event.currentTarget.getBoundingClientRect(); menu(box.right, box.bottom); }}><MoreVertical size={14} /></button>
      </div>}
      {open && <div className="library-group-body">{shown.length ? render(branch, 'User Library', 1, key) : <p className="library-group-empty">{t('Drag a project here')}</p>}</div>}
    </div>;
  };
  return <aside ref={panelRef} className={`library-panel ${collapsed ? 'collapsed' : ''}${!collapsed && !docked ? ' over' : ''}${inserting ? ' inserting' : ''}`} aria-label={t('MT Library')}>
    {viewed && <Suspense fallback={<div className="library-file-opening" role="status">{t('Opening')} {fileTitle(viewed)}…</div>}><LibraryFileView file={viewed} files={files} onOpen={setViewed} onClose={() => setViewed(null)} /></Suspense>}
    <div className="library-panel-heading"><Library size={17} />{!collapsed && <strong>{t('Library')}</strong>}
      {!collapsed && <span className="library-heading-actions">
        <button type="button" className="icon-button library-pin" title={t(docked ? 'Unpin the Library: it opens over the model and closes when you click outside it' : 'Pin the Library: it stays open beside the model')} aria-label={t('Pin the Library')} aria-pressed={docked} onClick={() => onDocked(!docked)}><Pin size={15} fill={docked ? 'currentColor' : 'none'} /></button>
        <button type="button" className="icon-button" title={t('Collapse all folders')} aria-label={t('Collapse all folders')} onClick={() => setExpanded(new Set())}><ChevronsUp size={15} /></button>
</span>}</div>   {/* the top bar's Library button opens and closes the panel: a second button here only repeated it */}
    {!collapsed && <><label className="library-search"><Search size={14} /><input aria-label={t('Search library')} value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t('Search library')} />
        <select className="library-show" aria-label={t('What the Library shows')} title={t('What the Library shows')} data-on={show !== 'all' || undefined} value={show} onChange={event => setShow(event.target.value)}>{SHOWS.map(([id, label]) => <option key={id} value={id}>{t(label)}</option>)}</select></label>
      <div className="library-legend" role="group" aria-label={t('Show projects by kind')}>
        <button type="button" className={`legend-all${filter === 'all' ? ' on' : ''}`} aria-pressed={filter === 'all'} title={t('Show every kind')} onClick={() => setFilter('all')}>{t('All')}</button>
        {Object.entries(TAGS).map(([key, row]) => <button type="button" key={key} className={filter === key ? 'on' : ''} aria-pressed={filter === key} title={`${row.label}: ${tagCounts[key] || 0} projects`} style={{ '--tag': row.colour }} onClick={() => setFilter(filter === key ? 'all' : key)}><i aria-hidden="true" /><span className="legend-text">{row.label === 'Tool library' ? t('Tools') : row.label}<small>{tagCounts[key] || 0}</small></span></button>)}
      </div>
      <div className="library-tree">
        {show !== 'documents' && <section data-library-root="Standard Library">
          <button className="library-folder" aria-expanded={mtClassesOpen} onClick={() => toggleFolder('Standard Library')}>
            {mtClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={mtClassesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title={t('Standard Library: shipped building blocks')}>{t('Standard')}</span><Lock size={11} className="section-lock" aria-label={t('Shipped: read only')} /></button>
          {mtClassesOpen && quick.length > 0 && <div className="library-quick" aria-label={t('Favourites and recent')}>
            <div className="library-quick-title">{t('Favourites and recent')}</div>
            {quick.map(entry => <div className="library-leaf" key={entry.source_path}><button className="library-entry" style={{ paddingLeft: 12 }} title={entry.source_path} onClick={() => choose(entry)} onDoubleClick={() => onKeep?.(entry.source_path)}>{favourites.includes(entry.source_path) ? <Star size={12} /> : <Clock size={12} />}<span>{entry.name}</span></button></div>)}
          </div>}
          {mtClassesOpen && render(tree.children['Standard Library'], 'Standard Library', 1)}
        </section>}
        <section data-library-root="Samples" className={dropOn === '' ? 'drop-here' : undefined} {...dropZone('')}>
          <button className="library-folder" aria-expanded={samplesOpen} onClick={() => toggleFolder('Samples')}>
            {samplesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={samplesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title={t('Benchmarks, demos and finished studies that come with the app')}>{t('Samples')}</span><span className="section-count">{sampleCount}</span><Lock size={11} className="section-lock" aria-label={t('Shipped: read only')} /></button>
          {samplesOpen && render(tree.children['User Library'], 'User Library', 1, 'samples')}
        </section>
        {filter === 'all' && (draftCount > 0 || !query.trim()) && <section data-library-root="Drafts">
          <button className="library-folder" aria-expanded={draftsOpen} onClick={() => toggleFolder('Drafts closed')}>
            {draftsOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={draftsOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title={t('New files that are in no project yet. Right-click one to rename it, which makes it a project, or to move it to a project you have')}>{t('Drafts')}</span><span className="section-count">{draftCount}</span></button>
          {draftCount > 0 && pickButton('drafts')}
          {draftsOpen && pickBar('drafts', [...draftBranch.entries.map(entry => entry.source_path.split('/')[1]), ...Object.keys(draftBranch.children)])}
          {draftsOpen && render(draftBranch, 'User Library', 1, 'drafts')}
        </section>}
        <section data-library-root="User Library" className={dropOn === '' ? 'drop-here' : undefined} {...dropZone('')}>
          <button className="library-folder" aria-expanded={userClassesOpen} onClick={() => toggleFolder('User Library')}>
            {userClassesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={userClassesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title={t('User Library: your own projects')}>{t('Projects')}</span><span className="section-count">{projectCount}</span></button>
          <button type="button" className="icon-button library-new-folder" title={t('New folder, to group projects. Their files stay where they are.')} aria-label={t('New folder for projects')} onClick={() => { setExpanded(current => new Set([...current, 'User Library'])); setNaming({ from: '', project: '' }); }}><FolderPlus size={14} /></button>
          {projectCount > 0 && pickButton('projects')}
          {userClassesOpen && pickBar('projects')}
          {userClassesOpen && naming?.from === '' && nameRow()}
          {userClassesOpen && groups.map(groupRow)}
          {userClassesOpen && render(tree.children['User Library'], 'User Library', 1, 'projects')}
        </section>
        {show !== 'models' && <section data-library-root="References">
          <button className="library-folder" aria-expanded={referencesOpen} onClick={() => toggleFolder('References')}>
            {referencesOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<TablerIcon name={referencesOpen ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title={t('Standards and rules the models use')}>{t('References')}</span><span className="section-count">{references.length}</span></button>
          {referencesOpen && references.filter(row => !query.trim() || `${row.id} ${row.title}`.toLowerCase().includes(query.trim().toLowerCase())).slice(0, query.trim() ? undefined : limitOf('references')).map(row => <div className="library-leaf" key={row.path}>
            <button className="library-entry" style={{ paddingLeft: 12 + 13 }} title={t('{id}: {title}. Opens in Documents.', { id: row.id, title: row.title })} onClick={() => onDocument?.(row.path)}><TablerIcon name="file-text" size={14} className="entry-icon" /><span className="entry-name">{row.id || row.title || row.name}</span></button></div>)}
          {referencesOpen && !query.trim() && moreRow('references', Math.max(0, references.length - limitOf('references')))}
        </section>}
        {trash.length > 0 && !query.trim() && <section data-library-trash>
          <button className="library-folder" aria-expanded={expanded.has('Trash')} onClick={() => toggleFolder('Trash')}>
            {expanded.has('Trash') ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<Trash2 size={14} className="folder-icon" /><span title={t('What you deleted. It stays here until you empty the trash.')}>{t('Trash')}</span><span className="section-count">{trash.length}</span></button>
          <button type="button" className="icon-button library-empty-trash" title={t('Empty trash…')} aria-label={t('Empty trash…')} onClick={() => onEmptyTrash(trash.map(row => row.id))}><FolderX size={14} /></button>
          {expanded.has('Trash') && trash.map(row => <div className="library-leaf" key={row.id} data-trash={row.path}>
            <span className="library-entry trashed" title={`${row.path} · ${row.deleted.replace('T', ' ')}`}><span className="entry-name">{row.name}</span><span className="project-count">{row.deleted.slice(0, 10)}</span></span>
            <button type="button" className="icon-button" title={t('Put {name} back where it was', { name: row.name })} aria-label={t('Restore {name}', { name: row.name })} onClick={() => onRestore([row.id])}><Undo2 size={14} /></button></div>)}
        </section>}
        {error && <p role="alert">{error}</p>}
      </div></>}
    {peek && (() => { const sig = peek.entry.method_signature || {}, ins = [...(sig.geometry_inputs || []), ...(sig.value_inputs || [])], outs = sig.outputs || (sig.output ? [sig.output] : []);
      return <div className="library-peek" role="tooltip" style={{ left: peek.x, top: Math.max(8, Math.min(peek.y, window.innerHeight - 250)) }}>
        <strong>{peek.entry.name}</strong><small>{peek.entry.qualified_name}</small>
        {peek.entry.summary && <p>{peek.entry.summary}</p>}
        {ins.length > 0 && <div><span className="peek-label">{t('In')}</span>{ins.slice(0, 6).map(row => <code key={row.name}>{row.name} <em>{row.type}</em></code>)}{ins.length > 6 && <code>+{ins.length - 6} more</code>}</div>}
        {outs.length > 0 && <div><span className="peek-label">{t('Out')}</span>{outs.map(row => <code key={row.name}>{row.name} <em>{row.type}</em></code>)}</div>}
      </div>; })()}
    {contextMenu && <><div className="scene-context-shield" onPointerDown={() => setContextMenu(null)} onContextMenu={event => { event.preventDefault(); setContextMenu(null); }} />
      <div className="scene-context-menu" role="menu" ref={keepInWindow} style={{ left: Math.max(4, Math.min(contextMenu.x, window.innerWidth - 220)), top: Math.max(4, contextMenu.y) }}>
        {contextMenu.kind === 'group' && <>
          <button role="menuitem" onClick={() => { const { name } = contextMenu; setContextMenu(null); setExpanded(current => new Set([...current, 'User Library'])); setNaming({ from: name }); }}><Pencil size={15} />{t('Rename…')}</button>
          <button role="menuitem" title={t('Its projects stay in the Library')} onClick={() => { const { name, count } = contextMenu; setContextMenu(null); changeGroups({ action: 'remove', name }).then(done => { if (done && count) window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text: `Folder ${name} is removed. ${count === 1 ? 'Its project is' : `Its ${count} projects are`} still in the Library.` } })); }); }}><FolderX size={15} />{t('Remove folder, keep projects')}</button></>}
        {contextMenu.kind === 'put' && <>
          {groups.map(group => <button role="menuitemradio" aria-checked={grouped[contextMenu.project] === group.name} key={group.name} onClick={() => { const { project } = contextMenu; setContextMenu(null); putIn(project, group.name); }}>{grouped[contextMenu.project] === group.name ? <Check size={15} /> : <FolderOpen size={15} />}{group.name}</button>)}
          <button role="menuitem" onClick={() => { const { project } = contextMenu; setContextMenu(null); setExpanded(current => new Set([...current, 'User Library'])); setNaming({ from: '', project }); }}><FolderPlus size={15} />{t('New folder…')}</button>
          {grouped[contextMenu.project] && <button role="menuitem" onClick={() => { const { project } = contextMenu; setContextMenu(null); putIn(project, ''); }}><FolderX size={15} />{t('Take out of')} {grouped[contextMenu.project]}</button>}</>}
        {contextMenu.kind !== 'group' && contextMenu.kind !== 'put' && <>
        {contextMenu.kind === 'folder' && /^User Library\/[^/]+$/.test(contextMenu.path) && tagOf(contextMenu.path.split('/')[1], savedTags) !== 'draft' && <button role="menuitem" title={t('Group projects in the Library. The files stay where they are.')} onClick={() => setContextMenu(current => ({ ...current, kind: 'put', project: current.path.split('/')[1] }))}><FolderInput size={15} />{t('Put in folder…')}</button>}
        {contextMenu.kind === 'folder' && /^User Library\/[^/]+$/.test(contextMenu.path) && (() => { const project = contextMenu.path.split('/')[1], sample = SAMPLE_TAGS.includes(tagOf(project, savedTags)); return <button role="menuitem" onClick={() => { setContextMenu(null); copyProject(project); }}><Copy size={15} />{sample ? t('Make my copy') : t('Duplicate')}</button>; })()}
        {contextMenu.kind === 'folder' && /^User Library\/[^/]+$/.test(contextMenu.path) && <button role="menuitem" onClick={() => { const project = contextMenu.path.split('/')[1]; setContextMenu(null); window.dispatchEvent(new CustomEvent('mt-studies', { detail: { project } })); }}><BookOpen size={15} />{t('Studies…')}</button>}
        {contextMenu.kind === 'folder' && /^User Library\/[^/]+$/.test(contextMenu.path) && Object.entries(TAGS).map(([key, row]) => <button role="menuitem" key={key} onClick={() => { setTag(contextMenu.path.split('/')[1], key); setContextMenu(null); }}><span className="tag-dot" style={{ background: row.colour }} aria-hidden="true" />{t('Tag as')} {row.label.toLowerCase()}</button>)}
        {/^User Library\/[^/]+(\/.*\.mt)?$/.test(contextMenu.path) && !/\/(Documents|Drawings)\//.test(contextMenu.path) && <button role="menuitem" onClick={() => { const { path, kind } = contextMenu; setContextMenu(null);
          window.dispatchEvent(new CustomEvent('mt-docs-new', { detail: { project: path.split('/')[1], about: kind === 'folder' ? '' : path } })); }}><FileText size={15} />{t('New document…')}</button>}
        {contextMenu.kind === 'file' && /^User Library\/[^/]+\/[^/]+\.mt$/.test(contextMenu.path) && assembled.has(contextMenu.path) && !isMain({ source_path: contextMenu.path }, mains) && <button role="menuitem" title={t('Listed first in its project')} onClick={() => { const { path } = contextMenu; setContextMenu(null); setMain(path); }}><Star size={15} />{t('Set as main assembly')}</button>}
        {onRename && contextMenu.path.startsWith('User Library/') && <button role="menuitem" onClick={() => { const { path } = contextMenu; setContextMenu(null); onRename(path); }}><Pencil size={15} />{t('Rename…')}</button>}
        {contextMenu.kind === 'file' && movable(contextMenu.path) && <button role="menuitem" onClick={() => { const { path } = contextMenu; setContextMenu(null); onMove(path, folders.filter(folder => folder.startsWith(`User Library/${path.split('/')[1]}/`)).map(folder => folder.split('/').slice(2).join('/'))); }}><FolderInput size={15} />{t('Move to folder…')}</button>}
        {contextMenu.kind !== 'folder' && onMove && contextMenu.path.startsWith('User Library/') && <button role="menuitem" onClick={() => { const { path } = contextMenu; setContextMenu(null); onMove(path); }}><FolderInput size={15} />{t('Move to project…')}</button>}
        {contextMenu.kind === 'file' && contextMenu.entry && contextMenu.path !== selectedPath && insertable(contextMenu.entry) && <button role="menuitem" onClick={() => { const { entry } = contextMenu; setContextMenu(null); insertClass(entry); }}><Plus size={15} />{t('Insert into the open model')}</button>}
        {contextMenu.kind === 'file' && contextMenu.entry?.qualified_name && contextMenu.path !== selectedPath && insertable(contextMenu.entry) && <button role="menuitem" title={t('Click in the assembly where each one goes')} onClick={() => { const name = contextMenu.entry.qualified_name, classes = ticked.includes(name) ? ticked : [name]; setContextMenu(null); setTicked([]); startPartWork({ mode: 'place', classes }); }}><MousePointerClick size={15} />{ticked.length > 1 && ticked.includes(contextMenu.entry.qualified_name) ? t('Place {length} parts with clicks', { length: ticked.length }) : t('Place with clicks')}</button>}
        {contextMenu.kind === 'file' && onSource && <button role="menuitem" onClick={() => { const { path } = contextMenu; setContextMenu(null); onKeep ? onKeep(path) : onSource(path); }}><Code2 size={15} />{t('Open')}</button>}
        {contextMenu.kind === 'file' && [...(contextMenu.entry?.method_signature?.assembly ? [['manage:open-parts', 'Open with chosen parts…', Package]] : []), ['manage:used-in', 'Used in…', Link2], ['manage:copy-design', 'Copy design…', Copy], ['manage:pack', 'Pack and go…', Package]].map(([action, label, Icon]) => <button role="menuitem" key={action} onClick={() => { const { path } = contextMenu; setContextMenu(null); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action, target: { path } } })); }}><Icon size={15} />{label}</button>)}
        <button role="menuitem" onClick={() => { const { kind, path } = contextMenu; setContextMenu(null); kind === 'folder' ? onDeleteFolder(path) : onDelete(path); }}><Trash2 size={15} />{contextMenu.kind !== 'folder' ? t('Delete file') : !isProject(contextMenu.path) ? t('Delete folder') : tagOf(contextMenu.path.split('/')[1], savedTags) === 'draft' ? t('Delete draft') : t('Delete project')}</button></>}
      </div></>}
  </aside>;
}
