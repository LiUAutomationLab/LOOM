import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Box, ChevronDown, Clock, Command, Compass, CornerDownLeft, Eye, FileText, Move3d, PencilRuler, Search, Settings } from 'lucide-react';
import TablerIcon from './TablerIcon.jsx';
import { libraryIconFor } from './libraryIcons.js';
import { PALETTE_TIP, chipRows, filterCommands, highlightPieces, inScope as scopeHas, isModel, kindRows, readRecents, rememberRecent, scopeLabel, sectionRows, suggestCommands, visibleId } from './commandSearch.js';
import { t } from './i18n/index.js';
import { reveal } from './reveal.js';

// A small picture per kind of command, so the list can be read at a glance.
const GROUP_ICONS = { Navigate: Compass, File: FileText, View: Eye, Model: Box, '3D view': Move3d, Sketch: PencilRuler, Settings, Recent: Clock };
// A library folder is a long path (Standard Library / Geometry / 07Operations, User Library / <project> / fasteners): the list shows only its last part
const groupLabel = group => String(group || '').includes(' / ') ? String(group).split(' / ').pop().replace(/^\d+/, '') : group;
const Pieces = ({ text, query }) => highlightPieces(text, query).map((piece, i) => piece.hit ? <mark key={i}>{piece.text}</mark> : <React.Fragment key={i}>{piece.text}</React.Fragment>);

// Ctrl+K palette. Commands are { id, label, group, keywords, run }. With nothing typed the list is in sections (recent first, then one for each group); with a query it
// is ranked, the matched words marked; the chips under the box narrow it to one group.
// One row of chips (All, Commands, Models, Help, Learn, More), a search's hits as commands then models, one line a row: the name, a grey hint and its
// shortcut; the command id only on the highlighted row (2026-12-11). keysFor gives a command's keys as the person set them.
export default function CommandPalette({ commands, extra, onClose, initialQuery = '', keysFor = command => command.defaults || [] }) {
  const [query, setQuery] = useState(initialQuery), [index, setIndex] = useState(0), [scope, setScope] = useState('');
  const input = useRef(null), list = useRef(null);
  const [recents, setRecents] = useState(() => readRecents(window.localStorage));
  const [ran, setRan] = useState('');   // what Ctrl+Enter last ran with the palette kept open
  const [moreOpen, setMoreOpen] = useState(false);
  // the chips are the main families, in the order the commands come: "Insert · Solids" and "Insert · Surfaces" are one chip, "Insert"; folders of the library are not chips
  const groups = useMemo(() => { const names = []; for (const command of commands) { const group = command.group; if (!group || group.includes(' / ')) continue; const family = group.split(' · ')[0]; if (!names.includes(family)) names.push(family); } return names; }, [commands]);
  const chips = useMemo(() => chipRows(groups), [groups]), cycle = useMemo(() => ['', ...chips.front, ...chips.more], [chips]);
  const inScope = command => scopeHas(command, scope);
  // narrow to the chosen chip BEFORE the result limit, or a chip's commands past the top 50/400 overall would never show
  const found = useMemo(() => [...filterCommands(scope ? commands.filter(inScope) : commands, query, query.trim() ? 50 : 400, recents), ...(extra ? extra(query) : [])], [commands, query, extra, recents, scope]);
  const shown = useMemo(() => (scope ? found.filter(inScope) : found), [found, scope]);
  const guesses = useMemo(() => (found.length || !query.trim() ? [] : suggestCommands(commands, query)), [found, commands, query]);
  const results = shown.length ? shown : (scope ? [] : guesses);
  const sectioned = !query.trim() && results === shown && results.length > 0;
  const layout = useMemo(() => (sectioned ? sectionRows(results) : kindRows(results, query)), [sectioned, results, query]);
  const order = layout.order;
  useEffect(() => { input.current?.focus(); }, []);
  useEffect(() => { setIndex(0); }, [query, scope]);
  useEffect(() => { reveal(list.current?.querySelector('li.active'), { block: 'nearest' }); }, [index, layout]);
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
    else if (event.key === 'Tab' && cycle.length > 1) { event.preventDefault(); const at = cycle.indexOf(scope); setScope(cycle[(at + (event.shiftKey ? -1 : 1) + cycle.length) % cycle.length]); setMoreOpen(false); }   // All, the chips, then More's groups, round both ways
    else if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); runKeep(order[index]); }
    else if (event.key === 'Enter') { event.preventDefault(); run(order[index]); }
    else if (event.key === 'ArrowRight' && !event.shiftKey && fill(event)) { event.preventDefault(); }
    else if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); onClose(); }
  };
  const option = command => {
    const i = order.indexOf(command), Icon = GROUP_ICONS[command.recent ? 'Recent' : command.group] || GROUP_ICONS[command.group] || Command, keys = isModel(command) ? [] : keysFor(command);
    return <li key={command.id} role="option" aria-selected={i === index} className={i === index ? 'active' : ''} onMouseEnter={() => setIndex(i)} onClick={event => (event.ctrlKey || event.metaKey || event.shiftKey ? runKeep(command) : run(command))}>
      {command.id?.startsWith('open:') ? <TablerIcon name={libraryIconFor({ source_path: command.id.slice(5) })} size={15} className="palette-icon" /> : <Icon size={15} className="palette-icon" aria-hidden="true" />}
      <span><Pieces text={command.label} query={query} />{command.detail && <em className="palette-detail">{command.detail}</em>}</span>
      {command.recent && !sectioned && <small className="palette-recent">recent</small>}
      {keys.length > 0 && <kbd className="palette-keys">{keys[0]}</kbd>}
      {isModel(command) && command.group && !sectioned && <small className="palette-group" title={command.group}>{groupLabel(command.group)}</small>}
      {i === index && <CornerDownLeft size={13} className="palette-enter" aria-hidden="true" />}
    </li>;
  };
  return <div className="modal-backdrop palette-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="palette" role="dialog" aria-modal="true" aria-label={t('Command palette')}>
      <div className="palette-input"><Search size={16} />
        <input ref={input} aria-label={t('Search commands')} placeholder={t('Search commands and models')} value={query} onChange={event => setQuery(event.target.value)} onKeyDown={keydown} />
        {query && <button type="button" className="palette-clear" aria-label={t('Clear the search')} onClick={() => { setQuery(''); input.current?.focus(); }}>clear</button>}
        <kbd className="palette-esc">{t('Esc')}</kbd></div>
      {groups.length > 0 && <div className="palette-scopes" role="group" aria-label={t('Show only')}>
        <button type="button" className={scope ? '' : 'active'} aria-pressed={!scope} onClick={() => { setScope(''); setMoreOpen(false); input.current?.focus(); }}>{t('All')}</button>
        {chips.front.map(name => <button type="button" key={name} className={scope === name ? 'active' : ''} aria-pressed={scope === name} onClick={() => { setScope(scope === name ? '' : name); setMoreOpen(false); input.current?.focus(); }}>{scopeLabel(name)}</button>)}
        {chips.more.length > 0 && <span className="palette-more">
          <button type="button" className={chips.more.includes(scope) ? 'active' : ''} aria-haspopup="menu" aria-expanded={moreOpen} onClick={() => setMoreOpen(open => !open)}>{chips.more.includes(scope) ? scope : t('More')}<ChevronDown size={12} aria-hidden="true" /></button>
          {moreOpen && <div className="palette-more-menu" role="menu">{chips.more.map(name => <button type="button" role="menuitemradio" aria-checked={scope === name} key={name} className={scope === name ? 'active' : ''} onClick={() => { setScope(scope === name ? '' : name); setMoreOpen(false); input.current?.focus(); }}>{name}</button>)}</div>}
        </span>}
      </div>}
      <div className="palette-body">
        <ul role="listbox" aria-label={t('Commands')} ref={list}>{layout.rows.length ? layout.rows.map((row, i) => row.head
          ? <li key={`head:${row.head}:${i}`} role="presentation" className="palette-head" title={row.head}>{groupLabel(row.head)}</li>
          : option(row.command)) : <li className="palette-empty">{scope ? t('Nothing matches in {value}', { value: scopeLabel(scope) }) : t('Nothing matches')}</li>}</ul>
        <Preview command={order[index]} keys={order[index] && !isModel(order[index]) ? keysFor(order[index]) : []} onRun={run} onRunKeep={runKeep} />
      </div>
      {!found.length && guesses.length > 0 && !scope && <p className="palette-tip" role="status">{t('No exact match. Did you mean one of these?')}</p>}
      <div className="palette-foot" aria-hidden="true">
        <span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>↵</kbd> run</span><span><kbd>{t('Tab')}</kbd> group</span>
        <b title={t('Ctrl+Enter runs and keeps the palette open; → fills the box with the highlighted name. {PALETTE_TIP}', { PALETTE_TIP: PALETTE_TIP })}>{order.length} {order.length === 1 ? 'result' : 'results'}{scope ? ` in ${scopeLabel(scope)}` : ''}</b>
      </div>
      {ran && <p className="palette-tip" role="status">{t('Ran {ran}. The palette stays open: Esc closes it.', { ran: ran })}</p>}
    </div>
  </div>;
}

