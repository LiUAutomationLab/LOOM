// The panel side of routing by clicks (tool guide audit, batch D, 2026-12-09; the rules are in routePicks.js, the 3D side in pickOverlay.js):
// useRoutePicks sends the markers the open row takes to the 3D view and writes a click on one into the rows; PortNameChoices, HarnessBuilder
// and LeadButton are drawn under a row by ModuleForm.
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import InfoTip from './InfoTip.jsx';
import './pickOverlay.css';   // the harness builder's rows
import { referenceFor } from './featureGuide.js';
import { lengthText } from './moduleCommands.js';
import { ALONG_PICKED, HARNESS_CLASSES, LEAD_FOR_FEATURE, MARKER_PICKED, PICKABLES, PICK_MARKERS, alongFieldFor, alongOf, alongValues, harnessNodes, leadFor,
  moduleOfReference, namesWith, nodeLabel, nodeMarkers, portClickValues, portMarkers, portNamesOf, routeInTrace, segmentsOf, wantsPortMarkers, withSegment, withoutSegment } from './routePicks.js';
import { t } from './i18n/index.js';

const short = cls => String(cls || '').split('.').pop();
const EMPTY = { ports: [], curves: [] };

export function useRoutePicks({ className, rows = [], active, values, setValues, setActive, setPicked, moduleOfObject, suggestions = [], visible = true, units = 'm', decimals = 2 }) {
  const [pickables, setPickables] = useState(() => window.mtPickables || EMPTY);
  useEffect(() => {
    const read = () => setPickables(window.mtPickables || EMPTY);
    window.addEventListener(PICKABLES, read);
    return () => window.removeEventListener(PICKABLES, read);
  }, []);
  const moduleOf = useCallback(id => (moduleOfObject ? moduleOfObject(id) : null) || null, [moduleOfObject]);
  const [firstNode, setFirstNode] = useState(null);
  const row = rows.find(item => item.name === active) || null;
  const harness = HARNESS_CLASSES.has(short(className));
  const nodes = useMemo(() => (harness ? harnessNodes(values.nodes, values.nodeNames) : []), [harness, values.nodes, values.nodeNames]);
  const routeModule = alongFieldFor(className) ? moduleOfReference(values.route) : null;
  const markers = useMemo(() => {
    if (wantsPortMarkers(className, row)) return portMarkers(pickables.ports, moduleOf, row.type === 'Port' ? [values[row.name]] : []);
    if (harness && (active === 'segments' || active === 'nodeNames')) return nodeMarkers(nodes, firstNode);
    return [];
  }, [className, row, pickables, moduleOf, values, harness, active, nodes, firstNode]);
  const [trace, setTrace] = useState(() => window.mtGuideTrace || null);
  useEffect(() => { const read = () => setTrace(window.mtGuideTrace || null); window.addEventListener('mt-guide-trace', read); return () => window.removeEventListener('mt-guide-trace', read); }, []);
  const along = useMemo(() => {
    if (!routeModule) return [];
    const drawn = pickables.curves.filter(curve => moduleOf(curve.id) === routeModule).map(curve => ({ key: curve.id, points: curve.corners }));
    const built = drawn.length ? null : routeInTrace(trace, values.route);
    return built ? [{ key: `route:${values.route}`, points: built }] : drawn;
  }, [routeModule, pickables, moduleOf, trace, values.route]);
  const sentKey = JSON.stringify([markers.map(item => [item.key, item.chosen, item.at, item.label]), along, visible]);   // a rebuild that moves a part moves its markers
  useEffect(() => {
    window.dispatchEvent(new CustomEvent(PICK_MARKERS, { detail: visible && (markers.length || along.length) ? { markers, along } : null }));
  }, [sentKey]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => window.dispatchEvent(new CustomEvent(PICK_MARKERS, { detail: null })), []);
  const nextEmpty = (next, from) => rows.find(item => item.name !== from && item.required && !item.default && !String(next[item.name] ?? '').trim());
  useEffect(() => {
    if (!visible) return undefined;
    const onMarker = event => {
      const key = String(event.detail?.key || '');
      if (key.startsWith('node:')) {   // two node clicks make a segment FROM>TO; the names are filled in first (N1, N2 ...) where blank
        const index = Number(key.slice(5)), node = nodes[index];
        if (!node) return;
        if (firstNode === null || firstNode === index) { setFirstNode(firstNode === index ? null : index); setPicked(firstNode === index ? '' : `From ${nodeLabel(node)}: now click the node the segment runs to.`); return; }
        const names = namesWith(values.nodeNames, nodes.length, -1, '');
        const named = harnessNodes(values.nodes, names), from = named[firstNode]?.name, to = named[index]?.name;
        setValues(previous => ({ ...previous, nodeNames: names, segments: withSegment(previous.segments, from, to) }));
        setPicked(`Segment ${from}>${to} added`); setFirstNode(null);
        return;
      }
      const marker = markers.find(item => item.key === key);
      if (!marker || !row) return;
      const solid = referenceFor(marker.module, 'Solid', suggestions) || `${marker.module}.solid`;
      const filled = portClickValues(className, row.name, marker, solid);
      const next = { ...values, ...filled };
      setValues(previous => ({ ...previous, ...filled }));
      setPicked(`${row.name === 'solid' ? 'name' : row.name} = ${marker.label}`);
      const following = nextEmpty(next, row.name);
      if (following) setActive(following.name);
    };
    const onAlong = event => {
      const curve = along.find(item => item.key === event.detail?.key);
      if (!curve) return;
      const click = alongOf(curve.points, event.detail.segment, event.detail.t);
      const filled = alongValues(className, click, metres => lengthText(metres, units, decimals));
      setValues(previous => ({ ...previous, ...filled }));
      setPicked(Object.entries(filled).map(([name, text]) => `${name} = ${text}`).join(', '));
    };
    window.addEventListener(MARKER_PICKED, onMarker); window.addEventListener(ALONG_PICKED, onAlong);
    return () => { window.removeEventListener(MARKER_PICKED, onMarker); window.removeEventListener(ALONG_PICKED, onAlong); };
  });
  return { ports: pickables.ports, moduleOf, nodes, firstNode, setFirstNode, routeModule };
}

