import { closeQuestion, forgetOpenWork, openWorkNames, useOpenWork, withOpenWork } from './openWork.js';
import { STARTERS } from './newFileStarters.js';
import { escCloses } from './dialogEscape.js';
import { withSummary } from './chat/newFlows.js';
import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { modelViewName } from './modelKind.js';
import { DRAFTS, startProject } from './newModelDialog.js';
import { chooseWorkspace } from './workspaceRequest.js';
import MtTextArea from './MtTextArea.jsx';
import NodesIcon from './NodesIcon.jsx';
import { Check, Boxes, Frame, History, FileText, Square, Minimize2, GraduationCap, Box, ChevronDown, Code2, Columns2, Keyboard, Library, Monitor, Moon, Search, Settings, Sun, ExternalLink, Home, FileInput, FilePlus2, FolderInput, FolderOpen, FolderPlus, Network, Pencil, PanelRightClose, PanelRightOpen, PanelTopClose, Plus, Trash2, Wrench, X, Save, RefreshCw, Copy, Download, Info, GitPullRequest } from 'lucide-react';
import NewDocument from './documents/NewDocument.jsx';
import LibraryPanel, { MT_CLASS_DRAG } from './LibraryPanel.jsx';
import LibraryWorkspace from './LibraryWorkspace.jsx';
import { api, apiLibrary, apiShared } from './model.js';
import { flightLaunch, setPendingStudy } from './studyOpen.js';
import { setOptimiseTarget } from './optimize/optimizeTarget.js';
import usePopoutWindows from './usePopoutWindows.js';
import StartScreen from './StartScreen.jsx';
import CommandPalette from './CommandPalette.jsx';
import ShortcutBar from './ShortcutBar.jsx';
import Logo from './Logo.jsx';
import { addKindNotes, libraryCommands } from './commandSearch.js';
import { kindsByClass, agenticPages, ribbonActions, WORKSPACES } from './commandMap.js';
import { applyLive } from './LayoutManager.jsx';
import { DEFAULT_LAYOUT, LAYOUT_EVENT, layoutForSpace, readLayouts } from './layouts.js';
import { parseRawCommand } from './moduleCommands.js';
import { allCommands } from './commandRegistry.js';
import { buildKeymap, effectiveKeys, matchEvent } from './keybindings.js';
import useNotices from './notices/useNotices.js';
import NoticeCenter from './notices/NoticeCenter.jsx';
import { ARM, BICYCLE, UR10E } from './motion/motionPose.js';
import { PAPER_PLANE } from './flight/flightPose.js';
import { useSettings } from './useSettings.js';
import { PAGES, applyProfile, getValues, readProfiles, setValues, updateSetting } from './settings.js';
import { profileList } from './profilePresets.js';
import useWalkthrough from './useWalkthrough.js';
import { runAction } from './actions.js';
import FeedbackWindow from './agentic/FeedbackWindow.jsx';
import { chooseMtFiles, filesFromDrop, hasFiles, openMtFiles, openedNotice } from './openFromDisk.js';
import { importKind } from './exchangeModel.js';
import { link as linkOriginal, links as linkedOriginals, unlink as unlinkOriginal, writeBack, writtenNotice } from './originalFiles.js';
import StatusBar from './StatusBar.jsx';
import DocumentTabs from './DocumentTabs.jsx';
import AskDialog from './AskDialog.jsx';
import { VIEW_PRESETS } from './namedViews.js';
import { nextTheme } from './theme.js';
import { clearDraft, forgetRecent, readDraft, rememberRecent } from './workspaceMemory.js';
import PanelHandle from './PanelHandle.jsx';
import DialogCard from './DialogCard.jsx';
import usePanelSize from './usePanelSize.js';
import useMovableDialogs from './useMovableDialogs.js';
import { showHint } from './hints.js';
import { SlotsContext } from './Slots.jsx';
import P6Dialogs from './p6/P6Dialogs.jsx';
import { currentSource } from './help/sourceProvider.js';

import defer from './defer.jsx';
import PartWorkPanel from './PartWorkPanel.jsx';   // parts put in, copied, replaced and made from the assembly (AS-005 to AS-030, AS-103)
import { startPartWork } from './partWork.js';
import { describeNotice } from './notices/describeProblem.js';
import CoupleJoints from './CoupleJoints.jsx';
import { openCoupleJoints } from './coupleJoints.js';
import InPlaceBar from './InPlaceBar.jsx';   // a part edited in its place in the assembly
import EditInContext from './EditInContext.jsx';   // AS-025: one panel, for the file on screen
const ImportStepDialog = defer(() => import('./ImportStepDialog.jsx'));
const ImportFileDialog = defer(() => import('./ImportFileDialog.jsx'));
const ImportAnyDialog = defer(() => import('./ImportAnyDialog.jsx'));
const ExportDialog = defer(() => import('./ExportDialog.jsx'));
const ShortcutsDialog = defer(() => import('./ShortcutsDialog.jsx'));
const CommandReference = defer(() => import('./CommandReference.jsx'));
const AboutDialog = defer(() => import('./AboutDialog.jsx'));
const MoveDialog = defer(() => import('./MoveDialog.jsx'));
const PreferencesDialog = defer(() => import('./PreferencesDialog.jsx'));
const FileLayoutBar = defer(() => import('./FileLayoutBar.jsx'));
const FormingDialog = defer(() => import('./forming/FormingDialog.jsx'));
const StudiesDialog = defer(() => import('./StudiesDialog.jsx'));
const MaterialsDialog = defer(() => import('./MaterialsDialog.jsx'));
const FormingToolsDrawer = defer(() => import('./FormingToolsDrawer.jsx'));
const FoldPlayer = defer(() => import('./forming/FoldPlayer.jsx'));
const FlightPlayer = defer(() => import('./flight/FlightPlayer.jsx'));
const MotionPlayer = defer(() => import('./motion/MotionPlayer.jsx'));
const LearnPanel = defer(() => import('./learn/LearnPanel.jsx'));
const HelpBot = defer(() => import('./help/HelpBot.jsx'));

const INITIAL_SOURCE = STARTERS[0].source;
const PAGE_ID = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;   // this page, for the list of files each open page has (open_files.py)
const STARTER_ICONS = { Box, Boxes, FileText, Square, Frame };
// the number (with its unit) around a caret: a click on 100 mm selects all of it, so typing replaces the size
const numberAt = (text, at) => { for (const found of text.matchAll(/-?\d+(?:\.\d+)?(?: ?(?:mm|cm|m|deg|°))?/g)) if (at >= found.index && at <= found.index + found[0].length) return [found.index, found.index + found[0].length]; return null; };

const OPEN_VIEWS = ['three', 'recipe', 'source', 'split'];
const LENS_VIEWS = ['recipe', 'three', 'source', 'knowledge', 'split', 'optimize'];
const openView = () => { const value = getValues()['general.openIn']; return OPEN_VIEWS.includes(value) ? value : 'three'; };   // Preferences, General, Open models in

