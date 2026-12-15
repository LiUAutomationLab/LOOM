// Instant3D in the workspace (audit PF-014, PF-015, 2026-12-08): what the 3D view's face drags and double-clicks write into the model.
// - `mt-face-drag` (a flat face let go after a drag, or a distance typed for it): the feature that made the face has its driving size edited
//   (instant3d.js featureDragEdit); a face with no such maker becomes a Press pull, or the distance of the Press pull that moved it (faceDrag.js).
// - `mt-feature-dimensions` (a face double-clicked): the maker's numbers and its sketch's dimensions go to the view as pills (`mt-feature-pills`,
//   FeaturePills.jsx); `mt-feature-pill-edit` (a pill's new value) writes that one input and the pills show the new value.
import { useEffect, useRef } from 'react';
import { faceDragCommand } from './faceDrag.js';
import { makerOfFace, makersOf } from './faceMakers.js';
import { builtPlanes, resolvePlane } from './sketchProfiles.js';
import { choiceParams } from './configurationChoice.js';
import { STEP_EVENT, lastStep } from './selectedStep.js';
import { keepOnFace } from './dragRules.js';
import { stepInputs } from './modelDimensions.js';
import { defaultsOf, dragEditable, featureDragEdit, featurePillRows, ownStep, parameterDrag, pillEditBindings } from './instant3d.js';

const say = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

