import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { RefreshCw, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { useDisplayUnits } from './documentSettings.js';
import { sheetFlatFor } from './sheetFlat.js';
import { BEND_COLOURS, PICKED_COLOUR, bendOverlay, bendRows, flatViewUrl, nearestBend, outlinePath, sameBend, viewBoxOf } from './sheetFlatView.js';
import './sheetFlatPanel.css';
import { t } from './i18n/index.js';
import { useFloatingPanel } from './floatingPanel.jsx';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

// Sheet > Flat view (audit SM-012, 2026-12-08): the open model's sheet-metal parts drawn flat beside the 3D view, with the bend list. A bend is
// picked by its row, by its line in the drawing, or by a click on the part in the 3D view (near the bend); it is then shown in all three.
// The model is not changed. Opened by P6Dialogs on sheet:flat-view.
export default function SheetFlatPanel({ sourcePath, onClose }) {
  const float = useFloatingPanel('sheet-flat');   // moved by its header, folded to it (floatingPanel.jsx)
  const display = useDisplayUnits();
  const [view, setView] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [partIndex, setPartIndex] = useState(0), [picked, setPicked] = useState(null), [ticket, setTicket] = useState(0);
  const [, setFlattened] = useState(0);
  useEffect(() => {      // Sheet > Flatten turned on or off while the panel is open: draw the bend lines on the part as it is now shown
    const on = () => window.setTimeout(() => setFlattened(value => value + 1), 0);
    window.addEventListener('mt-sheet-flatten', on);
    return () => window.removeEventListener('mt-sheet-flatten', on);
  }, []);
  const laid = sheetFlatFor(sourcePath);      // Sheet > Flatten is on: the 3D view shows the parts laid flat, so its bend lines are the laid ones
  useEffect(() => {
    let cancelled = false;
    setBusy(true); setError('');
    fetch(flatViewUrl(sourcePath)).then(async response => {
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(data?.error || `Request failed (${response.status})`);
      return data;
    }).then(data => { if (!cancelled) { setView(data); setPartIndex(index => (index < (data.parts || []).length ? index : 0)); } },
      failure => { if (!cancelled) { setView(null); setError(failure.message); } }).finally(() => { if (!cancelled) setBusy(false); });
    return () => { cancelled = true; };
  }, [sourcePath, ticket]);
  const parts = useMemo(() => view?.parts || [], [view]);
  useEffect(() => { fire('mt-analysis-overlay', parts.length ? bendOverlay(parts, picked, laid) : null); }, [parts, picked, laid]);
  useEffect(() => {      // a click on a part in the 3D view picks the bend nearest it (the 3D view sends the point while the panel is open)
    fire('mt-analysis-pick', { active: true });
    const onPick = event => {
      const found = nearestBend(parts, event.detail?.body, event.detail?.point || [0, 0, 0], laid, event.detail?.snap || 0);
      if (found) { setPartIndex(found.part); setPicked(found); } else setPicked(null);
    };
    window.addEventListener('mt-measure-pick', onPick);
    return () => window.removeEventListener('mt-measure-pick', onPick);
  }, [parts, laid]);
  useEffect(() => () => { fire('mt-analysis-overlay', null); fire('mt-analysis-pick', { active: false }); }, []);
  const choose = useCallback(number => setPicked(current => (sameBend(current, { part: partIndex, number }) ? null : { part: partIndex, number })), [partIndex]);
  const part = parts[partIndex], rows = bendRows(part, display);
  return <aside ref={float.ref} style={float.style} className={`analysis-panel sheet-flat-panel ${float.className}`} role="dialog" aria-label={t('Flat view')} onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
    <div className="analysis-heading" {...float.grip}>
      <strong className="sheet-flat-title">{t('Flat view')}</strong>
      {parts.length > 1 && <select aria-label={t('Part')} value={partIndex} onChange={event => { setPartIndex(Number(event.target.value)); setPicked(null); }}>
        {parts.map((item, index) => <option key={item.id || index} value={index}>{item.label}</option>)}</select>}
      <button type="button" className="icon-button" title={t('Read the model again (after a change or a save)')} aria-label={t('Refresh')} disabled={busy} onClick={() => setTicket(value => value + 1)}><RefreshCw size={14} /></button>
      {float.foldButton}
      <button type="button" className="icon-button" title={t('Close and clear the view')} aria-label={t('Close')} onClick={onClose}><X size={15} /></button>
    </div>
    <div className="analysis-body">
      {error && <p className="three-group-error" role="alert">{error}</p>}
      {busy && <p className="dialog-hint" role="status">{t('Laying the parts flat…')}</p>}
      {!busy && view && !parts.length && <p className="dialog-hint">The model has no sheet-metal parts: start one with Sheet &gt; Base flange.</p>}
      {part?.error && <p className="three-group-error" role="alert">{part.label}: {part.error}</p>}
      {part && !part.error && <>
        <svg className="sheet-flat-drawing" viewBox={viewBoxOf(part)} role="img" aria-label={t('{label} flat', { label: part.label })} preserveAspectRatio="xMidYMid meet">
          <g className="sheet-flat-outline" vectorEffect="non-scaling-stroke">{part.outline.map((item, index) => <path key={index} d={outlinePath(item)} vectorEffect="non-scaling-stroke" />)}</g>
          {part.bends.map(bend => {
            const chosen = sameBend(picked, { part: partIndex, number: bend.number }), [[x1, y1], [x2, y2]] = bend.flat;
            return <g key={bend.number} className={`sheet-flat-bend${chosen ? ' is-picked' : ''}`} onClick={() => choose(bend.number)}>
              <title>{t('Bend {number}: {direction} {angle}°', { number: bend.number, direction: bend.direction, angle: bend.angle })}</title>
              <line x1={x1} y1={-y1} x2={x2} y2={-y2} className="sheet-flat-hit" vectorEffect="non-scaling-stroke" />
              <line x1={x1} y1={-y1} x2={x2} y2={-y2} stroke={chosen ? PICKED_COLOUR : BEND_COLOURS[bend.direction]} vectorEffect="non-scaling-stroke" />
            </g>;
          })}
        </svg>
        <p className="dialog-hint">{t('Green bends up, orange down.')} <InfoTip about={t('the bends')}>{t('Click a bend in the list, on the drawing or on the part in the 3D view.')}</InfoTip></p>
        {rows.length > 0 ? <div className="analysis-rows"><table className="parameter-table sheet-flat-bends">
          <thead><tr><th>{t('Bend')}</th><th>{t('Direction')}</th><th>{t('Angle')}</th><th>{t('Radius')}</th><th>{t('Length')}</th><th>{t('Flange')}</th></tr></thead>
          <tbody>{rows.map(row => <tr key={row.number} className={sameBend(picked, { part: partIndex, number: row.number }) ? 'is-picked' : ''} tabIndex={0}
            onClick={() => choose(row.number)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); choose(row.number); } }}>
            <td>{row.number}</td><td>{row.direction}</td><td>{row.angle}</td><td>{row.radius}</td><td>{row.length}</td><td>{row.flange}</td></tr>)}</tbody>
        </table></div> : <p className="dialog-hint">{t('This part has no straight bends.')}</p>}
      </>}
    </div>
  </aside>;
}
