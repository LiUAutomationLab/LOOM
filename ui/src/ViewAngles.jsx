import React, { useEffect, useRef, useState } from 'react';
import { LENS, SNAP, SPIN_STOPS, TILT_STOPS, anglesOf, arcPoint, clampTilt, lensFromDrag, lensLabel, normaliseSpin, snapTo, stepLens, stepSpin, stepStop, tapeTicks, tiltFromPoint } from './viewAngles.js';
import { t } from './i18n/index.js';

// Spin and tilt: what opens from the small round view button once it has taken the view to isometric. A strip of ticks below and to its left is the spin of the
// model about its vertical axis (drag it like a turntable, click a tick to go there), and an arc between them is the tilt (drag the bead, click a stop).
// The number under the button is the perspective angle: drag it up or down, click it to go flat (orthographic) and back.
// Spin and tilt follow the camera while you orbit with the mouse, so they always say where you are. It stays while you work and goes away on Escape, when the button is
// pressed again at isometric, or after a few idle seconds. See viewAngles.js for the numbers.
// The button sits under the orientation ball at the top right, so the control opens down and to the left: the arc swings from level (left of the button)
// down to plan view (under it), and the strip runs below the arc.
const W = 220, H = 132, CX = 203, CY = 17, RADIUS = 52;    // the drawing, in px, with the button's centre at (CX, CY)
const TAPE = { left: 22, right: 184, y: 106, px: 0.9 };    // the strip: where it sits and how many px one degree of spin is
// viewAngles.js draws the arc upward from the centre; here it hangs below, so y is mirrored about the button's centre
const onArc = (tilt, r) => { const [x, y] = arcPoint(tilt, CX, CY, r); return [x, 2 * CY - y]; };
const tiltAt = (x, y) => tiltFromPoint(x, 2 * CY - y, CX, CY);
const LENS_BOX = { x: 198, y: 93, w: 52, h: 24 };            // the perspective number, right of the strip and under the button
const NOTCH = (TAPE.left + TAPE.right) / 2, HALF = (TAPE.right - TAPE.left) / 2;
const FACE_LETTER = { 0: 'F', 90: 'R', 180: 'B', 270: 'L' };
const IDLE_MS = 10000;   // with nothing touched and the camera still, it puts itself away after this long

