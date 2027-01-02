import { LAYOUT_EVENT } from './layouts.js';
import { tellNearClash } from './nearClash.js';
import { followMarker, markerAnchor } from './historyMarker.js';
import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { List, PenLine, PaintBucket, Expand, Scaling, Video, Equal, Pause, FileImage, LayoutGrid, Stamp, Disc, Cone } from 'lucide-react';
import { SquareSplitHorizontal, SquareSplitVertical, Check, Layers2, LocateFixed, MousePointer2, MoveHorizontal, MoveVertical, PencilLine, Radius, SeparatorVertical, SquareMousePointer, DraftingCompass, Undo2, X } from 'lucide-react';
import { Filter, Timer, Dices, TreeDeciduous, ChartColumn, ChartLine, ChartScatter, Gauge, Database, Info, MessageSquare, Scale, Sparkles, ArrowDown, ArrowUp, CloudSun, Contrast, Flashlight, Lightbulb, Minus, Moon, Plus, Settings2, SunDim, SunMedium, Calculator, CheckCheck, Cpu, FlaskConical, LineChart, Parentheses, ScatterChart, ShieldCheck, SlidersHorizontal, Table2, Target, Trophy, Workflow, Bug, Inbox, History, Save, Send, Upload, ListOrdered, FolderInput, Rocket, Share2, RefreshCw } from 'lucide-react';
import { BookOpen, FilePlus, FileText, Mail, ScrollText, Plus as PlusIcon } from 'lucide-react';
import { Heading, ListChecks, Image, Gavel, CalendarClock, Reply, Paperclip, TriangleAlert, Rows3, Columns3, FilePen, Footprints } from 'lucide-react';   // the Add buttons of Documents (proposal D)
import { askedTab, readHiddenTabs, saveHiddenTabs, visibleTabs } from './ribbonTabs.js';
import { FOLD_ICONS, GROUP_CAPTIONS, GROUP_ICONS, TIDY_WORKSPACES, fitGroups, menuSections, withPinned, usable, usableCommands } from './ribbonLayout.js';
import { CHAT_ROOM_EVENT } from './chat/chatRoom.js';
import { Droplets, Wind, Flame, Zap, ScanSearch, ArrowDownToLine, Bike, Bot, Hand, Pill, Orbit, Lasso, MoveUpRight, ChevronsUp } from 'lucide-react';
import { GitBranch, Activity, Aperture, Images, ArrowLeftRight, ChevronDown, Clapperboard, ClipboardCheck, Compass, Factory, GraduationCap, Hammer, PencilRuler, Pin, PinOff, Ruler, Search, ShoppingCart } from 'lucide-react';
import { Ellipsis, Landmark, NotebookPen, Fence, Rows4, ArrowUpRight, Egg, Tangent, Home, Library, Anchor, ArrowUpToLine, Box, BoxSelect, Boxes, Cable, Camera, ClipboardList, Cog, Circle, CircleDot, Combine, Component, CornerDownRight, CornerUpRight, Crosshair, Cuboid, Cylinder,
  Diamond, Donut, Dot, Download, FileDown, FileInput, FileSpreadsheet, FlipHorizontal2, FoldVertical, Frame, HeartPulse, FunctionSquare, Globe, Grid2x2, Grid3x3, Hexagon, Keyboard, Layers, Layers3, Leaf,
  Link, Link2, MapPin, Maximize, Merge, Mountain, Move, Move3d, Network, Package, Palette, Play, Plug, Printer, Radio, Repeat, RotateCcw, RotateCw, Scan, Scissors, Slash, Spline, Square, SquareDashed,
  Sun, SunMoon, TableProperties, Triangle, Waves, Waypoints, Weight, Copy } from 'lucide-react';
import HiddenEdgesIcon from './HiddenEdgesIcon.jsx';
import AskDialog from './AskDialog.jsx';
import PluginCommandDialog from './PluginCommandDialog.jsx';
import { pluginTabs, pluginTabsFor } from './pluginRibbon.js';
import { api } from './model.js';
import { commandColour } from './browserColours.js';
import ModuleForm from './ModuleForm.jsx';
import { featureCommandRecent } from './featurePicking.js';
import { OPTIONAL_TOOLS, WORKSPACES, withOptionalTools, gainedTab, buildRibbon, contextTabs, guessedBindings, insertBindings, workspaceOf, workspaceTabs } from './commandMap.js';
import { carryKindValues, ribbonGroups, suggestionsFor } from './moduleCommands.js';
import { runAction } from './actions.js';
import { commandTitle, missingInputs } from './commandHints.js';
import { SKETCH_FOR_FEATURE, finishesSketchFirst, keepOnStart, openAfterMake, openAfterSketch, pendingFor, pendingMake } from './sketchThenFeature.js';
import { useSettings } from './useSettings.js';
import { t } from './i18n/index.js';   // shown words only: labels stay English as ids (data-label, used, pins)
import { updateSetting } from './settings.js';
import { iconFor } from './moduleIcons.js';
import { takeWorkspaceRequest } from './workspaceRequest.js';
import { applyPins, RIBBON_COLUMNS, groupCommands, visibleItems, hasMenu, isPinned, menuItems, panelKey, readPins, resetPanel, savePins, spaced, togglePin } from './ribbonMenu.js';
import { openingTab } from './assemblyInsert.js';
import { POSITIONS_GROUP, withPositions } from './positionMenu.js';
import { rememberInsert, repeatOf } from './repeatLast.js';   // Audit PF-004: Repeat last after Cut is a Cut
import { LEAD_FOR_FEATURE, bindingsAfterLead } from './routePicks.js';   // tool guide batch D: Make a pipe route first, Add a port first
import { commandOn, statePicks } from './commandState.js';   // the light look and toggles shown as on (audit LGT-004)
import { reveal } from './reveal.js';

export const ICONS = { Droplets, Wind, Flame, Zap, HiddenEdgesIcon, Heading, ListChecks, Image, Gavel, CalendarClock, Reply, Paperclip, TriangleAlert, Rows3, Columns3, FilePen, Footprints, Ellipsis, Landmark, NotebookPen, ScanSearch, MoveUpRight, ChevronsUp, Images, Filter, List, PenLine, Orbit, Lasso, Fence, Rows4, ArrowUpRight, Egg, Pill, Tangent, ArrowDownToLine, Bike, Bot, Hand, PaintBucket, Expand, Scaling, BookOpen, FilePlus, FileText, Mail, ScrollText, Video, Equal, Pause, FileImage, LayoutGrid, Stamp, Disc, Cone, Pin, GraduationCap, GitBranch, Compass, SquareSplitHorizontal, SquareSplitVertical, Check, Layers2, LocateFixed, MousePointer2, MoveHorizontal, MoveVertical, PencilLine, Radius, SeparatorVertical, SquareMousePointer, DraftingCompass, Undo2, X, Ruler, Plug, Radio, Timer, Dices, TreeDeciduous, ChartColumn, ChartLine, ChartScatter, Gauge, Database, Aperture, Clapperboard, Activity, Hammer, Search, Home, Library, Anchor, ArrowUpToLine, Box, BoxSelect, Boxes, Cable, Camera, ClipboardList, Cog, Circle, CircleDot, Combine, Component, CornerDownRight, CornerUpRight, Crosshair, Cuboid, Cylinder,
  Diamond, Donut, Dot, Download, FileDown, FileInput, FileSpreadsheet, FlipHorizontal2, FoldVertical, Frame, HeartPulse, FunctionSquare, Globe, Grid2x2, Grid3x3, Hexagon, Keyboard, Layers, Layers3,
  Link, Link2, MapPin, Maximize, Merge, Mountain, Move, Move3d, Network, Package, Palette, Play, Printer, Repeat, RotateCcw, RotateCw, Scan, Scissors, Slash, Spline, Square, SquareDashed,
  Sun, SunMoon, TableProperties, Triangle, Waves, Waypoints, Weight, Leaf, Copy, Factory, ShoppingCart,
  Info, MessageSquare, Scale, Sparkles, ArrowDown, ArrowUp, CloudSun, Contrast, Flashlight, Lightbulb, Minus, Moon, Plus, Settings2, SunDim, SunMedium,
  Calculator, CheckCheck, Cpu, FlaskConical, LineChart, Parentheses, ScatterChart, ShieldCheck, SlidersHorizontal, Table2, Target, Trophy, Workflow, Bug, Inbox, History, Save, Send, Upload, ListOrdered, FolderInput, Rocket, Share2, RefreshCw };

