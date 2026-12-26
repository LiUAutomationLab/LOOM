import React, { useEffect, useMemo, useRef, useState } from 'react';
import { BookmarkPlus, Check, Move3d, Redo2, Trash2, Undo2, X } from 'lucide-react';
import { isTextEntry } from '../keybindings.js';
import { listItems, stringsIn } from '../sketch/sketchModel.js';
import { RelationIcon } from '../sketch/RelationIcon.jsx';
import { ValueBox } from '../ValueBox.jsx';
import { runAtMarker } from '../historyMarker.js';
import { circleThrough3D, edgePolylines3D, edges3D, freshName3D, pointNamed, points3D, sketch3DProblems, writeItem3D } from './sketch3dModel.js';
import { TOOLS3D, anchor3D, cancel3D, click3D, constrainPoint3D, delete3D, drag3D, drop3D, finish3D, hint3D, preview3D, redo3D, select3D, setTool3D, startSession3D, toggleLock3D, undo3D, withModel } from './sketch3dSession.js';
import { ANGLE_KINDS, DATUMS, addLink3D, addRelation3D, addSize3D, compact3D, coordinateText, editSize3D, freedomText, holdPoint3D, marks3D, measure3D, offers3D, placed, removeRule3D, ruleSaying, rulesOf, said3D, textOfSize, typeCoordinate } from './sketch3dRules.js';
import { addDatum3D, addOrigin3D, datums3D, heldTo3D, partUnder, planes3D } from './sketch3dDatums.js';
import { builtPlanes } from '../sketchProfiles.js';
import useSketch3DSolve, { measuredOnServer, pickOnPart3D } from './useSketch3DSolve.js';
import './sketch3d.css';
import { inSmallWindow } from '../dialogEscape.js';
import { noteOpenWork, parkSketch3D, parkedSketch3D } from '../openWork.js';
import { t } from '../i18n/index.js';

export const SKETCH3D_CLASS = 'Geometry.Sketches.Sketch3D';
const mm = metres => Number((metres * 1000).toFixed(3));
const LISTS = [['dims', 'dimensions'], ['angles', 'angles'], ['references', 'references'], ['picks', 'picks'], ['planes', 'planes'], ['axes', 'axes'], ['marks', 'marks']];      // the sketch's word and the module's input
const NONE = [];
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

// The radius an arc has now (metres), or NaN.
function radiusOf(model, name) {
  const spots = edges3D(model).find(edge => edge.name === name)?.refs.map(ref => pointNamed(model, ref)?.at) || [];
  return spots.length === 3 && spots.every(Boolean) ? circleThrough3D(...spots)?.radius ?? NaN : NaN;
}