export default function App() {
  const popouts = usePopoutWindows();
  useMovableDialogs();
  const [sourcePath, setSourcePath] = useState('');
  const [tab, setTab] = useState(openView), [rightPanel, setRightPanel] = useState('chat'), [newMenu, setNewMenu] = useState(false), [optimiseSpace, setOptimiseSpace] = useState(false), [docsView, setDocsView] = useState('page');   // the Optimise workspace is chosen: Split then shows Optimise and 3D side by side
  useEffect(() => {   // the New menu closes on Escape or a click anywhere else
    if (!newMenu) return undefined;
    const close = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !event.target.closest?.('.new-menu-wrap')) setNewMenu(false); };
    window.addEventListener('keydown', close); window.addEventListener('pointerdown', close);
    return () => { window.removeEventListener('keydown', close); window.removeEventListener('pointerdown', close); };
  }, [newMenu]);
  const libraryWidth = usePanelSize('mt-library-width', { initial: 238, min: 180, max: 480 });
  const learnWidth = usePanelSize('mt-learn-width', { initial: 430, min: 320, max: 760 });
  // The Learn panel: null when closed, otherwise the page it shows ('home', a tutorial id, or 'git'). It reopens where it was.
  const [learnPage, setLearnPageState] = useState(() => { try { return window.localStorage.getItem('mt-learn.page') || null; } catch { return null; } });
  const lastLearnPage = useRef(learnPage || 'home');
  const [learnStep, setLearnStep] = useState(null);   // a step to scroll to once the page shows: {id, n}
  const setLearnPage = page => { if (page) lastLearnPage.current = page; setLearnPageState(page); try { if (page) window.localStorage.setItem('mt-learn.page', page); else window.localStorage.removeItem('mt-learn.page'); } catch { /* not remembered */ } };
  useEffect(() => {   // the Learn ribbon and the Learn workspace open the panel
    const open = event => { setLearnPage(event.detail?.page || lastLearnPage.current); setLearnStep(event.detail?.step ? { id: event.detail.step, n: Date.now() } : null); };
    const onSpace = event => { if (event.detail?.space === 'learn') setLearnPage(lastLearnPage.current); };
    window.addEventListener('mt-learn', open); window.addEventListener('mt-workspace-change', onSpace);
    return () => { window.removeEventListener('mt-learn', open); window.removeEventListener('mt-workspace-change', onSpace); };
  }, []);
  const [actionsHost, setActionsHost] = useState(null), [statusHost, setStatusHost] = useState(null);
  const [stepOpen, setStepOpen] = useState(false);
  const [fileOpen, setFileOpen] = useState(false);
  const [anyOpen, setAnyOpen] = useState(false), [exportOpen, setExportOpen] = useState(false);   // Exchange > Import (any file) and Export (every format)
  const importedFile = result => { open(result.source_path); window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.project, created_source_path: result.source_path } })); setNotice(`Imported ${result.path} into ${result.project}${result.kind === 'cloud' ? ' as a fitted surface' : result.closed ? ' as a solid' : ' as a surface'}.`); };
  const importedStep = result => { open(result.source_path); window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.project, created_source_path: result.source_path } })); const said = result.updated ? `Updated ${result.project} from the STEP file. The files as they were are in reference/previous.` : `Imported ${result.parts} part${result.parts === 1 ? '' : 's'}${result.assemblies ? ` in ${result.assemblies} sub-assembl${result.assemblies === 1 ? 'y' : 'ies'}` : ''}${result.fasteners ? ' and the fasteners' : ''} into ${result.project}. Right-click a part and choose Convert to editable MT to rebuild it.`; if (!result.updated && result.instances > 1) notices.notify({ ...describeNotice(said, 'success'), source: 'notice', actions: [{ id: `mates.find:${result.source_path}`, label: 'Find mates' }] }); else setNotice(said); };
  const [dockHidden, setDockHiddenState] = useState(() => { try { return localStorage.getItem('mt-dock-hidden') === '1'; } catch { return false; } });   // the right-hand panel (Inspect, Chat ...) is folded away
  useEffect(() => {   // a layout was applied: the right-hand pane as it saved it
    const again = () => { try { setDockHiddenState(localStorage.getItem('mt-dock-hidden') === '1'); } catch { /* not readable */ } };
    window.addEventListener(LAYOUT_EVENT, again);
    return () => window.removeEventListener(LAYOUT_EVENT, again);
  }, []);
  useEffect(() => {   // opening a workspace applies the layout tied to it (Preferences > Layout), without a reload
    let shown = '';   // say so only when the layout changes: a new model re-opening the same workspace gave "Layout Default applied" (x2) every time
    const opened = event => { const layout = layoutForSpace(window.localStorage, event.detail?.space); if (layout) { applyLive(layout); if (layout.name !== shown) { shown = layout.name; setNotice(`Layout ${layout.name} applied for this workspace.`); } } };
    window.addEventListener('mt-workspace-change', opened);
    return () => window.removeEventListener('mt-workspace-change', opened);
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const setDockHidden = hide => { setDockHiddenState(hide); try { localStorage.setItem('mt-dock-hidden', hide ? '1' : '0'); } catch { /* private window */ } };
  const [pinned, setPinned] = useState(false), [homeHidden, setHomeHidden] = useState(true);   // homeHidden: the library is put away even on Home. Starts true: the app opens with the library closed (user, 2026-12-07); the books button opens it
  const [forming, setForming] = useState(null), [foldPlayer, setFoldPlayer] = useState(false), [formingStudy, setFormingStudy] = useState(null);   // the dieless folding study, opened from the Simulation > Forming ribbon
  useEffect(() => {
    const open = event => { if (event.detail?.tab === 'play') setFoldPlayer(true); else { setFormingStudy(event.detail?.study || null); setForming(event.detail?.tab || 'study'); } };
    window.addEventListener('mt-forming', open);
    return () => window.removeEventListener('mt-forming', open);
  }, []);
  const [sheetTools, setSheetTools] = useState(false);   // Sheet > Tool catalogue: the forming-tools drawer
  useEffect(() => {
    const open = () => setSheetTools(true);
    window.addEventListener('mt-sheet-tools', open);
    return () => window.removeEventListener('mt-sheet-tools', open);
  }, []);
  const [materials, setMaterials] = useState(null);   // the Materials workspace: browse, import an EduPack table, remove imports
  useEffect(() => {
    const open = event => setMaterials(event.detail?.command || 'browse');
    window.addEventListener('mt-materials', open);
    return () => window.removeEventListener('mt-materials', open);
  }, []);
  const notices = useNotices(), { setNotice, setProblems } = notices;
  const onNoticeAction = async (id, notice) => {   // the buttons a notice can carry
    if (id === 'help.explain') { window.dispatchEvent(new CustomEvent('mt-help', { detail: { error: notice?.detail || notice?.message || '' } })); return; }
    if (id === 'optimise.cancel') {
      try {
        const { run } = await api('/api/optimization/active');
        if (!run) { notices.notify({ kind: 'info', message: 'No optimisation is running any more.' }); return; }
        await api('/api/optimization/cancel', { method: 'POST', body: JSON.stringify({ id: run.id }) });
        notices.notify({ kind: 'success', message: 'Stopping the optimisation after the design being built.' });
      } catch (failure) { setProblems([failure.message]); }
    } else if (id === 'optimise.show') window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'optimise' } }));
    else if (id === 'clash.show') window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'inspect:interference' } }));
    else if (id.startsWith('parameter.change:')) window.dispatchEvent(new CustomEvent('mt-parameter-change', { detail: { name: id.split(':')[1], value: id.split(':').slice(2).join(':') } }));      // DM-112
    else if (id === 'drag.keep') window.dispatchEvent(new Event('mt-drag-keep'));      // DM-111
    else if (id.startsWith('mates.find:')) findMates(id.slice(11));      // AS-160: offered once after a STEP import
    else if (id === 'sketch.tangent-plane') window.dispatchEvent(new Event('mt-tangent-plane'));      // SK-003
    else if (id === 'problems.open') window.dispatchEvent(new Event('mt-open-problems'));
    else if (id === 'prefs.assistant') setPrefs({ page: 'assistant' });
  };   // setNotice(text) and setProblems([text]) work as before; notices.notify takes a title and actions
  useEffect(() => {   // Ctrl+F1 hides or shows the whole ribbon (layout.ribbonHidden, 2026-12-09)
    const key = event => { if (event.key === 'F1' && (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey) { event.preventDefault(); updateSetting('layout.ribbonHidden', !getValues()['layout.ribbonHidden']); } };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);
  useEffect(() => {   // the ribbon's search box opens the same palette
    const open = () => setPaletteOpen(true);
    window.addEventListener('mt-open-palette', open);
    return () => window.removeEventListener('mt-open-palette', open);
  }, []);
  useEffect(() => {   // a blocked action says why, as a notice
    const hint = event => setNotice(event.detail?.text || '', 'info'), full = event => notices.notify(event.detail || {});
    window.addEventListener('mt-hint', hint); window.addEventListener('mt-notify', full);      // mt-notify: a whole notice, with its kind and buttons
    return () => { window.removeEventListener('mt-hint', hint); window.removeEventListener('mt-notify', full); };
  }, []);
  const [createOpen, setCreateOpen] = useState(false), [creating, setCreating] = useState(false), [newFromFile, setNewFromFile] = useState(''), newFileInput = useRef(null);
  const [projectOpen, setProjectOpen] = useState(false), [projectCreating, setProjectCreating] = useState(false);
  const [projects, setProjects] = useState([]), [drafts, setDrafts] = useState([]), [newProject, setNewProject] = useState('');
  const [fileProject, setFileProject] = useState(''), [newFileName, setNewFileName] = useState('NewModel.mt');
  const [createError, setCreateError] = useState('');
  const [newProjectName, setNewProjectName] = useState('');   // a new project's own name (Pen), when it is not the first file's (Barrel)
  const [newSource, setNewSource] = useState(INITIAL_SOURCE), [newStarter, setNewStarter] = useState(STARTERS[0].id), [codeOpen, setCodeOpen] = useState(false), [copyOpen, setCopyOpen] = useState(false);
  const [deleteDialog, setDeleteDialog] = useState(null), [deleting, setDeleting] = useState(false), [deleteError, setDeleteError] = useState('');
  const [folderConfirmation, setFolderConfirmation] = useState('');
  const [startOpen, setStartOpen] = useState(true), [libraryPaths, setLibraryPaths] = useState([]);
  const [fileKinds, setFileKinds] = useState({});   // path: Part, Assembly or Document, told by each open workspace
  const noteKind = useCallback((path, kind) => setFileKinds(now => (!kind || now[path] === kind ? now : { ...now, [path]: kind })), []);
  // The Model Library is hidden while you work. It shows on Home, or when the library button is pinned open.
  const collapsed = !((startOpen && window.innerWidth >= 680 && !homeHidden) || pinned), setCollapsed = hide => setPinned(!hide);
  const toggleLibrary = () => { if (collapsed) { setPinned(true); setHomeHidden(false); } else { setPinned(false); setHomeHidden(true); } };
  // A part opened from the library: the library puts itself away at the next click outside it, so it does not keep the space (user, 2026-12-08).
  // Browsing (clicks inside the library) and choosing a workspace (the big Design button, 2026-12-12) keep it open; the books button opens it again.
  const libraryLeave = useRef(false);
  const openedFromLibrary = () => { libraryLeave.current = true; };
  useEffect(() => {
    if (collapsed) { libraryLeave.current = false; return undefined; }
    const away = event => {
      if (!libraryLeave.current || event.target?.closest?.('.library-panel, .library-toggle, .library-handle, .ribbon-space, [role="dialog"], [role="menu"]')) return;
      // after the click, not at the press: the page moves when the library goes, and the button pressed had moved from under the pointer, so its click was lost (GAP-044)
      const put = () => setTimeout(() => { if (!libraryLeave.current) return; libraryLeave.current = false; setPinned(false); setHomeHidden(true); }, 0);
      window.addEventListener('pointerup', put, { once: true, capture: true });
    };
    document.addEventListener('pointerdown', away, true);
    return () => document.removeEventListener('pointerdown', away, true);
  }, [collapsed]);
  const [restore, setRestore] = useState(null);
  const [openTabs, setOpenTabs] = useState([]), [unsavedPaths, setDirtyPaths] = useState({}), [closing, setClosing] = useState(null);
  const openWork = useOpenWork(), dirtyPaths = useMemo(() => withOpenWork(unsavedPaths, openWork), [unsavedPaths, openWork]);   // an open sketch with changes counts as unsaved
  const walk = useWalkthrough();   // the Get-started list on the Start page
  const [zen, setZen] = useState(false);   // Zen mode: only the model and the view switch; F9 or Esc brings everything back
  const [previewPath, setPreviewPath] = useState('');   // the one tab a single click in the library opened: italic, replaced by the next click, kept by a double-click or an edit
  const createdWorkspaces = useRef(new Map());
  const [paletteOpen, setPaletteOpen] = useState(false), [shortcutsOpen, setShortcutsOpen] = useState(false), [referenceOpen, setReferenceOpen] = useState(false), [aboutTab, setAboutTab] = useState(null);
  const [moduleTools, setModuleTools] = useState(null), [prefs, setPrefs] = useState(null);
  // Find mates for one file: at once when it is the open one, else as soon as it has opened (the import notice, the Chat's STEP card)
  const matesFor = useRef(''), findMates = path => { if (moduleTools?.path === path) startPartWork({ mode: 'mates' }); else { matesFor.current = path; open(path); } };
  const findMatesNow = useRef(null); findMatesNow.current = findMates;
  useEffect(() => { const on = event => findMatesNow.current(event.detail.path); window.addEventListener('mt-find-mates', on); return () => window.removeEventListener('mt-find-mates', on); }, []);
  const matesReady = moduleTools?.path === matesFor.current && moduleTools?.modules?.length > 0 && Boolean(moduleTools.source);      // the name of the file is there before its text
  useEffect(() => { if (matesFor.current && matesReady) { matesFor.current = ''; startPartWork({ mode: 'mates' }); } }, [matesReady]);
  const settings = useSettings(), theme = settings['appearance.theme'];
  const commands = useMemo(() => allCommands(moduleTools?.catalog), [moduleTools?.catalog]);
  const keymap = useMemo(() => buildKeymap(commands, settings['shortcuts.bindings']), [commands, settings]);
  // the search on the top bar: a box that says what it is and its key; on the Start screen it takes the middle, where the view switch does nothing (2026-12-11)
  const searchBox = <button type="button" className={`command-search search-box ${startOpen ? 'wide' : ''}`} onClick={() => setPaletteOpen(true)} title="Search commands and models (Ctrl+K)" aria-label="Search commands and models"><Search size={14} aria-hidden="true" /><span>Search commands and models</span><kbd>Ctrl K</kbd></button>;
  const keysById = useMemo(() => new Map(commands.map(command => [command.id, effectiveKeys(command, settings['shortcuts.bindings'])]).filter(([, keys]) => keys.length)), [commands, settings]);   // the palette shows a row's key as the person set it
  const keyRows = useMemo(() => commands.map(command => ({ keys: effectiveKeys(command, settings['shortcuts.bindings']).join(' / '), label: command.label, text: command.help, group: command.group })).filter(row => row.keys), [commands, settings]);
  const cycleTheme = () => updateSetting('appearance.theme', nextTheme(theme));
  useEffect(() => {   // actions from the ribbon that belong to the whole app
    const onAction = event => {
      const action = event.detail?.action;
      if (action === 'theme') cycleTheme(); else if (action === 'preferences' || action.startsWith('preferences:')) setPrefs(action.includes(':') ? { page: action.split(':')[1] } : {}); else if (action === 'shortcuts') setShortcutsOpen(true);
      else if (action === 'app:knowledge') activateTab('knowledge'); else if (action === 'app:start') setStartOpen(true); else if (action === 'app:library') toggleLibrary(); else if (action === 'app:library-open') { libraryLeave.current = false; setPinned(true); setHomeHidden(false); }   // open and stays, whatever it was (GAP-044: the press of the button itself had just put it away)
      else if (action === 'app:palette:Go to view' && !(moduleTools?.document?.views || []).some(view => view?.name)) setNotice('No saved views yet: View > Save view keeps the current camera under a name.');   // View > Named views
      else if (action === 'app:palette' || action.startsWith('app:palette:')) setPaletteOpen(action.slice(12) || true); else if (action.startsWith('app:parts:')) startPartWork({ mode: action.slice(10) }); else if (action === 'app:couple-joints') openCoupleJoints(); else if (action === 'app:import-step') setStepOpen(true); else if (action === 'app:import-file') setFileOpen(true); else if (action === 'app:import') setAnyOpen(true); else if (action === 'app:export' || action.startsWith('app:export:')) setExportOpen(action.slice(11) || true);
      else if (action === 'app:open-file') chooseMtFiles().then(openFromDisk);
      else if (action.startsWith('app:view:')) { setStartOpen(false); activateTab(action.slice(9)); }   // a page asks for a view, e.g. Optimise's Show in 3D asks for Split
    };
    window.addEventListener('mt-action', onAction);
    return () => window.removeEventListener('mt-action', onAction);
  });
  useEffect(() => {   // ribbon commands that run one engine command on the open model (Assemble > Contact > Turn all contact sets on, off)
    const onRun = event => {
      const { command, params, quiet, reply } = event.detail || {};   // reply: a view tool that needs the answer (the part triad, AS-017); it is told failures too
      if (!moduleTools) { if (reply) reply({ ok: false, error: 'Open a model first.' }); else setNotice('Open a model first.'); return; }
      moduleTools.run(command, params || {}).then(result => { reply?.(result); if (!quiet) setNotice(result?.summary || result?.message || 'Done.'); })
        .catch(failure => { if (reply) reply({ ok: false, error: failure.message }); if (!reply || !quiet) setProblems([failure.message]); });   // quiet: a view toggle (construction geometry)
    };
    window.addEventListener('mt-run-command', onRun);
    return () => window.removeEventListener('mt-run-command', onRun);
  });
  useEffect(() => {   // in Documents the top bar's views are of the document: the page, its code, or both (DocumentsWorkspace.jsx says which is on)
    const onView = event => setDocsView(event.detail?.view || 'page');
    window.addEventListener('mt-docs-view-is', onView);
    return () => window.removeEventListener('mt-docs-view-is', onView);
  }, []);
  useEffect(() => {   // choosing the Optimise workspace in the ribbon opens its screen; choosing any other brings the 3D view back
    const onWorkspace = event => {
      const optimise = event.detail?.space === 'optimise';
      setOptimiseSpace(optimise);
      if (event.detail?.space !== 'robotics' && (tab === 'twin' || tab === 'camera')) activateTab('three');   // leaving Robotics closes the digital twin and the camera
      if (event.detail?.space === 'agentic') { if (tab !== 'agentic') activateTab('agentic'); return; }   // the Agentic workspace: versions, diagrams, skills, with the chat beside
      if (event.detail?.space === 'documents') { if (tab !== 'documents') activateTab('documents'); return; }   // the Documents workspace: library, read, write, requirements
      if (tab === 'agentic' || tab === 'documents' || tab === 'drawingcheck') { activateTab(optimise ? 'optimize' : 'three'); return; }
      if (optimise) { if (tab !== 'optimize' && tab !== 'split') activateTab('optimize'); } else if (tab === 'optimize') activateTab('three');   // in a split, the panes just change
    };
    window.addEventListener('mt-workspace-change', onWorkspace);
    // Review > Drawing check is a page of its own (the drawing and its redraw report); the other Review tabs work on the 3D view
    const REVIEW_TABS = WORKSPACES.find(item => item.id === 'review').tabs.filter(id => id !== 'drawing_check');   // all of them: Make and Ask left the drawing page under their buttons
    const onRibbonTab = event => {
      const next = event.detail?.tab;
      if (next === 'drawing_check') { if (tab !== 'drawingcheck') activateTab('drawingcheck'); return; }
      if (tab === 'drawingcheck' && REVIEW_TABS.includes(next)) {
        window.mtRibbonNext = next;   // the 3D view mounts a ribbon of its own: told by an event, it was not there yet to hear it, opened on Drawing check and brought this page back
        activateTab('three');
      }
    };
    window.addEventListener('mt-ribbon-tab', onRibbonTab);
    const onTwin = event => { const command = event.detail?.command || ''; if (command === 'open' || command === 'sim' || command === 'live' || command.startsWith('model:')) { if (tab !== 'twin') activateTab('twin'); } if (command === 'sim') api('/api/twin/configure', { method: 'POST', body: JSON.stringify({ source: 'sim' }) }).catch(() => {}); else if (command.startsWith('model:')) api('/api/twin/configure', { method: 'POST', body: JSON.stringify({ model: command.slice(6) }) }).catch(() => {}); };
    window.addEventListener('mt-twin-command', onTwin);
    const onCamera = event => { const command = event.detail?.command || ''; const source = /^source:(virtual|webcam|stream)$/.exec(command)?.[1]; if (source) window.mtCameraRequest = { source }; if (command === 'open' || source) { if (tab !== 'camera') activateTab('camera'); } };
    window.addEventListener('mt-camera-command', onCamera);
    return () => { window.removeEventListener('mt-workspace-change', onWorkspace); window.removeEventListener('mt-ribbon-tab', onRibbonTab); window.removeEventListener('mt-twin-command', onTwin); window.removeEventListener('mt-camera-command', onCamera); };
  });
  const dirtyRef = useRef(false);
  const libraryBeforeKnowledge = useRef(null);
  const libraryFresh = useRef(false);   // the library list came from the server, not from the copy kept from the last visit
  useEffect(() => {
    const mobile = window.matchMedia('(max-width: 680px)');
    const resize = event => { if (event.matches) setCollapsed(true); };
    mobile.addEventListener('change', resize);
    return () => mobile.removeEventListener('change', resize);
  }, []);
  useEffect(() => {
    const apply = ({ projects: names, entries, tags }) => { const draft = name => (tags || {})[name] === 'draft'; setProjects((names || []).filter(name => !draft(name))); setDrafts((names || []).filter(draft)); setLibraryPaths((entries || []).map(row => row.source_path)); };
    // the list kept from the last visit only fills the first load: after a change it is older than what the window already has
    const refresh = event => apiLibrary(event ? undefined : kept => apply(kept), { after: Boolean(event), added: event?.detail?.added }).then(fresh => { libraryFresh.current = true; apply(fresh); }).catch(error => setProblems([error.message]));
    refresh(); window.addEventListener('mt-library-changed', refresh);
    return () => window.removeEventListener('mt-library-changed', refresh);
  }, []);
  const setDirty = useCallback((path, value) => { setDirtyPaths(previous => previous[path] === value ? previous : { ...previous, [path]: value }); }, []);
  dirtyRef.current = Object.values(dirtyPaths).some(Boolean);   // any tab, for the leave-page warning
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
    setOptimiseSpace(current => next === 'optimize' ? true : next === 'split' ? current : false);   // choosing a design view leaves the Optimise workspace; Split keeps whichever is chosen
    if (next === 'knowledge' && tab !== 'knowledge') {
      libraryBeforeKnowledge.current = collapsed;
      setCollapsed(true);
    } else if (tab === 'knowledge' && next !== 'knowledge' && libraryBeforeKnowledge.current !== null) {
      setCollapsed(libraryBeforeKnowledge.current);
      libraryBeforeKnowledge.current = null;
    }
    setTab(next);
  };
  const showThree = () => changeTab(tab === 'split' ? 'split' : 'three');   // 3D commands keep the split view when it is open
  const activateTab = next => {
    if (popouts.targets[`view:${next}`]) popouts.focus(`view:${next}`);
    else changeTab(next);
  };
  const toggleViewPopout = (mode, label) => {
    const id = `view:${mode}`;
    if (popouts.targets[id]) { popouts.close(id); changeTab(mode); return; }
    if (!popouts.open(id, label)) { setProblems(['Your browser blocked the pop-out window. Allow pop-ups for this local app and try again.']); return; }
    if (tab === mode) changeTab(['recipe', 'three', 'source', 'knowledge'].find(item => item !== mode && !popouts.targets[`view:${item}`]) || mode);
  };
  const toggleDockPopout = () => {
    if (popouts.targets.dock) popouts.close('dock');
    else if (!popouts.open('dock', 'Workspace panels')) setProblems(['Your browser blocked the pop-out window. Allow pop-ups for this local app and try again.']);
  };
  // a model that opens shows the Chat in the side panel (the user, 2026-12-07); Inspect is one click away
  useEffect(() => { if (sourcePath && !popouts.targets['panel:chat']) setRightPanel('chat'); }, [sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  const togglePanelPopout = (panel, label) => {
    const id = `panel:${panel}`;
    if (popouts.targets[id]) { popouts.close(id); setRightPanel(panel); return; }
    if (popouts.targets.dock) popouts.close('dock');
    if (!popouts.open(id, label)) { setProblems(['Your browser blocked the pop-out window. Allow pop-ups for this local app and try again.']); return; }
    if (rightPanel === panel) setRightPanel(panel === 'inspector' ? 'chat' : 'inspector');
  };
  useEffect(() => {
    const close = event => {
      if (event.key === 'Escape' && zen && !document.querySelector('.modal-backdrop, .command-palette, .cm-mt-peek, .crumb-menu')) { setZen(false); return; }
      if (event.key === 'Escape' && startOpen && sourcePath && !createOpen && !projectOpen) setStartOpen(false);
    };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [startOpen, sourcePath, createOpen, projectOpen, zen]);
  const viewCommand = (action, pose) => { setStartOpen(false); showThree(); window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: pose ? { action, pose } : { action } })), 60); };
  useEffect(() => {
    const keys = event => {
      const action = matchEvent(event, keymap);
      if (!action) return;
      if (action === 'palette') { event.preventDefault(); setPaletteOpen(value => !value); return; }
      if (action === 'save') { event.preventDefault(); if (!document.querySelector('.modal-backdrop')) window.dispatchEvent(new Event('mt-save')); return; }
      if (action === 'preferences') { event.preventDefault(); setPrefs(value => value ? null : {}); return; }
      if (action === 'problems') { event.preventDefault(); window.dispatchEvent(new Event('mt-open-problems')); return; }
      if (action === 'zen') { event.preventDefault(); setZen(value => !value); return; }
      if (action === 'open-file') { event.preventDefault(); if (!document.querySelector('.modal-backdrop')) window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'app:open-file' } })); return; }   // not the browser's own Open
      if (action.startsWith('panel:')) {   // the side panel's tabs
        if (document.querySelector('.modal-backdrop')) return;
        event.preventDefault();
        if (!sourcePath || startOpen) { showHint('noModel'); return; }
        const panel = action.slice(6);
        if (popouts.targets[`panel:${panel}`]) popouts.focus(`panel:${panel}`); else { setDockHidden(false); setRightPanel(panel); }
        return;
      }
      if (action.startsWith('tab:') || ['tab-close', 'tab-next', 'tab-previous', 'library-toggle', 'dock-toggle'].includes(action)) {   // views, model tabs and panels, as in the top bar
        if (document.querySelector('.modal-backdrop')) return;
        event.preventDefault();
        if (action === 'library-toggle') { toggleLibrary(); return; }
        if (!sourcePath) { showHint('noModel'); return; }
        if (action.startsWith('tab:')) { setStartOpen(false); activateTab(action.slice(4)); }
        else if (action === 'dock-toggle') { if (!startOpen) setDockHidden(!dockHidden); }
        else if (action === 'tab-close') { if (!startOpen) closeTab(sourcePath); }
        else if (openTabs.length > 1) { const step = action === 'tab-next' ? 1 : -1, at = openTabs.indexOf(sourcePath); setSourcePath(openTabs[(at + step + openTabs.length) % openTabs.length]); setStartOpen(false); }
        return;
      }
      if (document.querySelector('.modal-backdrop')) return;           // a dialog is open: leave plain keys to it
      // A sketch is open: its letters are its own (D is Dimension there, Extrude cut here). The sketch editor takes them first, but only once its
      // listener is in place; a 3D shortcut must never run under it, even in that moment
      if (document.querySelector('.sketch-editor') && !event.ctrlKey && !event.metaKey && !event.altKey) return;
      event.preventDefault();
      const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
      if (action === 'shortcuts') setShortcutsOpen(true);
      else if (startOpen) showHint('noModel');
      else if (tab !== 'three' && tab !== 'split') showHint('needs3d');
      else if (action.startsWith('pickmode:')) fire('mt-entity-mode-key', { action: action.slice(9) });
      else if (action.startsWith('insert:')) { if (moduleTools) fire('mt-insert-module', { class: action.slice(7) }); else showHint('noModel'); }
      else if (action === 'rename-module' || action === 'delete-module') fire('mt-module-key', { action: action.split('-')[0] });
      else runAction(action);
    };
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, [tab, startOpen, keymap, moduleTools, sourcePath, openTabs, dockHidden, collapsed]);
  const MAX_TABS = 8;
  const openTab = path => setOpenTabs(previous => {
    if (previous.includes(path)) return previous;
    const next = [path, ...previous];   // the newest tab goes first (left), so it is always in view
    while (next.length > MAX_TABS) { const drop = next.findLastIndex(other => other !== path && !dirtyPaths[other]); if (drop < 0) break; next.splice(drop, 1); }   // drops the oldest (rightmost) tab, never one with unsaved changes
    return next;
  });
  useEffect(() => {   // "Open part in new tab" on an assembly's module (BrowserTree) asks for the part's own file, as in SolidWorks or CATIA
    // `created`: a file just made (the chat's Save as new part) is not in the library list until it refreshes, and opens all the same
    const listener = event => { const path = event.detail?.path; if (/^User Library\/[^/]+\/Documents\/[^/]+\.mt$/.test(path || '')) { showDocument(path, event.detail?.page || 'read'); return; }   // a document is read in Documents, not built as a model
      if (path && (libraryPaths.includes(path) || event.detail?.created)) open(path, ...(OPEN_VIEWS.includes(event.detail?.view) ? [event.detail.view] : [])); };   // `view`: the chat opens a part it made in Split, code and 3D together
    window.addEventListener('mt-open-model', listener);
    return () => window.removeEventListener('mt-open-model', listener);
  });
  useEffect(() => { if (sourcePath && !startOpen) walk.tick('open'); }, [sourcePath, startOpen]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (Object.values(dirtyPaths).some(Boolean)) walk.tick('change'); }, [dirtyPaths]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (sourcePath && !startOpen && (tab === 'source' || tab === 'split')) walk.tick('code'); }, [tab, sourcePath, startOpen]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (previewPath && dirtyPaths[previewPath]) setPreviewPath(''); }, [dirtyPaths, previewPath]);   // changing the model keeps its tab
  useEffect(() => { if (previewPath && !openTabs.includes(previewPath)) setPreviewPath(''); }, [openTabs, previewPath]);
  const removeTab = path => {
    forgetOpenWork(path);
    createdWorkspaces.current.delete(path);
    const index = openTabs.indexOf(path), remaining = openTabs.filter(other => other !== path);
    setOpenTabs(remaining);
    setDirtyPaths(previous => { const { [path]: _gone, ...rest } = previous; return rest; });
    if (path === sourcePath) { const next = remaining[Math.min(index, remaining.length - 1)] || ''; setSourcePath(next); if (!next) setStartOpen(true); }
  };
  // A new model closed without ever being used (still the starter file, nothing unsaved) is removed, so NewModel does not fill up
  // with empty NewModel7, NewModel8 ...; the server decides (studio_new_model.discard_untouched) and keeps anything changed or used.
  const discardIfUntouched = path => {
    if (readDraft(path)) return;   // a recovery draft of it is kept on the Start page: it needs its file
    if (!/^User Library\/[^/]+\/(library\/)?[^/]+\.mt$/.test(path)) return;   // a project's file or a part in its library/ folder; the server keeps anything changed, tracked or used
    api('/api/library/new-model/discard', { method: 'POST', body: JSON.stringify({ source_path: path, page: PAGE_ID }) }).then(result => {
      if (!result?.deleted) return;
      forgetRecent(path);
      setNotice(`${path.split('/').pop().replace(/\.mt$/, '')} was still empty, so it was removed.`);
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { deleted_source_path: path } }));
    }).catch(() => { /* kept: nothing is lost by keeping an empty file */ });
  };
  const closeTab = path => {
    const name = path.split('/').pop().replace(/\.mt$/, '');
    if (openWorkNames(path).length) { setClosing(path); return; }   // no draft holds an open sketch: ask
    if (!dirtyPaths[path]) { removeTab(path); discardIfUntouched(path); return; }
    if (settings['general.drafts']) { setNotice(`${name} had unsaved changes. They are kept as a recovery draft on the Start page.`); removeTab(path); } else setClosing(path);
  };
  const restoreDraft = path => {
    const draft = readDraft(path);
    if (!draft) { setProblems(['That draft is no longer available.']); return; }
    createdWorkspaces.current.delete(path);
    setRestore({ path, source: draft.source, nonce: Date.now() });
    openTab(path); setSourcePath(path); changeTab('source'); setStartOpen(false); setNotice(''); setProblems([]);
  };
  // A single click in the library opens a preview tab: it takes the place of the earlier preview (unless that one has changes), so browsing
  // the library does not fill the strip. Anything else that opens a model keeps its tab, and so does a model that is already open.
  const openPreviewTab = path => {
    const old = previewPath && previewPath !== path ? previewPath : '';
    if (openTabs.includes(path)) return;
    if (old && openTabs.includes(old) && !dirtyPaths[old]) {
      setOpenTabs(openTabs.map(other => other === old ? path : other));
      createdWorkspaces.current.delete(old);
      setDirtyPaths(previous => { const { [old]: _gone, ...rest } = previous; return rest; });
      discardIfUntouched(old);
    } else openTab(path);
    setPreviewPath(path);
  };
  const keepTab = path => { if (path === previewPath) setPreviewPath(''); };
  const open = (path, mode = LENS_VIEWS.includes(tab) ? tab : openView(), options = {}) => {   // the view that is chosen now (Nodes, 3D, Code, Graph, Split), so a model opens as the Start page shows; the Preferences' view otherwise
    rememberRecent(path);
    if (options.preview && settings['general.previewTabs'] !== false) openPreviewTab(path); else { openTab(path); keepTab(path); }
    setStartOpen(false);
    setSourcePath(path); changeTab(mode); setNotice(''); setProblems([]);
    if (window.innerWidth < 680) setCollapsed(true);
  };
  const [flightPlayer, setFlightPlayer] = useState(false);   // Simulation > Flight: the example model and the flight panel
  const [studiesProject, setStudiesProject] = useState('');   // the Studies dialog of one project (right-click a project > Studies)
  const [studyStart, setStudyStart] = useState({ n: 0, launch: null, joint: '' });   // a saved study opened again: the settings the panel starts from
  useEffect(() => {
    const onStudies = event => setStudiesProject(event.detail?.project || '');
    const onStudy = event => {   // StudiesDialog > Open in ...: the study's model, in its workspace, with its saved settings (studyOpen.js)
      const record = event.detail?.record || {}, model = record.about?.model || record.data?.run?.study?.model || record.parts?.evaluator?.values?.source || '';
      if (record.source === 'flight' && model) { open(model, 'three'); setStudyStart(start => ({ n: start.n + 1, launch: flightLaunch(record), joint: '' })); setFlightPlayer(true); setMotionPlayer(null); }
      else if (record.source === 'motion' && model) { open(model, 'three'); setStudyStart(start => ({ n: start.n + 1, launch: null, joint: record.values?.joint || '' })); setFlightPlayer(false); setMotionPlayer(record.values?.kind === 'sweep' ? 'sweep' : 'drop'); }
      else if (record.source === 'optimise' && model) { setPendingStudy(model, { run: record.run, title: record.title, snapshot: record.data?.run }); setOptimiseTarget(model); open(model, 'optimize'); }
      else if (record.source === 'forming') window.dispatchEvent(new CustomEvent('mt-forming', { detail: { tab: 'accuracy', study: record.data?.result ? { title: record.title, result: record.data.result } : null } }));
      else if (record.source === 'twin') window.dispatchEvent(new CustomEvent('mt-twin-command', { detail: { command: record.values?.arm ? `model:${record.values.arm}` : 'open' } }));
      else setNotice('This study has no workspace to open in.');
    };
    window.addEventListener('mt-studies', onStudies); window.addEventListener('mt-study-open', onStudy);
    return () => { window.removeEventListener('mt-studies', onStudies); window.removeEventListener('mt-study-open', onStudy); };
  });
  const [motionPlayer, setMotionPlayer] = useState(null);   // Simulation > Motion: null, or the run the panel starts on ('drop' | 'sweep' | 'clashes')
  useEffect(() => {
    const onMotion = event => {
      const command = event.detail?.command;
      if (command === 'example-bicycle') open(BICYCLE, 'three');
      else if (command === 'example-arm') open(ARM, 'three');
      else if (command === 'example-ur10e') open(UR10E, 'three');
      else { setMotionPlayer(command === 'sweep' || command === 'clashes' ? command : 'drop'); setFlightPlayer(false); if (sourcePath && !startOpen) showThree(); }
    };
    const onSpace = event => { if (event.detail?.space && event.detail.space !== 'simulation') setMotionPlayer(null); };   // the panel belongs to Simulation
    window.addEventListener('mt-motion', onMotion); window.addEventListener('mt-workspace-change', onSpace);
    return () => { window.removeEventListener('mt-motion', onMotion); window.removeEventListener('mt-workspace-change', onSpace); };
  });
  useEffect(() => {
    const onFlight = event => { if (event.detail?.command === 'example') open(PAPER_PLANE, 'three'); else { setFlightPlayer(true); setMotionPlayer(null); if (sourcePath && !startOpen) showThree(); } };
    const onSpace = event => { if (event.detail?.space && event.detail.space !== 'simulation') setFlightPlayer(false); };   // the flight panel belongs to Simulation: leaving it closes the panel
    window.addEventListener('mt-flight', onFlight); window.addEventListener('mt-workspace-change', onSpace);
    return () => { window.removeEventListener('mt-flight', onFlight); window.removeEventListener('mt-workspace-change', onSpace); };
  });
  const reopened = useRef(false);
  // ?fresh=1: the launcher (studio.ps1 / studio_ctl start) opened this tab: start empty on the Start screen, and keep last time's list
  // saved until a model is opened here (2026-12-09: starting the Studio used to reopen old models, in yet another tab)
  const freshStart = useRef(new URLSearchParams(window.location.search).has('fresh'));
  useEffect(() => {
    if (!freshStart.current) return;
    try { const url = new URL(window.location.href); url.searchParams.delete('fresh'); window.history.replaceState(null, '', url); } catch { /* the address stays */ }
  }, []);
  useEffect(() => {   // this page is open, hidden tab or not: the launcher then opens no second browser tab (studio_ctl page_open)
    const alive = () => { fetch('/api/page-alive', { cache: 'no-store' }).catch(() => {}); };
    alive(); const timer = window.setInterval(alive, 30000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => {   // the files open in this page: another window closing its tab of one must not remove it as an untouched new file (2026-12-11)
    const tell = (paths, last = false) => { fetch('/api/library/open-files', { method: 'POST', headers: { 'Content-Type': 'application/json' }, keepalive: last, body: JSON.stringify({ page: PAGE_ID, paths }) }).catch(() => {}); };
    const now = () => tell(openTabs), leave = () => tell([], true);
    now(); const timer = window.setInterval(now, 30000);
    window.addEventListener('pagehide', leave); window.addEventListener('pageshow', now);
    return () => { window.clearInterval(timer); window.removeEventListener('pagehide', leave); window.removeEventListener('pageshow', now); };
  }, [openTabs]);
  useEffect(() => {   // Start and save: reopen the models that were open last time
    if (reopened.current || !libraryPaths.length || !libraryFresh.current) return;   // check saved tabs against the server's list, not last visit's copy
    reopened.current = true;
    if (!settings['general.reopen'] || freshStart.current) return;
    try {
      const saved = JSON.parse(window.localStorage.getItem('mt-studio.tabs.v1') || '{}');
      const tabs = (saved.tabs || []).filter(path => libraryPaths.includes(path)).slice(0, MAX_TABS);
      if (tabs.length) { setOpenTabs(tabs); setSourcePath(tabs.includes(saved.active) ? saved.active : tabs[0]); setStartOpen(false); }
    } catch { /* nothing saved, or storage blocked */ }
  }, [libraryPaths]);
  useEffect(() => {
    if (!reopened.current) return;
    if (freshStart.current) { if (!openTabs.length) return; freshStart.current = false; }   // a fresh start keeps the old list until a model opens
    try { window.localStorage.setItem('mt-studio.tabs.v1', JSON.stringify({ tabs: openTabs, active: sourcePath })); } catch { /* storage blocked */ }
  }, [openTabs, sourcePath]);
  // Where a new model goes and what it is called come from the server, which looks at the disk: NewModel when that project exists (NewModel.mt, NewModel2.mt ...), else a project of
  // its own; a name is free when no file or folder has it. Asked again when the dialog opens, when the destination changes, and right before the file is made, so a list the page
  // loaded a while ago can never offer a name that is taken. A name the user typed is theirs and is left alone.
  useEffect(() => setCreateError(''), [createOpen, newFileName, newProjectName, fileProject, newSource]);   // the dialog's error goes as soon as something is changed
  const typedName = useRef(false), chosenProject = useRef(false);   // chosenProject: the user picked the destination; a late first suggestion must not undo it
  const headerFor = (source, name) => source.replace(/^MT\s+[A-Za-z_]\w*/, `MT ${name}`);
  useEffect(() => { if (createOpen) setCopyOpen(false); }, [createOpen]);   // the menus start closed each time the dialog opens
  const baseName = () => newFileName.replace(/\.mt$/, '') || 'NewModel';
  // Where the new file goes. A part made in an existing project, or in a new project named apart from it, goes into the project's library/
  // folder with the other parts (as Bottle and TableAssembly keep theirs), so the project folder shows its assembly, documents and main
  // model, not every part beside them. Any other file goes into the project folder itself.
  const placeOf = (project, fileName) => {
    if (project === DRAFTS) { const stem = fileName.replace(/\.mt$/, ''); return { folder: stem, path: `User Library/${stem}/${stem}.mt`, newProject: true, separate: false, draft: true }; }
    const stem = fileName.replace(/\.mt$/, ''), name = project || newProjectName.trim() || stem, separate = !project && name !== stem;
    const sub = newStarter === 'part' && !newFromFile && (project || separate) ? 'library/' : '';
    return { folder: name, path: `User Library/${name}/${sub}${stem}.mt`, newProject: !project, separate };
  };
  const generated = useRef(INITIAL_SOURCE);   // the text a starting point gave: when the box differs, the person has edited it
  const keepEdits = () => newSource === headerFor(generated.current, baseName()) || window.confirm('Replace the code you edited?');
  const chooseStarter = starter => {
    if (!keepEdits()) return;
    generated.current = starter.source; setNewStarter(starter.id); setNewFromFile(''); setNewSource(headerFor(starter.source, baseName()));
  };
  useEffect(() => {   // the Chat's /part and /assembly (chat/newFlows.js): this dialog on that tile, the name and summary from the words; Create makes it
    const onNew = event => {
      const { starter: id, name = '', summary = '' } = event.detail || {}, starter = STARTERS.find(row => row.id === id);
      if (!starter || (createOpen && !keepEdits())) return;
      const source = withSummary(starter.source, summary), stem = name || baseName();
      if (name) { typedName.current = true; setNewFileName(`${name}.mt`); }   // the server's suggestion leaves a given name alone
      generated.current = source; setNewStarter(starter.id); setNewFromFile(''); setCopyOpen(false); setNewSource(headerFor(source, stem));
      setCreateOpen(true);
    };
    window.addEventListener('mt-new-file', onNew);
    return () => window.removeEventListener('mt-new-file', onNew);
  });
  const askName = async project => {
    const suggestion = await api('/api/library/new-model' + (project === undefined || project === DRAFTS ? '' : project ? `?project=${encodeURIComponent(project)}` : '?new=1'));
    return { project: suggestion.draft ? DRAFTS : suggestion.project || '', file: suggestion.file, name: suggestion.name };
  };
  const useSuggestion = suggestion => {
    setFileProject(suggestion.project); setNewFileName(suggestion.file); setNewSource(source => headerFor(source, suggestion.name));
    // the name box already has focus (autoFocus): keep the new suggestion selected, so typing still replaces it (hand build item 1)
    requestAnimationFrame(() => { const box = document.activeElement; if (box?.getAttribute?.('aria-label') === 'New MT filename' && !typedName.current) box.select(); });
  };
  // before the dialog is painted: the open model's project is chosen at once (as an effect, the dialog showed "New project" for a moment
  // and then switched to it)
  useLayoutEffect(() => {
    if (!createOpen || newFromFile) return;
    const start = startProject(sourcePath, projects, fileProject);
    if (start && start !== fileProject) setFileProject(start);
  }, [createOpen]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!createOpen) { typedName.current = false; chosenProject.current = false; return undefined; }
    if (newFromFile) return undefined;
    let cancelled = false;
    const start = startProject(sourcePath, projects, fileProject);
    // a destination chosen before this answer came back is the user's (sketch pass 7: picked New project, then it switched back)
    askName(start || undefined).then(suggestion => { if (!cancelled && !typedName.current && !chosenProject.current) useSuggestion(suggestion); }).catch(() => { /* the typed name is checked when the file is made */ });
    return () => { cancelled = true; };
  }, [createOpen]);   // eslint-disable-line react-hooks/exhaustive-deps
  const chooseProject = async value => {
    chosenProject.current = value === '' ? 'new' : value;     // the latest choice: an answer for an earlier one is dropped
    setFileProject(value);
    if (typedName.current || newFromFile) return;
    try {
      const suggestion = await askName(value);
      if (chosenProject.current !== (value === '' ? 'new' : value)) return;
      // a name typed while the server was asked is the user's: keep it, and the destination just chosen (item 29: Hand_PP1_06.mt became NewModel.mt)
      if (!typedName.current) useSuggestion({ ...suggestion, project: value || suggestion.project });
    } catch { /* checked when the file is made */ }
  };
  // The Document tile: a document lives in <project>/Documents/ and is read and written by the Documents workspace, not built as a model
  // (sent to /api/library/create it was always refused: "Unknown section 'document'"). The Documents workspace sits beside a model, so the
  // document opens there when a model is open; with none open, the notice says where it is.
  const showDocument = (path, page) => {
    try { localStorage.setItem('mt-docs.path', path); localStorage.setItem('mt-docs.page', page); } catch { /* the event below still shows it */ }
    window.dispatchEvent(new CustomEvent('mt-docs-show', { detail: { path, page } }));
    if (!sourcePath) return false;
    setStartOpen(false); window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'documents' } }));
    return true;
  };
  const madeProject = useRef('');
  const createDocument = async (project, name, source, newProject, draft = false) => {
    if (newProject && !projects.includes(project) && madeProject.current !== project) {
      await api('/api/library/projects', { method: 'POST', body: JSON.stringify({ name: project, draft }) });
      madeProject.current = project;   // a document that is then refused must not block its own retry with "That project already exists"
    }
    let made;
    try { made = await api('/api/docs/new', { method: 'POST', body: JSON.stringify({ project, name, source }) }); }
    catch (failure) {
      if (/already exists/i.test(failure.message || '')) throw new Error(`${project}/Documents/${name}.mt is already there: choose another name.`);
      throw failure;
    }
    setCreateOpen(false); setFileProject(''); setNewProjectName('');
    if (newProject) window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: project } }));
    if (showDocument(made.path, 'write')) setNotice(`Created ${made.path}.`);
    else setNotice(`Created ${made.path}. Documents open beside a model: open a model and choose the Documents workspace.`);
  };
  const create = async event => {
    event.preventDefault();
    setCreating(true); setProblems([]); setCreateError('');
    try {
      // "Barrel" is Barrel.mt: typing over the prefilled name took its .mt away, and the form then refused to send without saying why
      let project = fileProject, fileName = /\.mt$/i.test(newFileName) ? newFileName : `${newFileName}.mt`, source = newSource;
      if (fileName !== newFileName) source = source.replace(/^MT\s+[A-Za-z_]\w*/, `MT ${fileName.slice(0, -3)}`);
      if (!typedName.current && !newFromFile) {   // look again right now: the name was free a moment ago, but something may have taken it since
        const fresh = await askName(fileProject);
        project = fresh.project; fileName = fresh.file; source = headerFor(source, fresh.name);
      }
      if (!/^[A-Za-z_]\w*\.mt$/.test(fileName)) throw new Error('Choose a valid .mt filename');
      const place = placeOf(project, fileName), folder = place.folder, path = place.path;
      if (place.separate && !/^[A-Za-z_]\w*$/.test(folder)) throw new Error('A project name is letters, digits and _, starting with a letter');
      if (/\brole\s+Document\s*;/.test(source)) { await createDocument(folder, fileName.slice(0, -3), source, place.newProject || place.separate, Boolean(place.draft)); return; }
      let result;   // a new project and its first file are made in this one call: both, or neither
      try { result = await api('/api/library/create', { method: 'POST', body: JSON.stringify({ source_path: path, source, create_project: place.newProject, draft: Boolean(place.draft) }) }); }
      catch (failure) {
        if (place.separate && /project already exists/i.test(failure.message || '')) throw new Error(`There is already a project ${folder}: choose it in the Project list, or type another name.`);
        if (!/already exists/i.test(failure.message || '')) throw failure;
        const next = await askName(project);   // a name the user typed that is taken: say which one is free
        useSuggestion(next); typedName.current = false;
        throw new Error(`${fileName} is already there. ${next.file} is free: it is filled in, press Create again.`);
      }
      // A new model opens in the 3D view and the Design workspace, whichever workspace was open before.
      try { localStorage.setItem('mt-workspace', 'design'); } catch { /* not remembered */ }
      createdWorkspaces.current.set(result.entry.source_path, result);
      open(result.entry.source_path, 'three'); setCreateOpen(false); setFileProject(''); setNewProjectName('');
      chooseWorkspace({ space: 'design', tab: 'sketch' });   // a new model starts on the Sketch tab: its ribbon takes this when it mounts (workspaceRequest.js)
      // `added`: the list this window has takes the new file's row, instead of reading the whole library again (libraryAdd.js)
      const added = result.library_entry ? { entry: result.library_entry, folders: result.library_folders, project: result.library_entry.project, draft: Boolean(result.draft) } : null;
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: project ? null : folder, created_source_path: result.entry.source_path, added } }));
      setNotice('Created ' + result.entry.source_path + '.');
    } catch (error) { setCreateError((error.problems || [error.message]).join(' ')); }   // beside the name to change, not in a notice under the dialog
    finally { setCreating(false); }
  };
  // File > Open, Ctrl+O and .mt files dropped on the window: the library file with the same text, or a copy in User Library (openFromDisk.js)
  // A file opened from disk with a handle (Chrome, Edge) stays linked to its original: a Save writes it too (originalFiles.js). Not when the copy had to be
  // renamed: its text is no longer the original's.
  const [linked, setLinked] = useState(() => new Set());
  useEffect(() => { linkedOriginals().then(setLinked); }, []);
  useEffect(() => {
    const saved = async event => {
      const { path, source } = event.detail || {};
      const result = await writeBack(path, source);
      if (result.status === 'none') return;
      setNotice(writtenNotice(result));
      if (result.status === 'changed') setLinked(current => { const next = new Set(current); next.delete(path); return next; });
    };
    window.addEventListener('mt-file-saved', saved);
    return () => window.removeEventListener('mt-file-saved', saved);
  }, []);
  const openFromDisk = async picked => {
    if (!picked?.length) return;
    const step = picked.filter(row => importKind(row.file.name) === 'step');      // File > Open takes a STEP file too: it goes to Import STEP
    if (step.length) { if (picked.length === 1) setStepOpen(step[0].file); else setNotice('Open one STEP file at a time, and MT files on their own.'); return; }
    try {
      const result = await openMtFiles(picked);
      if (!result) return;
      setStartOpen(false); open(result.source_path, 'three');
      if (result.copied) window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.project, created_source_path: result.source_path } }));
      let linkedName = '';
      if (result.picked?.handle && !result.renamed_from) {
        try { linkedName = await linkOriginal(result.source_path, result.picked.handle, result.picked.file); setLinked(current => new Set(current).add(result.source_path)); } catch { /* opened as a copy */ }
      }
      setNotice(openedNotice(result, linkedName));
    } catch (error) { setProblems(error.problems || [`Could not open the file: ${error.message}`]); }
  };
  useEffect(() => {   // drop .mt files (or a project folder) anywhere on the window; drops a panel takes for itself are left alone
    const libraryPart = transfer => [...(transfer?.types || [])].includes(MT_CLASS_DRAG);
    const over = event => { if ((hasFiles(event.dataTransfer) || libraryPart(event.dataTransfer)) && !event.defaultPrevented) { event.preventDefault(); event.dataTransfer.dropEffect = 'copy'; } };
    const drop = async event => {
      if (libraryPart(event.dataTransfer) && !event.defaultPrevented) {   // a part dragged from the Model Library: insert it into the open model as a component
        event.preventDefault();
        if (event.target?.closest?.('.library-panel')) return;
        const name = event.dataTransfer.getData(MT_CLASS_DRAG);
        // onto the 3D view of an assembly: in at the cursor, mated to what is under it (AS-022, AS-025); anywhere else the Insert panel
        if (moduleTools && name && event.target?.tagName === 'CANVAS' && /\brole\s+Assembly\b/.test(moduleTools.currentSource?.() || '')) startPartWork({ mode: 'place', classes: name.split(' '), drop: { x: event.clientX, y: event.clientY } });
        else if (moduleTools && name) window.dispatchEvent(new CustomEvent('mt-insert-module', { detail: { class: name.split(' ')[0], userComponent: true } }));
        else showHint('noModel');
        return;
      }
      if (!hasFiles(event.dataTransfer) || event.defaultPrevented) return;
      event.preventDefault();
      const dropped = [...(event.dataTransfer.files || [])], step = dropped.length === 1 && importKind(dropped[0].name) === 'step' ? dropped[0] : null;
      if (step) { setStepOpen(step); return; }      // one STEP file: the Import STEP window opens with it chosen
      const { files, other } = await filesFromDrop(event.dataTransfer);
      if (files.length) openFromDisk(files);
      else if (other) setNotice('Drop .mt files, or one STEP file at a time. Other files come in with File > Import.');
    };
    window.addEventListener('dragover', over); window.addEventListener('drop', drop);
    return () => { window.removeEventListener('dragover', over); window.removeEventListener('drop', drop); };
  });
  const createProject = async event => {
    event.preventDefault(); setProjectCreating(true); setProblems([]);
    try {
      const result = await api('/api/library/projects', { method: 'POST', body: JSON.stringify({ name: newProject.trim() }) });
      setProjectOpen(false); setNewProject(''); setFileProject(result.name);
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.name } }));
      setNotice('Created project ' + result.name + '.');
      setCreateOpen(true);
    } catch (error) { setProblems(error.problems || [error.message]); }
    finally { setProjectCreating(false); }
  };
  // Rename and Move to project (studio_drafts.py): the file's tab, its place in the recent list and its chats follow.
  const [renaming, setRenaming] = useState(null), [moving, setMoving] = useState(null);
  const isDraft = path => drafts.includes((path || '').split('/')[1]);
  const askRelocate = (path, show) => {
    if (readDraft(path) || dirtyPaths[path]) { setProblems(['This file has unsaved changes. Save it first (Ctrl+S).']); return; }
    show({ path });
  };
  const relocate = async (path, route, change, said) => {
    const file = await api('/api/library/source?path=' + encodeURIComponent(path));
    const result = await api(route, { method: 'POST', body: JSON.stringify({ source_path: path, content_hash: file.content_hash, page: PAGE_ID, ...change }) });
    const moved = { ...result.moved, [path]: result.source_path }, to = other => moved[other] || other;
    Object.keys(moved).forEach(other => { if (other !== moved[other]) { clearDraft(other); forgetRecent(other); createdWorkspaces.current.delete(other); } });
    setOpenTabs(tabs => [...new Set(tabs.map(to))]);
    setDirtyPaths(previous => { const next = { ...previous }; Object.keys(moved).forEach(other => { delete next[other]; }); return next; });
    if (moved[sourcePath]) { setSourcePath(to(sourcePath)); rememberRecent(to(sourcePath)); }
    window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.draft ? null : result.project, created_source_path: result.source_path } }));
    setProblems([]); setNotice(said(result));
  };
  const renameModel = async newName => {
    const { path } = renaming; setRenaming(null);
    try { await relocate(path, '/api/library/rename', { new_name: newName }, result => `Renamed to ${result.source_path.split('/').pop()}.`); }
    catch (error) { setProblems([error.message]); }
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
      if (kind === 'file') clearDraft(path);
      const gone = tabPath => tabPath === path || (kind === 'folder' && tabPath.startsWith(path + '/'));
      const remaining = openTabs.filter(tabPath => !gone(tabPath));
      setOpenTabs(remaining);
      if (gone(sourcePath)) { setSourcePath(remaining[0] || ''); if (!remaining.length) setStartOpen(true); }
      window.dispatchEvent(new CustomEvent('mt-library-changed'));
      setProblems([]); setNotice(`Deleted ${kind === 'folder' ? 'folder ' : ''}${path}.`);
    } catch (error) { setDeleteError(error.message); }
    finally { setDeleting(false); }
  };
  const modelView = modelViewName(startOpen ? '' : fileKinds[sourcePath]), modelViewFull = modelView === '3D' ? '3D view' : `${modelView} (3D view)`, ModelViewIcon = { Assembly: Boxes, Document: FileText }[modelView] || Box;
  const paletteBase = [
    { id: 'start', label: 'Go to Start', group: 'Navigate', keywords: 'home recent samples', run: () => setStartOpen(true) },
    { id: 'open-file', label: 'Open MT file from disk…', group: 'File', keywords: 'open file disk folder load browse computer drag drop ctrl o', run: () => chooseMtFiles().then(openFromDisk) },
    ...(sourcePath && linked.has(sourcePath) ? [{ id: 'unlink-original', label: 'Stop writing to the original file', group: 'File', keywords: 'unlink original disk link save stop', run: () => unlinkOriginal(sourcePath).then(() => { setLinked(current => { const next = new Set(current); next.delete(sourcePath); return next; }); setNotice('Saving no longer writes the original file.'); }) }] : []),
    { id: 'new-file', label: 'New MT file', group: 'File', keywords: 'create', run: () => setCreateOpen(true) },
    { id: 'new-project', label: 'New project', group: 'File', keywords: 'create folder', run: () => setProjectOpen(true) },
    { id: 'import', label: 'Import any file', group: 'File', keywords: 'open bring in step stp iges stl obj gltf brep xbf point cloud drop', run: () => setAnyOpen(true) },
    { id: 'export', label: 'Export…', group: 'File', keywords: 'save download step stl iges gltf glb vrml brep xbf unit selection', run: () => setExportOpen(true) },
    { id: 'import-step', label: 'Import STEP', group: 'File', keywords: 'catia solidworks nx assembly stp', run: () => setStepOpen(true) },
    { id: 'import-file', label: 'Import mesh, IGES or point cloud', group: 'File', keywords: 'stl obj gltf glb iges igs brep scan point cloud xyz', run: () => setFileOpen(true) },
    ...[['three', modelView, '3D view'], ['source', 'Code', 'Code'], ['split', 'Split', optimiseSpace ? 'Optimise and 3D side by side' : 'Code and 3D side by side'], ['recipe', 'Nodes', 'Node modeller'], ['knowledge', 'Graph', 'Knowledge graph'], ['optimize', 'Optimise', 'Optimise'], ['agentic', 'Agentic', 'Agentic workspace']].map(([mode, short, label]) =>
      ({ id: `tab:${mode}`, label: short === label ? `Show ${label}` : `Show ${short} (${label})`, group: 'View', keywords: `tab switch view ${short} ${label}`, run: () => { setStartOpen(false); activateTab(mode); } })),
    // popping a view out is a right-click on its button in the top bar; here it can be found by name
    ...[['three', modelView, modelViewFull], ['source', 'Code', 'Code'], ['recipe', 'Nodes', 'Node modeller'], ['knowledge', 'Graph', 'Knowledge graph']].map(([mode, short, full]) => {
      const out = Boolean(popouts.targets[`view:${mode}`]);
      return { id: `popout:${mode}`, label: out ? `Dock ${short} back in the window` : `Pop out ${short} into its own window`, group: 'View', keywords: `pop out window detach undock dock second screen ${full}`, run: () => toggleViewPopout(mode, full) };
    }),
    ...(sourcePath && !startOpen ? [{ id: 'dock-popout', label: popouts.targets.dock ? 'Dock the side panel back in the window' : 'Pop out the side panel into its own window', group: 'View', keywords: 'side panel pop out window detach dock inspect chat second screen', run: toggleDockPopout }] : []),
    { id: 'notices-list', label: 'Show notices', group: 'View', keywords: 'notices notifications messages problems errors bell history list', run: () => window.dispatchEvent(new CustomEvent('mt-notices-toggle', { detail: { open: true } })) },
    { id: 'library-toggle', label: collapsed ? 'Show the Model Library' : 'Hide the Model Library', group: 'View', keywords: 'model library panel left books toggle', run: toggleLibrary },
    ...(sourcePath && !startOpen ? [{ id: 'dock-toggle', label: dockHidden ? 'Show the side panel (Inspect, Chat ...)' : 'Hide the side panel', group: 'View', keywords: 'side panel right inspect chat dock toggle', run: () => setDockHidden(!dockHidden) }] : []),
    ...(sourcePath && !startOpen ? [
      { id: 'tab-close', label: `Close tab: ${sourcePath.split('/').pop().replace(/\.mt$/, '')}`, group: 'Tabs', keywords: 'close model tab x', run: () => closeTab(sourcePath) },
      ...(previewPath === sourcePath ? [{ id: 'tab-keep', label: 'Keep the preview tab', group: 'Tabs', keywords: 'keep pin preview italic tab', run: () => keepTab(sourcePath) }] : []),
      ...(openTabs.length > 1 ? [-1, 1].map(step => ({ id: `tab-${step > 0 ? 'next' : 'previous'}`, label: step > 0 ? 'Next model tab' : 'Previous model tab', group: 'Tabs', keywords: 'switch tab model next previous',
        run: () => { const at = openTabs.indexOf(sourcePath); setSourcePath(openTabs[(at + step + openTabs.length) % openTabs.length]); setStartOpen(false); } })) : []),
    ] : []),
    ...openTabs.filter(path => path !== sourcePath || startOpen).map(path => ({ id: `tab-go:${path}`, label: `Go to tab: ${path.split('/').pop().replace(/\.mt$/, '')}`, group: 'Tabs', keywords: `switch open model tab ${path}`, run: () => { setSourcePath(path); setStartOpen(false); } })),
    { id: 'walkthrough', label: 'Get started (the checklist on the Start page)', group: 'Help', keywords: 'getting started walkthrough checklist first steps new user begin', run: () => { walk.show(); setStartOpen(true); } },
    ...profileList({ saved: readProfiles(), commands, current: getValues() }).map(row => ({ id: `profile:${row.name}`, label: `Profile: ${row.name}`, group: 'Profile', keywords: `settings setup preset keys look ${row.note} ${row.about || ''}`, run: () => { setValues(applyProfile(getValues(), { values: row.values })); setNotice(`Profile ${row.name} applied. Preferences > General > Profiles lists them all.`); } })),
    { id: 'profile-save', label: 'Profile: save the current setup…', group: 'Profile', keywords: 'settings setup save new export import', run: () => setPrefs({ page: 'general' }) },
    { id: 'ribbon-hide', label: getValues()['layout.ribbonHidden'] ? 'Show the ribbon' : 'Hide the ribbon', group: 'View', keywords: 'ribbon toolbar hide show collapse commands tabs more room ctrl+f1', run: () => updateSetting('layout.ribbonHidden', !getValues()['layout.ribbonHidden']) },
    { id: 'zen', label: zen ? 'Leave Zen mode' : 'Zen mode (only the model)', group: 'View', keywords: 'zen focus full screen hide panels distraction free clean', run: () => setZen(value => !value) },
    { id: 'problems', label: 'Show Problems', group: 'View', keywords: 'errors warnings problems list fixes quick fix', run: () => { setStartOpen(false); window.dispatchEvent(new Event('mt-open-problems')); } },
    { id: 'history', label: 'Show the file history (local snapshots)', group: 'View', keywords: 'timeline local history snapshots restore compare older versions', run: () => { setStartOpen(false); window.dispatchEvent(new Event('mt-open-history')); } },
    { id: 'repeat-feature', label: 'Repeat last feature', group: 'Model', keywords: 'again last command repeat feature', run: () => { setStartOpen(false); showThree(); window.setTimeout(() => window.dispatchEvent(new Event('mt-repeat-last-feature')), 80); } },
    { id: 'fit', label: 'Fit view', group: '3D view', keywords: 'camera zoom all', run: () => viewCommand('fit') },
    { id: 'view:normal-to', label: 'Normal To (look straight at the face, sketch or plane)', group: '3D view', keywords: 'normal to look at face on square perpendicular camera ctrl+8', run: () => viewCommand('view:normal-to') },
    ...VIEW_PRESETS.map(row => ({ id: `view:${row.id}`, label: `${row.label} view`, group: '3D view', keywords: 'camera named view', run: () => viewCommand(`view:${row.id}`) })),
    { id: 'command-reference', label: 'Command reference', group: 'Help', keywords: 'every command list values search reference help documentation inputs', run: () => setReferenceOpen(true) },
    { id: 'shortcuts', label: 'Keyboard shortcuts', group: 'Help', keywords: 'keys help', run: () => setShortcutsOpen(true) },
    { id: 'learn', label: 'Tutorials', group: 'Learn', keywords: 'learn tutorial lesson fuselage course help', run: () => setLearnPage('home') },
    { id: 'learn-git', label: 'Keep your work on GitHub', group: 'Learn', keywords: 'git github push commit repository save log out', run: () => setLearnPage('git') },
    { id: 'parameters', label: 'Parameters, sweep and configurations…', group: '3D view', keywords: 'parameter sweep configuration table dimensions', run: () => { setStartOpen(false); showThree(); window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-open-parameters')), 80); } },
    { id: 'about', label: 'About LOOM', group: 'Help', keywords: 'version build credits licence', run: () => setAboutTab('about') },
    { id: 'licence', label: 'Licence', group: 'Help', keywords: 'license licences third party open source credits copyright', run: () => setAboutTab('licence') },
    { id: 'research', label: 'Research behind LOOM', group: 'Help', keywords: 'about product realisation PRO IEI Linköping dieless folding packaging papers digital twin computer vision optimisation agentic documentation lighting', run: () => setAboutTab('research') },
    { id: 'contributing', label: 'Contributing', group: 'Help', keywords: 'contribute develop pull request tests report bug', run: () => setAboutTab('contributing') },
    { id: 'helper-toggle', label: settings['assistant.helpBot'] === false ? 'Show the helper bot' : 'Hide the helper bot', group: 'Help', keywords: 'helper bot assistant oscar aref mehdi hamideh mascot corner turn on off show hide toggle', run: () => runAction('setting:assistant.helpBot') },
    { id: 'preferences', label: 'Preferences…', group: 'Help', keywords: 'settings options configure', run: () => setPrefs({}) },
    ...PAGES.map(page => ({ id: `prefs:${page.id}`, label: `Preferences: ${page.label}`, group: 'Preferences', keywords: 'settings options', run: () => setPrefs({ page: page.id }) })),
    ...[DEFAULT_LAYOUT, ...readLayouts(window.localStorage)].map(layout => ({ id: `layout:${layout.id}`, label: `Layout: ${layout.name}`, group: 'Layout', keywords: 'window panels arrangement workspace', run: () => applyLive(layout) })),
    { id: 'theme', label: 'Change theme (system, light, dark)', group: 'View', keywords: 'dark mode light appearance', run: cycleTheme },
    ...(moduleTools ? [
      // the ribbon's New sketch (K) was not in the palette: typing "sketch" found only Open/Insert Sketch
      { id: 'sketch-new', label: 'New sketch', group: 'Sketch', keywords: 'create draw sketch plane start drawing', run: () => { setStartOpen(false); showThree(); window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'new' } })), 80); } },
      // the ribbon's model actions (Drive joints, Drag parts, Reach point, Motion study, Interference, Capture position, ...) were not in the palette: typing "drive joints" found Gear Coupling
      ...ribbonActions().map(row => ({ id: `ribbon:${row.action}`, label: row.label, group: `${row.tab} · ${row.panel}`, keywords: `ribbon command ${row.tip || ''}`, help: row.tip || '', run: () => { setStartOpen(false); showThree(); window.setTimeout(() => runAction(row.action), 80); } })),
      ...agenticPages().map(row => ({ id: `page:${row.action}`, label: row.label, group: 'Agentic', keywords: `page workspace agents ${row.tip}`, help: row.tip, run: () => { setStartOpen(false); runAction(row.action); } })),
      ...moduleTools.catalog.map(row => ({ id: `insert:${row.class}`, cls: row.class, label: `Insert ${row.name}`, group: `Insert · ${row.group}`, keywords: `add module feature ${row.summary}`, help: row.summary || '',
        run: () => { setStartOpen(false); showThree(); window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-insert-module', { detail: { class: row.class } })), 80); } })),
      ...moduleTools.modules.filter(row => !row.suppressed).map(row => {
        const sketch = row.class === 'Geometry.Sketches.Sketch', kind = row.class.split('.').pop();
        return { id: `edit:${row.name}`, label: `${sketch ? 'Edit sketch' : 'Edit'} ${row.name}`, group: `${sketch ? 'Sketch' : 'Feature'} · ${kind}`, keywords: `modify module feature history ${kind.replace(/([a-z])([A-Z])/g, '$1 $2')} ${Object.entries(row.bindings || {}).map(([input, value]) => `${input} ${value}`).join(' ')}`,
          run: () => { setStartOpen(false); showThree(); window.setTimeout(() => window.dispatchEvent(new CustomEvent(sketch ? 'mt-sketch-command' : 'mt-edit-module', { detail: sketch ? { command: 'edit', name: row.name } : { name: row.name } })), 80); } };
      }),
      ...(moduleTools.document?.views || []).filter(view => view?.name).map(view => ({ id: `savedview:${view.name}`, label: `Go to view ${view.name}`, group: 'Named view', keywords: 'camera saved view',
        run: () => viewCommand('pose', view) })),
      ...moduleTools.parameters.map(row => ({ id: `param:${row.name}`, label: `Parameter ${row.name} = ${row.default}`, group: 'Parameters', keywords: 'dimension value',
        run: () => { setStartOpen(false); showThree(); window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-open-parameters')), 80); } })),
    ] : []),
    ...libraryCommands(libraryPaths, path => open(path)),
  ];
  const paletteCommands = addKindNotes(paletteBase, kindsByClass());
  const rawCommands = query => {   // `module.suppress {"name": "tray", "bypass": true}` runs that command on the open model
    const raw = moduleTools && parseRawCommand(query);
    return raw ? [{ id: 'raw', label: `Run ${raw.command}${Object.keys(raw.params).length ? ' ' + JSON.stringify(raw.params) : ''}`, group: 'Command',
      run: () => moduleTools.run(raw.command, raw.params).catch(failure => setProblems([failure.message])) }] : [];
  };
  const hasModel = Boolean(sourcePath && !startOpen);
  const copyPath = () => navigator.clipboard.writeText(sourcePath).then(() => setNotice('MT file path copied.')).catch(() => setProblems(['Could not copy the MT file path.']));
  return <SlotsContext.Provider value={{ actions: actionsHost, status: statusHost }}><div className={`app-shell${zen ? ' zen' : ''}`}>
    <div className="model-tabs-row">
        <DocumentTabs tabs={openTabs} active={startOpen ? '' : sourcePath} dirty={dirtyPaths} preview={previewPath} onKeep={keepTab} onSelect={path => { setSourcePath(path); setStartOpen(false); }} onClose={closeTab} onNew={() => setCreateOpen(true)} />
    </div>
    <header className="topbar">
      <div className="brand" title="LOOM" aria-label="LOOM"><Logo size={22} /><span className="brand-name"><b className="brand-mt">LOOM</b></span></div>
      <span className="topbar-sep" aria-hidden="true" />
      <div className="new-menu-wrap file-menu-wrap"><button className="file-menu-button" aria-haspopup="menu" aria-expanded={newMenu} onClick={() => setNewMenu(value => !value)}>File</button>
        {newMenu && <div className="new-menu file-menu" role="menu">
          <button role="menuitem" title="Open an MT or STEP file from your computer. A file from outside the library opens as a copy in User Library; you can also drop .mt files on the window." onClick={() => { setNewMenu(false); chooseMtFiles().then(openFromDisk); }}><FolderOpen size={15} />Open…<kbd>Ctrl O</kbd></button>
          <hr />
          <button role="menuitem" onClick={() => { setNewMenu(false); setProjectOpen(true); }}><FolderPlus size={15} />New project</button>
          <button role="menuitem" onClick={() => { setNewMenu(false); setCreateOpen(true); }}><FilePlus2 size={15} />New MT file</button>
          <button role="menuitem" onClick={() => { setNewMenu(false); setStepOpen(true); }}><FileInput size={15} />Import STEP</button>
          <hr />
          <button role="menuitem" disabled={!hasModel} onClick={() => { setNewMenu(false); window.dispatchEvent(new Event('mt-save')); }}><Save size={15} />Save<kbd>Ctrl S</kbd></button>
          <button role="menuitem" disabled={!hasModel} onClick={() => { setNewMenu(false); window.dispatchEvent(new CustomEvent('mt-file-action', { detail: { action: 'reload' } })); }}><RefreshCw size={15} />Reload from disk</button>
          <button role="menuitem" disabled={!hasModel} onClick={() => { setNewMenu(false); copyPath(); }}><Copy size={15} />Copy file path</button>
          <button role="menuitem" disabled={!sourcePath.startsWith('User Library/')} title="The project's versions: every save and every applied change, to compare and go back to" onClick={() => { setNewMenu(false); runAction('agentic:versions'); }}><History size={15} />History</button>
          <button role="menuitem" disabled={!hasModel || !sourcePath.startsWith('User Library/')} onClick={() => { setNewMenu(false); askRelocate(sourcePath, setRenaming); }}><Pencil size={15} />Rename…</button>
          <button role="menuitem" disabled={!hasModel || !sourcePath.startsWith('User Library/')} title="Put this file in a project, with its drawings, builds and chats" onClick={() => { setNewMenu(false); askRelocate(sourcePath, setMoving); }}><FolderInput size={15} />Move to project…</button>
          <button role="menuitem" disabled={!hasModel || !sourcePath.startsWith('User Library/')} onClick={() => { setNewMenu(false); requestDelete(sourcePath); }}><Trash2 size={15} />Delete this file…</button>
          <hr />
          {[['step', 'Export STEP'], ['stl', 'Export STL'], ['iges', 'Export IGES'], ['glb', 'Export glTF (.glb)'], ['pdf', 'Export drawing sheet (PDF)'], ['svg', 'Export drawing sheet (SVG)'], ['bom', 'Export bill of materials (CSV)']].map(([format, label]) =>
            <button key={format} role="menuitem" disabled={!hasModel} onClick={() => { setNewMenu(false); runAction(`export:${format}`); }}><Download size={15} />{label}</button>)}
          <hr />
          <button role="menuitem" onClick={() => { setNewMenu(false); setPrefs({}); }}><Settings size={15} />Preferences…<kbd>Ctrl ,</kbd></button>
          <button role="menuitem" onClick={() => { setNewMenu(false); setShortcutsOpen(true); }}><Keyboard size={15} />Keyboard shortcuts<kbd>?</kbd></button>
          <hr />
          <button role="menuitem" onClick={() => { setNewMenu(false); setAboutTab('contributing'); }}><GitPullRequest size={15} />Contributing</button>
          <button role="menuitem" onClick={() => { setNewMenu(false); setAboutTab('about'); }}><Info size={15} />About LOOM</button></div>}</div>
      <div className="icon-group">
      <button className={`icon-button start-home ${startOpen ? 'active' : ''}`} title={startOpen ? 'Back to the model' : 'Start'} aria-label="Start" aria-pressed={startOpen} onClick={() => setStartOpen(value => !value)}><Home size={17} /></button>
      <button className={`icon-button library-toggle ${!collapsed ? 'active' : ''}`} title={collapsed ? 'Show Model Library' : 'Hide Model Library'} aria-label="Model Library" aria-pressed={!collapsed} onClick={toggleLibrary}><Library size={17} /></button>
      </div>
      <span className="topbar-sep" aria-hidden="true" />
      <div className="topbar-doc-actions" ref={setActionsHost} />
      {startOpen ? <div className="topbar-views topbar-search-slot">{searchBox}</div> : <div className="topbar-views">
        {tab === 'documents' ? <div className="lens-switch compact" role="group" aria-label="Document views">{[['page', 'Document', 'The document', FileText], ['source', 'Code', 'The document as MT code', Code2], ['split', 'Split', 'Code and document side by side: choose a line on the page and the code goes to it', Columns2], ['nodes', 'Nodes', 'The parts of the document as nodes (placeholder)', NodesIcon], ['graph', 'Graph', 'The document as a graph (placeholder)', Network]].map(([view, label, full, Icon]) =>
          <div className="tab-slot" key={view}><button className={docsView === view ? 'active' : ''} title={full} aria-label={label} aria-pressed={docsView === view} onClick={() => window.dispatchEvent(new CustomEvent('mt-docs-view', { detail: { view } }))}><Icon size={15} /><span className="lens-label">{label}</span></button></div>)}</div>
        : <div className="lens-switch compact" role="group" aria-label="Modelling views" title={sourcePath && !startOpen ? `${sourcePath.split('/').pop()}: the model is text; these are views of it` : 'Views of the model'}>{[['three', modelView, modelViewFull, ModelViewIcon], ['source', 'Code', 'Code', Code2], ['split', 'Split', optimiseSpace ? 'Optimise and 3D side by side' : 'Code and 3D side by side: select in one and the other follows', Columns2], ['recipe', 'Nodes', 'Node modeller', NodesIcon], ['knowledge', 'Graph', 'Knowledge graph', Network]].map(([mode, label, full, Icon]) =>
          <div className="tab-slot" key={mode}><button data-view={mode} className={tab === mode ? 'active' : ''} title={mode === 'split' ? full : `${full} (right-click: ${popouts.targets[`view:${mode}`] ? 'dock it again' : 'pop it out into its own window'})`} aria-label={full} aria-pressed={tab === mode} onClick={() => activateTab(mode)} onContextMenu={mode === 'split' ? undefined : event => { event.preventDefault(); toggleViewPopout(mode, full); }}><Icon size={15} /><span className="lens-label">{label}</span></button>
            {mode !== 'split' && <button className="tab-popout" title={popouts.targets[`view:${mode}`] ? `Dock ${full}` : `Pop out ${full}`} aria-label={popouts.targets[`view:${mode}`] ? `Dock ${full}` : `Pop out ${full}`} onClick={() => toggleViewPopout(mode, full)}>
              {popouts.targets[`view:${mode}`] ? <PanelTopClose size={12} /> : <ExternalLink size={12} />}</button>}</div>)}</div>}
      </div>}
      <div className="topbar-actions">
        <button className="icon-button about-toggle" onClick={() => setAboutTab('about')} title="About LOOM: what it is, who makes it, the research behind it" aria-label="About LOOM"><Info size={16} /></button>   {/* first on the right-hand row (2026-12-11; on the top bar since 2026-12-09) */}
        {zen && <button type="button" className="button secondary zen-exit" title="Leave Zen mode (F9 or Esc)" onClick={() => setZen(false)}><Minimize2 size={14} />Leave Zen</button>}
        {popouts.targets.dock && <button className="button secondary" onClick={() => popouts.close('dock')} title="Dock workspace panels"><PanelTopClose size={16} /><span>Dock panels</span></button>}
        {!startOpen && searchBox}
        <button className="icon-button theme-toggle" onClick={cycleTheme} title={`Theme: ${theme}. Click for ${nextTheme(theme)}`} aria-label={`Theme: ${theme}. Switch to ${nextTheme(theme)}`}>{theme === 'dark' || theme === 'warm' ? <Moon size={16} /> : theme === 'light' ? <Sun size={16} /> : <Monitor size={16} />}</button>
        <button className={`icon-button learn-toggle ${learnPage ? 'active' : ''}`} onClick={() => setLearnPage(learnPage ? null : lastLearnPage.current)} title={learnPage ? 'Hide the tutorials' : 'Learn: tutorials and GitHub'} aria-label="Learn" aria-pressed={Boolean(learnPage)}><GraduationCap size={16} /></button>
        <button className="icon-button" onClick={() => setPrefs({})} title="Preferences (Ctrl+,)" aria-label="Preferences"><Settings size={16} /></button>
        <button className="icon-button" onClick={() => setShortcutsOpen(true)} title="Keyboard shortcuts (?)" aria-label="Keyboard shortcuts"><Keyboard size={16} /></button>
        <button className={`icon-button dock-toggle ${!dockHidden && sourcePath && !startOpen ? 'active' : ''}`} title={dockHidden ? 'Show the side panel (Inspect, Chat ...)' : 'Hide the side panel'} aria-label="Side panel" aria-pressed={!dockHidden} disabled={!sourcePath || startOpen} onClick={() => setDockHidden(!dockHidden)}>{dockHidden ? <PanelRightOpen size={17} /> : <PanelRightClose size={17} />}</button>
      </div>
    </header>
    <div className={`studio-body mt-workspace ${collapsed ? 'library-collapsed' : ''} ${startOpen && !pinned ? 'library-home' : ''} ${learnPage ? 'learn-open' : ''}`} style={{ '--library-width': `${libraryWidth.size}px`, '--learn-width': `${learnWidth.size}px` }}>
      {learnPage && <PanelHandle panel={learnWidth} direction={-1} label="Resize the Learn panel" className="learn-handle" />}
      {learnPage && <LearnPanel page={learnPage} step={learnStep} openPath={sourcePath || ''} onPage={setLearnPage} onClose={() => setLearnPage(null)} libraryPaths={libraryPaths} notify={setNotice} problems={setProblems}
        onOpen={(path, mode) => open(path, mode)} onView={mode => { if (sourcePath) { setStartOpen(false); activateTab(mode); } else setNotice('Open a model first: the views show the model that is open.'); }}
        onNewProject={() => { setStartOpen(false); setProjectOpen(true); }}
        onNewFile={() => { if (projects.includes('FuselageTutorial')) setFileProject('FuselageTutorial'); setCreateOpen(true); }} />}
      {!collapsed && <PanelHandle panel={libraryWidth} direction={1} label="Resize the Model Library" className="library-handle" />}
      <LibraryPanel selectedPath={sourcePath} collapsed={collapsed} onToggle={toggleLibrary}
        onSelect={entry => { openedFromLibrary(); open(entry.source_path, undefined, { preview: true }); }} onKeep={keepTab} onSource={path => { openedFromLibrary(); open(path, 'source'); }} onDelete={requestDelete} onDeleteFolder={requestDeleteFolder} onRename={path => askRelocate(path, setRenaming)} onMove={path => askRelocate(path, setMoving)}
        onDocument={path => { if (!showDocument(path, 'read')) setNotice('Open a model first: documents are shown beside a model. This document opens with it when you go to the Documents workspace.'); }} />
      <div className="studio-content">
        {startOpen && <StartScreen walkthrough={walk} onLearn={id => setLearnPage(id)} library={libraryPaths} onOpen={path => open(path)} onRestore={restoreDraft}
          onNewFile={() => { setStartOpen(false); setCreateOpen(true); }} onNewProject={() => { setStartOpen(false); setProjectOpen(true); }} onImportStep={() => { setStartOpen(false); setStepOpen(true); }}
          onClose={sourcePath ? () => setStartOpen(false) : null} />}
        <div className="start-hidden-wrap" hidden={startOpen}>{openTabs.length ? openTabs.map(path => <div key={path} className="doc-pane" hidden={path !== sourcePath}>
          <LibraryWorkspace onKind={noteKind} libraryPaths={libraryPaths} initialWorkspace={createdWorkspaces.current.get(path)} key={path} active={path === sourcePath && !startOpen} sourcePath={path} mode={tab} optimiseSpace={optimiseSpace} recovery={restore?.path === path ? restore : null} onRestoreApplied={() => setRestore(null)} popoutTargets={path === sourcePath ? popouts.targets : {}} onDockPopout={toggleDockPopout} onPanelPopout={togglePanelPopout} onPanelDock={panel => { popouts.close(`panel:${panel}`); setRightPanel(panel); }} onViewDock={mode => { popouts.close(`view:${mode}`); changeTab(mode); }} onViewFocus={mode => popouts.focus(`view:${mode}`)}
        dockHidden={dockHidden || zen} onDockHidden={setDockHidden} rightPanel={rightPanel} onRightPanelChange={panel => popouts.targets[`panel:${panel}`] ? popouts.focus(`panel:${panel}`) : setRightPanel(panel)} setNotice={setNotice} notify={notices.notify} clearNotices={notices.clear} setProblems={setProblems}
        onModuleTools={setModuleTools} onDirtyChange={value => setDirty(path, value)} onShowSource={() => changeTab('source')} onShowNode={() => changeTab('recipe')} onShowThree={() => changeTab('three')} onShowSplit={() => changeTab('split')} onOpenSource={path => open(path, 'recipe')} onOpenInCode={path => open(path, 'source')} onDelete={requestDelete} /></div>) : <div className="library-message">No model open. Press the Home button, or Ctrl+K and type a name, to open one.</div>}</div></div>
    </div>
    <StatusBar name={sourcePath ? sourcePath.split('/').pop().replace(/\.mt$/, '') : ''} path={hasModel ? sourcePath : ''} dirty={Boolean(dirtyPaths[sourcePath])} onCopyPath={copyPath} statusRef={setStatusHost} noticesUnread={notices.unread} noticesTotal={notices.log.length} />
    {renaming && <AskDialog title={`Rename ${renaming.path.split('/').pop().replace(/\.mt$/, '')}`} confirmLabel="Rename" value={renaming.path.split('/').pop().replace(/\.mt$/, '')}
      message={isDraft(renaming.path) ? 'With a name of its own it leaves Drafts and becomes a project. To put it in a project you have, use Move to project instead.'
        : renaming.path.split('/').length === 3 && renaming.path.split('/')[2] === `${renaming.path.split('/')[1]}.mt` ? `This is the project's main model, so the project ${renaming.path.split('/')[1]} gets the new name too.` : 'It stays where it is. Models that use it follow the new name.'}
      onSubmit={renameModel} onCancel={() => setRenaming(null)} />}
    {moving && <MoveDialog path={moving.path} projects={projects} draft={isDraft(moving.path)} onClose={() => setMoving(null)}
      onMove={change => relocate(moving.path, '/api/library/move', change, result => `Moved to the project ${result.project}.`)} />}
    {closing && <AskDialog title={`Close ${closing.split('/').pop().replace(/\.mt$/, '')}?`} message="Its unsaved changes will be lost." {...(openWorkNames(closing).length ? closeQuestion(closing.split('/').pop().replace(/\.mt$/, ''), openWorkNames(closing)) : {})} confirmLabel="Close without saving" danger
      alternative={openWorkNames(closing).length ? { label: 'Go to the sketch', onSubmit: () => { open(closing, 'three'); setClosing(null); } } : null} onCancel={() => setClosing(null)} onSubmit={() => { removeTab(closing); setClosing(null); }} />}
    {prefs && <PreferencesDialog catalog={moduleTools?.catalog} file={moduleTools?.path ? { path: moduleTools.path, layout: moduleTools.document?.layout || null, run: moduleTools.run } : null} startPage={prefs.page} onClose={() => setPrefs(null)} />}
    {!startOpen && moduleTools?.path && moduleTools.document?.layout && <FileLayoutBar path={moduleTools.path} layout={moduleTools.document?.layout || null} />}
    <P6Dialogs sourcePath={startOpen ? '' : sourcePath} tools={moduleTools} notify={setNotice} fail={setProblems} onDraft={(path, source, editor) => setRestore({ path, source, editor, nonce: Date.now() })} />
    {paletteOpen && <CommandPalette initialQuery={typeof paletteOpen === 'string' ? paletteOpen : ''} commands={paletteCommands} extra={rawCommands} keysFor={command => keysById.get(command.id) || []} onClose={() => setPaletteOpen(false)} />}
    {aboutTab && <AboutDialog tab={aboutTab} onClose={() => setAboutTab(null)} onOpenModel={path => open(path)} />}
    {referenceOpen && <CommandReference onClose={() => setReferenceOpen(false)} />}
    <ShortcutBar commands={commands} />{/* the S bar and the right-drag gesture ring (audit X-007, PF-039) */}
    {shortcutsOpen && <ShortcutsDialog rows={keyRows} onClose={() => setShortcutsOpen(false)} />}
    <InPlaceBar tools={startOpen ? null : moduleTools} dirty={Boolean(dirtyPaths[sourcePath])} onNotice={setNotice} />
    {moduleTools && <PartWorkPanel tools={moduleTools} onNotice={setNotice} />}
    {moduleTools && <CoupleJoints tools={moduleTools} onNotice={setNotice} />}
    {moduleTools && <EditInContext tools={moduleTools} />}{/* AS-025: a component edited in context (Browser > Edit in context) */}
    <FeedbackWindow />
    {projectOpen && <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal" role="dialog" aria-modal="true" aria-labelledby="new-project-title" onSubmit={createProject}>
      <div className="modal-heading"><h2 id="new-project-title">New project</h2><button type="button" className="icon-button" title="Close" disabled={projectCreating} onClick={() => setProjectOpen(false)}><X size={16} /></button></div>
      <div className="modal-body"><label className="field"><span>Project name</span><input aria-label="Project name" required pattern="[A-Za-z_][A-Za-z0-9_]*" value={newProject} onChange={event => setNewProject(event.target.value)} /></label></div>
      <div className="modal-actions"><button type="button" className="button" disabled={projectCreating} onClick={() => setProjectOpen(false)}>Cancel</button><button className="button primary" disabled={projectCreating}>{projectCreating ? 'Creating...' : 'Create project'}</button></div>
    </form></div>}
    <NewDocument sourcePath={sourcePath} onMade={(path, page) => setNotice(showDocument(path, page) ? `Created ${path}.` : `Created ${path}. Documents open beside a model: open a model and choose the Documents workspace.`)}
      onImport={project => { if (!sourcePath) { setNotice('Open a model first: a file is imported in the Documents workspace, beside a model.'); return; } runAction('docs:library'); window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-docs-import', { detail: { project } })), 60); }} />
    {createOpen && <div className="modal-backdrop"><form className="modal new-mt-dialog" data-auto-height="1" role="dialog" aria-modal="true" aria-labelledby="new-mt-title" onSubmit={create}
        onKeyDown={event => { if (event.key === 'Escape' && !creating) setCreateOpen(false); }}>
      <div className="modal-heading"><h2 id="new-mt-title">New MT file</h2><button type="button" className="icon-button" title="Close" aria-label="Close" disabled={creating} onClick={() => setCreateOpen(false)}><X size={16} /></button></div>
      <div className="modal-body">
        <div className="dlg-tiles" role="group" aria-label="Start from">
          {STARTERS.filter(starter => starter.where === 'tile').map(starter => { const Icon = STARTER_ICONS[starter.icon] || Box; return <button key={starter.id} type="button" className="dlg-tile" aria-pressed={newStarter === starter.id} title={starter.hint} onClick={() => chooseStarter(starter)}>
            <Icon size={20} strokeWidth={1.6} aria-hidden="true" /><b>{starter.label}</b>{newStarter === starter.id && <Check size={14} className="dlg-tile-on" aria-hidden="true" />}<small>{starter.hint}</small></button>; })}
        </div>
        <div className="dlg-name">
          <label className="dlg-named"><span>Name</span><span className="dlg-stem"><input aria-label="New MT filename" required autoFocus spellCheck={false}
            // the prefilled name is selected when the box gets focus (also by a click: the mouse-up would put the caret back), so typing replaces it
            onFocus={event => { const box = event.target; box.select(); box.dataset.justFocused = '1'; }}
            onMouseUp={event => { if (event.currentTarget.dataset.justFocused) { delete event.currentTarget.dataset.justFocused; event.preventDefault(); } }}
            onKeyDown={event => { delete event.currentTarget.dataset.justFocused; }} pattern="[A-Za-z_][A-Za-z0-9_]*" title="A name of letters, digits and _, starting with a letter" placeholder="MyModel" value={newFileName.replace(/\.mt$/i, '')} onChange={event => {
            const name = event.target.value.replace(/\.mt$/i, '');   // .mt stands after the box; typed or pasted too, it is taken off
            typedName.current = true; setNewFileName(`${name}.mt`);
            if (/^[A-Za-z_]\w*$/.test(name)) setNewSource(source => headerFor(source, name));
          }} /><i aria-hidden="true">.mt</i></span></label>
          <label className="dlg-named"><span>Project</span><select aria-label="MT file project" value={fileProject} onChange={event => chooseProject(event.target.value)}><option value={DRAFTS}>Drafts (no project yet)</option><option value="">New project…</option>{projects.map(name => <option key={name} value={name}>{name}</option>)}</select></label>
        </div>
        {!fileProject && !newFromFile && <label className="dlg-named dlg-project-name"><span>Name of the new project</span>
          <input aria-label="New project name" spellCheck={false} pattern="[A-Za-z_][A-Za-z0-9_]*" placeholder={baseName()} value={newProjectName}
            title="The project's folder. Empty: the file's name. A project named apart from its first part (Pen, with the part Barrel) keeps that part in library/"
            onChange={event => setNewProjectName(event.target.value)} /></label>}
        <input ref={newFileInput} type="file" hidden accept=".mt,text/plain" aria-label="Open MT file" onChange={async event => {
          const file = event.target.files?.[0]; event.target.value = ''; if (!file || !keepEdits()) return;
          setNewSource(await file.text()); setNewFileName(file.name); setNewFromFile(file.name); setNewStarter('');
        }} />
        <div className="dlg-links">
          <span>Or start from</span>
          <button type="button" className="dlg-from" onClick={() => newFileInput.current?.click()}><FolderOpen size={14} aria-hidden="true" />An MT file…</button>
          <button type="button" className="dlg-from" aria-expanded={copyOpen} onClick={() => setCopyOpen(open => !open)}><Copy size={14} aria-hidden="true" />A copy of a model…</button>
          <button type="button" className="dlg-from dlg-code-toggle" aria-expanded={codeOpen} title={codeOpen ? 'Hide the code' : 'See and edit the code the file starts with'} onClick={() => setCodeOpen(open => !open)}><Code2 size={14} aria-hidden="true" />Code<ChevronDown size={13} aria-hidden="true" /></button>
        </div>
        {copyOpen && <select className="dlg-copy" aria-label="Model to copy" defaultValue="" onChange={async event => {
          const path = event.target.value; if (!path || !keepEdits()) return;
          try { const file = await api('/api/library/source?path=' + encodeURIComponent(path)); const text = file.content ?? file.source ?? ''; generated.current = text; setNewSource(headerFor(text, baseName())); setNewStarter(''); setNewFromFile(''); setCopyOpen(false); setCodeOpen(true); }
          catch (failure) { setProblems([failure.message || 'Could not read that model']); }
        }}><option value="">Choose a model to copy…</option>{libraryPaths.filter(path => path.startsWith('User Library/')).map(path => <option key={path} value={path}>{path.replace(/^User Library\//, '')}</option>)}</select>}
        <div className="dlg-codewrap" data-open={codeOpen} aria-hidden={!codeOpen}><div>
                  <MtTextArea className="product-mt-editor dlg-code" aria-label="New MT source" required spellCheck={false} value={newSource} onChange={event => setNewSource(event.target.value)}
          onClick={event => { const box = event.target, at = box.selectionStart; if (at !== box.selectionEnd) return; const token = numberAt(box.value, at); if (token) box.setSelectionRange(token[0], token[1]); }}
          tabIndex={codeOpen ? 0 : -1} autoSize minHeight={150} maxHeight={Math.round(window.innerHeight * 0.45)} />
        </div></div>
        {createError && <p className="three-group-error" role="alert">{createError}</p>}
        {newFromFile && <small className="dlg-hint">Starting from {newFromFile}. It is copied into the library: the original is not changed.</small>}
      </div>
      <div className="modal-actions"><span className="dlg-status dlg-path" title={`Saved as ${placeOf(fileProject, newFileName).path}`}>{placeOf(fileProject, newFileName).path.split('/').map((part, at, all) => <React.Fragment key={at}>{at > 0 && <i aria-hidden="true">›</i>}{at === all.length - 1 ? <b>{part}</b> : part}</React.Fragment>)}</span>
        <button type="button" className="button" disabled={creating} onClick={() => setCreateOpen(false)}>Cancel</button><button className="button primary" disabled={creating}>{creating ? 'Creating…' : newFromFile || !newStarter ? 'Create file' : `Create ${(STARTERS.find(row => row.id === newStarter)?.label || 'file').toLowerCase()}`}</button></div>
    </form></div>}
    {fileOpen && <ImportFileDialog onClose={() => setFileOpen(false)} onDone={result => { setFileOpen(false); importedFile(result); }} />}
    {stepOpen && <ImportStepDialog file={stepOpen === true ? null : stepOpen} onClose={() => setStepOpen(false)} onDone={result => { setStepOpen(false); importedStep(result); }} />}
    {anyOpen && <ImportAnyDialog onClose={() => setAnyOpen(false)} onFileDone={result => { setAnyOpen(false); importedFile(result); }} onStepDone={result => { setAnyOpen(false); importedStep(result); }} />}
    {exportOpen && <ExportDialog initial={typeof exportOpen === 'string' ? exportOpen : 'step'} onClose={() => setExportOpen(false)} />}
    {deleteDialog && <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal" role="dialog" aria-modal="true" aria-labelledby="delete-mt-title" onSubmit={deleteItem}>
      <div className="modal-heading"><h2 id="delete-mt-title">Delete {deleteDialog.kind === 'folder' ? `folder ${deleteDialog.name}` : `${deleteDialog.name}.mt` }?</h2><button type="button" className="icon-button" title="Close" disabled={deleting} onClick={() => setDeleteDialog(null)}><X size={16} /></button></div>
      <div className="modal-body"><div className="library-path">{deleteDialog.path}</div>
        {deleteDialog.kind === 'folder' && <><p>{deleteDialog.mtFileCount} MT files, {deleteDialog.otherFileCount} other files, {deleteDialog.directoryCount} subfolders will be removed.</p>
          <label className="field"><span>Type {deleteDialog.name} to confirm</span><input aria-label="Confirm folder name" required value={folderConfirmation} onChange={event => setFolderConfirmation(event.target.value)} /></label></>}
        {(sourcePath === deleteDialog.path || (deleteDialog.kind === 'folder' && sourcePath.startsWith(deleteDialog.path + '/'))) && dirtyRef.current && <p>Unsaved changes in the open file will be lost.</p>}
        {deleteError && <p role="alert" className="three-group-error">{deleteError}</p>}</div>
      <div className="modal-actions"><button type="button" className="button" disabled={deleting} onClick={() => setDeleteDialog(null)}>Cancel</button><button className="button primary" disabled={deleting || (deleteDialog.kind === 'folder' && folderConfirmation !== deleteDialog.name)}><Trash2 size={15} />{deleting ? 'Deleting...' : `Delete ${deleteDialog.kind}`}</button></div>
    </form></div>}
    {foldPlayer && <FoldPlayer onClose={() => setFoldPlayer(false)} />}
    {flightPlayer && <FlightPlayer key={`flight-${studyStart.n}`} path={startOpen ? '' : sourcePath} startLaunch={studyStart.launch} onClose={() => setFlightPlayer(false)} />}
    {motionPlayer && <MotionPlayer key={`motion-${studyStart.n}`} path={startOpen ? '' : sourcePath} startMode={motionPlayer} startJoint={studyStart.joint} lens={tab} onShowCode={() => { if (tab === 'source' || tab === 'split') return false; changeTab('split'); return true; }} onClose={() => setMotionPlayer(null)} />}
    {studiesProject && <StudiesDialog project={studiesProject} onClose={() => setStudiesProject('')} />}
    {materials && <MaterialsDialog command={materials} onClose={() => setMaterials(null)} />}
    {sheetTools && <FormingToolsDrawer hasModel={Boolean(moduleTools) && !startOpen} onNoModel={() => showHint('noModel')} onClose={() => setSheetTools(false)} />}
    {forming && <FormingDialog key={formingStudy?.title || 'forming'} startTab={forming} study={formingStudy} onClose={() => setForming(null)} />}
    <NoticeCenter notices={notices.notices} log={notices.log} onDismiss={notices.dismiss} onFold={notices.fold} onAction={onNoticeAction} onSeen={notices.markSeen} onForget={notices.forget} />
    {settings['assistant.helpBot'] !== false && <HelpBot getSource={currentSource} />}
  </div></SlotsContext.Provider>;
}
