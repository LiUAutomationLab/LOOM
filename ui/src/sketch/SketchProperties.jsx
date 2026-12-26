import React, { useLayoutEffect, useRef, useState } from 'react';
import { renameSize, sizeBody, sizeName, sizeRows } from './sketchSizes.js';
import { keepSizeName } from './sizeName.js';
import { polygonOf, setSides, sidesOf } from './sketchShapeEdit.js';
import { wordsValue } from './sketchWords.js';
import { X } from 'lucide-react';
import { RelationIcon } from './RelationIcon.jsx';
import { DIM_WORDS } from './sketchDimBox.js';      // one glossary for the measures (audit SK-054)
import { withPrefix } from '../expressionHints.js';
import { angleNumber, displayUnit, lengthNumber, parseLength } from '../format.js';
import { ORIGIN, curveFixed, heldByCurve, setCurveFixed, addRule, angleOf, dimensionText, evalAngle, evalCount, dimsOf, edgesOf, equalAll, evalDimension, measure, mergePoints, movePoint, moveTyped, pairDimension, pointAt, pointsOf, readDegrees, removeRule, ruleEach, rulesOf, setAngle, setDimension, setFixed, setSize, isConstruction, setConstruction, setEllipse, profileEdges } from './sketchModel.js';
import { t } from '../i18n/index.js';

// What is selected in the sketch and its numbers, to read and to type into. Every change goes back through `onChange` as a new sketch
// model, the same path the drawing tools use, so the solver, undo and the MT statements stay the one mechanism.
// Audit SK-051 (2026-12-08): every length label carries the document's unit (displayUnit, Document Settings), angles are in degrees (°), and the
// buttons that add a relation are named as the relation is everywhere else (Horizontal, Vertical; they were Level and Upright for two points).
const angleOrCount = (list, text) => (list === 'angles' && /^\s*-?[\d.]+\s*$/.test(text) ? `${text.trim()} deg` : text.trim());
const half = degrees => ((degrees % 180) + 180) % 180;     // a line has no direction, so an angle reads 0 up to 180
// Sizes in the document's units and decimals (audit SK-007, X-002: format.js); a bare number typed is in that unit too.

// A value box. A new value from outside (another point selected, a solve that moved it) replaces the text only while the box is not being
// typed in, and before the paint, so it never lands between a Ctrl+A and the typing (hand build item 41: Ctrl+A then 32 gave 3032, the
// selection lost to a late refresh); a box that had all its text selected keeps it selected. Focus selects the whole value.
function Field({ label, value, onCommit, hint, readOnly, placeholder }) {
  const [text, setText] = useState(value), box = useRef(null), typed = useRef(false);
  useLayoutEffect(() => {
    const input = box.current;
    if (typed.current && document.activeElement === input) return;      // the user's typing wins until Enter, Esc or leaving the box
    const all = input && document.activeElement === input && input.selectionStart === 0 && input.selectionEnd === input.value.length;
    setText(value);
    if (all) requestAnimationFrame(() => input.select());
  }, [value]);
  if (readOnly) return <div className="sp-row"><span>{label}</span><output>{value}</output></div>;
  const commit = () => { const wasTyped = typed.current; typed.current = false; if (text !== value || wasTyped) onCommit(text); };      // typing a value that is already shown still commits it: that pins the measured value as a dimension
  return <label className="sp-row"><span>{label}</span>
    <input ref={box} value={text} spellCheck={false} aria-label={label} title={hint} placeholder={placeholder} onChange={event => { typed.current = true; setText(event.target.value); }} onBlur={commit}
      onFocus={event => { const input = event.target; typed.current = false; input.select(); requestAnimationFrame(() => { if (document.activeElement === input && !typed.current) input.select(); }); }}
      onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); commit(); event.target.blur(); } if (event.key === 'Escape') { event.stopPropagation(); typed.current = false; setText(value); event.target.blur(); } }} /></label>;
}