// The interactive 3D sketch editor (SC289), a panel over the 3D view. Ribbon > 3D sketch starts a new one (sketch:sketch3d); Edit on a
// Sketch3D module opens it (sketch:sketch3d-edit). Points go on faces, edges, corners, the work plane or along a locked axis; lines, arcs and
// splines run through them; a point is moved by dragging it or typing its X, Y, Z. OK writes the statements back to the module
// (sketch3d.commit), as the 2D sketch editor's Finish writes a Sketch module.
// Select gives the points and lines that are clicked sizes and relations (SK-108, SK-109) and rounds corners (SK-111); a point put on a part is
// held to that corner, edge or face, and follows it (SK-110). The rules are in sketch3dRules.js, the solving in useSketch3DSolve.js.
export default function Sketch3DEditor({ active = true, moduleTools = null, path = '', wireframe = null, onEditing = () => {} }) {
  const [session, setSession] = useState(() => parkedSketch3D(path)?.session || null), [target, setTarget] = useState(() => parkedSketch3D(path)?.target || null), [hover, setHover] = useState(null), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const [box, setBox] = useState(null), [note, setNote] = useState(''), [waiting, setWaiting] = useState(NONE);      // the value box: { row (a new size) | item, text, title, client, problem }
  const now = useRef(null), shift = useRef(false), marksRef = useRef(NONE), partRef = useRef(null), openRef = useRef(null), takeRef = useRef(null);
  now.current = session;
  const update = change => { if (now.current) { now.current = change(now.current); setSession(now.current); } };      // at once: two clicks in one frame both count
  const parameters = moduleTools?.parameters || NONE, source = moduleTools?.source || '';
  const { answer, problem: unsolved } = useSketch3DSolve({ session, change: update, parameters, path, source, active });
  partRef.current = { wireframe, source, path, name: target?.name };
  const partAt = snap => partUnder(partRef.current.wireframe, partRef.current.source, partRef.current.name, snap);      // { solid } or { why }
  // The server builds the part for the first click on it: until it answers the panel says so
  const asked = async (what, solid, answer) => { const row = { what, solid }; setWaiting(rows => [...rows, row]); try { return await answer; } finally { setWaiting(rows => rows.filter(other => other !== row)); } };
  const hold = async (name, pick) => {      // a point put on a part is held there, so it follows the part; where it cannot be, that is said at once
    const { solid, why } = partAt(pick.snap), at = pointNamed(now.current.model, name)?.at;
    if (!at || heldTo3D(now.current.model).has(name) || now.current.model.items.some(item => item.t === 'rule' && ['online', 'midpoint', 'coincident', 'fix'].includes(item.word) && item.refs[0] === name)) return;
    if (!solid) { setNote(`${name} is not held: ${why}.`); return; }
    if (pick.snap.origin) { update(current => ({ ...current, model: addOrigin3D(current.model, 'corner', solid, pick.snap.origin, freshName3D, name)[0] })); return; }
    const found = await asked(name, solid, pickOnPart3D(solid, at, pick.snap, partRef.current)), there = now.current && pointNamed(now.current.model, name);
    if (!found && there) setNote(`${name} is not held: no corner, edge or face of ${solid} was found there.`);
    if (!found || !there || placed(there) || Math.hypot(...there.at.map((value, axis) => value - at[axis])) > 1e-3) return;
    update(current => ({ ...current, model: holdPoint3D(current.model, name, found.snap, solid, found.answer, freshName3D) }));
  };
  const selectPart = async pick => {      // Shift and a click on a part: its edge or face joins the selection, to measure from or hold to
    const { solid, why } = partAt(pick.snap), kind = pick.snap.kind === 'face' ? 'face' : 'edge';
    if (solid && pick.snap.origin) {      // a joint origin: its axis
      update(current => { const [model, name] = addOrigin3D(current.model, 'edge', solid, pick.snap.origin, freshName3D); return current.selected.includes(name) ? current : select3D({ ...current, model }, name, true); });
      return;
    }
    const found = solid && await asked(`The ${kind}`, solid, pickOnPart3D(solid, pick.at, { ...pick.snap, kind }, partRef.current));
    if (!found) { setNote(solid ? `No ${kind} of ${solid} was found there.` : `It cannot be used here: ${why}.`); return; }
    update(current => { const [model, name] = addLink3D(current.model, found.kind, solid, found.answer, freshName3D); return current.selected.includes(name) ? current : select3D({ ...current, model }, name, true); });
  };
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
      if (command === 'sketch3d') { setTarget({ name: null }); setSession(startSession3D([])); setProblem(''); setNote(''); setBox(null); }
      else if (command === 'sketch3d-edit') {
        const module = moduleTools?.modules.find(row => row.name === name);
        if (!module) return;
        const lists = Object.fromEntries(LISTS.map(([key, list]) => [key, listItems(module.bindings?.[list])]));
        setTarget({ name, lists: LISTS.filter(([key]) => lists[key].length).map(([, list]) => list) });
        setSession(startSession3D(stringsIn(module.bindings?.entities), { lists: { ...lists, parameters: moduleTools.parameters || [] } })); setProblem(''); setNote(''); setBox(null);
      }
    };
    window.addEventListener('mt-sketch-command', onCommand);
    return () => window.removeEventListener('mt-sketch-command', onCommand);
  }, [active, moduleTools]);
  useEffect(() => { onEditing(session ? target?.name || '' : null); }, [session ? target?.name || '' : null]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Another tab in front, or the Code view in this one: the sketch stays as it is, and is there again on the way back. It was thrown away.
  const targetNow = useRef(null), pathNow = useRef(path); targetNow.current = target;
  useEffect(() => { if (!active) { setHover(null); setBox(null); } }, [active]);
  useEffect(() => { if (pathNow.current !== path) { noteOpenWork(pathNow.current, '3d', ''); pathNow.current = path; setSession(null); setBox(null); } }, [path]);
  useEffect(() => { parkSketch3D(path, null); return () => { if (now.current) parkSketch3D(path, { session: now.current, target: targetNow.current }); }; }, [path]);
  useEffect(() => { noteOpenWork(path, '3d', session?.history.length ? target?.name ? `The 3D sketch ${target.name}` : 'The new 3D sketch' : ''); }, [Boolean(session?.history.length), target?.name, path]);
  const planes = useMemo(() => session ? planes3D(source, target?.name, builtPlanes(wireframe)) : NONE, [Boolean(session), source, wireframe, target?.name]);   // eslint-disable-line react-hooks/exhaustive-deps
  const take = (kind, output, add = true) => {      // a work plane, an axis, a point or a joint origin of the model joins the selection
    const [solid, origin] = kind === 'origin' ? output.split(/ (.*)/s) : [];
    update(current => {
      const [model, name] = origin ? addOrigin3D(current.model, 'corner', solid, origin, freshName3D) : addDatum3D(current.model, kind, output, freshName3D), point = kind === 'spot' || kind === 'origin';
      return add && current.selected.includes(name) ? current : select3D(point ? withModel(current, model) : { ...current, model }, name, add);
    });
  };
  takeRef.current = take;
  useEffect(() => {   // what the view draws
    if (!session || !active) { fire('mt-sketch3d-state', { on: false }); return; }
    const model = session.model, solved = answer?.solved ? answer : null, runs = solved?.samples || {}, corners = solved?.corners || [];
    const wrong = new Set([...(answer && !answer.solved ? answer.culprits || answer.failed || [] : []), ...(answer?.redundant || [])].map(text => ruleSaying(model, text)).filter(Boolean));
    marksRef.current = marks3D(model, parameters, runs, corners);
    const smooth = !session.dragFrom, edges = edgePolylines3D(model).map(row => ({ name: row.name, points: smooth && runs[row.name]?.length > 1 ? runs[row.name] : row.points }));
    const held = heldTo3D(model), links = model.items.filter(item => item.t === 'link' && session.selected.includes(item.name) && item.run?.length > 1).map(item => ({ name: item.name, points: item.run }));
    const lines = [...edges, ...(smooth ? corners.map(corner => ({ name: null, points: corner.run })) : []), ...links];
    fire('mt-sketch3d-state', { on: true, marks: marksRef.current.map(({ item, ...mark }) => ({ ...mark, selected: item === session.rule, bad: wrong.has(item) })), names: lines.map(row => row.name), tool: session.tool, lock: session.lock, plane: session.plane, planes, planeAt: session.planeAt, anchor: anchor3D(session), selected: session.selected,
      points: points3D(session.model).map(point => ({ name: point.name, at: point.at, held: held.has(point.name) })), lines: lines.map(row => row.points),
      preview: preview3D(session, hover?.at) });
  }, [session, hover, active, answer, parameters, planes]);
  useEffect(() => () => fire('mt-sketch3d-state', { on: false }), []);
  useEffect(() => {   // the view's picks
    if (!session) return undefined;
    const onPick = event => {
      const pick = event.detail || {};
      if (pick.type === 'hover') setHover(pick.at ? pick : null);
      else if (pick.type === 'click') {
        const before = now.current, mark = marksRef.current[pick.mark]?.item || null;
        if (!before) return;
        setBox(null); setNote('');
        if (pick.datum && !mark && !pick.point && !pick.edge) { takeRef.current('plane', pick.datum, shift.current); return; }
        if (before.tool === 'select' && shift.current && !mark && !pick.point && !pick.edge && pick.snap?.objectId) { selectPart(pick); return; }
        update(current => click3D(current, { ...pick, mark }, { shift: shift.current }));
        const made = before.tool !== 'select' && !pick.point && points3D(now.current.model).find(point => !pointNamed(before.model, point.name));
        if (made && pick.snap?.objectId) hold(made.name, pick);
      }
      else if (pick.type === 'drag' && pick.point) { setHover(pick); update(current => drag3D(current, pick.point, pick.at)); }
      else if (pick.type === 'drop' && pick.point) { setNote(''); update(current => drop3D(current, pick.point, pick.at)); if (pick.snap?.objectId) hold(pick.point, pick); }
      else if (pick.type === 'double') {
        const item = marksRef.current[pick.mark]?.item;
        if (item && item.t !== 'rule') openRef.current({ item }, pick.client); else update(current => finish3D(current));
      }
    };
    window.addEventListener('mt-sketch3d-pick', onPick);
    return () => window.removeEventListener('mt-sketch3d-pick', onPick);
  }, [Boolean(session)]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // keys: Esc, Enter, Delete, X/Y/Z locks, the tools, undo and redo
    if (!session || !active) return undefined;
    const keys = event => {
      shift.current = event.shiftKey;
      if (event.type !== 'keydown' || isTextEntry(event.target) || inSmallWindow(event.target)) return;
      const key = event.key.toLowerCase(), ctrl = event.ctrlKey || event.metaKey;
      let handled = true;
      if (ctrl && key === 'z') update(undo3D);
      else if (ctrl && key === 'y') update(redo3D);
      else if (ctrl) handled = false;
      else if (key === 'escape') update(current => current.drawing.length || current.selected.length ? cancel3D(current) : current);
      else if (key === 'enter') update(current => finish3D(current));
      else if (key === 'd' && now.current.tool === 'select' && offers3D(now.current.model, now.current.selected).sizes.length) openRef.current({ row: offers3D(now.current.model, now.current.selected).sizes[0] });
      else if (key === 'delete' || key === 'backspace') update(delete3D);
      else if (key === 'x' || key === 'y' || key === 'z') update(current => toggleLock3D(current, key));
      else if ({ p: 'point', l: 'line', a: 'arc', s: 'spline', v: 'select' }[key]) { const tool = { p: 'point', l: 'line', a: 'arc', s: 'spline', v: 'select' }[key]; update(current => setTool3D(current, tool)); }
      else handled = false;
      if (handled) { event.preventDefault(); event.stopImmediatePropagation(); }
    };
    window.addEventListener('keydown', keys, true); window.addEventListener('keyup', keys, true);
    return () => { window.removeEventListener('keydown', keys, true); window.removeEventListener('keyup', keys, true); };
  }, [Boolean(session), active]);   // eslint-disable-line react-hooks/exhaustive-deps
  const openSize = ({ row, item }, client = null) => {      // the value box: the size there is, or the one measured now
    const model = now.current.model, shown = row && (row.kind === 'fillet' ? 0.005 : measure3D(model, row, row.kind === 'radius' ? radiusOf(model, row.refs[0]) : null));
    const text = item ? textOfSize(model, item) : !Number.isFinite(shown) ? '' : ANGLE_KINDS.includes(row.kind) ? `${Number((shown * 180 / Math.PI).toFixed(3))} deg` : `${mm(shown)} mm`;
    const opened = { row, item, text, client, driven: Boolean(item?.driven), called: item?.called || '', title: row ? row.label : said3D(model, item, parameters) };
    setBox(opened);
    if (row && !text && row.kind !== 'fillet') measuredOnServer(model, row, parameters, partRef.current).then(value => Number.isFinite(value) && setBox(current => current === opened ? { ...current, text: `${mm(value)} mm` } : current));
  };
  openRef.current = openSize;
  const acceptSize = () => {
    const model = now.current.model, made = box.row ? addSize3D(model, { ...box.row, driven: box.driven, called: box.called }, box.text, parameters, freshName3D) : editSize3D(model, box.item, box.text, parameters, box.driven, box.called);
    if (made.problem) { setBox({ ...box, problem: made.problem }); return; }
    update(current => withModel(current, made.model, { rule: null })); setBox(null);
  };
  if (!session || !active) return null;
  const free = freedomText(session.model, answer), offers = session.tool === 'select' ? offers3D(session.model, session.selected) : { sizes: [], relations: [] };
  const datums = session.tool === 'select' ? datums3D(source, target?.name, wireframe) : NONE, heldTo = selected3D => heldTo3D(session.model).get(selected3D);
  const rules = rulesOf(session.model), chosen = new Set([...session.selected, ...edges3D(session.model).filter(edge => session.selected.includes(edge.name)).flatMap(edge => edge.refs)]);
  const about = session.selected.length ? rules.filter(item => item.refs.some(ref => chosen.has(ref))) : rules;
  const twice = answer?.redundant?.length ? ruleSaying(session.model, answer.redundant[0]) : null;
  const inTheWay = (answer && !answer.solved && answer.culprits || []).map(text => ruleSaying(session.model, text)).filter(Boolean).slice(0, 2).map(item => `"${said3D(session.model, item, parameters)}"`);
  const solverSays = unsolved || (inTheWay.length ? `These cannot all be met. Take out or change ${inTheWay.join(' or ')}.` : answer?.message) || (twice ? `"${said3D(session.model, twice, parameters)}" repeats the others. Take it out.` : '');
  const problems = [...sketch3DProblems(session.model), ...(solverSays ? [solverSays] : [])], selected = session.selected.length === 1 ? pointNamed(session.model, session.selected[0]) : null;
  const close = () => { setSession(null); setHover(null); setProblem(''); setBox(null); };
  const ok = async () => {
    if (!moduleTools) { setProblem('Open the model in its own tab to save the 3D sketch.'); return; }
    setBusy(true); setProblem('');
    try {
      const out = compact3D(session.model, writeItem3D), lists = Object.fromEntries(LISTS.map(([, list]) => [list, out[list]]).filter(([list, rows]) => rows.length || target?.lists?.includes(list)));
      if (target?.name) await moduleTools.run('sketch3d.commit', { entities: out.entities, ...lists, name: target.name });
      else await runAtMarker(moduleTools, 'sketch3d.commit', { entities: out.entities, ...lists });      // after the History marker, which then moves onto the new sketch
      close();
    } catch (failure) { setProblem(failure.message || String(failure)); }
    setBusy(false);
  };
  const typed = (axis, text) => {
    if (!selected || text.trim() === (coordinateText(session.model, selected, axis) ?? String(mm(selected.at[axis])))) return;
    const made = typeCoordinate(session.model, selected.name, axis, text, parameters);      // a number, or an expression that holds it
    setNote(made.problem || '');
    if (made.model) update(current => withModel(current, made.model));
  };
  const valueBox = box && <ValueBox className={`sketch3d-box${box.client ? ' at-mark' : ''}`} style={box.client ? { left: Math.min(box.client[0] + 12, window.innerWidth - 250), top: Math.min(box.client[1] + 12, window.innerHeight - 110) } : undefined}
    title={box.title} label={t('Value')} value={box.text} onChange={text => setBox({ ...box, text, problem: '' })} onAccept={acceptSize} onCancel={() => setBox(null)}>{(box.row?.kind || box.item?.t) !== 'fillet' && <label className="sketch3d-measure"><input type="checkbox" checked={Boolean(box.driven)} onChange={event => setBox({ ...box, driven: event.target.checked, problem: '' })} />{t('Driven (only measured)')}</label>}{box.driven && <label className="sketch3d-measure" title={t('A later step reads it by this name, as in route.sizes.gap')}>{t('Name')}<input type="text" aria-label={t('Name of the size')} placeholder="none" value={box.called} onChange={event => setBox({ ...box, called: event.target.value, problem: '' })} onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); acceptSize(); } else if (event.key === 'Escape') { event.stopPropagation(); setBox(null); } }} /></label>}{box.problem && <small className="sketch3d-wrong">{box.problem}</small>}</ValueBox>;
  return <>{box?.client && valueBox}<div className="sketch3d-panel" role="dialog" aria-label={t('3D sketch')}>
    <div className="sketch3d-head"><Move3d size={15} /><b>{target?.name ? t('3D sketch {name}', { name: target.name }) : t('New 3D sketch')}</b>
      <button type="button" className="icon-button" title={t('Undo (Ctrl+Z)')} aria-label={t('Undo')} disabled={!session.history.length} onClick={() => update(undo3D)}><Undo2 size={14} /></button>
      <button type="button" className="icon-button" title={t('Redo (Ctrl+Y)')} aria-label={t('Redo')} disabled={!session.future.length} onClick={() => update(redo3D)}><Redo2 size={14} /></button>
      <button type="button" className="icon-button" title={t('Checkpoint sketch: keep it as it is now')} aria-label={t('Checkpoint sketch')} disabled={busy} onClick={() => fire('mt-action', { action: 'manage:checkpoint' })}><BookmarkPlus size={14} /></button></div>
    <div className="sketch3d-tools" role="radiogroup" aria-label={t('Tool')}>{TOOLS3D.map(([id, label]) => <button key={id} type="button" role="radio" aria-checked={session.tool === id} className={session.tool === id ? 'on' : ''}
      title={`${label} (${{ select: 'V', point: 'P', line: 'L', arc: 'A', spline: 'S' }[id]})`} onClick={() => update(current => setTool3D(current, id))}>{label}</button>)}</div>
    <div className="sketch3d-row"><span>{t('Work plane')}</span><select aria-label={t('Work plane')} value={session.plane} onChange={event => { const plane = event.target.value; update(current => ({ ...current, plane })); }}>
      <option value="XY">{t('XY (flat)')}</option><option value="XZ">{t('XZ (front)')}</option><option value="YZ">{t('YZ (side)')}</option><option value="view">{t('Facing the view')}</option></select></div>
    <div className="sketch3d-row"><span>{t('Lock to axis')}</span><div className="sketch3d-axes">{['x', 'y', 'z'].map(axis => <button key={axis} type="button" aria-pressed={session.lock === axis} className={`axis-${axis}${session.lock === axis ? ' on' : ''}`}
      title={t('Keep moves and new points along {value} ({value2} key)', { value: axis.toUpperCase(), value2: axis.toUpperCase() })} onClick={() => update(current => toggleLock3D(current, axis))}>{axis.toUpperCase()}</button>)}</div></div>
    <p className="sketch3d-hint">{hint3D(session)}</p>
    {session.tool === 'select' && (session.selected.length > 0 || offers.sizes.length > 0) && <div className="sketch3d-offers">
      {session.selected.length > 0 && <div className="sketch3d-with" role="group" aria-label={t('Selection')}><b>{session.selected.join(', ')}</b><span>with</span>{DATUMS.map(name => <button key={name} type="button" aria-pressed={session.selected.includes(name)}
        className={session.selected.includes(name) ? 'on' : ''} title={name === 'O' ? t('The origin') : name.length === 1 ? t('The {name} axis', { name: name }) : t('The {name} plane', { name: name })} onClick={() => update(current => select3D(current, name, true))}>{name}</button>)}</div>}
      {offers.sizes.length > 0 && <div className="sketch3d-tools" role="group" aria-label={t('Sizes')}>{offers.sizes.map(row => <button key={row.label} type="button" title={t('{label}: type its size', { label: row.label })} onClick={() => openSize({ row })}>{row.label}</button>)}</div>}
      {offers.relations.length > 0 && <div className="sketch3d-tools" role="group" aria-label={t('Relations')}>{offers.relations.map(row => <button key={row.label} type="button" title={row.label} aria-label={row.label} onClick={() => update(current => withModel(current, addRelation3D(current.model, row, freshName3D)))}><RelationIcon name={row.icon} size={14} />{row.label}</button>)}</div>}
    </div>}
    {session.tool === 'select' && datums.length > 0 && <label className="sketch3d-row"><span>{t('From model')}</span><select aria-label={t('From the model')} title={t('A work plane, an axis, a point or a joint origin of the model to hold the sketch to')} value="" onChange={event => {
      const [kind, output] = event.target.value.split(/ (.*)/s);
      if (output) take(kind, output);
    }}><option value="">{t('Plane, axis or point')}</option>{datums.map(group => <optgroup key={group.label} label={group.label}>{group.rows.map(row => <option key={row.output} value={`${row.kind} ${row.output}`}>{row.label || row.output.split('.')[0]}</option>)}</optgroup>)}</select></label>}
    {box && !box.client && valueBox}
    <p className="sketch3d-snap" role="status">{hover?.at ? `${hover.snap?.label || ''} · ${hover.at.map(mm).join(', ')} mm` : t('Move the mouse over the model')}</p>
    {points3D(session.model).length > 0 && <label className="sketch3d-row">{t('Edit point')}<select aria-label={t('Edit point')} value={selected?.name || ''} onChange={event => {
      const name = event.target.value; update(current => ({ ...setTool3D(current, 'select'), selected: name ? [name] : [] }));
    }}><option value="">{t('Choose a point')}</option>{points3D(session.model).map(p => <option key={p.name}>{p.name}</option>)}</select></label>}
    {selected && <><label className="sketch3d-row">{t('Relationship')}<select aria-label={t('Point relationship')} value={selected.direction || ''} onChange={event => {
      const direction = event.target.value; update(current => constrainPoint3D(current, selected.name, direction, selected.anchor || '@origin'));
    }}><option value="">{t('Free')}</option>{['X','Y','Z','XY','XZ','YZ'].map(dir => <option key={dir} value={dir}>{dir.length === 1 ? t('Along axis') : t('On plane')} {dir}</option>)}</select></label>
    {selected.direction && <label className="sketch3d-row">{t('Through')}<select aria-label={t('Relationship reference')} value={selected.anchor} onChange={event => {
      const anchor = event.target.value; update(current => constrainPoint3D(current, selected.name, selected.direction, anchor));
    }}><option value="@origin">{t('Origin')}</option>{points3D(session.model).slice(0, points3D(session.model).indexOf(selected)).map(p => <option key={p.name}>{p.name}</option>)}</select></label>}</>}
    {selected && <div className="sketch3d-point" aria-label={t('Point {name}', { name: selected.name })}><b>{selected.name}</b>{['X', 'Y', 'Z'].map((label, axis) => <label key={label}><span>{label}</span>
      <input type="text" disabled={Boolean(placed(selected) || (selected.direction && !selected.direction.includes(label)))} title={coordinateText(session.model, selected, axis) || undefined} aria-label={t('{label} of {name} in mm', { label: label, name: selected.name })}
        key={`${selected.name}${axis}${selected.at[axis]}${selected.words?.[axis] || ''}`} defaultValue={coordinateText(session.model, selected, axis) ?? mm(selected.at[axis])}
        onBlur={event => typed(axis, event.target.value)} onKeyDown={event => { if (event.key === 'Enter') typed(axis, event.target.value); }} /></label>)}<small>mm</small></div>}
    {selected && <p className={`sketch3d-held${heldTo(selected.name) ? ' on' : ''}`}>{heldTo(selected.name) ? t('Held to {value}', { value: heldTo(selected.name) }) : waiting.some(row => row.what === selected.name) ? t('Not held yet') : t('Not held to a part')}</p>}
    <p className="sketch3d-count">{points3D(session.model).length} {t('points ·')} {edges3D(session.model).length} {t('edges ·')} <span className={`sketch3d-free ${free.tone}`} role="status">{free.text}</span></p>
    {about.length > 0 && <details className="sketch3d-rules" open><summary>{session.selected.length ? t('{length} of {length2}', { length: about.length, length2: rules.length }) : rules.length} {rules.length === 1 ? t('size or relation') : t('sizes and relations')}</summary><ul>{about.map((item, index) => <li key={index} className={item === session.rule ? 'on' : ''}>
      <button type="button" className="sketch3d-said" title={item.t === 'rule' ? undefined : t('Change the value')} onClick={() => { update(current => ({ ...current, rule: item, selected: [] })); if (item.t !== 'rule') openSize({ item }); }}>{item.t === 'rule' && <RelationIcon name={item.word} size={13} />}{said3D(session.model, item, parameters)}</button>
      <button type="button" className="icon-button" title={t('Remove')} aria-label={t('Remove {value}', { value: said3D(session.model, item, parameters) })} onClick={() => { setBox(null); update(current => withModel(current, removeRule3D(current.model, item), { rule: null })); }}><X size={12} /></button></li>)}</ul></details>}
    <div className="sketch3d-foot">
    {waiting.length > 0 && <p className="sketch3d-note" role="status">{waiting.map(row => row.what).join(', ')}{t(': looking on')} {waiting.at(-1).solid} ...</p>}
    {note && <p className="sketch3d-note warn" role="status">{note}</p>}
    {(answer?.notes || []).slice(0, 2).map(text => <p key={text} className="sketch3d-note">{text}</p>)}
    {(problem || problems.length > 0) && <ul className="sketch3d-problems">{problem && <li>{problem}</li>}{problems.slice(0, 3).map(text => <li key={text}>{text}</li>)}</ul>}
    <div className="sketch3d-actions">
      <button type="button" className="button" title={t('Remove what is selected (Delete)')} disabled={!session.selected.length && !session.rule} onClick={() => update(delete3D)}><Trash2 size={13} />{t('Delete')}</button>
      <span />
      <button type="button" className="button" onClick={close}><X size={13} />{t('Cancel')}</button>
      <button type="button" className="button primary" title={waiting.length ? t('Waiting for the place on the part') : undefined} disabled={busy || waiting.length > 0 || problems.some(text => !text.includes('kept as typed') && !text.includes('repeats the others'))} onClick={ok}><Check size={13} />OK</button>
    </div></div>
  </div></>;
}
