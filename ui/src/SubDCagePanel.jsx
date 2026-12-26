import React, { useEffect, useMemo, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { boxCage, cageBindings, cageOf, flatGrid, gridBindings, gridNormals, gridOf, insertLoop, lineOf, mirrored, movePoints, setCrease } from './subdCage.js';
import './analysisPanel.css';
import { t } from './i18n/index.js';
import { useFloatingPanel } from './floatingPanel.jsx';

const SUBD = 'Geometry.Solids.SubDSolid', PATCH = 'Geometry.Surfaces.ControlPointSurface';
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const NAMES = { point: 'Point', edge: 'Edge', face: 'Face', row: 'Row', column: 'Column' };

// Solid > Edit cage (surfacing gap 10) and Surface > Edit points (gap 16): the cage of a SubD form, or the grid of a control-point patch,
// drawn in the 3D view and dragged by hand. A SubD cage also takes a loop, a crease (0 to 100 %) or a mirror; a patch's points move one by
// one, a row or a column at a time, in the screen or along the surface's normal. Each change is written into the step as plain numbers, so
// it is undone with Ctrl+Z and read like any other step.
export default function SubDCagePanel({ tools, selected = '', prefer = 'subd', onClose }) {
  const float = useFloatingPanel('subd-cage');   // moved by its header, folded to it (floatingPanel.jsx)
  const forms = useMemo(() => (tools?.modules || []).filter(row => (row.class === SUBD || row.class === PATCH) && !row.suppressed), [tools?.modules]);
  const first = () => (forms.some(row => row.name === selected) ? selected : (forms.find(row => row.class === (prefer === 'patch' ? PATCH : SUBD)) || forms[0])?.name || '');
  const [name, setName] = useState(first);
  const [picked, setPicked] = useState(null), [weight, setWeight] = useState(100), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [along, setAlong] = useState('screen'), [sliding, setSliding] = useState(false);
  const module = forms.find(row => row.name === name), patch = module?.class === PATCH;
  const cage = useMemo(() => (!module ? null : patch ? gridOf(module) : cageOf(module)), [module, patch]);
  const latest = useRef(cage); latest.current = cage;
  useEffect(() => { if (!name && forms.length) setName(first()); }, [forms, name]);
  useEffect(() => {
    fire('mt-subd-cage', cage?.editable ? { cage, picked, along: patch ? along : 'screen', normals: patch ? gridNormals(cage) : null } : null);
  }, [cage, picked, along, patch]);
  useEffect(() => { setError(''); }, [cage]);   // a new cage (a change, an undo): the last problem is gone
  useEffect(() => () => fire('mt-subd-cage', null), []);
  const write = async next => {   // the changed cage, written into its step
    setBusy(true); setError('');
    try { await tools.run('module.edit', { name, bindings: patch ? gridBindings(next) : cageBindings(next) }); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  useEffect(() => {   // the crease is written once the slider rests, not at every step of it
    if (!sliding || picked?.kind !== 'edge' || !cage?.editable) return undefined;
    const wait = setTimeout(() => { setSliding(false); write(setCrease(cage, picked.indices[0], picked.indices[1], weight / 100)); }, 450);
    return () => clearTimeout(wait);
  }, [weight, sliding]);
  useEffect(() => {
    const onPick = event => { setPicked(event.detail); setError(''); };
    const onMoved = event => { const now = latest.current; if (now?.editable) write(movePoints(now, event.detail.indices, event.detail.delta)); };
    window.addEventListener('mt-subd-cage-pick', onPick); window.addEventListener('mt-subd-cage-moved', onMoved);
    return () => { window.removeEventListener('mt-subd-cage-pick', onPick); window.removeEventListener('mt-subd-cage-moved', onMoved); };
  }, [name, tools, patch]);
  useEffect(() => {   // an edge picked: the slider shows its crease as it is
    if (patch || picked?.kind !== 'edge' || !cage?.editable) return;
    const [a, b] = picked.indices, at = cage.creases.findIndex(([p, q]) => (p === a && q === b) || (p === b && q === a));
    setWeight(at < 0 ? 0 : Math.round((cage.weights?.[at] ?? 1) * 100));
  }, [picked, cage]);
  const edge = picked?.kind === 'edge' ? picked.indices : null;
  const insert = async (cls, bindings) => {   // a first form or patch to shape
    setBusy(true); setError('');
    try { const made = await tools.run('module.insert', { class: cls, bindings, expose: true }); if (made?.name) setName(made.name); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  const mirror = plane => { const made = mirrored(cage, plane); if (made.problem) setError(made.problem); else { setPicked(null); write(made.cage); } };
  const line = way => { const point = picked?.indices?.[0]; if (point != null) setPicked({ kind: way, indices: lineOf(cage, point, way) }); };
  const title = patch ? 'Edit points' : 'Edit cage';
  return <aside ref={float.ref} style={float.style} className={`analysis-panel subd-cage-panel ${float.className}`} role="dialog" aria-label={title} onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
    <div className="analysis-heading" {...float.grip}>
      {forms.length > 1 ? <select aria-label={t('Form or patch to edit')} value={name} onChange={event => { setName(event.target.value); setPicked(null); }}>
        {forms.map(row => <option key={row.name} value={row.name}>{row.name} ({row.class === PATCH ? t('control points') : t('SubD')})</option>)}</select>
        : <strong className="subd-cage-title">{title}{name ? ` · ${name}` : ''}</strong>}
      {float.foldButton}
      <button type="button" className="icon-button" title={t('Done: hide the points')} aria-label={t('Close')} onClick={onClose}><X size={15} /></button>
    </div>
    <div className="analysis-options">
      {!forms.length && <><p className="dialog-hint">{t('This model has no SubD form or control-point patch yet. Start one here and shape it by hand.')}</p>
        <div className="subd-cage-row">
          <button type="button" className="button" disabled={busy || !tools} onClick={() => insert(SUBD, cageBindings(boxCage(0.06, 0.04, 0.03)))}>{t('SubD from a box')}</button>
          <button type="button" className="button" disabled={busy || !tools} onClick={() => insert(PATCH, { ...gridBindings(flatGrid()), columns: '4' })}>{t('A 4 × 4 patch')}</button>
        </div></>}
      {cage && !cage.editable && <p className="three-group-error" role="alert">{cage.reason}</p>}
      {cage?.editable && patch && <>
        <p className="dialog-hint">{t('Drag a control point; the surface follows it smoothly. {rows} rows of {columns} points.', { rows: cage.grid.rows, columns: cage.grid.columns })}</p>
        <p className="dialog-hint" role="status">{picked ? `${NAMES[picked.kind]} ${picked.kind === 'row' || picked.kind === 'column' ? `of ${picked.indices.length} points` : picked.indices.join('–')} picked.` : t('Click a point to pick it.')}</p>
        <div className="subd-cage-row">
          <button type="button" className="button" disabled={!picked || busy} title={t('Pick the whole row the picked point is in: dragging one of its points moves them all')} onClick={() => line('row')}>{t('Whole row')}</button>
          <button type="button" className="button" disabled={!picked || busy} title={t('Pick the whole column the picked point is in')} onClick={() => line('column')}>{t('Whole column')}</button>
        </div>
        <label>{t('Move')}<select value={along} onChange={event => setAlong(event.target.value)}>
          <option value="screen">{t('in the plane of the screen (Shift: one axis)')}</option><option value="normal">{t('along the surface normal')}</option></select></label>
      </>}
      {cage?.editable && !patch && <>
        <p className="dialog-hint">{t('Drag a point, an edge or a face of the cage. Hold Shift to move along one axis only. {length} points, {length2} faces.', { length: cage.points.length, length2: cage.quads.length })}</p>
        <p className="dialog-hint" role="status">{picked ? t('{value} {value2} picked.', { value: NAMES[picked.kind], value2: picked.indices.join('–') }) : t('Click the cage to pick a point, an edge or a face.')}</p>
        <div className="subd-cage-row">
          <button type="button" className="button" disabled={!edge || busy} title={t('Put a loop of new points across the faces this edge runs through, half way along. More points pull the form a little closer to the cage.')}
            onClick={() => { write(insertLoop(cage, edge[0], edge[1])); setPicked(null); }}>{t('Insert loop')}</button>
        </div>
        <label>{t('Crease')} {edge ? `${weight} %` : ''}<input type="range" min="0" max="100" step="5" value={weight} disabled={!edge || busy} aria-label={t('Crease, 0 to 100 percent')}
          onChange={event => { setWeight(Number(event.target.value)); setSliding(true); }} /></label>
        <p className="dialog-hint">{t('0 %: smooth, 100 %: a sharp edge. Pick an edge first.')}</p>
        <label>{t('Mirror')}<select value={cage.mirror} disabled={busy} onChange={event => mirror(event.target.value)}>
          <option value="">none</option>{['YZ', 'XZ', 'XY'].map(plane => <option key={plane} value={plane}>{t('across the {plane} plane', { plane: plane })}</option>)}</select></label>
        {cage.mirror && <p className="dialog-hint">{t('The cage is one half; the grey half follows it. Points on the plane stay on it.')}</p>}
      </>}
      {busy && <p className="dialog-hint" role="status">{t('Building…')}</p>}
      {error && <p className="three-group-error" role="alert">{error}</p>}
    </div>
  </aside>;
}
