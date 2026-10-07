import React from 'react';
import { Box, GitBranch, MessageSquare, SlidersHorizontal } from 'lucide-react';

export function DockTabs({ value, onChange }) {
  return <div className="dock-tabs" role="tablist" aria-label="Workspace panels">
    {[['inspector', 'Inspector', SlidersHorizontal], ['structure', 'Structure', GitBranch], ['product', 'Product', MessageSquare]].map(([id, label, Icon]) =>
      <button key={id} role="tab" aria-selected={value === id} className={value === id ? 'active' : ''} onClick={() => onChange(id)} title={label}><Icon size={14} /><span>{label}</span></button>)}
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
