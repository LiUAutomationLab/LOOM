import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronRight, Timer, X } from 'lucide-react';
import { outlineOf } from './mtNavigation.js';
import { formatMs, moduleCosts } from './mtEfficiency.js';
import { t } from './i18n/index.js';
import { reveal } from './reveal.js';

// The Code view's outline: sections, comment-heading groups and declarations; click one to go there. The entry the caret
// is in is marked and kept in view. Groups of a long section start closed so the outline stays short.
const KIND_LABEL = { parameter: 'param', value: 'value', output: 'output', instance: 'module', let: 'let' };

export default function MtOutline({ text, index, timings = null, caret = 0, onJump, onClose }) {
  const outline = useMemo(() => outlineOf(text, index), [text, index]);
  const [filter, setFilter] = useState(''), [open, setOpen] = useState(() => new Map()), [bySpeed, setBySpeed] = useState(false);
  // "Slowest first": the model's modules by their build time in the latest build, with their share of it
  const slowest = useMemo(() => {
    const costs = moduleCosts(timings);
    return [...index.instances.values()].filter(symbol => costs.has(symbol.name)).map(symbol => ({ symbol, ...costs.get(symbol.name) }))
      .sort((a, b) => b.ms - a.ms).slice(0, 60);
  }, [timings, index]);
  const list = useRef(null);
  const query = filter.trim().toLowerCase();
  const matches = entry => !query || entry.name.toLowerCase().includes(query) || (entry.detail || '').toLowerCase().includes(query);

  // the deepest entry at or before the caret: that is where you are
  const current = useMemo(() => {
    let best = null;
    const visit = entries => { for (const entry of entries) { if (entry.from <= caret && (!best || entry.from >= best.from)) best = entry; if (entry.children) visit(entry.children); } };
    visit(outline);
    return best;
  }, [outline, caret]);
  useEffect(() => { reveal(list.current?.querySelector('.mt-outline-current'), { block: 'nearest' }); }, [current]);

  const isOpen = (entry, fallback) => open.has(`${entry.kind}:${entry.line}`) ? open.get(`${entry.kind}:${entry.line}`) : fallback;
  const toggle = (entry, fallback) => setOpen(previous => new Map(previous).set(`${entry.kind}:${entry.line}`, !isOpen(entry, fallback)));
  const holds = (entry, target) => entry === target || (entry.children || []).some(child => holds(child, target));

  const row = (group, depth, groups) => {
    // a comment over a single declaration is that declaration's title, not a group of one: one row, the name beside it
    const entry = group.kind === 'heading' && group.children.length === 1 && !group.children[0].children
      ? { ...group.children[0], name: group.name, detail: group.children[0].name, original: group.children[0] } : group;
    if (entry.original && (query ? !(matches(entry) || matches(entry.original)) : false)) return null;
    const children = (entry.children || []).filter(child => child.children ? child.children.some(matches) || matches(child) : matches(child));
    if (entry.kind !== 'section' && !entry.children && !entry.original && !matches(entry)) return null;
    if (entry.children && query && !children.length && !matches(entry)) return null;
    // a section starts open; a heading group starts closed when its section is long, and opens when the caret is in it
    const fallback = entry.kind === 'section' ? true : !(groups > 6) || holds(entry, current);
    const expanded = query ? true : isOpen(entry, fallback);
    const here = entry === current || (entry.original && entry.original === current);
    return <li key={`${entry.kind}:${entry.from}`}>
      <div className={`mt-outline-row mt-outline-${entry.kind}${entry.strong ? ' strong' : ''}${here ? ' mt-outline-current' : ''}`} style={{ paddingLeft: 6 + depth * 12 }}>
        {entry.children ? <button type="button" className="mt-outline-twist" aria-label={expanded ? t('Collapse') : t('Expand')} aria-expanded={expanded} onClick={() => toggle(entry, fallback)} disabled={!entry.children.length}><ChevronRight size={12} className={expanded ? 'open' : ''} /></button> : <span className="mt-outline-twist" />}
        <button type="button" className="mt-outline-name" title={`Line ${entry.line + 1}`} onClick={() => onJump?.(entry.from)}>
          {!entry.children && <span className={`mt-outline-kind ${entry.kind}`}>{KIND_LABEL[entry.kind]}</span>}
          <span className="mt-outline-label">{entry.name}</span>
          {entry.detail && <span className="mt-outline-detail">{entry.detail}</span>}
          {entry.children && entry.kind === 'heading' && <span className="mt-outline-count">{entry.children.length}</span>}
        </button>
      </div>
      {entry.children && expanded && children.length > 0 && <ul>{children.map(child => row(child, depth + 1, (entry.children || []).filter(item => item.kind === 'heading').length))}</ul>}
    </li>;
  };

  return <aside className="mt-outline" aria-label={t('Outline')}>
    <div className="mt-outline-head"><strong>{t('Outline')}</strong>
      <input type="search" value={filter} placeholder={t('Filter')} aria-label={t('Filter the outline')} onChange={event => setFilter(event.target.value)} />
      {slowest.length > 0 && <button type="button" className="icon-button" title={t('Slowest first: modules by build time')} aria-pressed={bySpeed} onClick={() => setBySpeed(!bySpeed)}><Timer size={14} /></button>}
      <button type="button" className="icon-button" title={t('Close the outline')} onClick={onClose}><X size={14} /></button></div>
    {bySpeed && slowest.length > 0
      ? <ul className="mt-outline-list mt-outline-costs" ref={list}>{slowest.filter(row => matches({ name: row.symbol.name, detail: row.symbol.className })).map(row =>
        <li key={row.symbol.from}><button type="button" className={`mt-outline-cost${row.slow ? ' slow' : ''}`} title={`${row.symbol.name}: ${formatMs(row.ms)}, ${Math.round(row.share * 100)}% of the ${formatMs(row.total)} build. Line ${row.symbol.line + 1}`} onClick={() => onJump?.(row.symbol.from)}>
          <span className="mt-outline-label">{row.symbol.name}</span><span className="mt-outline-ms">{formatMs(row.ms)}</span>
          <span className="mt-outline-bar" style={{ width: `${Math.max(2, row.share * 100)}%` }} /></button></li>)}</ul>
      : <ul className="mt-outline-list" ref={list}>{outline.map(section => row(section, 0, 0))}</ul>}
  </aside>;
}
