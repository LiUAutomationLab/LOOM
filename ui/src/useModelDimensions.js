// View > Dimensions (audit DM-102, DM-103): all, the selected feature's, or none. Feeds the lines to viewDimensions.js; a click on a value opens that step's sizes
// on the model (FeaturePills.jsx), where it can be changed.
import { useEffect, useMemo, useRef, useState } from 'react';
import { useDisplayUnits } from './documentSettings.js';
import { api } from './model.js';
import { modelDimensionItems, modelNoteItems, schemeLabel, sketchesShown } from './modelDimensions.js';
import { sketchSizeLines } from './sketchSizeLines.js';
import { STEP_EVENT, lastStep } from './selectedStep.js';
import { useSetting } from './useSettings.js';
import { frameOf, sketchPlane, toModel } from './sketchProfiles.js';

// The middle of a sketch, from the points of its solved curves.
const middleOf = (solved, place) => {
  const all = Object.values(solved.samples || {}).flat(), span = k => [Math.min(...all.map(p => p[k])), Math.max(...all.map(p => p[k]))];
  return all.length ? place([0, 1].map(k => { const [low, high] = span(k); return (low + high) / 2; })) : undefined;
};

export default function useModelDimensions({ active, moduleTools, wireframe, planes, path, solveSketch }) {
  const asked = useSetting('graphics.dimensions'), display = useDisplayUnits(), ticket = useRef(0);
  const [selected, setSelected] = useState(() => lastStep()?.module || '');
  useEffect(() => { const on = event => setSelected(event.detail?.module || ''); window.addEventListener(STEP_EVENT, on); return () => window.removeEventListener(STEP_EVENT, on); }, []);
  const [opened, setOpened] = useState('');      // a step whose sizes were opened by a double click (FeaturePills.jsx): its lines are drawn too, whatever is chosen under View (HS-002)
  useEffect(() => {
    const on = event => setOpened(event.detail?.module || ''), off = () => setOpened('');
    window.addEventListener('mt-feature-pills', on); window.addEventListener('mt-feature-pills-hidden', off);
    return () => { window.removeEventListener('mt-feature-pills', on); window.removeEventListener('mt-feature-pills-hidden', off); };
  }, []);
  const mode = asked === 'none' && opened ? 'feature' : asked, shownStep = useMemo(() => [...new Set([selected, opened])].filter(Boolean), [selected, opened]);
  const modules = moduleTools?.modules, parameters = moduleTools?.parameters || [];
  useEffect(() => {
    const send = items => window.dispatchEvent(new CustomEvent('mt-view-dimensions', { detail: { source: 'model', items } }));
    const now = ++ticket.current;
    if (!active) return undefined;
    if (!modules) { send([]); return undefined; }
    if (mode === 'drawing') {      // the sizes its drawing needs, worked out by the drawing engine (DM-146)
      send([]);
      api('/api/library/analysis', { method: 'POST', body: JSON.stringify({ path, kind: 'size-scheme', options: {}, ...(moduleTools?.source == null ? {} : { source: moduleTools.source }) }) }).then(found => {
        if (now !== ticket.current) return;
        send(found.items.map(row => ({ ...row, label: row.note ? row.label : schemeLabel(row, display) })));
        const said = [found.left_out && `${found.left_out} more sizes are not shown.`, ...found.notes].filter(Boolean);
        if (said.length) window.dispatchEvent(new CustomEvent('mt-notify', { detail: { kind: 'info', key: 'size-scheme', title: '', message: said.join(' '), source: 'notice' } }));
      }, () => {});
      return () => { ticket.current += 1; };
    }
    const items = modelDimensionItems({ modules, trace: wireframe?.program_trace, parameters, display, mode, selected: shownStep });
    send(items);
    if (mode === 'none') return undefined;
    Promise.all(sketchesShown(modules, mode, shownStep).map(async module => {
      const plane = sketchPlane(module, modules, planes || []), solved = plane && await solveSketch(module, parameters);
      if (!solved) return [];
      const frame = frameOf(plane), place = at => toModel(frame, at);
      return sketchSizeLines(module, solved, parameters, display).map(row => ({ ...row, from: place(row.from), to: place(row.to), module: module.name, ...(row.flat ? { centre: middleOf(solved, place) } : {}) }));
    })).then(lists => { if (now === ticket.current && lists.some(list => list.length)) send([...items, ...lists.flat()]); }, () => {});
    return () => { ticket.current += 1; };
  }, [active, mode, shownStep, modules, moduleTools?.parameters, wireframe, planes, path, display]);
  const holes = useSetting('graphics.holeNotes'), tolerances = useSetting('graphics.toleranceNotes'), finishes = useSetting('graphics.finishNotes');      // DM-145, DM-149
  useEffect(() => {
    const items = active ? modelNoteItems(wireframe?.meshes, { holes, tolerances, finishes }) : [];
    window.dispatchEvent(new CustomEvent('mt-view-dimensions', { detail: { source: 'notes', items } }));
    return () => window.dispatchEvent(new CustomEvent('mt-view-dimensions', { detail: { source: 'notes', items: [] } }));
  }, [active, wireframe, holes, tolerances, finishes]);
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-view-dimensions', { detail: { source: 'model', items: [] } })), []);
}
