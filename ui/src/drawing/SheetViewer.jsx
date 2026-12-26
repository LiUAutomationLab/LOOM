import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Maximize, ZoomIn, ZoomOut } from 'lucide-react';
import { sizeUnder } from './SheetSize.jsx';
import { t } from '../i18n/index.js';

// a view's place on the sheet, in millimetres from the lower left corner
const Mark = ({ box: [left, bottom, right, top], height }) => <div className="drawing-mark" style={{ left: left - 4, top: height - top - 4, width: right - left + 8, height: top - bottom + 8 }} />;

/** The drawn sheet on its paper: the wheel zooms, dragging moves it, a double click fits it. `marked` outlines one of its views;
 *  `onRole` is told which part of the sheet (its data-role) was clicked. With a tool chosen `onSpot` is told instead where on the paper, in mm from its
 *  lower left corner; `spots` are shown there. `onSize` is told of a size that was double-clicked. */
export default function SheetViewer({ svg, sheet, busy, empty, marked, onRole, onSpot, onSize, spots = [], children }) {
  const box = useRef(null);
  const [view, setView] = useState({ zoom: 1, x: 0, y: 0 });
  const drag = useRef(null);
  const fit = useCallback(() => {
    const host = box.current;
    if (!host || !sheet) return;
    const pad = 24, scale = Math.min((host.clientWidth - pad * 2) / sheet.width, (host.clientHeight - pad * 2) / sheet.height);
    setView({ zoom: scale, x: (host.clientWidth - sheet.width * scale) / 2, y: (host.clientHeight - sheet.height * scale) / 2 });
  }, [sheet?.width, sheet?.height]);
  useEffect(() => { fit(); }, [fit]);
  useEffect(() => {
    const host = box.current;
    if (!host) return undefined;
    const observer = new ResizeObserver(() => fit());
    observer.observe(host);
    const onFit = () => fit();
    window.addEventListener('mt-drawing-fit', onFit);
    return () => { observer.disconnect(); window.removeEventListener('mt-drawing-fit', onFit); };
  }, [fit]);
  const zoomAt = (factor, cx, cy) => setView(current => {
    const zoom = Math.min(40, Math.max(0.2, current.zoom * factor));
    const k = zoom / current.zoom;
    return { zoom, x: cx - (cx - current.x) * k, y: cy - (cy - current.y) * k };
  });
  const onWheel = event => {
    const rect = box.current.getBoundingClientRect();
    zoomAt(event.deltaY < 0 ? 1.15 : 1 / 1.15, event.clientX - rect.left, event.clientY - rect.top);
  };
  const centre = () => ({ cx: (box.current?.clientWidth || 0) / 2, cy: (box.current?.clientHeight || 0) / 2 });
  const twice = event => {
    const size = onSize && !onSpot && sizeUnder(event.clientX, event.clientY), rect = box.current.getBoundingClientRect();
    if (size) onSize({ ...size, x: event.clientX - rect.left, y: event.clientY - rect.top }); else fit();
  };
  return <div className={`drawing-viewer${onSpot ? ' placing' : ''}`} ref={box} onWheel={onWheel}
    onPointerDown={event => { drag.current = { x: event.clientX, y: event.clientY, view }; event.currentTarget.setPointerCapture(event.pointerId); }}
    onPointerMove={event => { const start = drag.current; if (start) setView({ ...start.view, x: start.view.x + event.clientX - start.x, y: start.view.y + event.clientY - start.y }); }}
    onPointerUp={event => {
      const start = drag.current; drag.current = null;
      if (!start || Math.hypot(event.clientX - start.x, event.clientY - start.y) >= 4) return;   // it was dragged
      if (onSpot && sheet) { const rect = box.current.getBoundingClientRect(); onSpot([(event.clientX - rect.left - view.x) / view.zoom, sheet.height - (event.clientY - rect.top - view.y) / view.zoom]); }
      else if (onRole) onRole(document.elementsFromPoint(event.clientX, event.clientY).map(node => node.getAttribute?.('data-role')).find(Boolean) || '');   // the pointer is captured, so the click itself is told only to the viewer
    }} onDoubleClick={twice} aria-label={t('Drawing sheet')}>
    {svg && sheet ? <div className="drawing-paper" style={{ width: `${sheet.width}px`, height: `${sheet.height}px`, transform: `translate(${view.x}px, ${view.y}px) scale(${view.zoom})` }}><div className="drawing-svg" dangerouslySetInnerHTML={{ __html: svg }} />{marked && sheet.views?.[marked] && <Mark box={sheet.views[marked]} height={sheet.height} />}</div> : <div className="drawing-empty">{busy ? t('Drawing the sheet…') : empty || t('No sheet to show yet.')}</div>}
    {sheet && spots.map(([x, y]) => <i key={`${x},${y}`} className="sheet-mark" style={{ left: view.x + x * view.zoom, top: view.y + (sheet.height - y) * view.zoom }} />)}
    {children}
    <div className="drawing-viewer-tools" onPointerDown={event => event.stopPropagation()}>
      <button type="button" title={t('Zoom in')} onClick={() => { const { cx, cy } = centre(); zoomAt(1.25, cx, cy); }}><ZoomIn size={15} /></button>
      <button type="button" title={t('Zoom out')} onClick={() => { const { cx, cy } = centre(); zoomAt(1 / 1.25, cx, cy); }}><ZoomOut size={15} /></button>
      <button type="button" title={t('Fit the sheet (double-click)')} onClick={fit}><Maximize size={15} /></button>
      {sheet && <span className="drawing-viewer-label">{sheet.size} {sheet.orientation} · {sheet.scale_label} · {sheet.projection === 'first' ? t('first angle') : t('third angle')}</span>}
    </div>
    {busy && svg && <div className="drawing-busy">{t('Updating…')}</div>}
  </div>;
}
