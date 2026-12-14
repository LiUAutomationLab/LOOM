import React from 'react';
import { EyeOff, Focus, PencilLine, X } from 'lucide-react';

// The bar at the top of the 3D view while bodies are selected: what is selected and how big it is (or, for two bodies, how far apart they are), and the things
// you most often do with a selection, one click away: Hide, Isolate, Edit the feature that made it, Clear. `summary` is selectionMeasure.describeSelection.
export default function SelectionBar({ summary, canEdit, onHide, onIsolate, onEdit, onClear }) {
  if (!summary) return null;
  return <div className="selection-bar" role="toolbar" aria-label="Selection">
    <span className="sb-text" title={`${summary.title}: ${summary.text}`}><strong>{summary.title}</strong><span>{summary.text}</span></span>
    <button type="button" title="Hide the selection (V)" aria-label="Hide" onClick={onHide}><EyeOff size={14} />Hide</button>
    <button type="button" title="Hide everything else" aria-label="Isolate" onClick={onIsolate}><Focus size={14} />Isolate</button>
    {canEdit && <button type="button" title="Edit the feature that made it" aria-label="Edit feature" onClick={onEdit}><PencilLine size={14} />Edit</button>}
    <button type="button" className="sb-clear" title="Clear the selection (Esc)" aria-label="Clear selection" onClick={onClear}><X size={14} /></button>
  </div>;
}
