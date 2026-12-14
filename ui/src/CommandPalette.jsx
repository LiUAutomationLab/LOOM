import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Box, Clock, Command, Compass, CornerDownLeft, Eye, FileText, Move3d, PencilRuler, Search, Settings } from 'lucide-react';
import TablerIcon from './TablerIcon.jsx';
import { libraryIconFor } from './libraryIcons.js';
import { PALETTE_TIP, filterCommands, highlightPieces, readRecents, rememberRecent, sectionRows, suggestCommands, visibleId } from './commandSearch.js';

// A small picture per kind of command, so the list can be read at a glance.
const GROUP_ICONS = { Navigate: Compass, File: FileText, View: Eye, Model: Box, '3D view': Move3d, Sketch: PencilRuler, Settings, Recent: Clock };
// A library folder is a long path (Standard Library / Geometry / 07Operations, User Library / <project> / fasteners): the list shows only its last part
const groupLabel = group => String(group || '').includes(' / ') ? String(group).split(' / ').pop().replace(/^\d+/, '') : group;
const Pieces = ({ text, query }) => highlightPieces(text, query).map((piece, i) => piece.hit ? <mark key={i}>{piece.text}</mark> : <React.Fragment key={i}>{piece.text}</React.Fragment>);

// Ctrl+K palette. Commands are { id, label, group, keywords, run }. With nothing typed the list is in sections (recent first, then one for each group); with a query it
// is ranked, the matched words marked; the chips under the box narrow it to one group.
export default function CommandPalette({ commands, extra, onClose, initialQuery = '' }) {
  const [query, setQuery] = useState(initialQuery), [index, setIndex] = useState(0), [scope, setScope] = useState('');
  const input = useRef(null), list = useRef(null);
  const [recents, setRecents] = useState(() => readRecents(window.localStorage));
  const [ran, setRan] = useState('');   // what Ctrl+Enter last ran with the palette kept open
  // the chips are the main families, in the order the commands come: "Insert · Solids" and "Insert · Surfaces" are one chip, "Insert"; folders of the library are not chips
  const groups = useMemo(() => { const names = []; for (const command of commands) { const group = command.group; if (!group || group.includes(' / ')) continue; const family = group.split(' · ')[0]; if (!names.includes(family)) names.push(family); } return names.slice(0, 12); }, [commands]);
  const inScope = command => command.group === scope || String(command.group || '').startsWith(`${scope} · `);
  // narrow to the chosen chip BEFORE the result limit, or a chip's commands past the top 50/400 overall would never show
  const found = useMemo(() => [...filterCommands(scope ? commands.filter(inScope) : commands, query, query.trim() ? 50 : 400, recents), ...(extra ? extra(query) : [])], [commands, query, extra, recents, scope]);
  const shown = useMemo(() => (scope ? found.filter(inScope) : found), [found, scope]);
  const guesses = useMemo(() => (found.length || !query.trim() ? [] : suggestCommands(commands, query)), [found, commands, query]);
  const results = shown.length ? shown : (scope ? [] : guesses);
  const sectioned = !query.trim() && results === shown && results.length > 0;
  const layout = useMemo(() => (sectioned ? sectionRows(results) : { rows: results.map(command => ({ command })), order: results }), [sectioned, results]);
  const order = layout.order;
  useEffect(() => { input.current?.focus(); }, []);
  useEffect(() => { setIndex(0); }, [query, scope]);
  useEffect(() => { list.current?.querySelector('li.active')?.scrollIntoView({ block: 'nearest' }); }, [index, layout]);
  const run = command => { if (!command) return; setRecents(rememberRecent(window.localStorage, command.id)); onClose(); command.run(); };
  // Ctrl+Enter (or Ctrl/Shift-click) runs the command and keeps the palette open, for running several in a row
  const runKeep = command => { if (!command) return; setRecents(rememberRecent(window.localStorage, command.id)); setRan(command.label); command.run(); window.setTimeout(() => input.current?.focus(), 0); };
  // Right arrow at the end of the text fills the box with the highlighted command's name (Tab already moves between the groups)
  const fill = event => { const command = order[index], box = event.currentTarget; if (!command || !query.trim() || box.selectionStart !== query.length || box.selectionEnd !== query.length || command.label === query) return false; setQuery(command.label); return true; };
  const keydown = event => {
    if (event.key === 'ArrowDown') { event.preventDefault(); setIndex(i => Math.min(order.length - 1, i + 1)); }
    else if (event.key === 'ArrowUp') { event.preventDefault(); setIndex(i => Math.max(0, i - 1)); }
    else if (event.key === 'PageDown') { event.preventDefault(); setIndex(i => Math.min(order.length - 1, i + 8)); }
    else if (event.key === 'PageUp') { event.preventDefault(); setIndex(i => Math.max(0, i - 8)); }
    else if (event.key === 'Tab' && groups.length) { event.preventDefault(); const at = groups.indexOf(scope), next = event.shiftKey ? at - 1 : at + 1; setScope(next === -1 ? '' : next < -1 ? groups[groups.length - 1] : next >= groups.length ? '' : groups[next]); }   // All sits between the last chip and the first, both ways
    else if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); runKeep(order[index]); }
    else if (event.key === 'Enter') { event.preventDefault(); run(order[index]); }
    else if (event.key === 'ArrowRight' && !event.shiftKey && fill(event)) { event.preventDefault(); }
    else if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); onClose(); }
  };
  const option = command => {
    const i = order.indexOf(command), Icon = GROUP_ICONS[command.recent ? 'Recent' : command.group] || GROUP_ICONS[command.group] || Command;
    return <li key={command.id} role="option" aria-selected={i === index} className={i === index ? 'active' : ''} onMouseEnter={() => setIndex(i)} onClick={event => (event.ctrlKey || event.metaKey || event.shiftKey ? runKeep(command) : run(command))}>
      {command.id?.startsWith('open:') ? <TablerIcon name={libraryIconFor({ source_path: command.id.slice(5) })} size={15} className="palette-icon" /> : <Icon size={15} className="palette-icon" aria-hidden="true" />}
      <span><Pieces text={command.label} query={query} />{command.detail && <em className="palette-detail">{command.detail}</em>}</span>
      {command.recent && !sectioned && <small className="palette-recent">recent</small>}
      {visibleId(command) && <code className="palette-id"><Pieces text={visibleId(command)} query={query} /></code>}
      {command.group && !sectioned && <small className="palette-group" title={command.group}>{groupLabel(command.group)}</small>}
      {i === index && <CornerDownLeft size={13} className="palette-enter" aria-hidden="true" />}
    </li>;
  };
  return <div className="modal-backdrop palette-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="palette" role="dialog" aria-modal="true" aria-label="Command palette">
      <div className="palette-input"><Search size={16} />
        <input ref={input} aria-label="Search commands" placeholder="Search commands and models" value={query} onChange={event => setQuery(event.target.value)} onKeyDown={keydown} />
        {query && <button type="button" className="palette-clear" aria-label="Clear the search" onClick={() => { setQuery(''); input.current?.focus(); }}>clear</button>}
        <kbd className="palette-esc">Esc</kbd></div>
      {groups.length > 0 && <div className="palette-scopes" role="group" aria-label="Show only">
        <button type="button" className={scope ? '' : 'active'} aria-pressed={!scope} onClick={() => { setScope(''); input.current?.focus(); }}>All</button>
        {groups.map(name => <button type="button" key={name} className={scope === name ? 'active' : ''} aria-pressed={scope === name} onClick={() => { setScope(scope === name ? '' : name); input.current?.focus(); }}>{name}</button>)}
      </div>}
      <ul role="listbox" aria-label="Commands" ref={list}>{layout.rows.length ? layout.rows.map((row, i) => row.head
        ? <li key={`head:${row.head}:${i}`} role="presentation" className="palette-head" title={row.head}>{groupLabel(row.head)}</li>
        : option(row.command)) : <li className="palette-empty">{scope ? `No matching command in ${scope}` : 'No matching command'}</li>}</ul>
      {!found.length && guesses.length > 0 && !scope && <p className="palette-tip" role="status">No exact match. Did you mean one of these?</p>}
      <div className="palette-foot" aria-hidden="true">
        <span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>↵</kbd> run</span><span><kbd>Ctrl</kbd><kbd>↵</kbd> keep open</span><span><kbd>→</kbd> fill</span><span><kbd>Tab</kbd> next group</span><span><kbd>Esc</kbd> close</span>
        <b>{order.length} {order.length === 1 ? 'command' : 'commands'}{scope ? ` in ${scope}` : ''}</b>
      </div>
      {ran && <p className="palette-tip" role="status">Ran {ran}. The palette stays open: Esc closes it.</p>}
      {!query.trim() && !ran && <p className="palette-tip">{PALETTE_TIP}</p>}
    </div>
  </div>;
}
