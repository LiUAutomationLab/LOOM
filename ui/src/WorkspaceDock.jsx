import React from 'react';
import { Box, ExternalLink, GitBranch, MessageSquare, PanelTopClose, SlidersHorizontal } from 'lucide-react';

export function DockTabs({ value, onChange, onPopout, onPanelPopout, detachedPanels = {}, detached = false }) {
  return <div className="dock-tabs" role="tablist" aria-label="Workspace panels">
    {[['inspector', 'Inspector', SlidersHorizontal], ['structure', 'Structure', GitBranch], ['product', 'Product', Box], ['chat', 'Chat', MessageSquare]].map(([id, label, Icon]) =>
      <div className={`dock-tab-slot${value === id ? ' active' : ''}`} key={id}><button role="tab" aria-selected={value === id} className={value === id ? 'active' : ''} onClick={() => onChange(id)} title={label}><Icon size={14} /><span>{label}</span></button>
        {onPanelPopout && <button className="dock-tab-popout" title={detachedPanels[`panel:${id}`] ? `Dock ${label} panel` : `Pop out ${label} panel`} aria-label={detachedPanels[`panel:${id}`] ? `Dock ${label} panel` : `Pop out ${label} panel`} onClick={() => onPanelPopout(id, label)}>
          {detachedPanels[`panel:${id}`] ? <PanelTopClose size={12} /> : <ExternalLink size={12} />}</button>}</div>)}
    {onPopout && <button className="dock-popout" role="button" title={detached ? 'Dock workspace panels' : 'Pop out workspace panels'} aria-label={detached ? 'Dock workspace panels' : 'Pop out workspace panels'} onClick={onPopout}>
      {detached ? <PanelTopClose size={14} /> : <ExternalLink size={14} />}</button>}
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
