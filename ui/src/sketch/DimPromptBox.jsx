// The dimension box: the one value box (ValueBox) for a dimension, fillet radius, pattern or angle, with its kind switches (radius or
// diameter, horizontal / vertical / aligned, which angle), the '?' help, the suggestions and the options under the field. Moved out of
// SketchEditor.jsx unchanged (audit SK-046, 2026-12-09); the editor keeps the state and passes it in.
import React, { useRef } from 'react';
import { flushSync } from 'react-dom';
import { MoveDiagonal2, MoveHorizontal, MoveVertical } from 'lucide-react';
import { ValueBox } from '../ValueBox.jsx';
import { angleValue, lengthValue } from '../format.js';
import { DimBoxHead, DimHintList, LineMeasureSwitch, dimBoxKeys, fromField, shownValue } from './DimensionBox.jsx';
import { DIM_TIPS, DIM_WORDS, dimBoxTitle, hintListKey, isAngleBox } from './sketchDimBox.js';
import { ArcConditionSwitch } from './ArcConditionSwitch.jsx';
import { PatternFields } from './PatternFields.jsx';
import { arcGeometry, isCentreLine, edgesOf, readDegrees } from './sketchModel.js';
import { promptHelp } from './sketchDimKinds.js';
import { dimensionHints } from './sketchExprHint.js';
import { t } from '../i18n/index.js';