// Port in's name: the ports of the chosen part, as buttons (the box still takes a typed name).
export function PortNameChoices({ ports, moduleOf, solid, value, onChoose }) {
  const module = moduleOfReference(solid), names = portNamesOf(ports, moduleOf, module);
  if (!module) return <p className="step-hint">{t('Click a port in the 3D view.')} <InfoTip about={t('the port')}>{t('The click fills the part and the name. You can also choose the part first.')}</InfoTip></p>;
  if (!names.length) return <p className="step-hint">{t('{module} has no ports shown in the 3D view. Add one with Port on part.', { module: module })}</p>;
  return <span className="module-words" role="group" aria-label={t('Ports of the part')}>{names.map(name => <button type="button" key={name} className="module-word"
    aria-pressed={String(value ?? '') === JSON.stringify(name)} onClick={() => onChoose(JSON.stringify(name))}>{name}</button>)}</span>;
}

// Harness: the nodes with a name box each, and the segments, made by clicking two nodes (here or in the 3D view). The lists stay as text above.
export function HarnessBuilder({ rowName, values, nodes, firstNode, onFirst, setValues }) {
  const segments = segmentsOf(values.segments);
  if (!nodes.length && /\w/.test(values.parts || '')) return rowName === 'segments' ? <p className="step-hint">{t('Join the connectors and clips in the table.')}</p> : null;
  if (!nodes.length) return <p className="step-hint">{t('Click the node points first.')} <InfoTip about={t('the nodes')}>{t('Click them in the 3D view (Node points), then name them and join them here.')}</InfoTip></p>;
  const pick = node => {
    if (firstNode === null || firstNode === node.index) { onFirst(firstNode === node.index ? null : node.index); return; }
    const names = namesWith(values.nodeNames, nodes.length, -1, ''), named = harnessNodes(values.nodes, names);
    setValues(previous => ({ ...previous, nodeNames: names, segments: withSegment(previous.segments, named[firstNode].name, named[node.index].name) }));
    onFirst(null);
  };
  return <div className="harness-builder" role="group" aria-label={t('Harness nodes and segments')}>
    {rowName === 'nodeNames' && nodes.map(node => <label key={node.index} className="harness-node"><small>{t('Node')} {node.index + 1}</small>
      <input aria-label={`Node ${node.index + 1} name`} value={node.name} placeholder={`N${node.index + 1}`} spellCheck={false}
        onChange={event => { const text = event.target.value; setValues(previous => ({ ...previous, nodeNames: namesWith(previous.nodeNames, nodes.length, node.index, text) })); }} /></label>)}
    {rowName === 'segments' && <>
      <span className="module-words" role="group" aria-label={t('Nodes to join')}>{nodes.map(node => <button type="button" key={node.index} className="module-word"
        aria-pressed={firstNode === node.index} onClick={() => pick(node)}>{nodeLabel(node)}</button>)}</span>
      <p className="step-hint">{firstNode === null ? t('Click two nodes, here or in the 3D view, to join them with a segment.') : t('From {value}: click the node it runs to.', { value: nodeLabel(nodes[firstNode]) })}</p>
      {segments.length > 0 && <ul className="harness-segments">{segments.map((segment, index) => <li key={segment}>{segment.replace('>', ' to ')}
        <button type="button" className="module-word" aria-label={t('Remove segment {segment}', { segment: segment })} onClick={() => setValues(previous => ({ ...previous, segments: withoutSegment(previous.segments, index) }))}>{t('Remove')}</button></li>)}</ul>}
    </>}
  </div>;
}

// "Make a pipe route first" / "Add a port first" under a row nothing in the model can fill yet.
export function LeadButton({ className, row, values, suggestions, ports }) {
  const lead = leadFor(className, row, values, suggestions, ports);
  if (!lead) return null;
  return <button type="button" className="module-word" title={lead.title}
    onClick={() => window.dispatchEvent(new CustomEvent(LEAD_FOR_FEATURE, { detail: { class: className, values, row: { name: row.name, type: row.type }, opens: lead.opens } }))}>{lead.label}</button>;
}
