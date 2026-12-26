import React, { useRef, useState } from 'react';
import { ACTION_LABELS, effectiveMap, gestureLabel, gestureOf, padMove } from './mouseMapping.js';
import { t } from './i18n/index.js';

// Preferences > Navigation > Mouse gestures: a pad under the table to try the mapping before keeping it. Press a button (with Shift, Ctrl or Alt
// if you like) and drag: the cube moves the way the 3D view would, the line says which gesture it was and what it did, and its cell in the table
// lights up (onGesture). The wheel zooms, with the wheel settings of the same page. Nothing in the model moves. It reads the working copy of the
// settings, so a change in the table can be tried before Apply.
const START = { yaw: -35, pitch: -25, x: 0, y: 0, scale: 1 };


export default function GesturePad({ preset, overrides, reverseZoom = false, toCursor = true, onGesture }) {
  const [view, setView] = useState(START), [line, setLine] = useState(null);
  const drag = useRef(null);
  const map = effectiveMap(preset, overrides);
  const down = event => {
    const key = gestureOf(event);
    if (!key) return;
    event.preventDefault();
    const action = map[key];
    drag.current = { key, action, x: event.clientX, y: event.clientY, id: event.pointerId };
    event.currentTarget.setPointerCapture?.(event.pointerId);
    setLine({ key, action }); onGesture?.(key);
  };
  const move = event => {
    const now = drag.current;
    if (!now || now.id !== event.pointerId) return;
    const dx = event.clientX - now.x, dy = event.clientY - now.y;
    now.x = event.clientX; now.y = event.clientY;
    if (now.action !== 'none') setView(current => padMove(current, now.action, dx, dy));
  };
  const up = event => { if (drag.current?.id === event.pointerId) drag.current = null; };
  const wheel = event => {
    const step = (reverseZoom ? -1 : 1) * Math.sign(event.deltaY) * 30;
    setView(current => padMove(current, 'zoom', 0, step));
    setLine({ key: 'wheel', action: 'zoom' }); onGesture?.(null);
  };
  const words = !line ? 'Try it here: press a mouse button on the pad and drag. Nothing in your model moves.'
    : line.key === 'wheel' ? `The wheel: Zoom${toCursor ? ' toward the cursor' : ''}`
    : line.action === 'none' ? `${gestureLabel(line.key)} button: nothing in the 3D view (${line.key.endsWith('left') ? 'left selects' : line.key.endsWith('right') ? 'right opens the menu' : 'left to the app'})`
    : `${gestureLabel(line.key)} button: ${ACTION_LABELS[line.action]}`;
  const { yaw, pitch, x, y, scale } = view;
  return <div className="gesture-pad-wrap">
    <div className="gesture-pad" role="application" aria-label={t('Gesture test pad: press a mouse button and drag')} tabIndex={0}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onContextMenu={event => event.preventDefault()} onWheel={wheel}
      onAuxClick={event => event.preventDefault()} onMouseDown={event => { if (event.button === 1) event.preventDefault(); }}>
      <div className="gesture-cube-stage" style={{ transform: `translate(${x}px, ${y}px) scale(${scale})` }}>
        <div className="gesture-cube" style={{ transform: `rotateX(${pitch}deg) rotateY(${yaw}deg)` }} aria-hidden="true">
          {['front', 'back', 'right', 'left', 'top', 'bottom'].map(face => <span key={face} className={`gesture-face ${face}`}>{face === 'front' ? t('Front') : face === 'top' ? t('Top') : face === 'right' ? t('Right') : ''}</span>)}
        </div>
      </div>
      <button type="button" className="link-button gesture-pad-reset" onPointerDown={event => event.stopPropagation()} onClick={() => { setView(START); setLine(null); onGesture?.(null); }}>{t('Reset')}</button>
    </div>
    <p className="gesture-pad-line" aria-live="polite">{words}</p>
  </div>;
}
