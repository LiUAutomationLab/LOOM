// The parts of the sketch's dimension value box added by the design tools audit, batch 7 (2026-12-08). The box itself is the one ValueBox;
// the editor puts these in it: the header's name field and Driven toggle (SK-022, SK-024), the hints as a list under the field instead of a row
// that made the card taller (SK-053), the line's Length / Angle to horizontal switch (SK-057), the keys (SK-026) and the live preview of what
// Enter would do (SK-021). The logic is in sketchDimBox.js.
import React, { useEffect, useRef, useState } from 'react';
import { Parentheses, Ruler } from 'lucide-react';
import { api } from '../model.js';
import { evalAngle, evalCount, evalDimension } from './sketchModel.js';
import { filledRows } from './sketchText.js';
import { fromField, nameShown, shownValue } from './sketchDimBox.js';
import { DIM_TIPS, DIM_WORDS, alreadyFixed, boundName, dimBoxKeys, editedIndex, freshDimName, isAngleBox, lineAnglePrompt, movedRuns, previewModel, splitName, withName } from './sketchDimBox.js';
import './dimensionBox.css';
import { t } from '../i18n/index.js';

// Whether the box can be made driven (a reference): a new dimension, or one being edited, but not a fillet, chamfer, offset or pattern box.
export function drivenToggleShown(model, prompt) {
  if (!prompt || prompt.pattern || prompt.fillet || prompt.kind === 'chamfer' || prompt.kind === 'offset') return false;
  const editing = prompt.index !== undefined || prompt.angleEdit !== undefined || prompt.drivenEdit !== undefined;
  return !editing || editedIndex(model, prompt) >= 0;
}

// The header's extras: the name (empty: no name; the D-name SolidWorks would give is the hint) and the Driven toggle.
export function DimBoxHead({ model, prompt, parameters, nameRef, onPrompt, opened }) {
  const bound = boundName(prompt.text), shownName = prompt.nameDraft !== undefined ? prompt.nameDraft : bound || splitName(prompt.text).name;
  const driven = Boolean(prompt.driven);
  if (!nameShown(prompt) && !drivenToggleShown(model, prompt)) return null;
  return <span className="dim-head">
    {nameShown(prompt) && <label className="dim-name-field"><span>{t('Name')}</span><input ref={nameRef} className="dim-name" aria-label={DIM_WORDS.name} value={shownName} placeholder={freshDimName(model, parameters)} spellCheck={false}
      readOnly={Boolean(bound)} title={bound ? t('Bound to the parameter {bound}: change it in the model\'s parameters.', { bound: bound }) : DIM_TIPS.name}
      onChange={event => { const draft = event.target.value; onPrompt(row => { const text = withName(row.text, draft); return { ...row, nameDraft: draft, ...(text !== null ? { text } : {}) }; }); }} /></label>}
    {drivenToggleShown(model, prompt) && <button type="button" className={`dim-driven${driven ? ' on' : ''}`} aria-pressed={driven} aria-label={DIM_WORDS.driven} title={driven ? DIM_TIPS.driven : DIM_TIPS.driving}
      onMouseDown={event => event.preventDefault()}
      onClick={() => onPrompt(row => ({ ...row, driven: !row.driven, measured: row.measured ?? row.auto ?? opened ?? row.text }))}><Parentheses size={12} aria-hidden="true" /><span>{t('Driven')}</span></button>}
  </span>;
}
export { fromField, nameShown, shownValue };

// The suggestions (a unit after a number, a parameter or function after an operator) as a list that opens under the field over the box,
// as an editor's autocomplete does: the row of chips under the field made the box grow and jump as the text changed (audit SK-053).
export function DimHintList({ hints, onPick, active }) {      // `active`: the suggestion marked by the keys (SK-053)
  if (!hints) return null;
  const { shown, next } = hints;
  return <>
    {(shown?.value || shown?.error) && <span className="mf-eval-line sk-eval">
      {shown.value && <small className="mf-eval" role="status" aria-label={t('Dimension value')}>{shown.value}</small>}
      {shown.error && <small className="mf-eval bad" role="status" aria-label={t('Dimension problem')}>{shown.error}</small>}</span>}
    {next.length > 0 && <span className="dim-hint-anchor"><ul className="dim-hint-list" role="listbox" aria-label={t('Dimension suggestions')}>
      {next.slice(0, 8).map((item, index) => <li key={item.label} role="option" aria-selected={index === active} title={item.note ? `${item.label}: ${item.note}` : item.label}
        onMouseDown={event => event.preventDefault()} onClick={() => onPick(item)}><span>{item.label}</span>{item.note && <small>{item.note}</small>}</li>)}
    </ul></span>}
  </>;
}

