// Sheet > Tool catalogue: the forming-tools drawer (layout A of the proposal). The named tools of the catalogue
// (mtstudio/kernel/geometry_sheet_catalogue.py, and your own in model_library/forming_tools.json) grouped by kind with their sizes;
// picking one opens the Forming tool catalogue feature with that tool, and you click the point on the sheet.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CircleDot, Disc, Minus, Scissors, Search, Star, Wind, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { CATALOGUE_CLASS, groupTools, toolBindings } from './formingTools.js';
import { t } from './i18n/index.js';

const ICON = { Embosses: Disc, 'Extruded flanges': CircleDot, Lances: Scissors, Louvres: Wind, Ribs: Minus };

function place() {
  const ribbon = document.querySelector('.ribbon')?.getBoundingClientRect();
  const learn = document.querySelector('.learn-panel')?.getBoundingClientRect();
  return { top: ribbon ? Math.round(ribbon.bottom) : 0, right: learn && learn.width > 0 ? Math.max(0, Math.round(window.innerWidth - learn.left)) : 0 };
}

export default function FormingToolsDrawer({ hasModel, onNoModel, onClose }) {
  const [data, setData] = useState(null), [filter, setFilter] = useState(''), [state, setState] = useState('open'), [where, setWhere] = useState(place);
  const input = useRef(null);
  useEffect(() => {
    let live = true;
    fetch('/api/sheet/forming-tools').then(response => response.json()).then(body => { if (live) setData(body); })
      .catch(error => { if (live) setData({ tools: [], error: `The forming tools could not be read: ${error.message}` }); });
    return () => { live = false; };
  }, []);
  const close = () => setState('closing');
  useEffect(() => {
    if (state !== 'closing') return undefined;
    const timer = window.setTimeout(onClose, 170);   // after the slide out
    return () => window.clearTimeout(timer);
  }, [state, onClose]);
  useEffect(() => {   // the filter takes focus; Escape or a click anywhere else closes it; a resize places it again
    input.current?.focus();
    const away = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !event.target.closest?.('.forming-tools-drawer, .ribbon-button, .modal-backdrop, .learn-panel')) close(); };
    const resize = () => setWhere(place());
    window.addEventListener('keydown', away); window.addEventListener('pointerdown', away); window.addEventListener('resize', resize);
    return () => { window.removeEventListener('keydown', away); window.removeEventListener('pointerdown', away); window.removeEventListener('resize', resize); };
  }, []);
  const groups = useMemo(() => groupTools(data?.tools, filter), [data, filter]);
  const pick = tool => {
    if (!hasModel) { onNoModel?.(); return; }
    close();
    window.dispatchEvent(new CustomEvent('mt-insert-module', { detail: { class: CATALOGUE_CLASS, bindings: toolBindings(tool.name) } }));
  };
  const count = data?.tools?.length || 0;
  return createPortal(<aside className="ribbon-drawer forming-tools-drawer" data-state={state} role="dialog" aria-label={t('Forming tools')}
    style={{ top: where.top, right: where.right, maxWidth: `calc(100vw - ${where.right}px)` }}>
    <div className="ribbon-drawer-head"><strong>{t('Forming tools')}</strong><small>{data ? t('{count} in the catalogue', { count: count }) : t('Loading…')}</small>
      <button type="button" className="icon-button" title={t('Close (Esc)')} aria-label={t('Close forming tools')} onClick={close}><X size={16} /></button></div>
    <label className="ribbon-drawer-filter"><Search size={13} aria-hidden="true" /><input ref={input} type="search" placeholder={t('Search tools: m4, louvre')} aria-label={t('Search forming tools')}
      value={filter} onChange={event => setFilter(event.target.value)} /></label>
    {data?.error && <p className="forming-tools-error" role="alert">{data.error}</p>}
    <div className="forming-tools-list">
      {groups.map(group => { const Icon = ICON[group.category] || Star; return <section key={group.category} aria-label={group.category}>
        <h3>{group.category}</h3>
        <ul>{group.tools.map(tool => <li key={tool.name}><button type="button" title={t('{name}: {sizes}. Opens the feature; then click a point on the sheet.', { name: tool.name, sizes: tool.sizes })} onClick={() => pick(tool)}>
          <Icon size={16} strokeWidth={1.6} aria-hidden="true" /><span className="forming-tools-name">{tool.name}{!tool.builtIn && <em> yours</em>}</span><small>{tool.sizes}</small></button></li>)}</ul>
      </section>; })}
      {data && !groups.length && <p className="ribbon-drawer-empty">{t('No tool matches “{filter}”.', { filter: filter })}</p>}
    </div>
    <p className="forming-tools-foot">{t('Pick a tool, then click the sheet.')} <InfoTip about={t('placing tools')}>{t('The left and right arrow keys turn it by 90 deg as you place it. Apply and continue places more. Your own tools go in model_library/')}{data?.file || 'forming_tools.json'}.</InfoTip></p>
  </aside>, document.body);
}
