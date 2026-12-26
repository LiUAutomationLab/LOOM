import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Box, Check, ChevronDown, ChevronLeft, ChevronRight, Plus, X } from 'lucide-react';
import { overflowSides, pageStep, revealOffset, scrollForThumb, thumbGeometry } from './tabScroll.js';
import { shownName as nameOf } from './blankFile.js';
import { t } from './i18n/index.js';

// One tab per open model. Each keeps its own undo history, selection and camera; a dot marks unsaved changes.
// Click selects, the x (or a middle click) closes, + opens a blank file (blankFile.js).
// When there are more tabs than room, a small arrow appears at each end that hides some, and a slim glowing line under the tabs shows where you
// are and can be dragged (or clicked); the mouse wheel and the active tab also move the strip. The + stays in view at the end.
export default function DocumentTabs({ tabs, active, dirty, preview = '', onKeep, onSelect, onClose, onNew }) {
  const strip = useRef(null), track = useRef(null), drag = useRef(null), listBox = useRef(null);
  const [listOpen, setListOpen] = useState(false), [filter, setFilter] = useState('');
  useEffect(() => {   // the list closes on a click elsewhere or Escape
    if (!listOpen) return undefined;
    const away = event => { if (!listBox.current?.contains(event.target)) setListOpen(false); };
    const key = event => { if (event.key === 'Escape') setListOpen(false); };
    document.addEventListener('pointerdown', away); document.addEventListener('keydown', key);
    return () => { document.removeEventListener('pointerdown', away); document.removeEventListener('keydown', key); };
  }, [listOpen]);
  const [m, setM] = useState({ scrollLeft: 0, clientWidth: 0, scrollWidth: 0, track: 0 });
  const measure = useCallback(() => {
    const el = strip.current;
    if (!el) return;
    const next = { scrollLeft: Math.round(el.scrollLeft), clientWidth: el.clientWidth, scrollWidth: el.scrollWidth, track: track.current?.clientWidth || el.clientWidth };
    setM(old => old.scrollLeft === next.scrollLeft && old.clientWidth === next.clientWidth && old.scrollWidth === next.scrollWidth && old.track === next.track ? old : next);
  }, []);
  useLayoutEffect(measure, [tabs, dirty, measure]);
  useEffect(() => {   // the strip changes size with the window, the panels and the tab names
    const el = strip.current;
    if (!el) return undefined;
    const watcher = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    watcher?.observe(el);
    window.addEventListener('resize', measure);
    return () => { watcher?.disconnect(); window.removeEventListener('resize', measure); };
  }, [measure]);
  useEffect(() => {   // the wheel moves the tabs sideways (it must be non-passive to stop the page also scrolling)
    const el = strip.current;
    if (!el) return undefined;
    const wheel = event => {
      if (el.scrollWidth <= el.clientWidth + 1) return;
      const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
      if (!delta) return;
      event.preventDefault();
      el.scrollLeft += delta;
    };
    el.addEventListener('wheel', wheel, { passive: false });
    return () => el.removeEventListener('wheel', wheel);
  }, []);
  useEffect(() => {   // the tab you chose, or just opened, is never left out of sight
    const el = strip.current, tab = el?.querySelector('.doc-tab.active');
    if (!el || !tab) return;
    const next = revealOffset({ tabLeft: tab.offsetLeft, tabRight: tab.offsetLeft + tab.offsetWidth, scrollLeft: el.scrollLeft, clientWidth: el.clientWidth, scrollWidth: el.scrollWidth });
    if (Math.abs(next - el.scrollLeft) > 1) el.scrollTo({ left: next, behavior: 'smooth' });
  }, [active, tabs.length]);

  const sides = overflowSides(m), thumb = thumbGeometry(m, m.track);
  const page = direction => strip.current?.scrollBy({ left: direction * pageStep(strip.current.clientWidth), behavior: 'smooth' });
  const startDrag = event => {
    if (!thumb) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    drag.current = { x: event.clientX, left: thumb.left };
  };
  const moveDrag = event => {
    if (!drag.current || !thumb) return;
    const el = strip.current;
    el.scrollLeft = scrollForThumb(drag.current.left + (event.clientX - drag.current.x), { scrollLeft: el.scrollLeft, clientWidth: el.clientWidth, scrollWidth: el.scrollWidth }, m.track);
  };
  const endDrag = event => { drag.current = null; event.currentTarget.releasePointerCapture?.(event.pointerId); };
  const jump = event => {   // a click on the line itself centres the thumb there
    if (!thumb || event.target !== event.currentTarget) return;
    const box = event.currentTarget.getBoundingClientRect(), el = strip.current;
    el.scrollTo({ left: scrollForThumb(event.clientX - box.left - thumb.width / 2, { scrollLeft: el.scrollLeft, clientWidth: el.clientWidth, scrollWidth: el.scrollWidth }, m.track), behavior: 'smooth' });
  };

  return <div className={`doc-tabs-shell ${sides.overflow ? 'overflowing' : ''}`}>
    <button type="button" className="doc-tabs-arrow left" aria-label={t('Scroll the tabs left')} title={t('Scroll the tabs left')} hidden={!sides.left} tabIndex={sides.left ? 0 : -1} onClick={() => page(-1)}><ChevronLeft size={15} /></button>
    <div className="doc-tabs-scroll">
      <div className="doc-tabs" role="tablist" aria-label={t('Open models')} ref={strip} onScroll={measure}>
        {tabs.map(path => <div key={path} role="presentation" className={`doc-tab ${path === active ? 'active' : ''}${path === preview ? ' preview' : ''}`}
          onAuxClick={event => { if (event.button === 1) { event.preventDefault(); onClose(path); } }}>
          <button type="button" role="tab" aria-selected={path === active} className="doc-tab-label" title={path === preview ? t('Preview tab (the next model you click replaces it; double-click to keep it): {path}', { path: path }) : path} onClick={() => onSelect(path)} onDoubleClick={() => { if (path === preview) onKeep?.(path); }}>
            <Box size={14} className="doc-tab-icon" aria-hidden="true" /><span>{nameOf(path)}</span>{dirty[path] && <i className="doc-tab-dot" title={t('Unsaved changes')} aria-label={t('Unsaved changes')} />}</button>
          <button type="button" className="doc-tab-close" aria-label={t('Close {value}', { value: nameOf(path) })} title={t('Close')} onClick={() => onClose(path)}><X size={12} /></button>
        </div>)}
      </div>
      <div className="doc-tabs-track" ref={track} hidden={!sides.overflow} onClick={jump} aria-hidden="true">
        {thumb && <div className="doc-tabs-thumb" style={{ width: thumb.width, transform: `translateX(${thumb.left}px)` }} onPointerDown={startDrag} onPointerMove={moveDrag} onPointerUp={endDrag} onPointerCancel={endDrag} />}
      </div>
    </div>
    <button type="button" className="doc-tabs-arrow right" aria-label={t('Scroll the tabs right')} title={t('Scroll the tabs right')} hidden={!sides.right} tabIndex={sides.right ? 0 : -1} onClick={() => page(1)}><ChevronRight size={15} /></button>
    {tabs.length > 1 && <div className="doc-tabs-list" ref={listBox}>
      <button type="button" className="doc-tabs-arrow" aria-label={t('List all open models')} aria-expanded={listOpen} title={t('All open models ({length})', { length: tabs.length })} onClick={() => { setFilter(''); setListOpen(open => !open); }}><ChevronDown size={15} /></button>
      {listOpen && <div className="doc-tabs-menu" role="menu" aria-label={t('Open models')}>
        {tabs.length > 7 && <input autoFocus className="doc-tabs-filter" value={filter} placeholder={t('Find an open model…')} aria-label={t('Find an open model')} onChange={event => setFilter(event.target.value)} />}
        <div className="doc-tabs-items">{tabs.filter(path => path.toLowerCase().includes(filter.trim().toLowerCase())).map(path =>
          <div key={path} className={`doc-tabs-item ${path === active ? 'active' : ''}`}>
            <button type="button" role="menuitem" title={path} onClick={() => { onSelect(path); setListOpen(false); }}><span className="menu-check">{path === active && <Check size={13} />}</span><span className="doc-tabs-name">{nameOf(path)}</span>{dirty[path] && <i className="doc-tab-dot" aria-label={t('Unsaved changes')} />}</button>
            <button type="button" className="doc-tab-close" aria-label={t('Close {value}', { value: nameOf(path) })} title={t('Close')} onClick={() => onClose(path)}><X size={12} /></button>
          </div>)}</div>
      </div>}
    </div>}
    <button type="button" className="doc-tab-new" aria-label={t('New file')} title={t('New blank file')} onClick={onNew}><Plus size={14} /></button>
  </div>;
}
