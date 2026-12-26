// The typed values while a shape is drawn (the HUD: a number typed while drawing is the size; Tab for the next box, Enter to place it).
// It follows the pointer until it is placed (typed.at). Moved out of SketchEditor.jsx unchanged (audit SK-046, 2026-12-09).
import React from 'react';
import { ValueBox, ValueField } from '../ValueBox.jsx';
import { PointerLayer } from './pointerStore.jsx';
import { typedFields } from './sketchTyped.js';
import { typedBoxSpot, typedTab } from './sketchTypedPreview.js';
import { previousDirection } from './sketchRelAngle.js';
import { TYPED_KEYS, TYPED_KEYS_MORE } from './sketchHints.js';
import './typedHud.css';
import { t } from '../i18n/index.js';

export function TypedHud({ typed, setTyped, finishTyped, cursorStore, size, tool, variants, draft, displayUnits, model, palette, setPalette }) {
  return <PointerLayer store={cursorStore} render={cursor => <ValueBox className="sk-typed" title={t('Size')} style={typedBoxSpot(typed.at || cursor, size)}
    onAccept={finishTyped} onCancel={() => setTyped(null)} acceptLabel="Place it"
    onPointerMove={event => event.stopPropagation()}>{/* the pointer over the box (to reach its step buttons) neither moves the box nor turns the shape being drawn */}
    {(typedFields(tool, variants, draft, displayUnits) || []).map(({ label, unit }, index) => <label key={label}><span>{label}</span>
      <ValueField autoFocus={index === 0} label={label} value={typed.fields[index]} placeholder={unit} onFocus={event => { const end = event.target.value.length; event.target.setSelectionRange(end, end); }} onKeyDown={typedTab}
        onChange={text => setTyped(row => ({ ...row, fields: row.fields.map((value, i) => i === index ? text : value) }))} /></label>)}
    {tool === 'line' && draft?.start?.name && previousDirection(model, draft.start.name) && <label className="sk-typed-rel" title={t('Measure the typed angle from the last line of the chain (0 carries on straight, 90 turns left), as AutoCAD and Fusion can. r30 in the box does it for one line.')}><input type="checkbox" checked={Boolean(palette.relativeAngle)} onChange={event => setPalette({ relativeAngle: event.target.checked })} /> {t('Angle from the last line')}</label>}
    <small title={TYPED_KEYS_MORE}>{TYPED_KEYS}</small>
  </ValueBox>} />;
}
