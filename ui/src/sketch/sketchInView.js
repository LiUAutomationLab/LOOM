// Audit SK-019 (2026-12-08): the sketch editor's side of showing the part shaded behind the drawing and of orbit (the 3D view's side is
// sketchInViewScene.js; the arithmetic is sketchCamera.js). While drawing, every change of the editor's view (pan, zoom, a resize) is sent to the 3D
// view, which stands normal to the plane at the same scale and pan. Orbit hands the mouse to the 3D view and sends the sketch's outline to be drawn
// on its plane there; Normal To brings the editor back. While orbited (round 3), a press near a point drags it on the plane and, with a drawing
// tool, a click places on the plane: the 3D view meets the pointer with the plane and the editor's own handlers run on that plane point.
// Round 4: the pointer moving over the turned view (no button held) is met with the plane too ('hover'), so the editor's cursor, snaps and the
// rubber band follow it; the rubber band (the line, arc, rectangle... being drawn, before the next click) is sent to be drawn on the plane.
import { useEffect, useRef } from 'react';

// The outline of the sketch for the 3D view: each edge's points in (u, v), split into profile edges and construction (dashed, left out of a profile).
// `points` (SK-019, round 3): the sketch's points as [name, u, v]: a press near one in the turned view drags it on the plane.
export function orbitLines(edges, lineOf, isConstruction, points = []) {
  const lines = [], construction = [];
  for (const edge of edges) { const at = lineOf(edge); if (at?.length > 1) (isConstruction(edge) ? construction : lines).push(at); }
  return { lines, construction, points };
}

// Audit SK-019 (round 3): a press, move or release in the turned 3D view, met with the sketch plane ({ phase, uv, button, keys }), as the pointer
// event the editor's own handlers read: at the editor's screen place of that plane point (`toScreen`), on its drawing (`target`).
export function planePointerEvent({ phase, uv, button = 0, keys = {} }, toScreen, box, target) {
  const [x, y] = toScreen(uv), type = { down: 'pointerdown', move: 'pointermove', hover: 'pointermove', up: 'pointerup' }[phase];
  return { type, clientX: box.left + x, clientY: box.top + y, button, buttons: phase === 'up' || phase === 'hover' ? 0 : 1, detail: 1, pointerId: 52019, isPrimary: true, pointerType: 'mouse',
    altKey: Boolean(keys.alt), shiftKey: Boolean(keys.shift), ctrlKey: Boolean(keys.ctrl), metaKey: Boolean(keys.meta), currentTarget: target, target, fromPlane: true,
    preventDefault: () => {}, stopPropagation: () => {} };
}

// Audit SK-019 (round 4): what the 3D view draws of the rubber band: the editor's own 2D preview (a (u, v) polyline, the same one the drawing
// shows) and any ghost outlines (Mirror's), each a polyline of two or more points.
export function draftLines(preview, ghosts = []) {
  return [preview, ...(ghosts || [])].filter(line => Array.isArray(line) && line.length > 1).map(line => line.map(([u, v]) => [u, v]));
}

// Audit SK-019 (round 4): while orbited, every pointer move (the store the editor's pointer layers read) and every change of the draft sends the
// rubber band to the 3D view ({ action: 'draft', lines }); it is sent again only when it changed, and cleared when orbit ends. `linesOf(cursor)`
// is made by the editor's last render, so it sees the draft and tool as they are; `deps` are what change the band without the pointer moving.
export function useSketchDraftInView({ orbit, store, linesOf, deps = [] }) {
  const latest = useRef(linesOf);
  latest.current = linesOf;
  useEffect(() => {
    if (!orbit) return undefined;
    let last = null;
    const send = lines => window.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail: { action: 'draft', lines } }));
    const update = () => {
      let lines = [];
      try { lines = latest.current(store.get()) || []; } catch { lines = []; }
      const key = JSON.stringify(lines);
      if (key !== last) { last = key; send(lines); }
    };
    update();
    const off = store.subscribe(update);
    return () => { off(); if (last && last !== '[]') send([]); };
  }, [orbit, store, ...deps]);   // eslint-disable-line react-hooks/exhaustive-deps
}

export function useSketchInView({ host, plane, view, size, name, orbit, outline, onTurned, onNormal, onPlanePointer, drawing = false }) {
  const calls = useRef({ onTurned, onNormal, onPlanePointer });
  calls.current = { onTurned, onNormal, onPlanePointer };
  const send = detail => window.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail }));
  useEffect(() => {   // drawing: the 3D view follows the editor's view
    if (orbit || !host.current || !size.w || !size.h) return;
    send({ action: 'follow', plane, view: { scale: view.scale, ox: view.ox, oy: view.oy }, editor: host.current, name });
  }, [orbit, plane, view.scale, view.ox, view.oy, size.w, size.h, name]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // orbit: the sketch is drawn in the 3D view, on its plane
    if (orbit) send({ action: 'orbit', plane, name, drawing, ...outline() });
  }, [orbit, plane, outline, drawing]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const turned = () => calls.current.onTurned?.(), normal = () => calls.current.onNormal?.(), pointer = event => calls.current.onPlanePointer?.(event.detail);
    window.addEventListener('mt-sketch-turned', turned); window.addEventListener('mt-sketch-normal', normal); window.addEventListener('mt-sketch-plane-pointer', pointer);
    return () => { window.removeEventListener('mt-sketch-turned', turned); window.removeEventListener('mt-sketch-normal', normal); window.removeEventListener('mt-sketch-plane-pointer', pointer); send({ action: 'end' }); };
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
}