export default function useInstant3D({ active, moduleTools, wireframe, units, decimals, setNotice, notify }) {
  const now = useRef({});
  now.current = { moduleTools, wireframe, units, decimals, setNotice, notify };
  useEffect(() => {
    if (!active) return undefined;
    const describe = cls => now.current.moduleTools?.describe?.(cls)?.catch?.(() => null) ?? Promise.resolve(null);
    // The step that made a face (asked for once per body, faceMakers.js): the drag's detail names the body and the face.
    const makerOf = detail => (detail?.meshId && detail.face >= 0 ? makersOf(detail.meshId).then(() => makerOfFace(detail.meshId, detail.face)) : Promise.resolve(null));
    const onFaceDrag = async event => {
      const detail = event.detail, step = await makerOf(detail).catch(() => null);
      const { moduleTools: tools, wireframe: model, units: u, decimals: d, setNotice: notice, notify: offer } = now.current;
      if (!tools) return;
      const module = ownStep(step) ? tools.modules.find(row => row.name === step.module && !row.suppressed) : null;
      if (module) {
        const plane = resolvePlane(module.bindings?.plane, tools.modules, builtPlanes(model)), built = stepInputs(model?.program_trace)[module.name]?.inputs;
        const edit = dragEditable(module.class) && featureDragEdit(module, plane, detail, { units: u, decimals: d, built, defaults: defaultsOf(await describe(module.class)) });
        const through = edit?.refused && offer && parameterDrag(module, plane, detail, tools.parameters || [], { units: u, decimals: d, built });
        if (through) {      // DM-112: the size is a parameter's: offer to change that
          offer({ kind: 'info', message: through.message, actions: [{ id: `parameter.change:${through.name}:${through.value}`, label: `Set ${through.name} to ${through.value}` }], source: 'face-drag', autoMs: 8000 });
          return;
        }
        if (edit?.refused) { notice?.(edit.refused); return; }
        if (edit) {
          const stop = detail.stop, maker = stop && await makerOf(stop).catch(() => null), kept = stop && ownStep(maker) && keepOnFace(module, edit.field, maker.module, stop, tools.modules);
          tools.run('module.edit', { name: edit.name, bindings: edit.bindings }).then(() => {
            if (!kept || !offer) { notice?.(`${edit.name}: ${edit.field} set to ${edit.bindings[edit.field]}`); return; }
            link = { name: edit.name, bindings: kept };      // DM-111: it ended on a face: the length can follow that face from now on
            offer({ kind: 'info', message: `${edit.name} now ends on a face of ${maker.module}.`, actions: [{ id: 'drag.keep', label: 'Keep it on that face' }], source: 'face-drag', autoMs: 8000 });
          }, failure => notice?.(failure.message));
          return;
        }
      }
      if (detail.round) { notice?.('This round face has no size of its own to drag. Double-click it to see the sizes of its feature.'); return; }
      const plan = faceDragCommand(tools.modules, detail, { units: u, decimals: d });      // no editable maker: a Press pull of the face
      if (plan) tools.run(plan.command, plan.params).then(() => notice?.(plan.command === 'module.edit' ? 'Face distance changed' : 'Face moved: Press pull added'), failure => notice?.(failure.message));
    };
    let link = null;      // the end a drag could keep (DM-111)
    const onKeep = () => {
      const { moduleTools: tools, setNotice: notice } = now.current, kept = link; link = null;
      if (kept && tools) tools.run('module.edit', kept).then(() => notice?.(`${kept.name} ends on that face and follows it.`), failure => notice?.(failure.message));
    };
    window.addEventListener('mt-drag-keep', onKeep);
    let shown = null;      // { module, at, parameters }: the pills on screen
    const send = () => {
      const tools = now.current.moduleTools, module = shown && tools?.modules.find(row => row.name === shown.module);
      if (!module) { say('mt-feature-pills', null); shown = null; return; }
      const edit = shown.edit; shown.edit = null;      // the value clicked on the model: its box opens at once
      say('mt-feature-pills', { module: module.name, className: module.class, at: shown.at, edit, rows: featurePillRows(module, shown.parameters, tools.modules, tools.parameters || []), configurations: tools.document?.configurations || [], drawingSizes: tools.document?.drawingSizes || [] });
    };
    const onDimensions = async event => {
      const detail = event.detail, tools = now.current.moduleTools;
      const module = detail?.module && tools?.modules.find(row => row.name === detail.module);
      if (!module) { shown = null; say('mt-feature-pills', null); return; }
      const described = await describe(module.class);
      shown = { module: module.name, at: detail.at, from: lastStep()?.module, edit: detail.key || null, parameters: described?.parameters || [] };
      send();
    };
    const onPillEdit = event => {
      const { row, text, where } = event.detail || {}, { moduleTools: tools, units: u, setNotice: notice } = now.current;
      const edit = tools && pillEditBindings(row, text, tools.modules, u);
      if (!edit || edit.refused) { if (edit) notice?.(edit.refused); send(); return; }
      const change = edit.parameter ? ['parameter.edit', { name: edit.parameter, default: edit.default, ...choiceParams(where) }] : ['module.edit', edit];      // DM-106: a size a parameter gives is changed in the parameter
      tools.run(...change).then(() => { if (where) notice?.(where === 'all' ? `${edit.parameter} is ${edit.default} in all configurations.` : `${edit.parameter} is ${edit.default} in ${where.slice(2)}. The model is as it was.`); window.setTimeout(send, 0); }, failure => { notice?.(failure.message); send(); });   // the pills read the module again once its new text is in
    };
    const onLink = event => {      // DM-079: two sizes made one, a parameter both read
      const { moduleTools: tools, setNotice: notice } = now.current;
      tools?.run('size.link', event.detail).then(done => { notice?.(`Linked. ${done?.name || 'One parameter'} sets both sizes now.`); window.setTimeout(send, 0); }, failure => notice?.(failure.message));
    };
    const onDrawing = event => now.current.moduleTools?.run('size.on_drawing', event.detail).then(() => window.setTimeout(send, 0), failure => now.current.setNotice?.(failure.message));
    window.addEventListener('mt-feature-pill-drawing', onDrawing);
    window.addEventListener('mt-feature-pill-link', onLink);
    const onParameter = event => now.current.moduleTools?.run('parameter.edit', { name: event.detail.name, default: event.detail.value }).then(() => now.current.setNotice?.(`${event.detail.name} set to ${event.detail.value}`), failure => now.current.setNotice?.(failure.message));
    window.addEventListener('mt-parameter-change', onParameter);
    const onHidden = () => { shown = null; };
    const onStep = event => { const next = event.detail?.module; if (shown && next && next !== shown.module && next !== shown.from) { shown = null; say('mt-feature-pills', null); } };      // another step chosen: its own sizes are drawn
    window.addEventListener(STEP_EVENT, onStep);
    const onRefresh = () => { if (shown) send(); };
    window.addEventListener('mt-feature-pills-refresh', onRefresh);
    window.addEventListener('mt-face-drag', onFaceDrag);
    window.addEventListener('mt-feature-dimensions', onDimensions);
    window.addEventListener('mt-feature-pill-edit', onPillEdit);
    window.addEventListener('mt-feature-pills-hidden', onHidden);
    return () => {
      window.removeEventListener('mt-drag-keep', onKeep); window.removeEventListener(STEP_EVENT, onStep); window.removeEventListener('mt-face-drag', onFaceDrag); window.removeEventListener('mt-feature-dimensions', onDimensions);
      window.removeEventListener('mt-feature-pill-edit', onPillEdit); window.removeEventListener('mt-feature-pills-hidden', onHidden); window.removeEventListener('mt-feature-pills-refresh', onRefresh);
      window.removeEventListener('mt-feature-pill-link', onLink); window.removeEventListener('mt-feature-pill-drawing', onDrawing); window.removeEventListener('mt-parameter-change', onParameter);
      if (shown) say('mt-feature-pills', null);
    };
  }, [active]);
  // the module list changes after an edit: pills on screen read their module again (a pill's value set from the Edit panel follows too)
  useEffect(() => { if (active) window.dispatchEvent(new CustomEvent('mt-feature-pills-refresh')); }, [active, moduleTools?.modules]);
}
