import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowDown, ArrowUp, Move3d, Pause, Play, Plus, Trash2, X } from 'lucide-react';
import AskDialog from '../AskDialog.jsx';
import FilmButton from '../FilmButton.jsx';
import { componentsOf, explode, freeName, middleOf, movedStep, posesOf, stepFromDrag, stepMatrix, withoutStep, withStep } from '../explodedViews.js';
import '../analysisPanel.css';
import './p6.css';
import { useFloatingPanel } from '../floatingPanel.jsx';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const AXES = { X: [1, 0, 0], Y: [0, 1, 0], Z: [0, 0, 1] };
const axisName = axis => Object.keys(AXES).find(key => AXES[key].every((v, i) => Math.abs(v - (axis || AXES.Z)[i]) < 1e-6)) || 'own';
const SECONDS_A_STEP = 0.9;

// The bodies in the 3D view with the part each belongs to, read again when the model is built again (the panel looks once a second while open).
function useComponents() {
  const [components, setComponents] = useState([]), signature = useRef('');
  useEffect(() => {
    const read = () => fire('mt-view-command', { action: 'view:bodies', reply: bodies => {
      const now = bodies.map(body => `${body.id}:${body.box}`).join('|');
      if (now !== signature.current) { signature.current = now; setComponents(componentsOf(bodies)); }
    } });
    read();
    const timer = window.setInterval(read, 1000);
    return () => window.clearInterval(timer);
  }, []);
  return components;
}

