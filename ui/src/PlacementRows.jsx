// Rows of the feature panel for the tools that took typed coordinates or directions (tool guide audit batch F, 2026-12-09; clickPlacement.js):
//  - a Direction and a Distance for a move or a step given as three lengths (Move, Place, Place many, Linear and Rectangular pattern of bodies):
//    the way is +X ... -Z or along an edge clicked in the 3D view, and an arrow from the body drags the distance (TG-108, 109, 219, 225, 231);
//  - Lies in (XY, XZ, YZ) for a rounded rectangle instead of its u and v vectors (TG-178);
//  - Then: Holes, Tapped holes or Fasteners at the points a Bolt circle, Line of points or Grid makes (TG-115, 116, 119).
// useCoordinateClick: while a row of typed coordinates is open (a point, a tube end, a centre), a click in the 3D view fills x, y and z.
import React, { useEffect, useState } from 'react';
import InfoTip from './InfoTip.jsx';
import { coordinateTriple, coordinatesOf, lengthTriplesFor, nextCoordinateRow, PLANE_VECTORS, planeOfVectors, planeVectorClass, pointsOutputFor, SERIES_LEADS, leadBindings } from './clickPlacement.js';
import { alongEdge, arrowBody, axisUnit, chooseDirection, readTriple, readWay, reversed, setDistance, shownKey, tripleChoices, wayChoices, wayValues } from './lengthDirection.js';
import { lengthMetres, lengthText } from './moduleCommands.js';
import { t } from './i18n/index.js';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const defaultsOf = info => Object.fromEntries((info?.parameters || []).map(row => [row.name, row.default]));
const hasFields = (info, fields) => fields.every(name => (info?.parameters || []).some(row => row.name === name));

// The series to open once the points are in (TG-115, 116, 119): the points panel's Then button sets it and sends the form; the ribbon names the new
// module in `mt-select-feature`, and the series opens with its `at` on that module's points.
let pendingLead = null;
const LEAD_WAIT_MS = 20000;
if (typeof window !== 'undefined') {
  window.addEventListener('mt-select-feature', event => {
    const lead = pendingLead, name = event.detail?.name;
    if (!lead || !name) return;
    pendingLead = null;
    if (Date.now() - lead.at > LEAD_WAIT_MS) return;
    const bindings = leadBindings(lead.from, name);
    if (bindings) window.setTimeout(() => fire('mt-insert-module', { class: lead.class, bindings }), 80);   // after the points panel has closed
  });
}

/** While a coordinate row is open (and no point field takes the clicks), a click on a corner, edge or face fills the row's x, y and z. */
export function useCoordinateClick({ cls, active, visible, pickTarget, setValues, setActive, setPicked, units, decimals }) {
  const triple = !pickTarget && visible ? coordinateTriple(cls, active) : null, key = triple ? `${triple.index}:${triple.snap}` : '';
  useEffect(() => {
    if (!triple) return undefined;
    fire('mt-pick-points', { active: true, snap: triple.snap });
    const onPoint = event => {
      const point = event.detail?.point;
      if (!Array.isArray(point) || point.some(value => !Number.isFinite(value))) return;
      setValues(previous => ({ ...previous, ...coordinatesOf(triple.fields, point, metres => lengthText(metres, units, decimals)) }));
      setPicked(`${triple.what.replace(/^the /, '')} placed on the ${event.detail.kind || 'model'}`);
      const next = nextCoordinateRow(cls, triple.index);
      if (next) setActive(next);
    };
    window.addEventListener('mt-point-picked', onPoint);
    return () => { window.removeEventListener('mt-point-picked', onPoint); fire('mt-pick-points', { active: false }); };
  }, [key, units, decimals]);   // eslint-disable-line react-hooks/exhaustive-deps
}

function DistanceBox({ label, metres, units, decimals, onCommit }) {
  const shown = Number.isFinite(metres) ? lengthText(metres, units, decimals) : '';
  const [text, setText] = useState(shown);
  useEffect(() => { setText(shown); }, [shown]);
  const commit = () => { const value = lengthMetres(text, [], units); if (value !== null && Number.isFinite(value)) onCommit(Math.abs(value)); else setText(shown); };
  return <input aria-label={label} className="mf-distance" value={text} spellCheck={false} onChange={event => setText(event.target.value)} onBlur={commit}
    onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); event.stopPropagation(); commit(); } }} />;
}

