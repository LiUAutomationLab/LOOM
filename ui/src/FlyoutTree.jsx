import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronRight, ListTree } from 'lucide-react';
import { featurePanelOpen } from './featurePicking.js';
import { flyoutNeeded, flyoutPlace, flyoutRows } from './flyoutTree.js';
import { t } from './i18n/index.js';

const rectOf = element => { const r = element?.getBoundingClientRect?.(); return r && r.width > 0 && r.height > 0 ? { left: r.left, top: r.top, right: r.right, bottom: r.bottom } : null; };

// The flyout feature tree in the 3D view while a feature panel covers the Browser (Round 3 PF-030, flyoutTree.js says when). Closed it is
// one line with the model's name; open, the features, and a click on one picks it into the panel's field (mt-object-picked, as a Browser row).
export default function FlyoutTree({ modules, name }) {
  const ref = useRef(null);
  const [open, setOpen] = useState(false), [shown, setShown] = useState(null);   // shown: { left, top } while the flyout is wanted
  useEffect(() => {
    let timer = 0;
    const check = () => {
      const view = ref.current?.parentElement, slot = view?.querySelector(':scope > .feature-slot'), panel = rectOf(slot?.firstElementChild);
      const browser = view?.querySelector(':scope > .browser-tree');
      const rowsShown = [...(browser?.querySelectorAll('[data-module]') || [])].some(row => row.offsetParent !== null);
      const wanted = flyoutNeeded({ panelOpen: featurePanelOpen(), panel, browser: rectOf(browser), rowsShown });
      setShown(previous => { const next = wanted ? flyoutPlace(panel, rectOf(view)) : null; return JSON.stringify(previous) === JSON.stringify(next) ? previous : next; });
    };
    const follow = () => { window.clearInterval(timer); check(); if (featurePanelOpen()) timer = window.setInterval(check, 400); };   // a panel dragged or the Browser moved: looked at again while one is open
    follow();
    window.addEventListener('mt-feature-panel', follow);
    return () => { window.clearInterval(timer); window.removeEventListener('mt-feature-panel', follow); };
  }, []);
  const rows = flyoutRows(modules);
  return <div ref={ref} className="flyout-tree" hidden={!shown || !rows.length} style={shown || undefined} aria-label={t('Feature tree')}>
    <button type="button" className="flyout-tree-head" aria-expanded={open} title={open ? t('Close the feature list') : t('The features of the model: click one to use it in the panel')} onClick={() => setOpen(value => !value)}>
      {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}<ListTree size={13} /><span>{name || t('Features')}</span></button>
    {open && <ul className="flyout-tree-rows">{rows.map(row => <li key={row.name}>
      <button type="button" title={t('Use {name} ({kind}) in the panel\'s field', { name: row.name, kind: row.kind })}
        onMouseEnter={() => window.dispatchEvent(new CustomEvent('mt-tree-hover', { detail: { modules: [row.name] } }))}
        onMouseLeave={() => window.dispatchEvent(new CustomEvent('mt-tree-hover', { detail: { modules: [] } }))}
        onClick={() => window.dispatchEvent(new CustomEvent('mt-object-picked', { detail: { module: row.name } }))}>{row.name}<small>{row.kind}</small></button></li>)}</ul>}
  </div>;
}