// Assemble > Exploded views: named views of the assembly taken apart, each with its own steps (gap audit AS-140 to AS-142). Only the 3D view
// moves; what is built, checked and exported stays together. Closing the panel puts the parts back.
export default function ExplodedPanel({ sourcePath, tools, onClose, fail, target, builtSteps, onBuiltSteps }) {
  const float = useFloatingPanel('exploded');   // moved by its header, folded to it (floatingPanel.jsx)
  const views = tools.document?.explodedViews || [];
  const [name, setName] = useState(target?.view || views[0]?.name || ''), [ask, setAsk] = useState(null), [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(Infinity), [playing, setPlaying] = useState(false), [drag, setDrag] = useState(null), [selected, setSelected] = useState([]);
  const components = useComponents();
  const view = views.find(row => row.name === name) || views[0] || null, count = view?.steps.length || 0;
  const shown = view && drag?.step ? withStep(view, drag.index, drag.step) : view;
  const at = drag?.index != null ? drag.index + 1 : progress;
  const state = useMemo(() => (shown ? explode(shown, components, at) : { matrices: new Map(), trails: [] }), [shown, components, at]);
  useEffect(() => { fire('mt-body-pose', { poses: posesOf(state.matrices) }); fire('mt-motion-overlay', { trails: state.trails }); }, [state]);
  useEffect(() => () => { fire('mt-view-command', { action: 'view:move-triad-stop' }); fire('mt-body-pose', { poses: null }); fire('mt-motion-overlay', { trails: null }); }, []);
  useEffect(() => {      // the parts clicked in the 3D view
    const on = event => { const ids = new Set(event.detail?.ids || []); setSelected([...new Set(components.filter(body => ids.has(body.id) && body.part).map(body => body.part))]); };
    window.addEventListener('mt-scene-selection', on);
    return () => window.removeEventListener('mt-scene-selection', on);
  }, [components]);
  useEffect(() => {
    if (!playing) return undefined;
    let frame = 0, start = 0;
    const turn = now => {
      start ||= now;
      const done = Math.min(count, (now - start) / 1000 / SECONDS_A_STEP);
      setProgress(done);
      if (done >= count) { setPlaying(false); setProgress(Infinity); } else frame = requestAnimationFrame(turn);
    };
    frame = requestAnimationFrame(turn);
    return () => cancelAnimationFrame(frame);
  }, [playing, count]);
  const run = async (command, params) => { setBusy(true); try { return await tools.run(command, params); } catch (failure) { fail([failure.message]); return null; } finally { setBusy(false); } };
  const save = (next, was) => run('explode.save', { view: next, ...(was ? { was } : {}) });
  const create = async (steps = []) => { const next = { name: freeName(views), trails: true, steps }; if (await save(next)) setName(next.name); };
  const auto = async () => { const made = await run('explode.auto', { distance: 50 }); if (made?.view) setName(made.view.name); };

  // a drag of the triad: the step while it runs, written when it is let go. `index` null: a new step of the parts selected
  const grab = (index, parts) => {
    const before = index == null ? state.matrices : explode(view, components, index).matrices, middle = middleOf(components, before, parts);
    const body = components.find(row => row.box && parts.some(part => part === row.part || part === row.part.split('#')[0]));
    if (!body || !middle) { fail(['None of these parts is shown in the 3D view.']); return; }
    const first = index == null ? null : stepMatrix(view.steps[index], middle);
    setPlaying(false); setProgress(Infinity); setDrag({ index, parts, middle, first, step: index == null ? null : view.steps[index] });
    window.setTimeout(() => fire('mt-view-command', { action: 'view:move-triad', id: body.id, explode: true }), 60);      // after the steps behind it have closed
  };
  const live = useRef(null);
  live.current = async ({ matrix, done }) => {
    if (!drag) return;
    const trail = drag.index != null && view.steps[drag.index].trail === false ? { trail: false } : {};
    const total = drag.first ? [0, 1, 2].map(i => [0, 1, 2, 3].map(j => matrix[i][0] * drag.first[0][j] + matrix[i][1] * drag.first[1][j] + matrix[i][2] * drag.first[2][j] + (j === 3 ? matrix[i][3] : 0))) : matrix;
    const step = { ...stepFromDrag(total, drag.parts, drag.middle), ...trail };
    if (!done) { setDrag(current => current && { ...current, step }); return; }
    if (step.move.some(Boolean) || step.turn) await (view ? save(withStep(view, drag.index, step)) : create([step]));
    setDrag(null);
  };
  useEffect(() => { const on = event => live.current(event.detail); window.addEventListener('mt-explode-drag', on); return () => window.removeEventListener('mt-explode-drag', on); }, []);
  const change = (index, part) => save(withStep(view, index, { ...view.steps[index], ...part }));
  const missing = step => components.length > 0 && !components.some(body => body.part && step.parts.some(part => part === body.part || part === body.part.split('#')[0]));

  return <aside ref={float.ref} style={float.style} className={`analysis-panel exploded-panel ${float.className}`} role="dialog" aria-label="Exploded views">
    <div className="analysis-heading" {...float.grip}>
      {views.length ? <select aria-label="Exploded view" value={view?.name} onChange={event => { setName(event.target.value); setProgress(Infinity); setPlaying(false); setDrag(null); }}>{views.map(row => <option key={row.name}>{row.name}</option>)}</select> : <strong style={{ flex: 1 }}>Exploded views</strong>}
      <button type="button" className="icon-button" title="New exploded view" aria-label="New exploded view" disabled={busy} onClick={() => create()}><Plus size={15} /></button>
      {view && <button type="button" className="icon-button" title={`Delete ${view.name}`} aria-label={`Delete ${view.name}`} disabled={busy} onClick={() => run('explode.delete', { name: view.name })}><Trash2 size={14} /></button>}
      {float.foldButton}
      <button type="button" className="icon-button" title="Close and put the parts back" aria-label="Close" onClick={onClose}><X size={15} /></button>
    </div>
    <div className="analysis-body">
      <p className="dialog-hint">Only the picture changes: checks and exports use the parts together.</p>
      {!views.length && <div className="p6-buttons"><button type="button" className="button primary" disabled={busy} onClick={auto}>Make one from the mates</button></div>}
      {view && <>
        <div className="exploded-bar">
          <button type="button" className="button" disabled={!count} onClick={() => { if (!playing) setDrag(null); setPlaying(!playing); }}>{playing ? <Pause size={13} /> : <Play size={13} />}{playing ? 'Stop' : 'Play'}</button>
          <FilmButton compact name={view.name} seconds={count * SECONDS_A_STEP} before={() => { setDrag(null); setPlaying(false); }} after={() => setProgress(Infinity)} fail={message => fail([message])} show={t => setProgress(Math.min(count, t / SECONDS_A_STEP))} />
          <input type="range" aria-label="How far it is taken apart" min="0" max={count} step="0.01" disabled={!count} value={Math.min(progress, count)} onChange={event => { setPlaying(false); setProgress(Number(event.target.value)); }} />
          <button type="button" className="button" disabled={busy} onClick={() => setAsk({ title: 'Rename exploded view', value: view.name, confirmLabel: 'Rename', onSubmit: async text => { setAsk(null); if (await save({ ...view, name: text }, view.name)) setName(text.trim()); } })}>Rename</button>
        </div>
        <label className="model-files-check"><input type="checkbox" checked={view.trails !== false} disabled={busy} onChange={event => save({ ...view, trails: event.target.checked })} /> Trails</label>
        <ol className="exploded-steps">{view.steps.map((step, index) => <li key={index} className={drag?.index === index ? 'selected' : ''}>
          <div><strong title={step.parts.join(', ')}>{step.parts.join(', ')}</strong>
            <button type="button" className="icon-button" title="Drag it in the 3D view" aria-label={`Drag step ${index + 1}`} disabled={busy} onClick={() => grab(index, step.parts)}><Move3d size={13} /></button>
            <button type="button" className="icon-button" title="Earlier" aria-label={`Move step ${index + 1} up`} disabled={busy || !index} onClick={() => save(movedStep(view, index, -1))}><ArrowUp size={13} /></button>
            <button type="button" className="icon-button" title="Later" aria-label={`Move step ${index + 1} down`} disabled={busy || index === count - 1} onClick={() => save(movedStep(view, index, 1))}><ArrowDown size={13} /></button>
            <button type="button" className="icon-button" title="Delete this step" aria-label={`Delete step ${index + 1}`} disabled={busy} onClick={() => save(withoutStep(view, index))}><Trash2 size={13} /></button></div>
          {missing(step) && <small role="alert">Not in the 3D view now</small>}
          <div className="exploded-values">{['X', 'Y', 'Z'].map((axis, i) => <Amount key={axis} label={`${axis} mm`} value={(drag?.index === index ? drag.step : step).move[i]} disabled={busy} onCommit={value => change(index, { move: step.move.map((v, j) => (j === i ? value : v)) })} />)}
            <Amount label="Turn °" value={(drag?.index === index ? drag.step : step).turn || 0} disabled={busy} onCommit={value => change(index, { turn: value, axis: step.axis || AXES.Z })} />
            {Boolean(step.turn) && <label><span>About</span><select aria-label={`Step ${index + 1} turns about`} value={axisName(step.axis)} disabled={busy} onChange={event => change(index, { axis: AXES[event.target.value] })}>{Object.keys(AXES).map(key => <option key={key}>{key}</option>)}{axisName(step.axis) === 'own' && <option value="own">its own</option>}</select></label>}
            <label title="The dashed line it leaves"><span>Trail</span><input type="checkbox" checked={step.trail !== false} disabled={busy || view.trails === false} onChange={event => change(index, { trail: event.target.checked })} /></label></div>
        </li>)}</ol></>}
      <p className="dialog-hint">{drag && drag.index == null ? 'Drag the arrows in the 3D view. Letting go adds the step.' : selected.length ? `Selected: ${selected.join(', ')}` : 'Click parts in the 3D view to take them apart.'}</p>
      <div className="p6-buttons"><button type="button" className="button primary" disabled={busy || !selected.length} onClick={() => grab(null, selected)}><Move3d size={14} />Move the selected parts</button></div>
      {builtSteps > 0 && <p className="dialog-hint">{builtSteps} exploded step{builtSteps === 1 ? ' is' : 's are'} built into this model, so checks and exports see {builtSteps === 1 ? 'it' : 'them'} too. <button type="button" className="link-button" disabled={busy} onClick={async () => { const made = await run('explode.take_out', {}); if (made?.view) setName(made.view.name); }}>Turn into a view</button> · <button type="button" className="link-button" onClick={onBuiltSteps}>Show</button></p>}
    </div>
    {ask && <AskDialog {...ask} onCancel={() => setAsk(null)} />}
  </aside>;
}

// One number of a step, written on Enter or when the box is left.
function Amount({ label, value, disabled, onCommit }) {
  const [text, setText] = useState(String(value));
  useEffect(() => { setText(String(value)); }, [value]);
  const commit = () => { const number = Number(text.replace(',', '.')); if (text.trim() && Number.isFinite(number)) { if (number !== value) onCommit(number); } else setText(String(value)); };
  return <label><span>{label}</span><input value={text} inputMode="decimal" disabled={disabled} spellCheck={false} onChange={event => setText(event.target.value)} onBlur={commit}
    onKeyDown={event => { if (event.key === 'Enter') commit(); else if (event.key === 'Escape') setText(String(value)); }} /></label>;
}
