// Work on the parts of an assembly (gap audit 2026-12-13): the rows of the right-click menus and the words of the panel (PartWorkPanel.jsx).
// Pure, so ui/test-part-work.mjs runs it without a browser. The server does the work: mtstudio/studio/assembly_commands.py.

/** Opens the panel: mode is place | copy | replace | new | links | onto | missing. */
export const startPartWork = detail => window.dispatchEvent(new CustomEvent(detail.mode === 'edit-here' ? 'mt-in-place' : 'mt-part-work', { detail }));

/** What a click in the 3D view gives a command: the point, the way out of the face, and the body under it. */
export function clickOf(detail) {
  if (!detail?.point) return null;
  return { at: [...detail.point].map(Number), ...(detail.direction ? { way: [...detail.direction].map(Number) } : {}), ...(detail.objectId ? { mesh: detail.objectId } : {}), entity: detail.kind === 'edge' ? 'edge' : 'face' };
}

/** The line that says what the next click does. */
export function placeWords(queue, at) {
  const next = queue[at % Math.max(queue.length, 1)];
  if (!next) return 'Tick the parts to put in.';
  if (queue.length > 1) return `Click where ${next.label} goes (${at + 1} of ${queue.length}).`;
  return `Click where ${next.label} goes. Each click puts one in.`;
}

/** Placing several parts goes through them once; one part is put in until Esc. */
export const placeDone = (queue, at) => queue.length > 1 && at >= queue.length;

/** The parts that match a search: every word of it in the name or the project. */
export function partsMatching(parts = [], query = '') {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return parts.filter(part => words.every(word => `${part.label} ${part.project} ${part.class}`.toLowerCase().includes(word)));
}

/** "constrain_1: insert, onto plate" for a mate in the copy list. */
export function mateWords(mate) {
  const kind = String(mate.kind || String(mate.class || '').split('.').pop()).replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase();
  return `${kind}${mate.parent ? ` onto ${mate.parent}` : ''}`;
}

/** One found mate: "Pin into plate: round part in hole". */
export const foundWords = mate => `${mate.part} ${mate.type === 'on' ? 'on' : 'into'} ${mate.parent}`;

/** The parts that can still move with the found mates, in words, the ones that are held left out. */
export const stillFree = (parts = [], freedom = null) => parts.filter(part => part.left !== 0 && part.left !== null).map(part => ({ name: part.name, words: freedom?.[part.name] || part.freedom }));

/** What Find mates could not do, one line each. */
export function foundGaps(found) {
  const rows = [], count = found?.other_bodies || 0;
  if (count) rows.push(`${count} ${count === 1 ? 'body is' : 'bodies are'} not one part's own, so ${count === 1 ? 'it was' : 'they were'} not looked at.`);
  for (const row of found?.left_out || []) rows.push(`${row.part} and ${row.parent} (${row.says}) left out: ${row.why}`);
  return rows;
}

export const linkWords = row => (row.state === 'frozen' ? `${row.value}, was ${row.text}` : row.text);