export default function ViewAngles({ pose, onClose }) {
  const svg = useRef(null), drag = useRef(null), goal = useRef(null), busy = useRef(performance.now());
  const [angles, setAngles] = useState({ spin: 45, tilt: 35 });
  const [lens, setLens] = useState(() => pose.current?.lens?.() ?? LENS.usual), lastLens = useRef(LENS.usual);   // 0 is flat; the last angle is what a click goes back to
  useEffect(() => { if (lens) lastLens.current = lens; }, [lens]);
  useEffect(() => {   // follow the camera, whoever moves it
    const read = () => {
      const now = pose.current?.get?.();
      if (!now) return;
      if (drag.current?.kind !== 'lens') setLens(pose.current.lens?.() ?? LENS.usual);
      const next = anglesOf(now.position, now.target);
      setAngles(old => (Math.abs(old.tilt - next.tilt) < 0.15 && Math.abs(old.spin - next.spin) < 0.15) ? old : next);
    };
    read();
    const timer = window.setInterval(read, 60);
    return () => window.clearInterval(timer);
  }, [pose]);
  useEffect(() => {   // Escape puts it away; so does a while with nothing touched and the camera still
    const key = event => { if (event.key === 'Escape') onClose(); };
    const idle = window.setInterval(() => { if (!drag.current && performance.now() - busy.current > IDLE_MS) onClose(); }, 1000);
    window.addEventListener('keydown', key);
    return () => { window.removeEventListener('keydown', key); window.clearInterval(idle); };
  }, [onClose]);
  useEffect(() => { busy.current = performance.now(); }, [angles, lens]);   // the camera moving, however it is moved, keeps the control open

  const go = (spin, tilt, immediate = false) => { goal.current = { spin: normaliseSpin(spin), tilt: clampTilt(tilt), at: performance.now() }; busy.current = performance.now(); pose.current?.orient?.(goal.current.spin, goal.current.tilt, immediate); };
  const latest = () => (goal.current && performance.now() - goal.current.at < 800 ? goal.current : angles);   // keys pressed in a quick row step from where the last one is going, not from where the camera has got to
  const local = event => { const box = svg.current.getBoundingClientRect(); return [event.clientX - box.left, event.clientY - box.top]; };

  // spin: the tape follows the pointer, so dragging right turns the model back
  const tapeDown = event => {
    event.currentTarget.setPointerCapture?.(event.pointerId);
    drag.current = { kind: 'spin', x: event.clientX, spin: angles.spin, moved: false, at: local(event)[0] };
  };
  const tapeMove = event => {
    const d = drag.current;
    if (d?.kind !== 'spin') return;
    const dx = event.clientX - d.x;
    if (Math.abs(dx) > 3) d.moved = true;
    if (!d.moved) return;
    const raw = d.spin - dx / TAPE.px;
    go(event.shiftKey ? raw : snapTo(normaliseSpin(raw), SPIN_STOPS, SNAP.spin, true), angles.tilt, true);
  };
  const tapeUp = event => {
    const d = drag.current; drag.current = null;
    event.currentTarget.releasePointerCapture?.(event.pointerId);
    if (d?.kind !== 'spin' || d.moved) return;
    const tick = tapeTicks(angles.spin, HALF, TAPE.px).map(row => ({ ...row, gap: Math.abs(NOTCH + row.x - d.at) })).sort((a, b) => a.gap - b.gap)[0];   // a click: go to the tick under it
    if (tick && tick.gap < 14) go(tick.angle, angles.tilt);
  };
  const spinKey = event => {
    const direction = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!direction) return;
    event.preventDefault();
    const now = latest();
    if (event.shiftKey) go(now.spin + direction * 5, now.tilt, true); else go(stepSpin(now.spin, direction), now.tilt);
  };

  // tilt: the bead runs along the arc
  const arcDown = event => {
    event.currentTarget.setPointerCapture?.(event.pointerId);
    const [x, y] = local(event);
    drag.current = { kind: 'tilt' };
    go(angles.spin, tiltAt(x, y), true);
  };
  const arcMove = event => {
    if (drag.current?.kind !== 'tilt') return;
    const [x, y] = local(event), raw = tiltAt(x, y);
    go(angles.spin, event.shiftKey ? raw : snapTo(raw, TILT_STOPS, SNAP.tilt), true);
  };
  const arcUp = event => { drag.current = null; event.currentTarget.releasePointerCapture?.(event.pointerId); };
  const tiltKey = event => {
    const direction = event.key === 'ArrowUp' ? 1 : event.key === 'ArrowDown' ? -1 : 0;
    if (!direction) return;
    event.preventDefault();
    const now = latest();
    go(now.spin, stepStop(now.tilt, TILT_STOPS, direction));
  };

  // perspective: the number itself is dragged. The view follows at once, and the preference is kept when the drag ends.
  const look = (value, keep) => { const got = pose.current?.setLens?.(value, keep); if (got !== undefined) setLens(got); };
  const lensDown = event => {
    event.currentTarget.setPointerCapture?.(event.pointerId);
    drag.current = { kind: 'lens', y: event.clientY, lens, moved: false };
  };
  const lensMove = event => {
    const d = drag.current;
    if (d?.kind !== 'lens') return;
    const up = d.y - event.clientY;
    if (Math.abs(up) > 3) d.moved = true;
    if (d.moved) look(lensFromDrag(d.lens, up, event.shiftKey), false);
  };
  const lensUp = event => {
    const d = drag.current; drag.current = null;
    event.currentTarget.releasePointerCapture?.(event.pointerId);
    if (d?.kind !== 'lens') return;
    if (d.moved) look(lens, true); else if (event.type === 'pointerup') look(lens ? 0 : lastLens.current, true);
  };
  const lensKey = event => {
    const direction = event.key === 'ArrowUp' || event.key === 'ArrowRight' ? 1 : event.key === 'ArrowDown' || event.key === 'ArrowLeft' ? -1 : 0;
    if (!direction && event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    look(direction ? stepLens(lens, direction) : lens ? 0 : lastLens.current, true);
  };

  const ticks = tapeTicks(angles.spin, HALF, TAPE.px), bead = onArc(angles.tilt, RADIUS), label = onArc(angles.tilt, RADIUS + 17);
  const arc = `M${CX - RADIUS} ${CY} A${RADIUS} ${RADIUS} 0 0 0 ${CX} ${CY + RADIUS}`;
  return <svg ref={svg} className="view-angles" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="group" aria-label={t('Spin, tilt and perspective')}>
    <g className="va-tilt">
      <path d={arc} className="va-arc" />
      <path d={arc} className="va-arc-hit" onPointerDown={arcDown} onPointerMove={arcMove} onPointerUp={arcUp} onPointerCancel={arcUp} />
      {TILT_STOPS.map(stop => { const [x, y] = onArc(stop, RADIUS); return <circle key={stop} cx={x} cy={y} r="3.2" className="va-stop" data-tilt={stop} onClick={() => go(angles.spin, stop)} />; })}
      <g role="slider" tabIndex={0} aria-label={t('Tilt')} aria-valuemin={0} aria-valuemax={90} aria-valuenow={Math.round(angles.tilt)} aria-valuetext={`${Math.round(angles.tilt)} degrees`} onKeyDown={tiltKey} className="va-bead-group">
        <circle cx={bead[0]} cy={bead[1]} r="9" className="va-bead-hit" onPointerDown={arcDown} onPointerMove={arcMove} onPointerUp={arcUp} onPointerCancel={arcUp} />
        <circle cx={bead[0]} cy={bead[1]} r="6.5" className="va-bead" />
      </g>
      <text x={label[0]} y={label[1]} className="va-read" textAnchor="middle" dominantBaseline="central" data-readout="tilt">{Math.round(angles.tilt)}°</text>
    </g>
    <g className="va-spin" role="slider" tabIndex={0} aria-label={t('Spin')} aria-valuemin={0} aria-valuemax={360} aria-valuenow={Math.round(angles.spin)} aria-valuetext={`${Math.round(angles.spin)} degrees`} onKeyDown={spinKey}>
      <line x1={TAPE.left} y1={TAPE.y} x2={TAPE.right} y2={TAPE.y} className="va-tape" />
      {ticks.map(tick => <g key={tick.angle + ':' + Math.round(tick.x)}>
        <line x1={NOTCH + tick.x} x2={NOTCH + tick.x} y1={TAPE.y - (tick.corner ? 7 : 4)} y2={TAPE.y + (tick.corner ? 7 : 4)} className={`va-tick ${tick.corner ? 'corner' : 'face'}`} data-angle={tick.angle} />
        {FACE_LETTER[tick.angle] !== undefined && <text x={NOTCH + tick.x} y={TAPE.y + 15} className="va-face" textAnchor="middle">{FACE_LETTER[tick.angle]}</text>}
      </g>)}
      <polygon points={`${NOTCH - 5},${TAPE.y - 14} ${NOTCH + 5},${TAPE.y - 14} ${NOTCH},${TAPE.y - 7}`} className="va-notch" />
      <text x={NOTCH} y={TAPE.y - 22} className="va-read" textAnchor="middle" dominantBaseline="central" data-readout="spin">{Math.round(angles.spin) % 360}°</text>
      <rect x={TAPE.left - 4} y={TAPE.y - 7} width={TAPE.right - TAPE.left + 8} height="22" className="va-tape-hit" onPointerDown={tapeDown} onPointerMove={tapeMove} onPointerUp={tapeUp} onPointerCancel={tapeUp} />
    </g>
    <g className="va-lens" role="slider" tabIndex={0} aria-label={t('Perspective angle')} aria-valuemin={0} aria-valuemax={LENS.max} aria-valuenow={lens} aria-valuetext={lens ? `${lens} degrees` : 'Flat'} onKeyDown={lensKey}
      onPointerDown={lensDown} onPointerMove={lensMove} onPointerUp={lensUp} onPointerCancel={lensUp}>
      <title>{`Perspective angle: drag up for more, down for less. Click to ${lens ? 'go flat (parallel lines stay parallel)' : `go back to ${lensLabel(lastLens.current)}`}`}</title>
      <rect x={LENS_BOX.x} y={LENS_BOX.y} width={LENS_BOX.w} height={LENS_BOX.h} rx="6" className="va-lens-box" />
      <text x={LENS_BOX.x + 20} y={LENS_BOX.y + LENS_BOX.h / 2 + 0.5} className="va-lens-read" textAnchor="middle" dominantBaseline="central" data-readout="lens">{lensLabel(lens)}</text>
      <path d={`M${LENS_BOX.x + 39} ${LENS_BOX.y + 10} l3.5 -3.5 l3.5 3.5 M${LENS_BOX.x + 39} ${LENS_BOX.y + 14} l3.5 3.5 l3.5 -3.5`} className="va-lens-arrows" />
      <text x={LENS_BOX.x + LENS_BOX.w / 2} y={LENS_BOX.y + LENS_BOX.h + 11} className="va-face" textAnchor="middle">perspective</text>
    </g>
  </svg>;
}