// The box for a dimension on an arc, switched to another way of measuring it: radius, diameter, length along it, or how far it sweeps.
// Audit SK-004 (2026-12-08): Horizontal, Vertical or Aligned for two points, as a small switch of icons, not three tabs; shown only for an oblique
// pair (the editor decides), else the kind follows where the value was placed. The arrow keys move along it; Space in the value box steps it.
const KIND_ICONS = [['dx', 'Horizontal', MoveHorizontal], ['dy', 'Vertical', MoveVertical], ['distance', 'Aligned', MoveDiagonal2]];
function KindSwitch({ value, onPick }) {
  const group = useRef(null);
  const step = (event, by) => {
    event.preventDefault();
    const next = KIND_ICONS[(KIND_ICONS.findIndex(([id]) => id === value) + by + KIND_ICONS.length) % KIND_ICONS.length][0];
    onPick(next, true);
    group.current?.querySelector(`[data-kind="${next}"]`)?.focus();
  };
  return <div ref={group} className="sk-kind sk-kind-icons" role="radiogroup" aria-label={t('Measure')}
    onKeyDown={event => { if (event.key === 'ArrowRight' || event.key === 'ArrowDown') step(event, 1); else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') step(event, -1); }}>
    {KIND_ICONS.map(([id, label, Icon]) => <button key={id} data-kind={id} type="button" role="radio" aria-checked={value === id} aria-label={label} title={t('{label} (Space in the value box switches)', { label: label })}
      tabIndex={value === id ? 0 : -1} className={value === id ? 'on' : ''} onMouseDown={event => event.preventDefault()} onClick={() => onPick(id, false)}><Icon size={14} aria-hidden="true" /></button>)}
  </div>;
}

// `display`: the document's units and decimals (format.js, audit SK-007).
export function arcPrompt(model, name, id, row, display) {
  const arc = arcGeometry(model, name); if (!arc) return row;
  const common = { x: row.x, y: row.y, arcOf: name }, mm = value => lengthValue(value, display);
  if (id === 'radius' || id === 'diameter') return { ...common, edge: name, diameter: id === 'diameter', text: mm(id === 'diameter' ? arc.r * 2 : arc.r) };
  if (id === 'length') return { ...common, arcLength: name, text: mm(arc.length) };
  return { ...common, arcAngle: name, text: angleValue(arc.sweep * 180 / Math.PI, display) };
}

// A plain length such as "12.5 mm" times a factor ("25 mm" for 2); anything else (a name, an expression) comes back unchanged.
const scaleLiteral = (text, factor) => { const match = /^\s*(-?\d+(?:\.\d+)?)\s*(mm|cm|m|in|ft)?\s*$/i.exec(String(text ?? '')); return match ? `${Number((parseFloat(match[1]) * factor).toPrecision(8))}${match[2] ? ` ${match[2]}` : ''}` : text; };

// The words of the box: its title and the field's label, by what it sets.
export const promptLabel = row => row.pattern ? 'Pattern: copies, step across, step up (mm)' : row.fillet ? 'Fillet radius' : row.angleEdit !== undefined ? 'Angle' : row.angleOf ? 'Angle between the lines' : row.anglePts ? 'Angle at the point' : row.arcAngle ? 'Arc angle' : row.arcLength ? 'Arc length' : row.pathOf ? 'Path length' : row.ellipseAxis ? row.doubled ? 'Whole width' : (row.axis === 'major' ? 'Long half-axis' : 'Short half-axis') : row.gapOf || row.betweenOf ? 'Distance to the line' : 'Dimension';
export const promptTitle = row => row.pattern ? 'Pattern' : row.fillet ? 'Fillet' : row.angleEdit !== undefined || row.angleOf || row.anglePts || row.arcAngle ? 'Angle' : row.arcLength ? 'Arc length' : row.pathOf ? 'Path length' : row.ellipseAxis ? 'Ellipse' : row.offset || row.kind === 'offset' ? 'Offset' : 'Dimension';

// `style`: where the box goes ({ left, top }, promptSpot); the rest is the editor's state and handlers for the box.
export function DimPromptBox({ prompt, setPrompt, model, parameters, displayUnits, boxUnit, style, promptForm, promptBox, promptName, dimPreview, submitPrompt, cancelPrompt, promptKeys, changeKind, shownAngle, shownLength, setProblem, kindChoice, kindPrompt }) {
  // audit SK-053 (round 3): the suggestion list under the field is driven by the keys too: down and up move in it, Enter takes the one
  // marked, Esc closes it for this text (a second Esc closes the box). With the list closed (or Shift / Alt held) the arrows step the value.
  const hints = !prompt.pattern && !prompt.driven ? dimensionHints(shownValue(prompt), isAngleBox(model, prompt) ? 'Angle' : 'Length', parameters, boxUnit) : null;
  const listed = hints && prompt.hintsClosed !== shownValue(prompt) ? hints.next.slice(0, 8) : [];
  const pickHint = item => { setPrompt(row => ({ ...fromField(row, item.insert), hintAt: undefined })); promptBox.current?.focus(); };
  const keys = event => {
    const move = hintListKey(event, listed.length, prompt.hintAt);
    if (!move) { promptKeys(event); return; }
    event.preventDefault(); event.stopPropagation();
    if (move.pick !== undefined) pickHint(listed[move.pick]);
    else if (move.close) setPrompt(row => ({ ...row, hintAt: undefined, hintsClosed: shownValue(row) }));
    else setPrompt(row => ({ ...row, hintAt: move.at }));
  };
  return <ValueBox formRef={promptForm} title={dimBoxTitle(model, prompt) || promptTitle(prompt)} titleHint={dimBoxTitle(model, prompt) || undefined} ariaLabel={t('{value} box', { value: promptTitle(prompt) })} label={prompt.angleLine ? DIM_WORDS.lineAngle : promptLabel(prompt)} inputRef={promptBox} value={shownValue(prompt)} step={!prompt.pattern}
    readOnly={Boolean(prompt.driven && !prompt.pattern && !prompt.fillet)} onBoxKeyDown={prompt.pattern ? undefined : event => dimBoxKeys(event, { value: promptBox.current, name: promptName.current })}
    headExtra={<DimBoxHead model={model} prompt={prompt} parameters={parameters} nameRef={promptName} onPrompt={setPrompt} opened={dimPreview.opened} />}
    style={style}
    onChange={text => setPrompt(row => ({ ...fromField(row, text), hintAt: undefined }))} onAccept={submitPrompt} onCancel={cancelPrompt} onKeyDown={keys}
    before={<>
    <LineMeasureSwitch model={model} prompt={prompt} onPrompt={update => changeKind(() => setPrompt(update))} format={shownAngle} />
    {prompt.index === undefined && !prompt.pattern && !prompt.fillet && (arcName => arcName && <div className="sk-kind" role="radiogroup" aria-label={t('Measure the arc')}>{[['radius', 'Radius'], ['diameter', 'Diameter'], ['length', 'Length'], ['angle', 'Angle']].map(([id, label]) => { const now = prompt.arcLength ? 'length' : prompt.arcAngle ? 'angle' : prompt.diameter ? 'diameter' : 'radius'; return <button key={id} type="button" role="radio" aria-checked={now === id} className={now === id ? 'on' : ''}
      onMouseDown={event => event.preventDefault()} onClick={() => { setProblem(''); changeKind(() => setPrompt(row => arcPrompt(model, arcName, id, row, displayUnits))); }}>{label}</button>; })}</div>)(prompt.arcOf || (prompt.edge && edgesOf(model).find(row => row.name === prompt.edge)?.t === 'arc' ? prompt.edge : null))}
    {prompt.anglePts && prompt.index === undefined && <div className="sk-kind" role="group" aria-label={t('Which angle')}><button type="button" title={DIM_TIPS.flipCorner} onClick={() => setPrompt(row => { const degrees = readDegrees(row.text); return { ...row, text: Number.isFinite(degrees) ? angleValue((360 - degrees) % 360, displayUnits) : row.text }; })}>{DIM_WORDS.flip}</button></div>}
    {prompt.angleOf && prompt.index === undefined && <div className="sk-kind" role="group" aria-label={t('Which angle')}><button type="button" title={DIM_TIPS.flipLines} onClick={() => { setPrompt(row => { const degrees = readDegrees(row.text); return { ...row, angleOf: { edge: row.angleOf.from, from: row.angleOf.edge }, text: Number.isFinite(degrees) ? angleValue((180 - degrees) % 180, displayUnits) : row.text }; }); }}>{DIM_WORDS.flip}</button></div>}
    {prompt.index === undefined && prompt.edge && !prompt.pattern && !prompt.fillet && edgesOf(model).find(row => row.name === prompt.edge)?.t !== 'arc' && <div className="sk-kind" role="radiogroup" aria-label={t('Measure')}>{[[false, 'Radius'], [true, 'Diameter']].map(([diameter, label]) => <button key={label} type="button" role="radio" aria-checked={Boolean(prompt.diameter) === diameter} className={Boolean(prompt.diameter) === diameter ? 'on' : ''}
      onMouseDown={event => event.preventDefault()} onClick={() => changeKind(() => setPrompt(row => (Boolean(row.diameter) === diameter ? row : { ...row, diameter, text: scaleLiteral(row.text, diameter ? 2 : 0.5) })))}>{label}</button>)}</div>}
    {prompt.ellipseAxis && <div className="sk-kind" role="radiogroup" aria-label={t('Measure the ellipse')}>{[[false, 'Half'], [true, 'Whole']].map(([doubled, label]) => <button key={label} type="button" role="radio" aria-checked={Boolean(prompt.doubled) === doubled} className={Boolean(prompt.doubled) === doubled ? 'on' : ''}
      onMouseDown={event => event.preventDefault()} onClick={() => changeKind(() => setPrompt(row => (Boolean(row.doubled) === doubled ? row : { ...row, doubled, text: scaleLiteral(row.text, doubled ? 2 : 0.5) })))}>{label}</button>)}</div>}
    <ArcConditionSwitch model={model} prompt={prompt} onPick={update => changeKind(() => setPrompt(row => update(row, shownLength)))} />
    {kindChoice && <KindSwitch value={prompt.kind} onPick={(id, keys) => (keys ? flushSync : changeKind)(() => setPrompt(row => kindPrompt(row, id)))} />}</>}>
    {prompt.pattern && <PatternFields text={prompt.text} onText={text => setPrompt(row => ({ ...row, text }))} />}{/* audit SK-032: count, spacing and angle as fields; the text below stays */}
    {prompt.pattern && <span className="sk-pick-row" role="group" aria-label={t('Pick on the sketch')}>{[['ref', 'Pick reference', 'Click a point or line the copies run up to'], ['dim', 'Pick dimension to vary', 'Click the value of a named dimension to change in each copy']].map(([id, label, title]) => <button key={id} type="button" className={prompt.pick === id ? 'on' : ''} aria-pressed={prompt.pick === id} title={title}
      onMouseDown={event => event.preventDefault()} onClick={() => { setProblem(''); setPrompt(row => ({ ...row, pick: row.pick === id ? null : id })); }}>{label}</button>)}</span>}
    {prompt.pattern && prompt.pick && <small className="sk-pick-status" role="status">{prompt.pick === 'ref' ? t('Click the point or line the copies run up to on the sketch. Esc goes back.') : t('Click the value of a named dimension on the sketch (like w = 20 mm). Esc goes back.')}</small>}
    {(help => <>{/* audit SK-003: one short line; what can be typed is behind '?' */}
      <small className="sk-prompt-line">{help.line}<button type="button" className="sk-help-q" aria-label={t('What can I type?')} aria-expanded={Boolean(prompt.help)} title={help.syntax}
        onMouseDown={event => event.preventDefault()} onClick={() => setPrompt(row => ({ ...row, help: !row.help }))}>?</button></small>
      {prompt.help && <small className="sk-prompt-syntax" role="note">{help.syntax}</small>}</>)(promptHelp(prompt))}
    {hints && <DimHintList hints={{ ...hints, next: listed }} active={prompt.hintAt} onPick={pickHint} />}
    {prompt.index === undefined && (prompt.toLine || prompt.betweenOf?.other) && isCentreLine(model, edgesOf(model).find(row => row.name === (prompt.toLine || prompt.betweenOf.other))) && <label className="sk-linked" title={DIM_TIPS.doubled}><input type="checkbox" checked={Boolean(prompt.doubled)} onChange={event => setPrompt(row => ({ ...row, doubled: event.target.checked }))} /> {DIM_WORDS.doubled}</label>}
    {Array.isArray(prompt.fillet) && prompt.fillet.length > 1 && <label className="sk-linked" title={t('Each fillet gets a dimension of its own, so they can differ later (SolidWorks: Dimension each fillet). Off: one radius for all of them.')}><input type="checkbox" checked={Boolean(prompt.each)} onChange={event => setPrompt(row => ({ ...row, each: event.target.checked }))} /> {t('Dimension each fillet')}</label>}
    {prompt.pattern && <label className="sk-linked"><input type="checkbox" checked={prompt.linked !== false} onChange={event => setPrompt(row => ({ ...row, linked: event.target.checked }))} /> {t('Linked: change the step once and every copy follows')}</label>}
  </ValueBox>;
}