/** The rows of a part in the Components list and in the 3D view. kind: 'part' | 'assembly' (a sub-assembly) | 'body' (drawn here, named by a component). */
export function partWorkItems(name, { kind = 'part', names = [name], layout = false, configurations = [], current = '' } = {}) {
  const work = (id, label, mode, title, icon) => ({ id, label, icon, title, run: { type: 'part-work', detail: { mode, name } } });
  const several = names.length > 1 && names.includes(name);
  return [
    ...(configurations.length ? [{ id: 'configuration', label: 'Configuration', icon: 'Settings2', children: ['', ...configurations].map(row => ({ id: `configuration:${row}`, label: row || 'As drawn', checked: row === current,
      icon: row === current ? 'Check' : undefined, run: { type: 'command', command: 'component.replace', params: { name, configuration: row } } })) }] : []),
    ...(kind === 'body' ? [] : [work('edit-here', 'Edit here', 'edit-here', 'Its own tools and sketches, with the other parts shown faded around it', 'PencilLine')]),
    work('replace', 'Replace…', 'replace', 'Another part in its place. Its mates stay; the ones that lose their face ask for a new one.', 'Repeat'),
    work('copy-mates', 'Copy with mates…', 'copy', 'Another of this part: click the new face for each mate', 'Copy'),
    { id: 'every-hole', label: 'Copy to every equal hole', icon: 'Grid3x3', title: 'One mated copy in each free hole of the same size on the same face', run: { type: 'command', command: 'component.every_hole', params: { name } } },
    { id: 'levels', label: 'Sub-assembly', icon: 'Combine', children: [{ id: 'make-sub', label: several ? `Make sub-assembly of ${names.length} parts…` : 'Make sub-assembly…', icon: 'Combine', title: 'These parts and the mates between them go into an assembly file of their own', run: { type: 'part-work', detail: { mode: 'sub', name, names: several ? names : [name] } } },
      ...(kind === 'assembly' ? [{ id: 'inside', label: 'Move a part inside…', icon: 'Move3d', title: 'Turn or slide one of its parts here only. Other places it is used stay.', run: { type: 'part-work', detail: { mode: 'inside', name } } },
        { id: 'reach', label: 'Mate a part inside…', icon: 'Link2', title: 'One of its parts turns or slides until a face of it meets another part of this assembly', run: { type: 'part-work', detail: { mode: 'reach', name } } },
        { id: 'dissolve', label: 'Dissolve sub-assembly', icon: 'Ungroup', title: 'Its parts and mates come into this assembly. Its file stays.', run: { type: 'command', command: 'component.dissolve', params: { name } } }] : [])] },
    ...(kind === 'body' ? [] : [work('size-input', 'Make a size an input…', 'size-input', 'This assembly, or the size of another part, sets it from then on', 'Ruler')]),
    ...(kind === 'body' ? [{ id: 'save-out', label: 'Save as part file…', icon: 'FilePlus2', title: 'This body gets a part file of its own', run: { type: 'part-work', detail: { mode: 'saveout', name } } }] : []),
    ...(layout ? [] : [work('onto', 'Put on the layout…', 'onto', 'On a point, line or plane of a sketch of this assembly or of a skeleton part. It follows the layout.', 'Crosshair')]),
    { id: 'layout', label: 'Layout', checked: layout, icon: layout ? 'Check' : 'PencilRuler', title: 'A part of points and lines the others are placed on: shown, not counted', run: { type: 'command', command: 'component.layout', params: { name, layout: !layout } } },
    { rule: true },
  ];
}

/** The same rows without sub-menus, for the sub-menu of the part in the 3D view's right-click menu. */
export const flatPartItems = (name, state) => partWorkItems(name, state).filter(row => !row.rule && row.id !== 'configuration').flatMap(row => row.children || [row]);

/** The part a body of an assembly is, among the steps that made it: the one that is a file of its own. */
export const partAmong = (names = [], modules = []) => names.find(name => { const cls = modules.find(row => row.name === name)?.class || ''; return cls && !/^(Geometry|Collections)\./.test(cls); }) || '';

/** A part dropped on the row of another: into it when that is a sub-assembly and the drop is on its middle, else before or after it. */
export function dropPlace(box, y, subAssembly) {
  const part = (y - box.top) / (box.height || 1);
  if (subAssembly && part > 0.3 && part < 0.7) return 'into';
  return part < 0.5 ? 'before' : 'after';
}

/** The configuration in a class name: `Asm.Cfg.Variant_4c6f6e67` is "Long". */
export function configurationOf(cls = '') {
  const code = /\.Variant_((?:[0-9a-f]{2})+)$/.exec(cls)?.[1];
  return code ? new TextDecoder().decode(Uint8Array.from(code.match(/../g), pair => parseInt(pair, 16))) : '';
}

/** The warning that says a part of the assembly is left out because its file is not there (mtstudio/studio/missing_parts.py); '' without one. */
export const missingNote = warnings => (warnings || []).map(row => String(row?.message || row)).find(text => /\b(is|are) left out[:,]/.test(text)) || '';