// A line's box (the Dimension tool on one line): its Length, or its Angle to the horizontal (audit SK-057: before, only Properties > Angle
// could write that dimension). `format(degrees)` writes an angle.
export function LineMeasureSwitch({ model, prompt, onPrompt, format }) {
  const lineName = prompt.angleLine || (prompt.line && prompt.index === undefined && !prompt.toLine ? prompt.line : null);
  if (!lineName || prompt.pattern || prompt.fillet) return null;
  const now = prompt.angleLine ? 'angle' : 'length';
  const pick = id => { if (id === now) return; onPrompt(row => id === 'angle' ? lineAnglePrompt(model, row, format) : { ...(row.back || row), driven: row.driven }); };
  return <div className="sk-kind dim-line-switch" role="radiogroup" aria-label={t('Measure the line')}>
    {[['length', DIM_WORDS.length, Ruler], ['angle', 'Angle', null]].map(([id, label, Icon]) => <button key={id} type="button" role="radio" aria-checked={now === id} aria-label={id === 'angle' ? DIM_WORDS.lineAngle : label} className={now === id ? 'on' : ''}
      title={id === 'angle' ? DIM_TIPS.lineAngle : t('The line\'s length')} onMouseDown={event => event.preventDefault()} onClick={() => pick(id)}>{Icon ? <Icon size={12} aria-hidden="true" /> : '∠'} {label}</button>)}
  </div>;
}

// The live preview (audit SK-021): 150 ms after the typing stops, the model Enter would make is solved by the server, as the Offset box's
// dashed copy is, and what would move is drawn ghosted until Enter or Esc. Nothing is sent for the value the box opened with.
export function useDimPreview({ prompt, modelRef, parameters, unit, samples }) {
  const [ghost, setGhost] = useState([]);
  const sequence = useRef(0), opened = useRef({ key: '', text: '' });
  const key = prompt ? `${prompt.x},${prompt.y},${prompt.index ?? ''},${prompt.angleEdit ?? ''}` : '';
  if (opened.current.key !== key) opened.current = { key, text: prompt?.text };
  const text = prompt?.text, shape = prompt ? JSON.stringify([prompt.kind, prompt.diameter, prompt.angleLine, prompt.driven, prompt.edge, prompt.arcLength, prompt.arcAngle]) : '';
  useEffect(() => {
    const id = ++sequence.current;
    if (!prompt || text === opened.current.text) { setGhost([]); return undefined; }
    const timer = setTimeout(async () => {
      try {
        const model = modelRef.current?.model, candidate = model && previewModel(model, prompt, parameters, unit);
        if (!candidate) { if (id === sequence.current) setGhost([]); return; }
        const values = candidate.dims.map(row => evalDimension(row, parameters)), angles = (candidate.angles || []).map(row => evalAngle(row, parameters));
        if (values.some(value => !Number.isFinite(value)) || angles.some(value => !Number.isFinite(value))) { if (id === sequence.current) setGhost([]); return; }
        const result = await api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ entities: filledRows(candidate, parameters), dimensions: values, angles, counts: (candidate.counts || []).map(text => evalCount(text, parameters)) }) });
        if (id === sequence.current) setGhost(result?.solved === false ? [] : movedRuns(modelRef.current?.solved?.samples || samples || {}, result?.samples || {}));
      } catch { if (id === sequence.current) setGhost([]); }
    }, 150);
    return () => clearTimeout(timer);
  }, [key, text, shape]);   // eslint-disable-line react-hooks/exhaustive-deps
  return { ghost: prompt ? ghost : [], opened: opened.current.text };
}

// A new size the sketch already fixes (DM-038): asked of the solver as the box opens, with the size it measures, so Enter adds a reference and the sketch never
// turns over-defined on the way. The Driven button still makes it a driving size.
export function useFixedSize({ prompt, modelRef, parameters, unit, setPrompt }) {
  const fresh = Boolean(prompt) && !prompt.pattern && !prompt.fillet && prompt.index === undefined && prompt.angleEdit === undefined && prompt.drivenEdit === undefined;
  const key = fresh ? JSON.stringify([prompt.x, prompt.y, prompt.a, prompt.b, prompt.kind, prompt.edge, prompt.angleLine, prompt.arcLength, prompt.arcAngle, prompt.gapOf, prompt.betweenOf, prompt.angleOf, prompt.anglePts, prompt.pathOf, prompt.toLine]) : '';
  useEffect(() => {
    if (!key) return undefined;
    let live = true;
    const now = modelRef.current?.model, before = modelRef.current?.solved, text = prompt.text;
    if (!now || !before?.solved || !drivenToggleShown(now, prompt)) return undefined;
    (async () => {
      const made = previewModel(now, { ...prompt, driven: false }, parameters, unit); if (!made) return;
      const values = made.dims.map(row => evalDimension(row, parameters)), angles = (made.angles || []).map(row => evalAngle(row, parameters));
      if ([...values, ...angles].some(value => !Number.isFinite(value))) return;
      const result = await api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ entities: filledRows(made, parameters), dimensions: values, angles, counts: (made.counts || []).map(text => evalCount(text, parameters)) }) });
      if (!live || !alreadyFixed(before, result)) return;
      setPrompt(row => !row || row.x !== prompt.x || row.y !== prompt.y || row.driven !== undefined ? row : { ...row, fixed: true, ...(row.text === text ? { driven: true, measured: row.auto ?? row.text } : {}) });
    })().catch(() => { /* the bar after Enter still offers it */ });
    return () => { live = false; };
  }, [key]);   // eslint-disable-line react-hooks/exhaustive-deps
}

// Whether the box takes an angle (for the hints and the reference a click on another dimension puts in); the box's keys (SK-026).
export { dimBoxKeys, isAngleBox };
