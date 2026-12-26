import React from 'react';
import './dockCards.css';
import { Box, ExternalLink, History, MessageSquareText, Network, Package, PanelTopClose, ScanSearch, TriangleAlert } from 'lucide-react';
import './ideas.css';
import { t } from './i18n/index.js';

export function DockTabs({ value, onChange, onPopout, onPanelPopout, detachedPanels = {}, detached = false, problemCounts = null }) {
  return <div className="dock-tabs" role="tablist" aria-label={t('Workspace panels')}>
    {[['chat', 'Chat', MessageSquareText], ['inspector', 'Inspect', ScanSearch], ['problems', 'Problems', TriangleAlert], ['timeline', 'History', History]].map(([id, label, Icon]) => {
      const badge = id === 'problems' && problemCounts ? (problemCounts.errors ? { n: problemCounts.errors, tone: 'error' } : problemCounts.warnings ? { n: problemCounts.warnings, tone: 'warning' } : null) : null;
      return <div className={`dock-tab-slot${value === id ? ' active' : ''}${id === 'chat' ? ' ai-feature' : ''}${badge ? ' badged' : ''}`} key={id}><button role="tab" aria-selected={value === id} className={value === id ? 'active' : ''} onClick={() => onChange(id)} title={badge ? t('{label}: {errors} errors, {warnings} warnings', { label: label, errors: problemCounts.errors, warnings: problemCounts.warnings }) : label}><Icon size={16} strokeWidth={1.9} /><span>{label}</span>{badge && <i className={`dock-tab-badge ${badge.tone}`}>{badge.n}</i>}</button>
        {onPanelPopout && <button className="dock-tab-popout" title={detachedPanels[`panel:${id}`] ? t('Dock {label} panel', { label: label }) : t('Pop out {label} panel', { label: label })} aria-label={detachedPanels[`panel:${id}`] ? t('Dock {label} panel', { label: label }) : t('Pop out {label} panel', { label: label })} onClick={() => onPanelPopout(id, label)}>
          {detachedPanels[`panel:${id}`] ? <PanelTopClose size={12} /> : <ExternalLink size={12} />}</button>}</div>; })}
    {/* no button to pop the whole side panel out (2026-12-05): Ctrl+K has it, and each tab still pops out on its own */}
  </div>;
}

export function StructureList({ groups, selectedId, onSelect }) {
  return <div className="structure-list">{groups.filter((group) => group.items?.length).map((group) => <section key={group.label}>
    <h3>{group.label}<span>{group.items.length}</span></h3>
    {group.items.map((item) => <button key={item.id} className={selectedId === item.id ? 'selected' : ''} onClick={() => onSelect(item)} title={item.id}>
      <Box size={14} /><span>{item.label || item.id}<small>{item.type || item.method_id}</small></span>
    </button>)}
  </section>)}</div>;
}
