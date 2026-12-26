import React, { useEffect, useRef, useState } from 'react';
import { Box, ChevronDown, ChevronRight, FileText, Folder, Package } from 'lucide-react';
import './ideas.css';
import { t } from './i18n/index.js';

const ICON = { project: Folder, file: FileText, feature: Box, class: Package };

// The trail over the 3D view (breadcrumbs.js): Project > File > Feature > Class. A step with a menu opens it on a click: the
// places next to it (the other models of the project, the other features of the file). A step without one just names where you are.
export default function ModelBreadcrumbs({ trail = [], onOpen, onSelect }) {
  const [open, setOpen] = useState(-1), [filter, setFilter] = useState(''), root = useRef(null);
  useEffect(() => {
    if (open < 0) return undefined;
    const away = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !root.current?.contains(event.target)) setOpen(-1); };
    window.addEventListener('keydown', away); window.addEventListener('pointerdown', away);
    return () => { window.removeEventListener('keydown', away); window.removeEventListener('pointerdown', away); };
  }, [open]);
  if (!trail.length) return null;
  const pick = item => { setOpen(-1); if (item.select) onSelect?.(item.select); else if (item.open) onOpen?.(item.open); };
  return <nav className="model-crumbs" aria-label={t('Where you are in the model')} ref={root}>
    {trail.map((step, at) => {
      const Icon = ICON[step.kind] || Box, items = (step.items || []).filter(item => item.label.toLowerCase().includes(filter.trim().toLowerCase()));
      return <React.Fragment key={`${step.kind}:${step.label}`}>
        {at > 0 && <ChevronRight size={12} className="crumb-sep" aria-hidden="true" />}
        <span className={`crumb ${step.kind}${open === at ? ' open' : ''}`}>
          <button type="button" className="crumb-main" title={step.title} aria-haspopup={step.items?.length ? 'menu' : undefined} aria-expanded={step.items?.length ? open === at : undefined}
            onClick={() => { if (step.items?.length) { setFilter(''); setOpen(open === at ? -1 : at); } else if (step.open) onOpen?.(step.open); }}>
            <Icon size={13} aria-hidden="true" /><span className="crumb-label">{step.label}</span>{step.tag && <small>{step.tag}</small>}{step.items?.length > 0 && <ChevronDown size={11} aria-hidden="true" />}
          </button>
          {open === at && <div className="crumb-menu" role="menu" aria-label={t('{label}: places next to it', { label: step.label })}>
            {step.items.length > 10 && <input className="crumb-filter" autoFocus value={filter} placeholder={t('Find…')} aria-label={t('Find')} onChange={event => setFilter(event.target.value)} />}
            <div className="crumb-items">{items.length ? items.map(item => <button type="button" role="menuitem" key={item.select || item.open || item.label} className={`${item.active ? 'active' : ''}${item.dim ? ' dim' : ''}`} onClick={() => pick(item)}>
              <span>{item.label}</span>{item.tag && <small>{item.tag}</small>}</button>) : <p>{t('Nothing matches.')}</p>}</div>
          </div>}
        </span>
      </React.Fragment>;
    })}
  </nav>;
}