// A point's Across and Up, edited as one position (hand build item 44): Tab from one box to the other keeps the typing, and the position
// goes to the solver once, with both values, when Enter is pressed or the focus leaves the pair. Applied one box at a time, each used the
// other's old value, so a point held on a circle stopped short and took three or four rounds to get there.
function PointFields({ name, point, readOnly, onApply, display }) {
  const shown = { u: lengthNumber(point.u, display), v: lengthNumber(point.v, display) }, unit = displayUnit(display);
  const [texts, setTexts] = useState(shown), typed = useRef({ u: false, v: false }), pair = useRef(null);
  useLayoutEffect(() => {        // a new position from outside, in a box not being typed in
    setTexts(old => ({ u: typed.current.u ? old.u : shown.u, v: typed.current.v ? old.v : shown.v }));
  }, [shown.u, shown.v]);   // eslint-disable-line react-hooks/exhaustive-deps
  const apply = () => {
    const changed = typed.current.u || typed.current.v;
    typed.current = { u: false, v: false };
    if (changed && (texts.u !== shown.u || texts.v !== shown.v)) onApply(texts.u === shown.u ? null : texts.u, texts.v === shown.v ? null : texts.v);      // null: left as shown, so it keeps its exact value (the box rounds it)
  };
  const box = (axis, label) => <label className="sp-row"><span>{label}</span>
    <input value={texts[axis]} spellCheck={false} aria-label={label} readOnly={readOnly}
      onChange={event => { typed.current[axis] = true; const text = event.target.value; setTexts(old => ({ ...old, [axis]: text })); }}
      onFocus={event => { const input = event.target; input.select(); requestAnimationFrame(() => { if (document.activeElement === input && !typed.current[axis]) input.select(); }); }}
      onBlur={event => { if (!pair.current?.contains(event.relatedTarget)) apply(); }}
      onKeyDown={event => {
        if (event.key === 'Enter') { event.preventDefault(); apply(); event.target.blur(); }
        if (event.key === 'Escape') { event.stopPropagation(); typed.current = { u: false, v: false }; setTexts(shown); event.target.blur(); }
      }} /></label>;
  if (readOnly) return <><div className="sp-row"><span>{t('Across ({unit})', { unit: unit })}</span><output>{shown.u}</output></div><div className="sp-row"><span>{t('Up ({unit})', { unit: unit })}</span><output>{shown.v}</output></div></>;
  return <div className="sp-pair" ref={pair}>{box('u', `Across (${unit})`)}{box('v', `Up (${unit})`)}</div>;
}

function sized2(model, points, kind, text, onChange, onProblem, parameters, unit) {
  const value = dimensionText(withPrefix(text, parameters), unit);
  if (!Number.isFinite(evalDimension(value, parameters))) { onProblem('Use a value like 45 mm, inputs.height, or height = 120 mm.'); return; }
  onProblem(''); onChange(pairDimension(model, points[0], points[1], kind, value));
}

function Rules({ model, kind, name, onChange }) {
  const rules = rulesOf(model, kind, name);
  if (!rules.length) return <p className="sp-none">{t('No relations on it.')}</p>;
  return <ul className="sp-rules">{rules.map(rule => <li key={rule.index}><span className="sp-rule-name">{rule.relation && <RelationIcon name={rule.relation} size={14} />}{rule.label}</span>
    <button type="button" aria-label={t('Remove {label}', { label: rule.label })} title={t('Remove this relation')} onClick={() => onChange(removeRule(model, rule.index))}><X size={12} /></button></li>)}</ul>;
}