const SPACE_ICONS = { design: PencilRuler, make: Factory, analysis: Ruler, review: ClipboardCheck, documents: FileText, exchange: ArrowLeftRight, learn: GraduationCap, optimise: Target, agentic: Sparkles, simulation: Activity, production: Package, robotics: Cog };
// One short line per workspace in the workspace menu (three lines at most there): what it is for, in the order the menu lists them.
const SPACE_NOTES = { design: 'Sketch, model, surfaces and assemblies, with sheet metal, weldments, pipes and cables.', analysis: 'Measure and check the model, and see what loads and heat do to it: sections and mass, clashes, walls, tolerances, surface quality, stress and temperature.', review: 'Sign a model off, make its shop outputs (flat patterns, cut lists, bills), manage parameters and materials, and try what-ifs: a gallery of variants, a sweep charted, configurations side by side.', documents: 'Standards, specifications, requirements and drawings, read and written in MT.', exchange: 'Import any CAD, mesh or point-cloud file; export the model or the selected parts as STEP, STL, IGES, glTF and more.', learn: 'The fuselage course and workshops by tool, the knowledge graph, the model library and every shortcut.', simulation: 'What the model does over time: take it apart and move its parts by hand, drop it, drive a joint and find parts that run into each other.', production: 'Get it made: shop and batch, cost and route, cut, machine and print files, packaging and decals.', robotics: 'Robots from your model: reach, moves and programs, floor routes, sensors, a live twin and training data.', optimise: 'Search the design space: set variables and goals, run the study and read the results.', agentic: 'Ask the assistant about your model, run agents, write briefs, keep versions and give feedback.' };