/** Palette option B (user, 2026-12-11): the highlighted command explained beside the list, so a name can be checked before it runs:
 *  its group, what it does, its keys and its id. Hidden when the window is narrow (styles.css). */
export function Preview({ command, keys, onRun, onRunKeep }) {
  if (!command) return <aside className="palette-preview" aria-hidden="true" />;
  const model = isModel(command), id = visibleId(command);
  const help = command.help || command.summary || (model ? `Opens ${command.id.slice(5)}` : '');
  return <aside className="palette-preview" aria-live="polite">
    <strong>{command.label}</strong>
    {command.group && <small className="palette-preview-group">{String(command.group).replaceAll(' / ', ' › ').replaceAll(' · ', ' › ')}</small>}
    {help ? <p>{help}</p> : <p className="palette-preview-none">{t('No description yet.')}</p>}
    <dl>
      {keys.length > 0 && <><dt>{t('Keys')}</dt><dd>{keys.map(key => <kbd key={key} className="palette-keys">{key}</kbd>)}</dd></>}
      {id && <><dt>{t('Id')}</dt><dd><code>{id}</code></dd></>}
      {command.detail && <><dt>{t('Kind')}</dt><dd>{command.detail}</dd></>}
    </dl>
    <div className="palette-preview-run">
      <button type="button" onClick={() => onRun(command)}>{model ? t('Open') : t('Run')}<kbd>↵</kbd></button>
      <button type="button" className="quiet" title={t('Run and keep the palette open')} onClick={() => onRunKeep(command)}>{t('Keep open')}<kbd>{t('Ctrl ↵')}</kbd></button>
    </div>
  </aside>;
}
