// One value box (audit X-001 / SK-008 / SK-005, 2026-12-08). The sketch's dimension box, its Offset, Fillet and Pattern boxes, the typed
// values while drawing and the 3D handle pill each had their own: one had OK/Cancel pills, one only Enter and Esc, one neither. Now they
// share this: a header with the box's name and ✓ (accept, as Enter) and ✗ (cancel, as Esc), the field with its ▲ ▼ step buttons (the arrow
// keys too: Shift 10, Alt 0.1), and whatever the caller puts round it (the kind switch, Reference only, the name and expression hints, the
// live preview it draws from onChange). Where a click away should accept, the caller does it (the sketch canvas, the 3D view): the box
// cannot tell a click on the drawing from a click on another panel.
import React, { useCallback, useRef } from 'react';
import { Check, X } from 'lucide-react';
import { stepFor, stepText, wheelStep } from './sketch/sketchTyped.js';
import { getValues } from './settings.js';
import './valueBox.css';
import { t } from './i18n/index.js';

// The small up and down buttons beside a typed value (S-l): a click steps the number by 1, Shift 10, Alt 0.1, as the arrow keys do. They take
// no focus (the press is held back), so typing goes on in the box. `onStep(direction, step)`.
// Audit SK-023 (2026-12-08): the buttons are 24 px targets (they were 18 x 10 px), the step is the Preferences one (design.stepSize) and is shown
// beside them, and the wheel over a field that is being typed in steps it as the arrow keys do.
export const stepBase = () => { const size = Number(getValues()['design.stepSize']); return size > 0 ? size : 1; };
const stepWords = base => `${Number(base.toFixed(6))} (Shift ${Number((base * 10).toFixed(6))}, Alt ${Number((base / 10).toFixed(6))}, or the wheel)`;
export function StepButtons({ onStep, label = 'value' }) {
  const base = stepBase();
  const button = (direction, text, name) => <button type="button" tabIndex={-1} aria-label={`${name} ${label}`} title={t('{name} by {value}', { name: name, value: stepWords(base) })}
    onPointerDown={event => { event.preventDefault(); event.stopPropagation(); }} onMouseDown={event => event.preventDefault()}
    onClick={event => { event.preventDefault(); onStep(direction, stepFor(event, base)); }}>{text}</button>;
  return <span className="sk-step" role="group" aria-label={t('Step {label}', { label: label })}>{button(1, '▲', 'Step up')}{button(-1, '▼', 'Step down')}<small className="vb-step-size" aria-hidden="true">±{Number(base.toFixed(6))}</small></span>;
}


// The ✓ and ✗ of a box. They take no focus either, so a box that accepts when its field loses focus does not accept twice.
export function ValueBoxActions({ acceptLabel = 'OK', onCancel }) {
  const keep = event => event.preventDefault();
  return <span className="vb-actions">
    <button type="submit" className="vb-ok" aria-label={acceptLabel} title={t('{acceptLabel} (Enter)', { acceptLabel: acceptLabel })} onMouseDown={keep}><Check size={13} strokeWidth={2.4} /></button>
    <button type="button" className="vb-cancel" aria-label={t('Cancel')} title={t('Cancel (Esc)')} onMouseDown={keep} onClick={onCancel}><X size={13} strokeWidth={2.4} /></button>
  </span>;
}

