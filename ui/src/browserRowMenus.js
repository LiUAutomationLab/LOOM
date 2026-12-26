// Right-click menus for the Browser rows that are not modules or bodies: section headings, parameters, named views and the origin.
// Pure: each item is { id, label, icon?, do: <action name>, arg?, disabled? } (or { rule: true }); BrowserTree runs the action by name.

const SECTIONS = ['favourites', 'doc', 'binder', 'parameters', 'views', 'origin', 'reference', 'bodies', 'features', 'notes'];

export function sectionMenu(key, { open = {}, hasModel = false, bodies = [], parts = [], lightweight = [], mates = [] } = {}) {
  const isOpen = Boolean(open[key]);
  const items = [{ id: 'toggle', label: isOpen ? 'Collapse' : 'Expand', icon: isOpen ? 'Minus' : 'Expand', do: 'toggleSection', arg: key },
    { id: 'expand-all', label: 'Expand all', icon: 'Expand', do: 'expandAll', disabled: SECTIONS.every(name => open[name]) },
    { id: 'collapse-all', label: 'Collapse all', icon: 'Minus', do: 'collapseAll', disabled: !SECTIONS.some(name => open[name]) }];
  const extra = {
    doc: hasModel ? [{ id: 'props', label: 'Design Properties…', icon: 'Info', do: 'designProperties' }] : [],
    parameters: hasModel ? [{ id: 'manage', label: 'Manage parameters…', icon: 'ListTree', do: 'manageParameters' },
      { id: 'configurations', label: 'Configurations…', icon: 'Layers', do: 'manageParameters', arg: 'configurations' }] : [],
    components: hasModel && parts.length ? [{ id: 'open-parts', label: 'Choose open parts…', icon: 'ListTree', do: 'openParts' },
      { id: 'light-all', label: 'All parts graphics only', icon: 'Layers', do: 'partsLight', arg: true, disabled: parts.every(name => lightweight.includes(name)) },
      { id: 'resolve-all', label: 'Resolve all parts (build again)', icon: 'History', do: 'partsLight', arg: false, disabled: !parts.some(name => lightweight.includes(name)) }] : [],
    // a mate as one line of MT (hinge door.pin in frame.barrel;): the ones whose faces have a name, when every part stays where it is
    mates: hasModel && mates.length ? [{ id: 'mate-lines', label: 'Write the mates as lines', icon: 'ListTree', do: 'mateLines', disabled: mates.every(module => module.mate_line || module.weld_line) }] : [],
    features: hasModel ? [{ id: 'replay', label: 'Show how it was built', icon: 'History', do: 'historyPlay' }] : [],
    views: [{ id: 'save-view', label: 'Save current view…', icon: 'ScanEye', do: 'saveView' }],
    origin: [{ id: 'origin-show', label: 'Show origin and axes', icon: 'Eye', do: 'originAll', arg: true },
      { id: 'origin-hide', label: 'Hide origin, axes and planes', icon: 'EyeOff', do: 'originAll', arg: false }],
    bodies: bodies.length ? [{ id: 'show-all', label: 'Show all bodies', icon: 'Eye', do: 'bodiesAll', arg: true, disabled: bodies.every(body => body.visible) },
      { id: 'hide-all', label: 'Hide all bodies', icon: 'EyeOff', do: 'bodiesAll', arg: false, disabled: !bodies.some(body => body.visible) }] : [],
  }[key] || [];
  return extra.length ? [...items, { rule: true }, ...extra] : items;
}

export function parameterMenu(parameter) {
  return [{ id: 'edit', label: 'Edit value…', icon: 'PencilLine', do: 'manageParameters' },
    { id: 'copy-name', label: 'Copy name', icon: 'Layers2', do: 'copyText', arg: parameter.name },
    { id: 'copy-value', label: 'Copy value', icon: 'Layers2', do: 'copyText', arg: String(parameter.default ?? '') }];
}

export function viewMenu(view, { saved = false } = {}) {
  const items = [{ id: 'go', label: 'Go to view', icon: 'ScanEye', do: saved ? 'savedView' : 'presetView', arg: saved ? view : view.id }];
  if (!saved) return items;
  return [...items, { rule: true }, { id: 'rename', label: 'Rename…', icon: 'PencilLine', do: 'renameView', arg: view },
    { id: 'delete', label: 'Delete', icon: 'Trash2', do: 'deleteView', arg: view, danger: true }];
}

// A folder head of the Features list (browserFolders.js): collapse or expand it, rename it, or dissolve it (its features stay).
export function folderMenu(folder, { open = true } = {}) {
  return [{ id: 'toggle', label: open ? 'Collapse' : 'Expand', icon: open ? 'Minus' : 'Expand', do: 'folderToggle', arg: folder.name },
    { id: 'rename', label: 'Rename folder…', icon: 'PencilLine', do: 'folderRename', arg: folder.name },
    { rule: true }, { id: 'delete', label: 'Delete folder, keep what is in it', icon: 'Trash2', do: 'folderDelete', arg: folder.name, danger: true }];
}

// The folder and dependents items of a feature's menu (SceneMenu items run by BrowserTree's row runner). `names` are the features the folder
// would take: the selection when the feature is part of it, else the feature alone.
export function featureLinkItems(module, { names = [], inFolder = null, feeds = 0, reads = 0 } = {}) {
  const group = names.length ? names : [module.name];
  return [{ id: 'folder-new', label: group.length > 1 ? `Group ${group.length} rows into a folder…` : 'Group into a new folder…', icon: 'Folder', run: { type: 'module', action: 'folderNew', name: module.name, names: group } },
    ...(inFolder ? [{ id: 'folder-out', label: `Take out of ${inFolder}`, icon: 'Folder', run: { type: 'module', action: 'folderOut', name: module.name, names: group } }] : []),
    { rule: true },
    { id: 'show-feeds', label: feeds ? `Show what depends on this (${feeds})` : 'Show what depends on this', icon: 'Link2', disabled: !feeds, run: { type: 'module', action: 'relate', name: module.name, relation: 'feeds' } },
    { id: 'show-reads', label: reads ? `Show what this reads (${reads})` : 'Show what this reads', icon: 'Link2', disabled: !reads, run: { type: 'module', action: 'relate', name: module.name, relation: 'reads' } },
    { rule: true }];
}

export function originMenu(row) {
  const items = [{ id: 'toggle', label: row.on ? `Hide ${row.title}` : `Show ${row.title}`, icon: row.on ? 'EyeOff' : 'Eye', do: 'toggleOrigin', arg: row }];
  if (row.kind !== 'plane') return items;
  return [{ id: 'sketch', label: `Sketch on ${row.title}`, icon: 'PencilRuler', do: 'sketchOn', arg: row.label },
    { id: 'look', label: 'Normal To', icon: 'ScanEye', do: 'lookAtPlane', arg: row.label },
    { id: 'select', label: 'Select', icon: 'Crosshair', do: 'selectPlane', arg: row.label }, { rule: true }, ...items];
}
