import React, { useEffect, useRef, useState } from 'react';
import { Check, Move3d, Redo2, Trash2, Undo2, X } from 'lucide-react';
import { isTextEntry } from '../keybindings.js';
import { stringsIn } from '../sketch/sketchModel.js';
import { runAtMarker } from '../historyMarker.js';
import { edgePolylines3D, edges3D, pointNamed, points3D, sketch3DProblems, writeSketch3D } from './sketch3dModel.js';
import { TOOLS3D, anchor3D, cancel3D, click3D, constrainPoint3D, delete3D, drag3D, drop3D, finish3D, hint3D, preview3D, redo3D, setPoint3D, setTool3D, startSession3D, toggleLock3D, undo3D } from './sketch3dSession.js';
import './sketch3d.css';

export const SKETCH3D_CLASS = 'Geometry.Sketches.Sketch3D';
const mm = metres => Number((metres * 1000).toFixed(3));
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

// The interactive 3D sketch editor (SC289), a panel over the 3D view. Ribbon > 3D sketch starts a new one (sketch:sketch3d); Edit on a
// Sketch3D module opens it (sketch:sketch3d-edit). Points go on faces, edges, corners, the work plane or along a locked axis; lines, arcs and
// splines run through them; a point is moved by dragging it or typing its X, Y, Z. OK writes the statements back to the module
// (sketch3d.commit), as the 2D sketch editor's Finish writes a Sketch module.
export default function Sketch3DEditor({ active = true, moduleTools = null, path = '', onEditing = () => {} }) {
  const [session, setSession] = useState(null), [target, setTarget] = useState(null), [hover, setHover] = useState(null), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const now = useRef(null), shift = useRef(false);
  now.current = session;
  const update = change => setSession(current => current && change(current));
  useEffect(() => {
    if (!active) return;
    const capture = ({detail}) => { if (detail.path === path && now.current) detail.sketch3d = { session: now.current, target }; };
    const restore = ({detail}) => {
      if (detail.path !== path) return;
      setSession(detail.sketch3d?.session || null); setTarget(detail.sketch3d?.target || null); setHover(null); setProblem('');
    };
    window.addEventListener('mt-capture-checkpoint', capture);
    window.addEventListener('mt-restore-sketch3d', restore);
    return () => { window.removeEventListener('mt-capture-checkpoint', capture); window.removeEventListener('mt-restore-sketch3d', restore); };
  }, [active, path, target]);
  useEffect(() => {   // open: a new 3D sketch, or one of the file's
    if (!active) return undefined;
    const onCommand = event => {
      const { command, name } = event.detail || {};
      if (command === 'sketch3d') { setTarget({ name: null }); setSession(startSession3D([])); setProblem(''); }
      else if (command === 'sketch3d-edit') {
        const module = moduleTools?.modules.find(row => row.name === name);
        if (module) { setTarget({ name }); setSession(startSession3D(stringsIn(module.bindings?.entities))); setProblem(''); }
      }
    };
    window.addEventListener('mt-sketch-command', onCommand);
    return () => window.removeEventListener('mt-sketch-command', onCommand);
  }, [active, moduleTools]);
  useEffect(() => { onEditing(session ? target?.name || '' : null); }, [session ? target?.name || '' : null]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!active && now.current) setSession(null); }, [active]);
  useEffect(() => { setSession(null); }, [path]);
  useEffect(() => {   // what the view draws
    if (!session || !active) { fire('mt-sketch3d-state', { on: false }); return; }
    fire('mt-sketch3d-state', { on: true, tool: session.tool, lock: session.lock, plane: session.plane, planeAt: session.planeAt, anchor: anchor3D(session), selected: session.selected,
      points: points3D(session.model).map(point => ({ name: point.name, at: point.at })), lines: edgePolylines3D(session.model).map(row => row.points),
      preview: preview3D(session, hover?.at) });
  }, [session, hover, active]);
  useEffect(() => () => fire('mt-sketch3d-state', { on: false }), []);
  useEffect(() => {   // the view's picks
    if (!session) return undefined;
    const onPick = event => {
      const pick = event.detail || {};
      if (pick.type === 'hover') setHover(pick.at ? pick : null);
      else if (pick.type === 'click') update(current => click3D(current, pick, { shift: shift.current }));
      else if (pick.type === 'drag' && pick.point) { setHover(pick); update(current => drag3D(current, pick.point, pick.at)); }
      else if (pick.type === 'drop' && pick.point) update(current => drop3D(current, pick.point, pick.at));
      else if (pick.type === 'double') update(current => finish3D(current));
    };
    window.addEventListener('mt-sketch3d-pick', onPick);
    return () => window.removeEventListener('mt-sketch3d-pick', onPick);
  }, [Boolean(session)]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // keys: Esc, Enter, Delete, X/Y/Z locks, the tools, undo and redo
    if (!session || !active) return undefined;
    const keys = event => {
      shift.current = event.shiftKey;
      if (event.type !== 'keydown' || isTextEntry(event.target)) return;
      const key = event.key.toLowerCase(), ctrl = event.ctrlKey || event.metaKey;
      let handled = true;
      if (ctrl && key === 'z') update(undo3D);
      else if (ctrl && key === 'y') update(redo3D);
      else if (ctrl) handled = false;
      else if (key === 'escape') update(current => current.drawing.length || current.selected.length ? cancel3D(current) : current);
      else if (key === 'enter') update(current => finish3D(current));
      else if (key === 'delete' || key === 'backspace') update(delete3D);
      else if (key === 'x' || key === 'y' || key === 'z') update(current => toggleLock3D(current, key));
      else if ({ p: 'point', l: 'line', a: 'arc', s: 'spline', v: 'select' }[key]) { const tool = { p: 'point', l: 'line', a: 'arc', s: 'spline', v: 'select' }[key]; update(current => setTool3D(current, tool)); }
      else handled = false;
      if (handled) { event.preventDefault(); event.stopImmediatePropagation(); }
    };
    window.addEventListener('keydown', keys, true); window.addEventListener('keyup', keys, true);
    return () => { window.removeEventListener('keydown', keys, true); window.removeEventListener('keyup', keys, true); };
  }, [Boolean(session), active]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!session || !active) return null;
  const problems = sketch3DProblems(session.model), selected = session.selected.length === 1 ? pointNamed(session.model, session.selected[0]) : null;
  const close = () => { setSession(null); setHover(null); setProblem(''); };
  const ok = async () => {
    if (!moduleTools) { setProblem('Open the model in its own tab to save the 3D sketch.'); return; }
    setBusy(true); setProblem('');
    try {
      const entities = writeSketch3D(session.model);
      if (target?.name) await moduleTools.run('sketch3d.commit', { entities, name: target.name });
      else await runAtMarker(moduleTools, 'sketch3d.commit', { entities });      // after the History marker, which then moves onto the new sketch
      close();
    } catch (failure) { setProblem(failure.message || String(failure)); }
    setBusy(false);
  };
  const typed = (axis, text) => {
    const value = Number(text);
    if (!selected || !Number.isFinite(value)) return;
    const at = [...selected.at]; at[axis] = value / 1000;
    update(current => setPoint3D(current, selected.name, at));
  };
  return <div className="sketch3d-panel" role="dialog" aria-label="3D sketch">
    <div className="sketch3d-head"><Move3d size={15} /><b>{target?.name ? `3D sketch ${target.name}` : 'New 3D sketch'}</b>
      <button type="button" className="icon-button" title="Undo (Ctrl+Z)" aria-label="Undo" disabled={!session.history.length} onClick={() => update(undo3D)}><Undo2 size={14} /></button>
      <button type="button" className="icon-button" title="Redo (Ctrl+Y)" aria-label="Redo" disabled={!session.future.length} onClick={() => update(redo3D)}><Redo2 size={14} /></button></div>
    <div className="sketch3d-tools" role="radiogroup" aria-label="Tool">{TOOLS3D.map(([id, label]) => <button key={id} type="button" role="radio" aria-checked={session.tool === id} className={session.tool === id ? 'on' : ''}
      title={`${label} (${{ select: 'V', point: 'P', line: 'L', arc: 'A', spline: 'S' }[id]})`} onClick={() => update(current => setTool3D(current, id))}>{label}</button>)}</div>
    <div className="sketch3d-row"><span>Work plane</span><select aria-label="Work plane" value={session.plane} onChange={event => { const plane = event.target.value; update(current => ({ ...current, plane })); }}>
      <option value="XY">XY (flat)</option><option value="XZ">XZ (front)</option><option value="YZ">YZ (side)</option><option value="view">Facing the view</option></select></div>
    <div className="sketch3d-row"><span>Lock to axis</span><div className="sketch3d-axes">{['x', 'y', 'z'].map(axis => <button key={axis} type="button" aria-pressed={session.lock === axis} className={`axis-${axis}${session.lock === axis ? ' on' : ''}`}
      title={`Keep moves and new points along ${axis.toUpperCase()} (${axis.toUpperCase()} key)`} onClick={() => update(current => toggleLock3D(current, axis))}>{axis.toUpperCase()}</button>)}</div></div>
    <p className="sketch3d-hint">{hint3D(session)}</p>
    <p className="sketch3d-snap" role="status">{hover?.at ? `${hover.snap?.label || ''} · ${hover.at.map(mm).join(', ')} mm` : 'Move the mouse over the model'}</p>
    {points3D(session.model).length > 0 && <label className="sketch3d-row">Edit point<select aria-label="Edit point" value={selected?.name || ''} onChange={event => {
      const name = event.target.value; update(current => ({ ...setTool3D(current, 'select'), selected: name ? [name] : [] }));
    }}><option value="">Choose a point</option>{points3D(session.model).map(p => <option key={p.name}>{p.name}</option>)}</select></label>}
    {selected && <><label className="sketch3d-row">Relationship<select aria-label="Point relationship" value={selected.direction || ''} onChange={event => {
      const direction = event.target.value; update(current => constrainPoint3D(current, selected.name, direction, selected.anchor || '@origin'));
    }}><option value="">Free</option>{['X','Y','Z','XY','XZ','YZ'].map(dir => <option key={dir} value={dir}>{dir.length === 1 ? 'Along axis' : 'On plane'} {dir}</option>)}</select></label>
    {selected.direction && <label className="sketch3d-row">Through<select aria-label="Relationship reference" value={selected.anchor} onChange={event => {
      const anchor = event.target.value; update(current => constrainPoint3D(current, selected.name, selected.direction, anchor));
    }}><option value="@origin">Origin</option>{points3D(session.model).slice(0, points3D(session.model).indexOf(selected)).map(p => <option key={p.name}>{p.name}</option>)}</select></label>}</>}
    {selected && <div className="sketch3d-point" aria-label={`Point ${selected.name}`}><b>{selected.name}</b>{['X', 'Y', 'Z'].map((label, axis) => <label key={label}><span>{label}</span>
      <input type="number" step="any" disabled={Boolean(selected.direction && !selected.direction.includes(label))} aria-label={`${label} of ${selected.name} in mm`} key={`${selected.name}${axis}${selected.at[axis]}`} defaultValue={mm(selected.at[axis])}
        onBlur={event => typed(axis, event.target.value)} onKeyDown={event => { if (event.key === 'Enter') typed(axis, event.target.value); }} /></label>)}<small>mm</small></div>}
    <p className="sketch3d-count">{points3D(session.model).length} points · {edges3D(session.model).length} edges</p>
    {(problem || problems.length > 0) && <ul className="sketch3d-problems">{problem && <li>{problem}</li>}{problems.slice(0, 3).map(text => <li key={text}>{text}</li>)}</ul>}
    <div className="sketch3d-actions">
      <button type="button" className="button" disabled={busy} onClick={() => fire('mt-action', { action: 'manage:checkpoint' })}>Checkpoint sketch</button>
      <button type="button" className="button" title="Remove the selected points and the edges through them (Delete)" disabled={!session.selected.length} onClick={() => update(delete3D)}><Trash2 size={13} />Delete</button>
      <span />
      <button type="button" className="button" onClick={close}><X size={13} />Cancel</button>
      <button type="button" className="button primary" disabled={busy || problems.some(text => !text.includes('kept as typed'))} onClick={ok}><Check size={13} />OK</button>
    </div>
  </div>;
}