// One field: the text, ▲ ▼ beside it, ↑ ↓ to step. `onKeyDown` runs first; a key it handles (preventDefault) is left alone here.
// `onStep(text)`: also called with a stepped value, for a box that shows it live (the 3D handle moves as the arrow keys step it).
// `readOnly`: the field shows a value that cannot be typed (a driven dimension's measurement, audit SK-022): greyed, no step buttons.
export function ValueField({ value, onChange, label, inputRef, autoFocus = false, step = true, onKeyDown, onStep, onBlur, placeholder, selectOnFocus = true, onFocus, className = '', readOnly = false }) {
  const stepped = text => { onChange(text); onStep?.(text); };
  const steps = step && !readOnly;
  // the wheel needs a listener that is not passive to keep the drawing from zooming as well; it reads the latest value and handlers from here
  const latest = useRef(null); latest.current = { value, steps, stepped };
  const own = useRef(null);
  const attach = useCallback(element => {
    own.current?.removeEventListener('wheel', own.current.wheelStep);
    if (element) {
      element.wheelStep = event => {
        const now = latest.current, text = now.steps && wheelStep(event, now.value, stepBase(), element.ownerDocument.activeElement === element);
        if (text === null || text === false) return;
        event.preventDefault(); event.stopPropagation(); now.stepped(text);
      };
      element.addEventListener('wheel', element.wheelStep, { passive: false });
    }
    own.current = element;
    if (typeof inputRef === 'function') inputRef(element); else if (inputRef) inputRef.current = element;
  }, [inputRef]);
  return <span className={`sk-step-field ${className}${readOnly ? ' read-only' : ''}`.trim()}>
    <input ref={attach} autoFocus={autoFocus} aria-label={label} value={value} spellCheck={false} placeholder={placeholder} readOnly={readOnly} aria-readonly={readOnly || undefined}
      onFocus={onFocus || (selectOnFocus ? event => event.target.select() : undefined)}
      onChange={event => onChange(event.target.value)} onBlur={onBlur}
      onKeyDown={event => {
        onKeyDown?.(event);
        if (event.defaultPrevented || !steps) return;
        if (event.key === 'ArrowUp' || event.key === 'ArrowDown') { event.preventDefault(); stepped(stepText(event.target.value, event.key === 'ArrowUp' ? 1 : -1, stepFor(event, stepBase()))); }
      }} />
    {steps && <StepButtons label={label || t('the value')} onStep={(direction, amount) => stepped(stepText(value, direction, amount))} />}
  </span>;
}

// The box. With `value` it holds one field (the usual case); without, the caller puts its fields in `children`. `before` goes between the
// header and the field (a kind switch), `children` after it. Enter or ✓ calls onAccept, Esc or ✗ onCancel. `compact` puts the field and the
// ✓ ✗ on one row with no header (the 3D handle pill, which sits on the model where a header would cover it).
// `headExtra` is a quiet row under the field (it stood in the header, where it left no room for the name of what is measured, 2026-12-13) (the dimension box's name field and Driven toggle, audit SK-022 / SK-024);
// `onBoxKeyDown` sees every key in the box first (the dimension box's Tab and Enter, SK-026); `readOnly` greys the field (ValueField).
export function ValueBox({ title, value, onChange, onAccept, onCancel, label, inputRef, formRef, autoFocus = true, step = true, onKeyDown, onStep, onBlur, placeholder, before, children,
  acceptLabel = 'OK', compact = false, className = '', style, onPointerDown, onPointerMove, ariaLabel, headExtra, onBoxKeyDown, readOnly = false, titleHint }) {
  const field = value !== undefined && <ValueField value={value} onChange={onChange} label={label} inputRef={inputRef} autoFocus={autoFocus} step={step} onKeyDown={onKeyDown} onStep={onStep} onBlur={onBlur} placeholder={placeholder} readOnly={readOnly} />;
  return <form ref={formRef} className={`sk-prompt value-box${compact ? ' compact' : ''} ${className}`.trim()} style={style} aria-label={ariaLabel || title || label}
    onSubmit={event => { event.preventDefault(); onAccept?.(); }}
    onKeyDown={event => { onBoxKeyDown?.(event); if (event.key === 'Escape' && !event.defaultPrevented) { event.preventDefault(); event.stopPropagation(); onCancel?.(); } }}
    onPointerDown={onPointerDown || (event => event.stopPropagation())} onPointerMove={onPointerMove}>
    {compact ? <div className="vb-row">{field}<ValueBoxActions acceptLabel={acceptLabel} onCancel={onCancel} /></div>
      : <><div className="vb-head">{title && <span className="vb-title" title={titleHint}>{title}</span>}<ValueBoxActions acceptLabel={acceptLabel} onCancel={onCancel} /></div>{before}{field}{headExtra}</>}
    {children}
  </form>;
}
