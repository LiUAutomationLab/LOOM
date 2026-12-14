// The context toolbar (SolidWorks' context toolbar): with Select, what is selected (one to four points, lines or circles) shows the
// relations that fit it, Dimension and Construction, in a small bar over the selection. Moved out of SketchEditor.jsx unchanged
// (audit SK-046, 2026-12-09).
import React from 'react';
import { Ruler, SquareDashed } from 'lucide-react';
import { RelationIcon } from './RelationIcon.jsx';
import { RELATIONS, applicableRelations, dimensionStart } from './sketchMenus.js';
import { EXTRA_RELATIONS, applyExtraRelation, extraRelations } from './sketchDimKinds.js';
import { edgesOf, isConstruction, pointAt } from './sketchModel.js';
import './sketchContextBar.css';

// Where the bar goes and what it holds, or null: { x, y, names, extras, dim, construction, pts, rows }. `busy`: a menu, value box, shape
// being drawn, drag or selection box is open, so no bar.
export function contextBarOf({ tool, busy, selection, model, toScreen, edgeLine, size }) {
  if (tool !== 'select' || busy || !selection.size) return null;
  const pts = [...selection].filter(key => key.startsWith('p:')).map(key => key.slice(2)), rows = [...selection].filter(key => key.startsWith('e:')).map(key => edgesOf(model).find(edge => edge.name === key.slice(2))).filter(Boolean);
  if (pts.length + rows.length !== selection.size || selection.size > 4) return null;
  const names = applicableRelations(pts, rows), extras = extraRelations(pts, rows);
  const dim = dimensionStart(model, pts, rows);      // audit SK-018: Dimension and Construction beside the relations
  const construction = rows.length && !pts.length ? (rows.some(edge => !isConstruction(model, edge.name)) ? 'on' : 'off') : null;
  if (!names.length && !extras.length && !dim && !construction) return null;
  const spots = [...pts.map(name => pointAt(model, name)).filter(Boolean).map(p => toScreen([p.u, p.v])), ...rows.flatMap(edge => (edgeLine(edge) || []).filter((_, index, line) => index === 0 || index === line.length - 1 || index === Math.floor(line.length / 2)).map(toScreen))];
  if (!spots.length) return null;
  const left = Math.min(...spots.map(spot => spot[0])), right = Math.max(...spots.map(spot => spot[0])), top = Math.min(...spots.map(spot => spot[1]));
  const count = names.length + extras.length + (dim ? 1 : 0) + (construction ? 1 : 0);
  return { x: Math.max(8, Math.min((left + right) / 2 - count * 15, size.w - count * 30 - 16)), y: Math.max(8, top - 46), names, extras, dim, construction, pts, rows };
}

// `act`: what the buttons do, the editor's own setters and commands ({ applyRelation, commit, live, setSelection, setTool, setDraft, setInferred, p3Command }).
export function SketchContextBar({ contextBar, act }) {
  const { applyRelation, commit, live, setSelection, setTool, setDraft, setInferred, p3Command } = act;
  return <div className="sk-context-bar" role="toolbar" aria-label="Relations and actions for the selection" style={{ left: contextBar.x, top: contextBar.y }} onPointerDown={event => event.stopPropagation()}>
    {contextBar.names.map(name => { const row = RELATIONS.find(item => item.name === name); return <button key={name} type="button" title={`${row.label} (add this relation to the selection)`} aria-label={row.label} onClick={() => applyRelation(name)}><RelationIcon name={name} size={18} /></button>; })}
    {contextBar.extras.map(name => { const row = EXTRA_RELATIONS.find(item => item.name === name); return <button key={name} type="button" title={`${row.label} (add this relation to the selection)`} aria-label={row.label} onClick={() => { commit(applyExtraRelation(live.current.model, name, contextBar.pts, contextBar.rows)); setSelection(new Set()); }}><RelationIcon name={name} size={18} /></button>; })}
    {(contextBar.dim || contextBar.construction) && (contextBar.names.length > 0 || contextBar.extras.length > 0) && <span className="sk-context-sep" aria-hidden="true" />}
    {contextBar.dim && <button type="button" title="Dimension the selection (D): then click where the value goes" aria-label="Dimension" onClick={() => { const start = contextBar.dim; setTool('dimension'); setSelection(new Set()); setDraft(start); setInferred('Click where the dimension goes. Esc cancels.'); }}><Ruler size={15} /></button>}
    {contextBar.construction && <button type="button" className={contextBar.construction === 'off' ? 'on' : undefined} aria-pressed={contextBar.construction === 'off'} title={contextBar.construction === 'on' ? 'Make construction (dashed: Extrude leaves it out)' : 'Make normal geometry (part of the profile again)'} aria-label={contextBar.construction === 'on' ? 'Make construction' : 'Make normal geometry'}
      onClick={() => p3Command('construction-toggle')}><SquareDashed size={15} /></button>}</div>;
}