export default function PlacementRows({ cls, info, values, setValues, active, setActive, setPicked, visible, inserting, units = 'mm', decimals = 2 }) {
  const display = { units, decimals }, defaults = defaultsOf(info);
  const triples = lengthTriplesFor(cls).filter(triple => hasFields(info, triple.fields));
  const [focus, setFocus] = useState(0), [edgeFor, setEdgeFor] = useState(null), [customFor, setCustomFor] = useState(() => new Set());
  useEffect(() => () => { pendingLead = null; }, []);   // a Then pressed in a panel that closed without inserting: nothing follows later
  const reading = (triple, from) => (triple.way ? readWay(triple.fields, from, defaults) : readTriple(triple.fields, from, defaults, units));   // a way only (Tee, TG-037): plain numbers
  const readings = triples.map(triple => reading(triple, values));
  const shown = triples[focus] && !triples[focus].way ? readings[focus] : null, body = arrowBody(values);
  const arrowKey = shown && shown.key !== 'custom' && !customFor.has(focus) && edgeFor === null ? `${body}|${(shown.unit || [1, 0, 0]).join(',')}|${shown.distance}` : '';
  // the arrow from the body along the way set, as long as the distance: drag its tip to set the distance, click it to reverse (LibraryWorkspace
  // resolves the body's middle: useMoveArrow.js)
  useEffect(() => {
    if (!visible || !arrowKey) return undefined;
    fire('mt-move-arrow', { module: body, direction: shown.unit || [1, 0, 0], length: shown.distance || 0 });
    return () => fire('mt-move-arrow', null);
  }, [visible, arrowKey, active]);   // eslint-disable-line react-hooks/exhaustive-deps   // active: back after a count's ring had the view's one handle
  useEffect(() => {
    if (!visible || !arrowKey) return undefined;
    const triple = triples[focus];
    const onDrag = event => {
      const metres = Number(event.detail?.length);
      if (!Number.isFinite(metres)) return;
      setValues(previous => ({ ...previous, ...setDistance(triple.fields, readTriple(triple.fields, previous, defaults, units), metres, display) }));
      setPicked(`${triple.distance} set by dragging in the 3D view`);
    };
    const onFlip = () => { setValues(previous => ({ ...previous, ...reversed(triple.fields, readTriple(triple.fields, previous, defaults, units), display) })); setPicked('Reversed by clicking the arrow in the 3D view'); };
    window.addEventListener('mt-direction-drag', onDrag); window.addEventListener('mt-direction-flip', onFlip);
    return () => { window.removeEventListener('mt-direction-drag', onDrag); window.removeEventListener('mt-direction-flip', onFlip); };
  }, [visible, arrowKey, focus]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Along an edge: the next click on a straight edge sets the way
  useEffect(() => {
    if (edgeFor === null || !visible || !triples[edgeFor]) return undefined;
    const triple = triples[edgeFor];
    fire('mt-pick-points', triple.way ? { active: true } : { active: true, only: 'edge' });   // a way only: an edge (along it) or a face (out of it)
    const onPoint = event => {
      const way = event.detail?.direction;
      if (!Array.isArray(way) || !(Math.hypot(...way) > 0)) { setPicked(triple.way ? 'Click a straight edge or a face: the way runs along the edge or out of the face' : 'Click a straight edge: its direction is the way'); return; }
      setValues(previous => ({ ...previous, ...(triple.way ? wayValues(triple.fields, way) : alongEdge(triple.fields, readTriple(triple.fields, previous, defaults, units), way, display)) }));
      setPicked(triple.way ? `${triple.label} set ${event.detail?.kind === 'face' ? 'out of the face' : 'along the edge'} clicked. Reverse turns it round` : `${triple.label} set along the edge clicked. Click the arrow to turn it round`);
      setEdgeFor(null);
    };
    window.addEventListener('mt-point-picked', onPoint);
    return () => { window.removeEventListener('mt-point-picked', onPoint); fire('mt-pick-points', { active: false }); };
  }, [edgeFor, visible]);   // eslint-disable-line react-hooks/exhaustive-deps

  const rows = triples.map((triple, index) => {
    const now = readings[index], custom = now.key === 'custom' || customFor.has(index), turn = from => (triple.way ? (from.unit ? wayValues(triple.fields, from.unit.map(value => -value)) : {}) : reversed(triple.fields, from, display));
    const choose = key => {
      setFocus(index);
      setCustomFor(previous => { const next = new Set(previous); if (key === 'custom') next.add(index); else next.delete(index); return next; });
      if (key === 'edge') { setActive(triple.fields[0]); setEdgeFor(index); setPicked(triple.way ? 'Click a straight edge or a face in the 3D view: the way runs along the edge or out of the face' : 'Click a straight edge in the 3D view: the way runs along it'); return; }
      setEdgeFor(previous => (previous === index ? null : previous));
      setValues(previous => ({ ...previous, ...(triple.way ? wayValues(triple.fields, axisUnit(key)) : chooseDirection(triple.fields, readTriple(triple.fields, previous, defaults, units), key, display)) }));
    };
    return <div className="step-row inline direction" data-step={`direction-${index}`} key={triple.fields[0]} onFocus={() => setFocus(index)}>
      <div className="step-head static"><span className="step-dot">⇄</span><span className="step-name">{triple.label}</span>
        <span className="mf-direction">
          <select aria-label={t('{label}: which way', { label: triple.label })} title={t('Which way: along X, Y or Z, or along an edge you click in the 3D view. The arrow in the view drags the distance; a click on it turns it round.')}
            value={edgeFor === index ? 'edge' : custom ? 'custom' : shownKey(now)} onChange={event => choose(event.target.value)}>
            {(triple.way ? wayChoices(now) : tripleChoices(now)).map(choice => <option key={choice.key} value={choice.key}>{choice.label}</option>)}
          </select>
          {!custom && now.unit && <button type="button" className="module-word" title={t('Turn it the other way')} onClick={() => { setFocus(index); setValues(previous => ({ ...previous, ...turn(reading(triple, previous)) })); }}>{t('Reverse')}</button>}
        </span></div>
      {!custom && !triple.way && <div className="step-head static"><span className="step-dot" /><span className="step-name">{triple.distance}</span>
        <DistanceBox label={t('{distance} in {units}', { distance: triple.distance, units: units })} metres={now.distance ?? 0} units={units} decimals={decimals}
          onCommit={metres => { setFocus(index); setValues(previous => ({ ...previous, ...setDistance(triple.fields, readTriple(triple.fields, previous, defaults, units), metres, display) })); }} /></div>}
      {custom && <div className="step-head static"><span className="step-dot" /><span className="step-name">{triple.fields.join(', ')}</span>
        <span className="mf-direction">{triple.fields.map(name => <input key={name} aria-label={t('{name} expression', { name: name })} className="mf-distance" value={values[name] ?? ''} placeholder={String(defaults[name] ?? '')} spellCheck={false}
          onChange={event => setValues(previous => ({ ...previous, [name]: event.target.value }))} />)}</span></div>}
      {edgeFor === index && <p className="step-hint inline-hint">{triple.way ? <>{t('Click a straight edge or a face.')} <InfoTip about={t('the direction')}>{t('The way runs along the edge, or out of the face: the end face of a pipe for the header, its side for a branch.')}</InfoTip></> : <>{t('Click a straight edge.')} <InfoTip about={t('the direction')}>{t('The way runs along the edge, from the end nearer its start.')}</InfoTip></>}</p>}
    </div>;
  });

  const plane = planeVectorClass(cls) && hasFields(info, ['ux', 'vz']) ? planeOfVectors(values, defaults) : null;
  const points = inserting && pointsOutputFor(cls);
  return <>
    {rows}
    {plane && <div className="step-row inline direction" data-step="lies-in"><div className="step-head static"><span className="step-dot">▭</span><span className="step-name">{t('Lies in')}</span>
      <span className="mf-direction"><select aria-label={t('Plane the rectangle lies in')} title={t('The plane the width and height run in: XY is flat, XZ and YZ stand up. Other: the u and v directions under More.')} value={plane}
        onChange={event => { const chosen = PLANE_VECTORS[event.target.value]; if (chosen) setValues(previous => ({ ...previous, ...chosen })); }}>
        {Object.keys(PLANE_VECTORS).map(key => <option key={key} value={key}>{key}</option>)}
        <option value="other" disabled={plane !== 'other'}>{t('Other (u, v under More)')}</option></select></span></div></div>}
    {points && <div className="step-row inline direction" data-step="then"><div className="step-head static"><span className="step-dot">→</span><span className="step-name">{t('Then')}</span>
      <span className="mf-direction">{SERIES_LEADS.map(lead => <button type="button" key={lead.class} className="module-word" title={lead.title}
        onClick={event => { pendingLead = { class: lead.class, from: cls, at: Date.now() }; event.currentTarget.form?.requestSubmit(); }}>{lead.label}</button>)}</span></div>
      <p className="step-hint inline-hint">{t('Points only: Then inserts them and adds a hole or fastener.')}</p></div>}
  </>;
}
