import React from 'react';
import { draggedSize, keyedSize } from './panelSize.js';
import { t } from './i18n/index.js';

// The draggable edge of a resizable panel. `direction` is 1 on the panel's right edge and -1 on its left edge.
// With `across` it is the top edge of a strip (direction -1): it moves up and down, and answers the up and down arrows.
// It answers the pointer, the arrow keys (Shift for bigger steps), Home to reset and double-click to reset, and it
// reports its state to assistive technology as a separator with a value.
export default function PanelHandle({ panel, label, direction, across = false, className = '', style }) {
  const { size, min, max, set, reset } = panel;
  const drag = event => {
    if (event.button !== 0) return;
    const handle = event.currentTarget, at = pointer => (across ? pointer.clientY : pointer.clientX), startX = at(event), start = size;
    handle.setPointerCapture(event.pointerId);
    document.body.classList.add('panel-resizing');
    const move = moveEvent => set(draggedSize(start, startX, at(moveEvent), direction, min, max), false);
    const stop = stopEvent => {
      handle.removeEventListener('pointermove', move); handle.removeEventListener('pointerup', stop); handle.removeEventListener('pointercancel', stop);
      document.body.classList.remove('panel-resizing');
      set(draggedSize(start, startX, at(stopEvent) ?? startX, direction, min, max), true);
    };
    handle.addEventListener('pointermove', move); handle.addEventListener('pointerup', stop); handle.addEventListener('pointercancel', stop);
    event.preventDefault();
  };
  const press = event => {
    if (event.key === 'Home') { reset(); event.preventDefault(); return; }
    const next = keyedSize(size, across ? { ArrowUp: 'ArrowLeft', ArrowDown: 'ArrowRight' }[event.key] : event.key, direction, min, max, event.shiftKey);
    if (next === null) return;
    set(next, true);
    event.preventDefault();
  };
  return <div className={`panel-handle ${across ? 'panel-handle-across ' : ''}${className}`} role="separator" aria-orientation={across ? 'horizontal' : 'vertical'} aria-label={label}
    aria-valuemin={min} aria-valuemax={max} aria-valuenow={size} tabIndex={0} style={style}
    onPointerDown={drag} onKeyDown={press} onDoubleClick={reset} title={t('Drag to resize. Double-click to reset')} />;
}