export default function SketchProperties({ model, selection, solved, parameters, onChange, onProblem, docked, snap, onSnap, labels = true, onLabels, ellipseAxes, inferenceRadius, onDisplayChange, display }) {
  const unit = displayUnit(display), mm = value => lengthNumber(value, display), deg = degrees => angleNumber(degrees, display);
  const keys = [...selection];
  const one = keys.length === 1 ? keys[0] : null;
  const sized = (edge, text) => {
    const value = dimensionText(withPrefix(text, parameters), unit);
    if (!Number.isFinite(evalDimension(value, parameters))) { onProblem('Use a value like 45 mm, inputs.height, or height = 120 mm.'); return; }
    onProblem(''); onChange(setSize(model, edge, value));
  };
  const turned = (edge, from, typedAngle) => {
    const text = withPrefix(typedAngle, parameters);
    if (!Number.isFinite(readDegrees(text)) && !Number.isFinite(evalAngle(text, parameters))) { onProblem('An angle is like 30, -45 deg, 0.5 rad, tilt = 30 deg (makes a parameter) or inputs.tilt.'); return; }
    onProblem(''); onChange(setAngle(model, edge, from, text));
  };
  const changed = (index, text) => {
    const value = dimensionText(withPrefix(text, parameters), unit);
    if (!Number.isFinite(evalDimension(value, parameters))) { onProblem('Use a value like 45 mm, inputs.height, or height = 120 mm.'); return; }
    onProblem(''); onChange(setDimension(model, index, value));
  };
  const resize = ({ list, index, value, name }, text) => {
    if (text.trim() === value) return;
    if (list === 'words') {      // words a text shows
      const next = withPrefix(text, parameters);
      if (wordsValue(next, parameters) === null) { onProblem('Use words in quotes, or a parameter that holds words.'); return; }
      onProblem(''); onChange({ ...model, words: model.words.map((row, at) => (at === index ? keepSizeName(row, next) : row)) }); return;
    }
    const read = { dims: evalDimension, angles: evalAngle, counts: evalCount }[list], next = list === 'dims' ? dimensionText(withPrefix(text, parameters), unit) : angleOrCount(list, withPrefix(text, parameters));
    if (!Number.isFinite(read(next, parameters))) { onProblem({ dims: 'Use a value like 45 mm, width / 2 or inputs.height.', angles: 'Use an angle like 30 deg or inputs.tilt.', counts: 'Use a whole number like 4.' }[list]); return; }
    onProblem(''); onChange({ ...model, [list]: model[list].map((row, at) => (at === index ? keepSizeName(row, next) : row)) });
  };
  const rename = (list, index, name) => {
    const done = renameSize(model, list, index, name);
    onProblem(done.problem || '');
    if (done.model && done.model !== model) onChange(done.model);
  };
  const sizeNameField = (list, index) => <Field label={t('Name')} value={sizeName(model[list]?.[index])} onCommit={text => { if (text.trim() || sizeName(model[list]?.[index])) rename(list, index, text); }} hint={t('One word, such as width: the sketch and its other sizes read it')} />;
  const ellipseSize = (edge, key, text) => {
    const value = parseLength(text, display);
    if (!(value > 0)) { onProblem(`A half-axis is a length (a bare number is in ${unit}), more than zero.`); return; }
    onProblem(''); onChange(setEllipse(model, edge.name, { [key]: value }));
  };
  const where = (name, u, v) => {
    const here = pointAt(model, name), a = u === null ? here?.u : parseLength(u, display), b = v === null ? here?.v : parseLength(v, display);
    if (!Number.isFinite(a) || !Number.isFinite(b)) { onProblem(`A position is a number in ${unit} (or with its unit, like 12 mm).`); return; }
    const typed = moveTyped(model, name, a, b);     // the rule-linked points move with it; the editor checks the value was reached
    onProblem(''); onChange(typed.model, { drag: typed.targets, reach: { name, at: [a, b] } });
  };
  let body, title = 'Sketch';
  if (one?.startsWith('p:')) {
    const name = one.slice(2), point = pointAt(model, name);
    title = name === ORIGIN ? 'Origin' : `Point ${name}`;
    body = !point ? null : <>
      <PointFields key={name} name={name} point={point} display={display} readOnly={name === ORIGIN || heldByCurve(model, name)} onApply={(u, v) => where(name, u, v)} />
      {point.derived && <p className="sp-note">{t('Made by fillet {fillet}: lines can start here and Coincident joins points to it; it moves with the fillet.', { fillet: point.fillet })}</p>}
      {name !== ORIGIN && !point.derived && <label className="sp-row sp-check"><span>{t('Fixed in place')}</span><input type="checkbox" checked={Boolean(point.fixed)} onChange={event => onChange(setFixed(model, name, event.target.checked))} /></label>}
      <h4>{t('Relations')}</h4><Rules model={model} kind="p" name={name} onChange={onChange} /></>;
  } else if (one?.startsWith('e:')) {
    const edge = edgesOf(model).find(row => row.name === one.slice(2));
    title = edge ? `${{ line: 'Line', axis: 'Centre line', arc: 'Arc', circle: 'Circle', ellipse: 'Ellipse', spline: 'Spline' }[edge.t]} ${edge.name}` : 'Sketch';
    const size = edge ? measure(model, edge) : {};
    body = !edge ? null : <>
      <label className="sp-row sp-check"><span>{t('Fixed curve')}</span><input type="checkbox" checked={curveFixed(model, edge.name)} onChange={event => onChange(setCurveFixed(model, edge.name, event.target.checked))} /></label>
      <fieldset disabled={curveFixed(model, edge.name)} style={{ display: 'contents' }}>
      {size.length !== undefined && <><Field label={t('Length ({unit})', { unit: unit })} value={mm(size.length)} onCommit={text => sized(edge, text)} hint={t('45 mm, inputs.height, or height = 120 mm')} />
        <Field label={t('Angle (°)')} value={deg(half(angleOf(model, edge)))} onCommit={text => turned(edge, null, text)} hint={t('degrees counter-clockwise from the horizontal, like 30 or -45')} /></>}
      {size.radius !== undefined && <Field label={t('Radius ({unit})', { unit: unit })} value={mm(size.radius)} onCommit={text => sized(edge, text)} hint={t('45 mm, inputs.height, or height = 120 mm')} />}
      {polygonOf(model, edge.name) && <Field label={t('Sides')} value={sidesOf(model, polygonOf(model, edge.name))} onCommit={text => { const made = setSides(model, edge.name, text, parameters); onProblem(made.error || ''); if (made.model) onChange(made.model); }} hint={t('3 to 64, or a parameter that holds a whole number')} />}
      {edge.t === 'spline' && <div className="sp-row"><span>{t('Points')}</span><output>{edge.points.length}</output></div>}
      {edge.t === 'ellipse' && <>
        <Field label={t('Half-axis ({unit})', { unit: unit })} value={mm(edge.rx)} onCommit={text => ellipseSize(edge, 'rx', text)} hint={t('half the length along the ellipse\'s turn')} />
        <Field label={t('Half-width ({unit})', { unit: unit })} value={mm(edge.ry)} onCommit={text => ellipseSize(edge, 'ry', text)} hint={t('half the width across it')} />
        <Field label={t('Turn (°)')} value={deg(edge.turn || 0)} onCommit={text => { const d = Number(text); if (!Number.isFinite(d)) { onProblem('A turn is a number of degrees.'); return; } onProblem(''); onChange(setEllipse(model, edge.name, { turn: d })); }} hint="degrees counter-clockwise from the horizontal" /></>}
      </fieldset>
      {edge.t !== 'axis' && <label className="sp-row sp-check" title={t('Construction geometry guides the solver but is not part of the profile')}><span>{t('Construction')}</span>
        <input type="checkbox" checked={isConstruction(model, edge.name)} onChange={event => onChange(setConstruction(model, edge.name, event.target.checked))} /></label>}
      <h4>{t('Relations')}</h4><Rules model={model} kind="e" name={edge.name} onChange={onChange} /></>;
  } else if (one?.startsWith('r:')) {
    const item = model.items[Number(one.slice(2))];
    const rawWord = item?.t === 'raw' ? String(item.text || '').trim().split(/\s+/)[0] : '';      // a line the editor keeps as written (offset, include, intersect...): named by its own first word
    title = item?.t === 'dim' ? 'Dimension' : item?.t === 'fillet' ? `Fillet ${item.name}` : rawWord ? rawWord[0].toUpperCase() + rawWord.slice(1) : 'Relation';
    body = (item?.t === 'dim' || item?.t === 'fillet') && String(item.value).startsWith('#')
      ? <>{sizeNameField('dims', Number(item.value.slice(1)))}
        <Field label={t('Value')} value={sizeBody(model.dims[Number(item.value.slice(1))])} onCommit={text => changed(Number(item.value.slice(1)), text)} hint={t('45 mm, inputs.height, or height = 120 mm')} /></>
      : item?.t === 'dim' && String(item.value).startsWith('@') ? sizeNameField('angles', Number(item.value.slice(1)))
      : <p className="sp-none">{item ? (item.t === 'raw' ? item.text : item.t) : ''}</p>;
  } else if (keys.length > 1) {
    const points = keys.filter(key => key.startsWith('p:')).map(key => key.slice(2));
    const edges = keys.filter(key => key.startsWith('e:')).map(key => edgesOf(model).find(row => row.name === key.slice(2))).filter(Boolean);
    const others = keys.length - points.length - edges.length;
    const act = next => { onProblem(''); onChange(next); };
    const buttons = list => <div className="sp-buttons">{list.map(([label, run, hint]) => <button key={label} type="button" className="button" title={hint} onClick={run}>{label}</button>)}</div>;
    title = `${keys.length} selected`;
    if (points.length >= 2 && !edges.length && !others) {
      title = `${points.length} points`;
      const pair = points.length === 2 ? points.map(name => pointAt(model, name)) : null;
      const allFixed = points.every(name => pointAt(model, name)?.fixed);
      body = <>
        {pair && <>
          <Field label={t('Across ({unit})', { unit: unit })} value={mm(Math.abs(pair[1].u - pair[0].u))} onCommit={text => sized2(model, points, 'dx', text, onChange, onProblem, parameters, unit)} hint={t('45 mm, inputs.height, or height = 120 mm')} />
          <Field label={t('Up ({unit})', { unit: unit })} value={mm(Math.abs(pair[1].v - pair[0].v))} onCommit={text => sized2(model, points, 'dy', text, onChange, onProblem, parameters, unit)} hint={t('45 mm, inputs.height, or height = 120 mm')} />
          <Field label={`${DIM_WORDS.distance} (${unit})`} value={mm(Math.hypot(pair[1].u - pair[0].u, pair[1].v - pair[0].v))} onCommit={text => sized2(model, points, 'distance', text, onChange, onProblem, parameters, unit)} hint={t('45 mm, inputs.height, or height = 120 mm')} /></>}
        <label className="sp-row sp-check"><span>{t('All fixed in place')}</span><input type="checkbox" checked={allFixed} onChange={event => act(points.reduce((m, name) => name === ORIGIN ? m : setFixed(m, name, event.target.checked), model))} /></label>
        {pair && buttons([['Horizontal', () => act(addRule(model, 'horizontal', points)), 'Horizontal relation: the two points at the same height'], ['Vertical', () => act(addRule(model, 'vertical', points)), 'Vertical relation: the two points one above the other'], ['Join', () => act(mergePoints(model, points[0], points[1])), 'Make them one point']])}</>;
    } else if (edges.length >= 2 && !points.length && !others) {
      const lines = edges.every(edge => edge.t === 'line' || edge.t === 'axis'), round = edges.every(edge => edge.t === 'arc' || edge.t === 'circle');
      const names = edges.map(edge => edge.name);
      title = `${edges.length} ${lines ? 'lines' : round ? 'circles and arcs' : 'shapes'}`;
      body = <>
        {edges.length === 2 && lines && <Field label={t('Angle (°)')} value={deg(half(angleOf(model, edges[1], edges[0])))} onCommit={text => turned(edges[1], edges[0], text)} hint={t('from the first line to the second, counter-clockwise')} />}
        {(lines || round) ? buttons([
          ...(lines ? [['Horizontal', () => act(ruleEach(model, 'horizontal', names)), 'Make each line level'], ['Vertical', () => act(ruleEach(model, 'vertical', names)), 'Make each line upright']] : []),
          ...(edges.length === 2 && !lines && edges.every(edge => ['line', 'axis', 'arc', 'circle'].includes(edge.t)) ? [['Tangent', () => act(addRule(model, 'tangent', names)), 'Make the two touch without crossing, on the side they are drawn']] : []),
          ...(lines && edges.length === 2 ? [['Parallel', () => act(addRule(model, 'parallel', names)), 'Make the two lines run the same way'], ['Perpendicular', () => act(addRule(model, 'perpendicular', names)), 'Make the two lines meet at a right angle']] : []),
          ['Equal', () => act(equalAll(model, names)), lines ? 'Give every line the length of the first' : 'Give every circle or arc the radius of the first'],
        ]) : <p className="sp-none">{t('Lines and circles cannot be made equal to each other.')}</p>}</>;
    } else body = <p className="sp-none">{t('Select shapes of one kind.')}</p>;
  } else {
    const rules = model.items.filter(item => !['point', 'line', 'axis', 'arc', 'circle', 'spline', 'dim'].includes(item.t)).length;
    body = <>
      <div className="sp-row"><span>{t('Points')}</span><output>{pointsOf(model).length}</output></div>
      <div className="sp-row"><span>{t('Shapes')}</span><output>{edgesOf(model).length}</output></div>
      <div className="sp-row"><span>{t('Relations')}</span><output>{rules}</output></div>
      <div className="sp-row"><span>{t('Dimensions')}</span><output>{dimsOf(model).filter(item => !item.linkedStatement).length}</output></div>
      <div className="sp-row"><span>{t('Free')}</span><output>{solved ? (solved.solved ? `${solved.dof} degree${solved.dof === 1 ? '' : 's'}` : t('no solution')) : 'solving'}</output></div>
      {sizeRows(model).length > 0 && <><h4>{t('Sizes')}</h4>{sizeRows(model).map(row => <div className="sp-size" key={`${row.list}${row.index}`}>
        <Field label={`Name of ${row.name || row.value}`} placeholder="name" value={row.name} onCommit={text => { if (text.trim() || row.name) rename(row.list, row.index, text); }} hint={t('Its name in this sketch')} />
        <Field label={`Value of ${row.name || row.value}`} value={row.value} onCommit={text => resize(row, text)} hint={t('45 mm, width / 2 or inputs.height')} /></div>)}</>}
      {/* the rules that repeat others get a line of their own across the panel: in the 84 px value column they made a tall narrow stack */}
      {solved?.solved && solved.redundant?.length > 0 && <p className="sp-open sp-redundant">{t('Over defined:')} {solved.redundant.join('; ')} {solved.redundant.length === 1 ? 'repeats' : 'repeat'} {t('the others. Delete')} {solved.redundant.length === 1 ? 'it' : t('one of them')} {t('or make a dimension a reference.')}</p>}
      {solved && !solved.closed && profileEdges(model).length > 0 && solved.profile_message && <p className="sp-open">{solved.profile_message}</p>}
      <p className="sp-none">{t('Click a shape or a point.')}</p></>;
  }
  return <aside className={`sk-props${docked ? ' docked' : ''}`} aria-label={t('Sketch properties')} onPointerDown={event => event.stopPropagation()}>
    <h3>{title}</h3>{body}
    {onSnap && <label className="sp-row sp-check sp-snap"><span>{t('Snap to grid')}</span><input type="checkbox" checked={snap} onChange={event => onSnap(event.target.checked)} /></label>}
    {onDisplayChange && <>
      <label className="sp-row sp-check"><span>{t('Show ellipse axes')}</span><input type="checkbox" checked={ellipseAxes} onChange={event => onDisplayChange({ ellipseAxes: event.target.checked })} /></label>
    </>}
    {onLabels && <label className="sp-row sp-check" title={t('Dimension values and relation icons (horizontal, vertical, equal, ...). Hide them when they cover the shapes; the dimensions still hold.')}><span>{t('Show labels')}</span><input type="checkbox" checked={labels} onChange={event => onLabels(event.target.checked)} /></label>}</aside>;
}