// Tabs follow the work (Model, Geometry, Surface, Assemble, Insert, Inspect, Manage, View); panels group verbs
// (Create, Modify, Arrange, Combine); each button is a command with its own icon and one-key shortcut. A tab for
// sheet-metal or weldment modules comes forward by itself when the model gains such a module. Tabs can be hidden
// in Preferences, Layout. "All modules" keeps the raw library, grouped by folder, so nothing is out of reach.
// An Insert button opens the form pre-filled with the newest matching outputs; inserting is `module.insert`.
// `home` is the workspace this ribbon is mounted for: the Optimise screen has its own ribbon so you can switch back from it.
// `inFront`: false while another design tab is in front. The ribbon of a tab stays mounted then (its open feature panel and what was typed in it are kept: O-b), but
// hidden, and it answers nothing and tells nobody its tab.
export default React.memo(Ribbon);   // drawn again only when its props change: a hover or a key in another panel does not redraw it (SPD-032)
function Ribbon({ tools, home, initialTab, selectedModules = [], inFront = true }) {
  const selectedNow = useRef(selectedModules), selectedAtInsert = useRef([]);
  selectedNow.current = selectedModules;     // the bodies selected when a command opens fill its solid inputs (selectionBindings)
  const settings = useSettings();
  const baseTabs = useMemo(() => withOptionalTools(buildRibbon(tools.catalog), settings).filter(item => settings[`layout.tab.${item.id}`] !== false), [tools.catalog, settings]);
  const [pins, setPins] = useState(() => readPins(globalThis.localStorage)), [menu, setMenu] = useState(null), [spaceMenu, setSpaceMenu] = useState(null);
  useEffect(() => { const again = () => setPins(readPins(globalThis.localStorage)); window.addEventListener(LAYOUT_EVENT, again); return () => window.removeEventListener(LAYOUT_EVENT, again); }, []);   // a layout was applied: its ribbon pins
  const [splitMenu, setSplitMenu] = useState(null), [picked, setPicked] = useState({});   // the open split-button menu; the member of each group used last
  useEffect(() => {
    if (!splitMenu) return undefined;
    const close = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !event.target.closest?.('.ribbon-split-menu, .ribbon-split-caret')) setSplitMenu(null); };
    window.addEventListener('keydown', close); window.addEventListener('pointerdown', close);
    return () => { window.removeEventListener('keydown', close); window.removeEventListener('pointerdown', close); };
  }, [splitMenu]);
  useEffect(() => {   // the Positions caret lists the saved positions, each a Revert (Audit AS-029)
    if (splitMenu?.group !== POSITIONS_GROUP || splitMenu.loaded || !tools.run) return undefined;
    let live = true;
    tools.run('position.list', {}).then(found => { if (live) setSplitMenu(current => current?.group === POSITIONS_GROUP ? withPositions(current, found?.positions) : current); }).catch(() => {});
    return () => { live = false; };
  }, [splitMenu, tools]);
  const allTabs = useMemo(() => applyPins(baseTabs, pins, tools.catalog), [baseTabs, pins, tools.catalog]);
  const changePins = next => { setPins(next); savePins(globalThis.localStorage, next); };
  useEffect(() => {   // the more menu closes on Escape or a click anywhere else
    if (!menu && !spaceMenu) return undefined;
    const close = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !event.target.closest?.('.ribbon-more-menu, .ribbon-more, .ribbon-space-menu, .ribbon-space-button')) { setMenu(null); setSpaceMenu(null); } };
    window.addEventListener('keydown', close); window.addEventListener('pointerdown', close);
    return () => { window.removeEventListener('keydown', close); window.removeEventListener('pointerdown', close); };
  }, [menu, spaceMenu]);
  const [space, setSpace] = useState(() => { if (home) return home; try { const saved = (stored => stored === 'make' || stored === 'explore' || stored === 'lighting' ? 'review' : stored)(localStorage.getItem('mt-workspace')); /* Explore became Review > What if (2026-12-18), Lighting Review > View > Light (2026-12-19) */ return saved !== 'optimise' && saved !== 'agentic' && saved !== 'documents' && WORKSPACES.some(item => item.id === saved) ? saved : 'design'; } catch { return 'design'; } });
  // Every change of workspace goes through enterSpace: it is remembered for the next start and the app is told (mt-workspace-change: its layout,
  // the Learn panel, the Documents, Agentic and Optimise screens). A change made with setSpace alone left the ribbon in one workspace and the
  // screen in another. `always` tells the app even when the workspace is the same (choosing it again from the menu reopens its screen).
  const spaceNow = useRef(space); spaceNow.current = space;
  const enterSpace = (id, always = false) => {
    if (!id || (id === spaceNow.current && !always)) return;
    spaceNow.current = id; setSpace(id);
    if (id !== 'optimise' && id !== 'agentic' && id !== 'documents') try { localStorage.setItem('mt-workspace', id); } catch { /* private window: the choice just is not remembered */ }   // Optimise and Agentic are screens, so a restart opens Design
    window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: id, from: 'ribbon' } }));
  };
  const [hiddenTabs, setHiddenTabs] = useState(() => readHiddenTabs(globalThis.localStorage)), [tabsMenu, setTabsMenu] = useState(null);   // the + menu: which tabs show
  useEffect(() => {   // the + menu closes on Escape or a click outside it, as the other ribbon menus do
    if (!tabsMenu) return undefined;
    const close = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !event.target.closest?.('.ribbon-tabs-menu, .ribbon-tabs-plus')) setTabsMenu(null); };
    window.addEventListener('keydown', close); window.addEventListener('pointerdown', close);
    return () => { window.removeEventListener('keydown', close); window.removeEventListener('pointerdown', close); };
  }, [tabsMenu]);
  const [pluginRibbon, setPluginRibbon] = useState([]), [pluginRun, setPluginRun] = useState(null);   // the enabled plugins' tabs (pluginRibbon.js); the plugin command being asked for
  useEffect(() => {
    let live = true;
    const load = () => api('/api/plugins').then(value => { if (live) setPluginRibbon(value.ribbon || []); }).catch(() => {});
    load(); window.addEventListener('mt-plugins-changed', load);
    return () => { live = false; window.removeEventListener('mt-plugins-changed', load); };
  }, []);
  const ownPluginTabs = useMemo(() => pluginTabsFor(pluginTabs(pluginRibbon, tools.catalog), space), [pluginRibbon, tools.catalog, space]);
  const presentTabs = useMemo(() => contextTabs(tools.modules), [tools.modules]);
  const optionalTabs = useMemo(() => WORKSPACES.find(item => item.id === space)?.optional || [], [space]);
  const optionalTools = OPTIONAL_TOOLS.filter(item => item.space === space);   // Flight in Motion, Forming in Cut: groups that show when turned on here
  const changeHiddenTabs = next => { setHiddenTabs(next); saveHiddenTabs(globalThis.localStorage, next); };
  const spaceTabs = useMemo(() => { const shown = workspaceTabs(space, allTabs); return [...(shown.length ? shown : allTabs), ...ownPluginTabs]; }, [allTabs, space, ownPluginTabs]);   // a plugin's tab goes at the end of its workspace's tabs
  const tabs = useMemo(() => visibleTabs(spaceTabs, hiddenTabs), [spaceTabs, hiddenTabs]);   // every tab of the workspace, the process tabs too, unless hidden in the + menu
  const chooseSpace = id => {
    setCollapsed(false); enterSpace(id, true);
    const first = workspaceTabs(id, allTabs)[0];
    if (first) setTab(first.id);
  };
  useEffect(() => {   // a workspace opened from elsewhere (Open Optimise, Render, a Documents or Agentic link, a document in the library): the ribbon follows,
    // so its tabs are that workspace's, not the last one's. Its own announcements (from: 'ribbon') are skipped; a ribbon pinned to a screen (home) stays.
    const follow = event => {
      const id = event.detail?.space;
      if (home || event.detail?.from === 'ribbon' || !id || id === spaceNow.current || !WORKSPACES.some(item => item.id === id)) return;
      spaceNow.current = id; setSpace(id); setCollapsed(false);
      if (id !== 'optimise' && id !== 'agentic' && id !== 'documents') try { localStorage.setItem('mt-workspace', id); } catch { /* not remembered */ }
      const first = workspaceTabs(id, allTabs)[0];
      if (first) setTab(first.id);
    };
    window.addEventListener('mt-workspace-change', follow);
    return () => window.removeEventListener('mt-workspace-change', follow);
  });
  useEffect(() => {   // a new model asks for the Design workspace
    const choose = event => { if (event.detail?.space && !home) { chooseSpace(event.detail.space); if (event.detail.tab) setTab(event.detail.tab); } };
    window.addEventListener('mt-choose-workspace', choose);
    return () => window.removeEventListener('mt-choose-workspace', choose);
  });
  useEffect(() => {   // a request made before this ribbon mounted (a new model's tab): taken once, by the first ribbon of a model to mount
    if (home) return;
    const asked = takeWorkspaceRequest();
    if (asked?.space) { chooseSpace(asked.space); if (asked.tab) setTab(asked.tab); }
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const groups = useMemo(() => ribbonGroups(tools.catalog), [tools.catalog]);
  const [tab, setTab] = useState(() => initialTab || askedTab(home, window.mtRibbonNext, WORKSPACES) || 'sketch'), [group, setGroup] = useState('Solids'), [inserting, setInserting] = useState(null), [collapsed, setCollapsed] = useState(false);
  const [saving, setSaving] = useState(false), [used, setUsed] = useState('');
  const foldedBeforeRoom = useRef(null);
  useEffect(() => {   // "More room for the chat" (chat/chatRoom.js) folds the ribbon to its tabs; turned off, it is as it was
    const follow = event => setCollapsed(current => {
      if (event.detail?.on) { if (foldedBeforeRoom.current == null) foldedBeforeRoom.current = current; return true; }
      const before = foldedBeforeRoom.current; foldedBeforeRoom.current = null;
      return before ?? current;
    });
    window.addEventListener(CHAT_ROOM_EVENT, follow);
    return () => window.removeEventListener(CHAT_ROOM_EVENT, follow);
  }, []);
  useEffect(() => { if (!inserting) setUsed(''); }, [inserting]);   // the button stays lit only while its panel is open: after Apply or Cancel nothing on the ribbon looks still in use
  // All modules is a drawer from the right edge, opened by the button beside Search (it is the whole library, not one of this workspace's tabs).
  const [drawer, setDrawer] = useState('closed'), [drawerTop, setDrawerTop] = useState(96), [drawerRight, setDrawerRight] = useState(0), [filter, setFilter] = useState('');   // 'closed', 'open' or 'closing' (sliding out)
  const ribbonRef = useRef(null), allButton = useRef(null), filterInput = useRef(null);
  useEffect(() => {   // the view's resize handles start below the ribbon (--ribbon-height), so the Inspect divider does not run up through the tabs
    const ribbon = ribbonRef.current, view = ribbon?.closest('.library-view');
    if (!ribbon || !view || typeof ResizeObserver === 'undefined') return undefined;
    const set = () => { view.style.setProperty('--ribbon-height', `${Math.round(ribbon.getBoundingClientRect().bottom - view.getBoundingClientRect().top)}px`); window.dispatchEvent(new CustomEvent('mt-ribbon-size')); };   // the Library over the view follows it (useLibraryPin.js)
    const watch = new ResizeObserver(set); watch.observe(ribbon); set();
    return () => { watch.disconnect(); view.style.removeProperty('--ribbon-height'); };
  }, []);
  const placeDrawer = () => {   // below the ribbon, and against the right edge, or against the left edge of the Learn panel while that is open (it holds the tutorial being followed)
    const box = ribbonRef.current?.getBoundingClientRect(); if (box) setDrawerTop(Math.round(box.bottom));
    const learn = document.querySelector('.learn-panel')?.getBoundingClientRect();
    setDrawerRight(learn && learn.width > 0 ? Math.max(0, Math.round(window.innerWidth - learn.left)) : 0);
  };
  const openAll = () => { setMenu(null); setSpaceMenu(null); placeDrawer(); setDrawer('open'); };
  const closeAll = (refocus = false) => { setDrawer(current => current === 'open' ? 'closing' : current); if (refocus) allButton.current?.focus(); };
  useEffect(() => {
    if (drawer !== 'closing') return undefined;
    const timer = window.setTimeout(() => { setDrawer('closed'); setFilter(''); }, 170);   // after the slide out
    return () => window.clearTimeout(timer);
  }, [drawer]);
  useEffect(() => {   // a tutorial's button can open the drawer (data-act="all-modules" in the Learn panel)
    const open = () => { if (inFront && space !== 'optimise') openAll(); };
    window.addEventListener('mt-open-all-modules', open);
    return () => window.removeEventListener('mt-open-all-modules', open);
  });
  useEffect(() => {   // open: the filter takes focus; Escape, a click anywhere else, or a resize closes or re-places it
    if (drawer !== 'open') return undefined;
    filterInput.current?.focus();
    const away = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !event.target.closest?.('.ribbon-drawer, .ribbon-all, .modal-backdrop, .learn-panel')) closeAll(event.type === 'keydown'); };
    window.addEventListener('keydown', away); window.addEventListener('pointerdown', away); window.addEventListener('resize', placeDrawer);
    return () => { window.removeEventListener('keydown', away); window.removeEventListener('pointerdown', away); window.removeEventListener('resize', placeDrawer); };
  }, [drawer]);
  const suggestions = useMemo(() => suggestionsFor(tools.modules, tools.catalog, tools.parameters), [tools.modules, tools.catalog, tools.parameters]);
  const present = contextTabs(tools.modules).join(','), before = useRef(null);
  useEffect(() => {   // a model that gains sheet-metal or weldment modules brings that tab forward (gainedTab: not on opening a model, never another workspace)
    const now = { path: tools.modulesFor || null, tabs: present ? present.split(',') : [] };
    const fresh = gainedTab(before.current, now, space);
    before.current = now;
    // A feature panel that is open or just closed (the Hole wizard's live preview or its OK adds a hole) leaves the ribbon as it is.
    // Audit SK-087 (2026-12-08): nor does an open sketch: a sketch on a face of a sheet-metal part reloaded the module list, the Sheet tab
    // counted as gained and came forward over the Sketch tab
    if (fresh && !home && !featureCommandRecent() && !wasSketching.current && allTabs.some(item => item.id === fresh)) setTab(fresh);
  }, [present, allTabs, tools.modulesFor]);
  useEffect(() => { if (askedTab(home, window.mtRibbonNext, WORKSPACES)) window.mtRibbonNext = null; }, []);   // taken once
  useEffect(() => { if (inFront) window.dispatchEvent(new CustomEvent('mt-ribbon-tab', { detail: { tab } })); }, [tab, inFront]);   // the accent follows the tab in front, and comes back with it
  useEffect(() => {   // a screen (Agentic) can bring one of its tabs forward when its page changes
    const select = event => { const next = event.detail?.tab; if (next && tabs.some(item => item.id === next)) setTab(next); };
    window.addEventListener('mt-ribbon-select', select);
    return () => window.removeEventListener('mt-ribbon-select', select);
  }, [tabs]);
  // The helper's "Show me": go to the button's tab (in its own workspace) and light the button for a moment. A button folded into its group's
  // "more" menu is not on screen: the group's label is lit instead. {tab, panel, label} come from the button's record (feature registry).
  const spotlight = useRef(null), [spotTick, setSpotTick] = useState(0);
  useEffect(() => {
    const show = event => {
      const { tab: wanted, panel, label } = event.detail || {};
      if (!wanted || !inFront) return;
      if (!tabs.some(item => item.id === wanted)) {
        const target = workspaceOf(wanted);
        if (!target || home) return;   // a ribbon pinned to one workspace (the Optimise screen) does not leave it
        chooseSpace(target);
      }
      setTab(wanted); setCollapsed(false);
      spotlight.current = { panel: String(panel || ''), label: String(label || '') };
      setSpotTick(n => n + 1);
    };
    window.addEventListener('mt-spotlight', show);
    return () => window.removeEventListener('mt-spotlight', show);
  });
  useEffect(() => {
    const want = spotlight.current;
    if (!want) return undefined;
    const timer = window.setTimeout(() => {
      spotlight.current = null;
      const root = panelsRef.current;
      if (!root) return;
      const same = (a, b) => String(a || '').trim().toLowerCase() === String(b || '').trim().toLowerCase();
      const group = [...root.querySelectorAll('.ribbon-panel')].find(element => same(element.getAttribute('aria-label'), want.panel));
      const scope = group || root;
      const hit = [...scope.querySelectorAll('button[data-label]')].find(element => same(element.dataset.label, want.label))
        || [...root.querySelectorAll('button[data-label]')].find(element => same(element.dataset.label, want.label))
        || group?.querySelector('.ribbon-fold, .ribbon-more') || group;
      if (!hit) return;
      reveal(hit, { block: 'nearest', inline: 'center' });
      hit.classList.add('ribbon-spotlight');
      window.setTimeout(() => hit.classList.remove('ribbon-spotlight'), 3200);
    }, 160);   // after the tab has drawn its buttons
    return () => window.clearTimeout(timer);
  }, [spotTick, tab]);
  const cancelled = useRef(false), tabBefore = useRef(null), tabNow = useRef(null), wasSketching = useRef(false), [sketchMode, setSketchMode] = useState({ active: false }); tabNow.current = tab;   // inside a sketch the Sketch tab comes forward and its drawing tools wake up
  useEffect(() => {
    const onState = event => {
      if (!inFront) return;   // the sketch is in the tab in front, not this one
      const next = event.detail || {};
      // A sketch that ends hands over to the Model tab (the features that use it), in the same workspace: Sketch no longer carries its own Extrude and Revolve.
      // A sketch that is discarded goes back to the tab it was opened from instead (nothing was made for the Model tab to use).
      // a command waiting on this sketch (Sketch it now, or a feature pressed while it was open) opens now with it (hands-on HS-08, HS-09)
      if (next.active && !wasSketching.current) { if (!keepOnStart(pendingSketch.current)) pendingSketch.current = null; finishedSketch.current = ''; }
      if (!next.active && wasSketching.current) {
        const waiting = pendingSketch.current, bindings = openAfterSketch(waiting, { cancelled: cancelled.current, sketch: finishedSketch.current });
        if (waiting?.why !== 'make') pendingSketch.current = null;   // a lead to another tool waits on through a sketch drawn for that tool (tool guide batch I)
        // once the module list has the sketch: the command goes after it (insertAfter is the last module when the panel opens)
        const sketch = finishedSketch.current, open = tries => {
          if (!sketch || tries > 30 || (toolsRef.current?.modules || []).some(module => module.name === sketch)) openInsertRef.current?.(waiting.entry, bindings);
          else window.setTimeout(() => open(tries + 1), 100);
        };
        if (bindings && waiting?.entry) window.setTimeout(() => open(0), 0);
      }
      if (!next.active && wasSketching.current && !home) { const back = cancelled.current && tabBefore.current ? tabBefore.current : 'model'; setTab(current => current === 'sketch' ? back : current); }
      if (next.active && !wasSketching.current) { tabBefore.current = tabNow.current; cancelled.current = false; }
      wasSketching.current = Boolean(next.active);
      setSketchMode(next); if (next.active && !home) { setCollapsed(false); enterSpace(WORKSPACES.find(item => item.id === spaceNow.current)?.tabs.includes('sketch') ? spaceNow.current : 'design'); setTab('sketch'); } };   // a workspace with the Sketch tab keeps it, so sketching there does not switch workspace
    const onCancel = () => { cancelled.current = true; };
    window.addEventListener('mt-sketch-cancelled', onCancel);
    window.addEventListener('mt-sketch-state', onState);
    return () => { window.removeEventListener('mt-sketch-state', onState); window.removeEventListener('mt-sketch-cancelled', onCancel); };
  }, [home, inFront]);
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-ribbon-tab', { detail: { tab: 'model' } })), []);
  // The Kind row of a panel: the other commands of the same split-button group (Extrude: blind, mid plane, up to a plane ...), and what was typed that the new kind also has.
  const carried = useRef({});
  // One class can sit in two groups (Extrude is both the Extrude and the Cut button, Audit PF-004): the group of the button pressed wins.
  const runGroup = useRef(null);
  const kindsFor = row => {
    for (const tab of allTabs) for (const panel of tab.panels) {
      const mine = panel.commands.find(command => command.class === row.class && command.group && command.group === runGroup.current)
        || panel.commands.find(command => command.class === row.class && command.group);
      if (mine) return panel.commands.filter(command => command.group === mine.group && command.entry).map(command => ({ class: command.class, label: command.kind || command.label,
        ...(command.tab ? { tab: command.tab, bindings: command.bindings || null } : {}) }));   // the Mate kinds carry their tab (AS-001)
    }
    return [];
  };
  const changeKind = (cls, values, bindings = null) => {
    const next = tools.catalog.find(item => item.class === cls);
    if (!next) return;
    const button = allTabs.flatMap(tab => tab.panels.flatMap(panel => panel.commands)).find(command => command.class === cls && command.group && command.group === runGroup.current);
    carried.current = { ...carryKindValues(values, inserting?.class, cls, next.inputs), ...(bindings || button?.bindings || {}) };   // Cut's kind is Extrude with operation cut (Audit PF-004); a Mate kind its own (AS-001)
    if (cls === inserting?.class) { if (!bindings) delete carried.current.kind; insertRun.current += 1; setInserting({ ...next }); return; }   // Constrain to Symmetric (Constrain): the panel opens again with the kind written
    setInserting(next);
  };
  // what the panel guessed when it opened, kept: worked out again on each render, the guess took in the panel's own preview (a Rotate's body
  // became rotate1.solid) and the row's "guessed: check it" went away though nothing was checked
  const openGuess = useRef({ run: null, guessed: {} });
  const guessedOnOpen = () => {
    const run = `${inserting?.class}:${insertRun.current}`;
    if (openGuess.current.run !== run) openGuess.current = { run, guessed: guessedBindings(inserting, suggestions, tools.document, selectedAtInsert.current, carried.current) };
    return openGuess.current.guessed;
  };
  const pendingSketch = useRef(null), finishedSketch = useRef(''), openInsertRef = useRef(null);
  const toolsRef = useRef(tools); toolsRef.current = tools;   // a command waiting on a sketch (sketchThenFeature.js)
  const pendingLead = useRef(null);   // { entry, values, row, opens }: the panel waiting on the tool its lead opened
  const allTabsRef = useRef(allTabs); allTabsRef.current = allTabs;
  useEffect(() => {
    const onFinished = event => { if (wasSketching.current && event.detail?.name) finishedSketch.current = event.detail.name; };   // the sketch just finished selects itself
    const onAsk = event => {   // a panel's Sketch it now: it closes, the sketch starts, and the panel comes back with the sketch (HS-08)
      if (!inFront) return;
      const entry = toolsRef.current?.catalog?.find(item => item.class === event.detail?.class);
      if (!entry) return;
      const detail = event.detail || {};
      if (detail.make) {   // tool guide batch I (2026-12-09): Add joint origin, Bolt circle first ...: that tool opens, and this panel comes back with its result
        const made = toolsRef.current?.catalog?.find(item => item.class === detail.make);
        if (!made) return;
        pendingSketch.current = detail.replace ? null : { ...pendingMake(entry, detail.values, detail.row, detail.make, detail.output), before: new Set((toolsRef.current?.modules || []).map(module => module.name)) };
        setInserting(null);
        window.setTimeout(() => openInsertRef.current?.(made, detail.carry || {}), 0);
        return;
      }
      pendingSketch.current = pendingFor(entry, detail.values, 'sketch', Date.now(), detail.row);   // a line or path row: the sketch fills that row (batch I)
      setInserting(null);
      window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'new' } }));
    };
    const onLead = event => {   // a panel's Make a pipe route first / Add a port first: that tool opens, and the panel comes back with what it made (tool guide batch D)
      if (!inFront) return;
      const catalog = toolsRef.current?.catalog || [], entry = catalog.find(item => item.class === event.detail?.class), opens = catalog.find(item => item.class === event.detail?.opens);
      if (!entry || !opens) return;
      pendingLead.current = { entry, values: { ...(event.detail.values || {}) }, row: event.detail.row, opens: opens.class };
      const button = allTabsRef.current.flatMap(tab => tab.panels.flatMap(panel => panel.commands)).find(command => command.class === opens.class && command.bindings);   // Pipe route's standard and size
      setInserting(null); window.setTimeout(() => openInsertRef.current?.(opens, button?.bindings || {}), 0);
    };
    const onAdded = () => {   // the tool a lead started was applied: once the module list has it, the waiting panel opens again with it
      const waiting = pendingSketch.current;
      if (!waiting || waiting.why !== 'make') return;
      const look = tries => {
        const made = (toolsRef.current?.modules || []).find(module => !waiting.before?.has(module.name) && String(module.class || '').split('.').pop() === String(waiting.make).split('.').pop());
        const bindings = made && openAfterMake(waiting, made);
        if (bindings) { pendingSketch.current = null; openInsertRef.current?.(waiting.entry, bindings); }
        else if (!made && tries < 30) window.setTimeout(() => look(tries + 1), 100);
      };
      window.setTimeout(() => look(0), 0);
    };
    window.addEventListener('mt-select-feature', onFinished); window.addEventListener(SKETCH_FOR_FEATURE, onAsk); window.addEventListener(LEAD_FOR_FEATURE, onLead); window.addEventListener('mt-feature-added', onAdded);
    return () => { window.removeEventListener('mt-select-feature', onFinished); window.removeEventListener(SKETCH_FOR_FEATURE, onAsk); window.removeEventListener(LEAD_FOR_FEATURE, onLead); window.removeEventListener('mt-feature-added', onAdded); };
  }, [inFront]);
  const backFromLead = (made = null) => {   // the waiting panel opens again, once the module list has what was made (so it goes after it)
    const lead = pendingLead.current; pendingLead.current = null;
    if (!lead) return;
    const bindings = bindingsAfterLead(lead, made), open = tries => {
      if (!made?.name || tries > 30 || (toolsRef.current?.modules || []).some(module => module.name === made.name)) openInsertRef.current?.(lead.entry, bindings);
      else window.setTimeout(() => open(tries + 1), 100);
    };
    window.setTimeout(() => open(0), 0);
  };
  const insertRun = useRef(0), lastInserted = useRef(null);      // insertRun renews the panel for Apply and continue; lastInserted is what Repeat last feature opens
  const insertAfter = useRef(null);   // the last feature when the panel opened: a preview adds one, and OK must still go after the one that was last before it
  const openInsert = (row, bindings = {}) => {   // `bindings`: inputs already chosen (a right-click on a face passes the face as a pick)
    carried.current = { ...bindings }; selectedAtInsert.current = selectedNow.current;
    insertAfter.current = markerAnchor(tools.path || '', tools.modules) || [...tools.modules].reverse().find(module => !module.suppressed)?.name || null;
    window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'stop-choosing' } }));
    const scaleGroup = row.class === 'Geometry.Operations.ScaleSolid' && selectedAtInsert.current.length > 1 && !Object.keys(bindings).length;
    setInserting((scaleGroup && tools.catalog.find(item => item.class === 'Geometry.Operations.ScaleSolids')) || row);
    if (settings['tools.viewOnInsert']) runAction('view:iso');
  };
  openInsertRef.current = openInsert;
  const openLatest = useRef(openInsert); openLatest.current = openInsert;   // openInsert of the latest render, for an Insert opened after another went in
  useEffect(() => {      // Repeat last feature (Alt+R, or the palette): the command that was last applied opens again, with what is selected now
    const repeat = event => {
      if (ribbonRef.current && ribbonRef.current.offsetParent === null) return;   // another design tab is in front: its ribbon answers
      if (event.type === 'keydown') {
        const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName) || event.target?.isContentEditable;
        if (!(event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey && event.key.toLowerCase() === 'r') || typing) return;
        event.preventDefault();
      }
      const again = repeatOf(lastInserted.current, allTabs);   // a Cut repeats as a Cut (Audit PF-004): the button's own values come again
      if (again && !inserting) { runGroup.current = again.group; openInsert(again.row, again.bindings); }
    };
    window.addEventListener('mt-repeat-last-feature', repeat); window.addEventListener('keydown', repeat);
    return () => { window.removeEventListener('mt-repeat-last-feature', repeat); window.removeEventListener('keydown', repeat); };
  });
  useEffect(() => {
    const open = event => { if (ribbonRef.current && ribbonRef.current.offsetParent === null) return; const row = tools.catalog.find(item => item.class === event.detail?.class) || (event.detail?.userComponent && { class: event.detail.class, label: event.detail.class.split('.').pop(), inputs: [] }); if (row) { if (event.detail) event.detail.handled = true; runGroup.current = null;
      // a part's Insert still open goes in first (ModuleForm answers mt-insert-finish), so a second Insert never undoes the first (hands-on HA-05)
      const finishing = { done: null };
      if (inserting) window.dispatchEvent(new CustomEvent('mt-insert-finish', { detail: finishing }));
      const bindings = event.detail?.bindings || {};
      if (finishing.done) finishing.done.then(went => { if (went) window.setTimeout(() => openLatest.current(row, bindings), 0); }); else openInsert(row, bindings); } };   // after the first is in the module list
    window.addEventListener('mt-insert-module', open);
    return () => window.removeEventListener('mt-insert-module', open);
  });
  const active = tabs.find(item => item.id === tab) || tabs[0];
  // An assembly opens on Assemble, where Insert part and the mates are, not on Sketch (hands-on HA-01): once per file, when its text is in
  const openedOn = useRef(null), textNow = tools.currentSource?.() || '', roleTab = openingTab(textNow, tabs.map(item => item.id));
  useEffect(() => {
    if (home || !textNow || !tools.path || openedOn.current === tools.path) return;
    openedOn.current = tools.path;
    if (roleTab) setTab(roleTab);
  }, [tools.path, Boolean(textNow), roleTab]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (active && active.id !== tab && !tabs.some(item => item.id === tab)) setTab(active.id); }, [active?.id, tab, tabs]);   // a tab not in this workspace (the start-up default, a hidden tab) is replaced by the one shown, so the accent and the rest of the app follow the tab in front
  // The panels' sideways scroll (hand build items 13/20): a tab opens scrolled to its start, and a re-render on the same tab (a tool picked,
  // a split button showing its last kind, sketch mode) keeps the scroll it had, so buttons stay where the pointer saw them. The scroll is
  // read while rendering (the DOM still shows the old layout) or at the press, and put back after the commit.
  // the Agentic page that is open keeps its button marked, however it was opened (AgenticWorkspace.jsx says which)
  const [pageOpen, setPageOpen] = useState(''), isPage = command => /^agentic:[a-z]+$/.test(command.action || '');
  useEffect(() => { const mark = event => setPageOpen(event.detail?.page ? `agentic:${event.detail.page}` : ''); window.addEventListener('mt-agentic-page', mark); return () => window.removeEventListener('mt-agentic-page', mark); }, []);
  const panelsRef = useRef(null), scrollKeep = useRef({ tab: null, left: 0, pressed: null });
  if (panelsRef.current) scrollKeep.current.left = scrollKeep.current.pressed ?? panelsRef.current.scrollLeft;
  useLayoutEffect(() => {
    const element = panelsRef.current, keep = scrollKeep.current, tabNow = active?.id || null;
    if (!element) { keep.tab = tabNow; return; }
    const left = keep.tab === tabNow ? keep.left : 0;
    if (element.scrollLeft !== left) element.scrollLeft = left;
    if (keep.tab !== tabNow) { const ribbon = ribbonRef.current; if (ribbon && ribbon.scrollLeft) ribbon.scrollLeft = 0; }
    keep.tab = tabNow; keep.pressed = null;
  });
  // The width there is for the groups: what does not fit is folded (ribbonLayout.fitGroups), never cut off at the edge.
  const [room, setRoom] = useState(0);
  useLayoutEffect(() => {
    const element = panelsRef.current;
    if (!element) return undefined;
    const measure = () => { if (element.clientWidth) setRoom(element.clientWidth); };
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(element);
    return () => watch.disconnect();
  }, [collapsed, Boolean(active)]);   // eslint-disable-line react-hooks/exhaustive-deps
  // A drawing command that can also begin a sketch (Insert DXF, Canvas): the sketch starts first (its plane is asked), then the command runs in it.
  const startsWith = useRef('');
  useEffect(() => {
    const drop = event => { if (['stop-choosing', 'edit'].includes(event.detail?.command)) startsWith.current = ''; };
    window.addEventListener('mt-sketch-command', drop);
    return () => window.removeEventListener('mt-sketch-command', drop);
  }, []);
  useEffect(() => {
    if (!sketchMode.active || !startsWith.current) return undefined;
    const action = startsWith.current; startsWith.current = '';
    const timer = window.setTimeout(() => runAction(action), 120);   // once the sketch editor listens
    return () => window.clearTimeout(timer);
  }, [sketchMode.active]);   // eslint-disable-line react-hooks/exhaustive-deps
  const raw = groups.find(item => item.name === group) || groups[0];
  const needle = filter.trim().toLowerCase();
  const shown = useMemo(() => needle ? groups.flatMap(item => item.classes).filter(row => `${row.name} ${row.summary || ''} ${row.class}`.toLowerCase().includes(needle)) : (raw?.classes || []), [groups, raw, needle]);
  const total = useMemo(() => groups.reduce((sum, item) => sum + item.classes.length, 0), [groups]);
  const last = [...tools.modules].reverse().find(module => !module.suppressed);
  const run = command => {
    setUsed(command.label); setSplitMenu(null);
    window.dispatchEvent(new CustomEvent('mt-ribbon-run', { detail: { label: command.label, tab } }));   // the helper's "Do it with me" ticks its first step off (help/guide.js)
    if (command.group) setPicked(current => ({ ...current, [command.group]: command.label }));
    if (command.action === 'view:save') { setSaving(true); return; }
    if (command.action === 'ribbon:tabs-only') { setCollapsed(true); return; }
    if (command.pluginCommand) { setPluginRun(command); return; }
    startsWith.current = '';
    if (command.starts && !sketchMode.active) { startsWith.current = command.action; window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'new' } })); return; }
    runGroup.current = command.group || null;
    if (finishesSketchFirst(command, sketchMode.active)) {   // not over the open sketch: it is finished first, and the command opens after it (HS-09)
      pendingSketch.current = pendingFor(command.entry, command.bindings || {}, 'finish');
      window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'finish' } }));
      return;
    }
    if (command.action) runAction(command.action, command.target); else if (command.entry) openInsert(command.entry, command.bindings || {});   // Cut opens Extrude with operation cut (Audit PF-004)
  };
  if (!tabs.length && !groups.length) return null;
  const iconsOnly = settings['layout.toolbarLabels'] === 'icons';
  const firstProcess = tabs.find(item => optionalTabs.includes(item.id))?.id;   // the process tabs (Sheet to Cables) stand a little apart and quieter; the ones this model uses light up
  // The groups of the tab in front, with how many buttons each shows in this width (0: folded into one button).
  const inUse = command => (sketchMode.active ? command.action === `sketch:${sketchMode.tool}` : used === command.label);
  const endPanel = active?.panels.find(panel => panel.end && usableCommands(panel.commands, sketchMode.active).length) || null;
  const sideIcons = TIDY_WORKSPACES.includes(space) ? GROUP_ICONS : RIBBON_COLUMNS, cell = iconsOnly ? 40 : 74;
  const drawn = (active?.panels || []).filter(panel => !panel.end).map(panel => ({ panel, ...withPinned((usable => groupCommands(usable, { ...picked, ...statePicks(usable, settings) }))(usableCommands(panel.commands, sketchMode.active)), panel.columns || sideIcons) }))
    .filter(({ panel, items }) => items.length || (!sketchMode.active && hasMenu(panelKey(active.id, panel.label))));
  const endWidth = endPanel ? usableCommands(endPanel.commands, sketchMode.active).length * 84 - 50 + 20 : 0;   // Undo is an icon alone
  const icons = fitGroups(drawn.map(({ items, limit }) => ({ count: items.length, limit })), room ? room - 20 - endWidth : 0, { cell });
  drawn.forEach((row, index) => { row.icons = icons[index]; });
  const openPanelMenu = (panel, rect) => { const key = panelKey(active.id, panel.label); setMenu(current => current?.key === key ? null : { key, tab: active.id, label: panel.label, x: rect.left, y: rect.bottom + 2 }); };
  const coloured = settings['layout.workspaceColours'] !== false, paint = coloured ? space : undefined;   // the ribbon's accent follows the workspace
  const kindTint = command => settings['layout.ribbonKindColours'] !== false ? commandColour(command) : '';   // the Browser's kind colours (browserColours.js)
  const hiddenRibbon = Boolean(settings['layout.ribbonHidden']);   // Hide the ribbon (2026-12-09): a thin bar brings it back; dialogs it opened (portals) stay
  return <>{hiddenRibbon && <div className="ribbon-hidden-bar" data-space={paint}>
    <button type="button" onClick={() => updateSetting('layout.ribbonHidden', false)} title={t('Show the ribbon (Ctrl+F1)')} aria-label={t('Show the ribbon')}><ChevronDown size={11} /> {t('Show the ribbon')} <kbd>Ctrl+F1</kbd></button></div>}
  <div className={`ribbon${collapsed ? ' ribbon-collapsed' : ''}`} data-space={paint} role="toolbar" aria-label="Commands" ref={ribbonRef} hidden={hiddenRibbon} style={hiddenRibbon ? { display: 'none' } : undefined}>
    {tools?.activeComponent && <button type="button" className="button" title={t('Return to the assembly')} onClick={() => tools.setActiveComponent('')}>{t('Editing {name} · Finish component', { name: tools.activeComponent })}</button>}
    <div className="ribbon-space">
      <button type="button" className="ribbon-space-button" aria-haspopup="menu" aria-expanded={Boolean(spaceMenu)} title={t('Workspace: which toolbar tabs are shown. The model, history and views stay put.')}
        onClick={event => { const rect = event.currentTarget.getBoundingClientRect(); setMenu(null); setSpaceMenu(current => current ? null : { x: rect.left, y: rect.bottom + 2 }); }}>
        {(() => { const Icon = SPACE_ICONS[space] || PencilRuler; return <Icon size={30} strokeWidth={1.5} />; })()}
        <b>{t(WORKSPACES.find(item => item.id === space)?.label)}</b><small>{t('Workspace')} <ChevronDown size={11} /></small></button></div>
    <div className="ribbon-main">
    <div className="ribbon-tabs" role="tablist">
      {tabs.map(item => <button key={item.id} type="button" role="tab" aria-selected={active?.id === item.id} className={[active?.id === item.id && 'active', optionalTabs.includes(item.id) && 'process', item.id === firstProcess && 'first-process', optionalTabs.includes(item.id) && presentTabs.includes(item.id) && 'present'].filter(Boolean).join(' ')}
        title={item.plugin ? t('From the plugin {plugin}. Turn it off in Preferences > Plugins.', { plugin: item.plugin }) : optionalTabs.includes(item.id) ? t(presentTabs.includes(item.id) ? '{tab}: this model uses it. The + after the tabs shows or hides it.' : '{tab}: a way of making parts. The + after the tabs shows or hides it.', { tab: t(item.label) }) : undefined} aria-label={item.plugin ? `${item.label} (plugin ${item.plugin})` : undefined} data-plugin={item.plugin ? 'true' : undefined}
        onClick={() => { setTab(item.id); setCollapsed(false); }}>{t(item.label)}{item.plugin && <Plug size={10} strokeWidth={2} className="ribbon-tab-plug" aria-label="plugin" />}</button>)}
      <button type="button" className="ribbon-tabs-plus" aria-haspopup="menu" aria-expanded={Boolean(tabsMenu)} title={t('Toolbar tabs: show or hide tabs, collapse the ribbon to its tabs, reset the toolbar')} aria-label={t('Toolbar tabs')}
        onClick={event => { const rect = event.currentTarget.getBoundingClientRect(); setTabsMenu(current => current ? null : { x: rect.left, y: rect.bottom + 2 }); }}><PlusIcon size={13} /></button>
      <span className="ribbon-tabs-spacer" />
      {space !== 'optimise' && <button type="button" className="ribbon-all" ref={allButton} aria-haspopup="dialog" aria-expanded={drawer === 'open'} onClick={() => drawer === 'open' ? closeAll() : openAll()}
        title={t('All modules: the whole library, by folder')}><Boxes size={15} strokeWidth={1.6} /><span>{t('All modules')}</span><small className="ribbon-all-count" aria-label={t('{n} modules', { n: total })}>{total}</small><ChevronDown size={12} className="ribbon-all-caret" aria-hidden="true" /></button>}
      <button type="button" className="ribbon-search" onClick={() => window.dispatchEvent(new Event('mt-open-palette'))} title={t('Search commands (Ctrl+K)')} aria-label={t('Search commands')}><Search size={14} /><span>{t('Search commands')}</span><kbd>Ctrl K</kbd></button>
      <button type="button" className="ribbon-collapse" aria-expanded={!collapsed} onClick={() => setCollapsed(value => !value)} title={t(collapsed ? "Show the ribbon's buttons" : 'Tabs only: fold the buttons away (click a tab to show them)')} aria-label={t(collapsed ? 'Show the ribbon buttons' : 'Fold the ribbon to its tabs')}><ChevronDown size={14} style={{ transform: collapsed ? 'none' : 'rotate(180deg)' }} /></button></div>
    {!collapsed && active && <div className="ribbon-panels" ref={panelsRef} onPointerDown={event => { scrollKeep.current.pressed = event.target.closest?.('button') ? event.currentTarget.scrollLeft : null; }}
      onPointerUp={event => { const element = event.currentTarget, keep = scrollKeep.current; if (keep.pressed != null) element.scrollLeft = keep.pressed; setTimeout(() => { keep.pressed = null; }, 0); }}>{drawn.map(({ panel, items, icons }) => { const key = panelKey(active.id, panel.label);
      if (!icons) { const Icon = ICONS[FOLD_ICONS[panel.label]] || ICONS[items[0]?.main.icon] || Box; return <div className="ribbon-panel" key={panel.label} role="group" aria-label={panel.label}><div className="ribbon-commands">
        <button type="button" className={`ribbon-command ribbon-fold ${items.some(item => item.members.some(inUse)) ? 'used' : ''}`} aria-haspopup="menu" aria-expanded={menu?.key === key} aria-label={panel.label}
          title={`${t(panel.label)}: ${items.map(item => t(item.main.label)).join(', ')}`} onClick={event => openPanelMenu(panel, event.currentTarget.getBoundingClientRect())}><Icon size={22} strokeWidth={1.6} /><span>{t(panel.label)}</span><ChevronDown size={10} className="ribbon-fold-caret" /></button></div></div>; }
      const fit = visibleItems(items, { columns: icons, keep: inUse });
      return <div className="ribbon-panel" key={panel.label} role="group" aria-label={panel.label}>
      <div className="ribbon-commands">{fit.shown.map(item => { const command = item.main, Icon = ICONS[command.icon] || Box; const button = <button key={command.label} type="button" disabled={command.planned || !usable(command, sketchMode.active)} aria-current={pageOpen === command.action ? 'page' : undefined} aria-pressed={commandOn(command.action, settings) ?? undefined} className={`ribbon-command ${commandOn(command.action, settings) ? 'on ' : ''}${(sketchMode.active && command.action === `sketch:${sketchMode.tool}`) || (!sketchMode.active && !isPage(command) && used === command.label) || pageOpen === command.action ? 'used' : ''}${command.planned ? ' planned' : ''}${command.soon ? ' soon' : ''}${command.entry && missingInputs(command.entry, suggestions).length ? ' needs' : ''}`}
        title={commandTitle(command, suggestions)} aria-label={iconsOnly ? t(command.label) : undefined} data-label={command.label} onClick={() => run(command)}>
        <Icon size={22} strokeWidth={1.6} style={kindTint(command) ? { color: kindTint(command) } : undefined} /><span>{t((item.members.length > 1 && GROUP_CAPTIONS[item.group]) || command.caption || command.label)}</span>{command.key && <kbd>{command.key.toUpperCase()}</kbd>}</button>;
        return item.members.length > 1 ? <div className="ribbon-split" key={command.label}>{button}
          <button type="button" className="ribbon-split-caret" aria-haspopup="menu" aria-expanded={splitMenu?.group === item.group} aria-label={t('{group}: more kinds', { group: t(item.group) })} title={item.members.map(member => t(member.label)).join(', ')}
            onClick={event => { const rect = event.currentTarget.getBoundingClientRect(); setSplitMenu(current => current?.group === item.group ? null : { group: item.group, members: item.members, x: rect.left, y: rect.bottom + 2 }); }}><ChevronDown size={10} /></button></div> : button; })}</div>
      <button type="button" className="ribbon-panel-label ribbon-more" aria-haspopup="menu" aria-expanded={menu?.key === panelKey(active.id, panel.label)} title={fit.hidden ? t(fit.hidden === 1 ? '{n} more {group} command: open the list' : '{n} more {group} commands: open the list', { n: fit.hidden, group: t(panel.label).toLowerCase() }) : t('More {group} commands', { group: t(panel.label).toLowerCase() })}
          onClick={event => { const rect = event.currentTarget.getBoundingClientRect(); openPanelMenu(panel, rect); }}>{t(panel.label)}{panel.plugin && <small className="ribbon-panel-plugin"> · {t('from plugin {plugin}', { plugin: panel.plugin })}</small>}{fit.hidden > 0 && <small className="ribbon-more-count">+{fit.hidden}</small>}<ChevronDown size={10} /></button></div>; })}
      {endPanel && <div className="ribbon-end" role="group" aria-label={endPanel.label}>{usableCommands(endPanel.commands, sketchMode.active).map(command => { const Icon = ICONS[command.icon] || Box; return <button key={command.label} type="button"
        className={`ribbon-end-button ${command.action === 'sketch:finish' ? 'main' : ''}`} data-label={command.label} aria-label={t(command.label)} title={commandTitle(command, suggestions)} onClick={() => run(command)}><Icon size={15} strokeWidth={1.8} />{command.action !== 'sketch:undo' && <span>{t(command.caption || command.label)}</span>}</button>; })}</div>}</div>}
    </div>
    {tabsMenu && createPortal(<div className="ribbon-more-menu ribbon-tabs-menu" data-space={paint} role="menu" aria-label={t('Toolbar tabs')} style={{ left: Math.min(tabsMenu.x, window.innerWidth - 270), top: tabsMenu.y }}
      onPointerDown={event => event.stopPropagation()}>
      <div className="ribbon-more-list"><p className="ribbon-more-empty" style={{ margin: '4px 8px' }}>{t('Toolbar tabs')}</p>
        {spaceTabs.filter(item => !optionalTabs.includes(item.id) && !item.plugin).map(item => { const on = !hiddenTabs.includes(item.id); return <label className="ribbon-tab-toggle" key={item.id}><input type="checkbox" checked={on} disabled={on && tabs.length <= 1}
          onChange={() => changeHiddenTabs(on ? [...hiddenTabs, item.id] : hiddenTabs.filter(id => id !== item.id))} /> {t(item.label)}</label>; })}
        {ownPluginTabs.length > 0 && <p className="ribbon-more-empty" style={{ margin: '8px 8px 4px' }}>{t('From plugins')}</p>}
        {ownPluginTabs.map(item => { const on = !hiddenTabs.includes(item.id); return <label className="ribbon-tab-toggle" key={item.id}><input type="checkbox" checked={on} disabled={on && tabs.length <= 1}
          onChange={() => changeHiddenTabs(on ? [...hiddenTabs, item.id] : hiddenTabs.filter(id => id !== item.id))} /> {item.label} <small>({item.plugin})</small></label>; })}
        {optionalTabs.length > 0 && <p className="ribbon-more-empty" style={{ margin: '8px 8px 4px' }}>{t('Process tabs')}</p>}
        {spaceTabs.filter(item => optionalTabs.includes(item.id)).map(item => { const on = !hiddenTabs.includes(item.id); return <label className="ribbon-tab-toggle" key={item.id}><input type="checkbox" checked={on} disabled={on && tabs.length <= 1}
          onChange={() => changeHiddenTabs(on ? [...hiddenTabs, item.id] : hiddenTabs.filter(id => id !== item.id))} /> {t(item.label)}{presentTabs.includes(item.id) ? <small> {t('(in this model)')}</small> : null}</label>; })}
        {optionalTools.length > 0 && <p className="ribbon-more-empty" style={{ margin: '8px 8px 4px' }}>{t('Optional tools')}</p>}
        {optionalTools.map(item => { const on = settings[item.setting] === true; return <label className="ribbon-tab-toggle" key={item.setting}><input type="checkbox" checked={on}
          onChange={() => { updateSetting(item.setting, !on); if (!on) { setTab(item.tab); setCollapsed(false); } }} /> {t(item.label)} <small>({t('in {tab}', { tab: t(allTabs.find(tab => tab.id === item.tab)?.label || '') })})</small></label>; })}</div>
      <div className="ribbon-more-foot">
        <button type="button" onClick={() => { setTabsMenu(null); setCollapsed(value => !value); }}>{t(collapsed ? 'Show the ribbon' : 'Ribbon tabs only')}</button>
        <button type="button" onClick={() => { setTabsMenu(null); updateSetting('layout.ribbonHidden', true); }} title={t('Hide the whole ribbon; Ctrl+F1 brings it back')}>{t('Hide the ribbon')}</button>
        <button type="button" onClick={() => { setTabsMenu(null); changeHiddenTabs([]); changePins({}); }}>{t('Reset toolbar')}</button></div></div>, document.body)}
    {splitMenu && createPortal(<div className="ribbon-more-menu ribbon-split-menu" data-space={paint} role="menu" aria-label={t('{group} kinds', { group: t(splitMenu.group) })} style={{ left: Math.min(splitMenu.x, window.innerWidth - 270), top: splitMenu.y }}>
      <div className="ribbon-more-list">{splitMenu.members.map(member => { const Icon = ICONS[member.icon] || Box; return <div className="ribbon-more-row" key={member.label}>
        <button type="button" role={commandOn(member.action, settings) === null ? 'menuitem' : 'menuitemcheckbox'} aria-checked={commandOn(member.action, settings) ?? undefined} className={`ribbon-more-run${member.entry && missingInputs(member.entry, suggestions).length ? ' needs' : ''}${commandOn(member.action, settings) ? ' on' : ''}`} title={commandTitle(member, suggestions)} disabled={member.planned} onClick={() => run(member)}>
          <Icon size={16} strokeWidth={1.6} className="ribbon-more-icon" style={kindTint(member) ? { color: kindTint(member) } : undefined} /><span className="ribbon-more-text"><b>{t(member.label)}</b>{member.tip && <small>{t(member.tip)}</small>}</span>{member.key && <kbd>{member.key.toUpperCase()}</kbd>}</button></div>; })}</div></div>, document.body)}
    {spaceMenu && createPortal(<div className="ribbon-space-menu" data-space={paint} role="menu" aria-label={t('Workspace')} style={{ left: spaceMenu.x, top: spaceMenu.y, maxHeight: `calc(100vh - ${Math.round(spaceMenu.y)}px - 8px)`, overflowY: 'auto' }}>
      {WORKSPACES.map((item, n) => { const Icon = SPACE_ICONS[item.id] || PencilRuler; return <React.Fragment key={item.id}>{n > 0 && item.group !== WORKSPACES[n - 1].group && <div className="space-divider" role="separator" />}<button type="button" role="menuitemradio" data-space={item.id} aria-checked={space === item.id} className={space === item.id ? 'chosen' : ''}
        onClick={() => { setSpaceMenu(null); chooseSpace(item.id); }}><Icon size={18} strokeWidth={1.6} /><span><b>{t(item.label)}</b><small>{t(SPACE_NOTES[item.id])}</small></span>{space === item.id && <em className="space-current" title={t('The workspace you are in')} aria-hidden="true"><Check size={10} strokeWidth={3.5} /></em>}</button></React.Fragment>; })}</div>, document.body)}
    {drawer !== 'closed' && createPortal(<aside className="ribbon-drawer" data-state={drawer} data-space={paint} role="dialog" aria-label={t('All modules')} style={{ top: drawerTop, right: drawerRight, maxWidth: `calc(100vw - ${drawerRight}px)` }}>
      <div className="ribbon-drawer-head"><strong>{t('All modules')}</strong><small>{t('{n} in the library', { n: total })}</small>
        <button type="button" className="icon-button" title={t('Close (Esc)')} aria-label={t('Close all modules')} onClick={() => closeAll(true)}><X size={16} /></button></div>
      <label className="ribbon-drawer-filter"><Search size={13} aria-hidden="true" /><input ref={filterInput} type="search" placeholder={t('Filter modules')} aria-label={t('Filter modules')} value={filter} onChange={event => setFilter(event.target.value)} /></label>
      {!needle && <div className="ribbon-groups" role="tablist" aria-label={t('Library groups')}>{groups.map(item => <button key={item.name} type="button" role="tab" aria-selected={raw?.name === item.name}
        className={raw?.name === item.name ? 'active' : ''} onClick={() => setGroup(item.name)}>{item.name}</button>)}</div>}
      <div className="ribbon-drawer-grid">{shown.map(row => <button key={row.class} type="button" className="ribbon-button" title={`${row.name}: ${row.summary}`}
        onClick={() => { closeAll(); openInsert(row); }}>{(() => { const Icon = ICONS[iconFor(row.class)] || Box; return <Icon size={24} strokeWidth={1.5} />; })()}<span>{spaced(row.name)}</span></button>)}
        {!shown.length && <p className="ribbon-drawer-empty">{t('No module matches “{filter}”.', { filter })}</p>}</div></aside>, document.body)}
    {menu && (() => {
      const base = [...baseTabs, ...ownPluginTabs].find(item => item.id === menu.tab)?.panels.find(item => item.label === menu.label), shown = allTabs.find(item => item.id === menu.tab)?.panels.find(item => item.label === menu.label);
      const defaults = (base?.commands || []).map(command => command.class).filter(Boolean), fromLibrary = hasMenu(menu.key) ? menuItems(menu.key, tools.catalog) : [];
      const own = usableCommands((shown?.commands || base?.commands || []).flatMap(command => [command, ...(command.more || [])]), sketchMode.active).filter(command => !command.class || !fromLibrary.some(row => row.class === command.class));   // every command of the panel, then the library's others
      const items = fromLibrary;
      return createPortal(<div className="ribbon-more-menu" data-space={paint} role="menu" aria-label={t('More {group} commands', { group: t(menu.label) })} style={{ left: Math.min(menu.x, window.innerWidth - 270), top: menu.y }}>
        <div className="ribbon-more-list">{menuSections(own).flatMap(part => [part.name && <div className="ribbon-more-section" role="presentation" key={`section:${part.name}`}>{t(part.name)}</div>, ...part.commands.map(command => { const Icon = ICONS[command.icon] || Box; return <div className="ribbon-more-row" key={`own:${command.label}`}>
          <button type="button" role={commandOn(command.action, settings) === null ? 'menuitem' : 'menuitemcheckbox'} aria-checked={commandOn(command.action, settings) ?? undefined} className={`ribbon-more-run${commandOn(command.action, settings) ? ' on' : ''}`} disabled={command.planned} title={commandTitle(command, suggestions)} onClick={() => { setMenu(null); run(command); }}><Icon size={16} strokeWidth={1.6} className="ribbon-more-icon" /><span className="ribbon-more-text"><b>{t(command.label)}</b>{command.tip && <small>{t(command.tip)}</small>}</span>{command.key && <kbd>{command.key.toUpperCase()}</kbd>}</button></div>; })])}
          {own.length > 0 && items.length > 0 && <hr className="menu-rule" />}{items.length ? items.map(row => { const on = shown ? isPinned(shown, row.class) : false; return <div className="ribbon-more-row" key={row.class}>
          <button type="button" role="menuitem" className="ribbon-more-run" title={row.summary} onClick={() => { setMenu(null); openInsert(row); }}>{(() => { const Icon = ICONS[iconFor(row.class)] || Box; return <Icon size={16} strokeWidth={1.6} className="ribbon-more-icon" style={kindTint(row) ? { color: kindTint(row) } : undefined} />; })()}<span className="ribbon-more-text"><b>{spaced(row.name)}</b>{row.summary && <small>{row.summary}</small>}</span></button>
          <button type="button" className={`ribbon-more-pin ${on ? 'on' : ''}`} aria-pressed={on} aria-label={t(on ? 'Unpin {name} from the ribbon' : 'Pin {name} to the ribbon', { name: row.name })} title={t(on ? 'Unpin from the ribbon' : 'Pin to the ribbon')}
            onClick={() => changePins(togglePin(pins, menu.key, row.class, defaults, on))}>{on ? <><Pin size={13} className="pin-idle" /><PinOff size={13} className="pin-act" /></> : <Pin size={13} className="pin-act" />}</button></div>; }) : !own.length && <p className="ribbon-more-empty">{t('No modules for this panel in the library.')}</p>}</div>
        <div className="ribbon-more-foot">{pins[menu.key] && <button type="button" onClick={() => changePins(resetPanel(pins, menu.key))}>{t('Reset this panel')}</button>}
          <button type="button" onClick={() => { setMenu(null); openAll(); }}>{t('All modules…')}</button></div></div>, document.body);
    })()}
    {inserting && createPortal(<div style={{ display: inFront ? 'contents' : 'none' }}><ModuleForm key={`${inserting.class}:${insertRun.current}`} mode="insert" kinds={kindsFor(inserting)} onKind={changeKind} module={{ name: '', class: inserting.class, bindings: insertBindings(inserting, suggestions, tools.document, selectedAtInsert.current, carried.current), guessed: guessedOnOpen() }} describe={tools.describe} moduleOfObject={tools.moduleOfObject} suggestWords={tools.pickWords}
      suggestions={suggestions} onCancel={() => { const back = pendingLead.current?.opens === inserting.class; setInserting(null); if (back) backFromLead(); }} currentSource={tools.currentSource} sourcePath={tools.path} onRevert={tools.revert}
      onCommand={(command, params, options) => tools.run(command, params, options)}
      onPreview={(bindings, name, options, preview) => tools.preview('module.insert', { class: inserting.class, name, bindings, ...options, framePicks: tools.path || '', ...(insertAfter.current ? { after: insertAfter.current } : {}) }, preview)}
      onSubmit={async (bindings, name, options, preview, again) => {
        // a joint with one motion gets its own document parameter as it is inserted, so Drive moves it at once (Audit AS-006): the server adds it in the same edit
        // a pick on a parent that joints move is written on that parent, toFrame "parent", so the part follows it (Audit AS-020): framePicks
        const result = await tools.run('module.insert', { class: inserting.class, name, bindings, ...options, driveParameter: true, framePicks: tools.path || '', ...(insertAfter.current ? { after: insertAfter.current } : {}) }, preview);
        if (options.activate && result?.name) tools.setActiveComponent(result.name);
        tellNearClash({ path: tools.path, source: result?.source ?? tools.currentSource?.(), module: result?.name || name, cls: inserting.class });
        followMarker(tools.path || '', insertAfter.current, result?.name || name);
        lastInserted.current = rememberInsert(inserting, runGroup.current);
        // the feature just made is the selected one (as a finished sketch is), so the command that follows takes it and not an older feature still selected:
        // a Flat pattern after a Hem took the Edge flange the Hem was made on, and left the hem out of the flat part
        if (result?.name || name) window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: result?.name || name, part: Boolean(options?.placement) } }));   // part: the 3D view selects it too (HA-10)
        if (!again && pendingLead.current?.opens === inserting.class) { setInserting(null); backFromLead({ class: inserting.class, name: result?.name || name, bindings }); return; }   // tool guide batch D
        if (again) { insertRun.current += 1; openInsert(inserting, {}); } else setInserting(null);      // Apply keeps the command open for the next one, starting from what was just made
      }} /></div>, document.body)}
    {pluginRun && createPortal(<PluginCommandDialog command={pluginRun} plugin={(ownPluginTabs.find(item => item.panels.some(panel => panel.commands.includes(pluginRun))) || {}).plugin || 'plugin'}
      onRun={(command, params) => tools.run(command, params)} onClose={() => { setPluginRun(null); setUsed(''); }} />, document.body)}
    {saving && createPortal(<AskDialog title={t('Save view')} message={t('Name the current camera. It appears under Named Views in the Browser and in the Views menu.')} value="" confirmLabel={t('Save')}
      onCancel={() => setSaving(false)} onSubmit={name => { setSaving(false); window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'view:save', name } })); }} />, document.body)}
  </div></>;
}
