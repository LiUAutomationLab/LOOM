// Instant3D in the workspace (audit PF-014, PF-015, 2026-12-08): what the 3D view's face drags and double-clicks write into the model.
// - `mt-face-drag` (a flat face let go after a drag, or a distance typed for it): the feature that made the face has its driving size edited
//   (instant3d.js featureDragEdit); a face with no such maker becomes a Press pull, or the distance of the Press pull that moved it (faceDrag.js).
// - `mt-feature-dimensions` (a face double-clicked): the maker's numbers and its sketch's dimensions go to the view as pills (`mt-feature-pills`,
//   FeaturePills.jsx); `mt-feature-pill-edit` (a pill's new value) writes that one input and the pills show the new value.
import { useEffect, useRef } from 'react';
import { faceDragCommand } from './faceDrag.js';
import { makerOfFace, makersOf } from './faceMakers.js';
import { builtPlanes, resolvePlane } from './sketchProfiles.js';
import { defaultsOf, featureDragEdit, featurePillRows, ownStep, pillEditBindings } from './instant3d.js';

const say = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

export default function useInstant3D({ active, moduleTools, wireframe, units, decimals, setNotice }) {
  const now = useRef({});
  now.current = { moduleTools, wireframe, units, decimals, setNotice };
  useEffect(() => {
    if (!active) return undefined;
    const describe = cls => now.current.moduleTools?.describe?.(cls)?.catch?.(() => null) ?? Promise.resolve(null);
    // The step that made a face (asked for once per body, faceMakers.js): the drag's detail names the body and the face.
    const makerOf = detail => (detail?.meshId && detail.face >= 0 ? makersOf(detail.meshId).then(() => makerOfFace(detail.meshId, detail.face)) : Promise.resolve(null));
    const onFaceDrag = async event => {
      const detail = event.detail, step = await makerOf(detail).catch(() => null);
      const { moduleTools: tools, wireframe: model, units: u, decimals: d, setNotice: notice } = now.current;
      if (!tools) return;
      const module = ownStep(step) ? tools.modules.find(row => row.name === step.module && !row.suppressed) : null;
      if (module) {
        const plane = resolvePlane(module.bindings?.plane, tools.modules, builtPlanes(model));
        const edit = plane && featureDragEdit(module, plane, detail, { units: u, decimals: d, defaults: defaultsOf(await describe(module.class)) });
        if (edit?.refused) { notice?.(edit.refused); return; }
        if (edit) {
          tools.run('module.edit', { name: edit.name, bindings: edit.bindings }).then(
            () => notice?.(`${edit.name}: ${edit.field} set to ${edit.bindings[edit.field]}`), failure => notice?.(failure.message));
          return;
        }
      }
      const plan = faceDragCommand(tools.modules, detail, { units: u, decimals: d });      // no editable maker: a Press pull of the face
      if (plan) tools.run(plan.command, plan.params).then(() => notice?.(plan.command === 'module.edit' ? 'Face distance changed' : 'Face moved: Press pull added'), failure => notice?.(failure.message));
    };
    let shown = null;      // { module, at, parameters }: the pills on screen
    const send = () => {
      const tools = now.current.moduleTools, module = shown && tools?.modules.find(row => row.name === shown.module);
      if (!module) { say('mt-feature-pills', null); shown = null; return; }
      say('mt-feature-pills', { module: module.name, className: module.class, at: shown.at, rows: featurePillRows(module, shown.parameters, tools.modules) });
    };
    const onDimensions = async event => {
      const detail = event.detail, tools = now.current.moduleTools;
      const module = detail?.module && tools?.modules.find(row => row.name === detail.module);
      if (!module) { shown = null; say('mt-feature-pills', null); return; }
      const described = await describe(module.class);
      shown = { module: module.name, at: detail.at, parameters: described?.parameters || [] };
      send();
    };
    const onPillEdit = event => {
      const { row, text } = event.detail || {}, { moduleTools: tools, units: u, setNotice: notice } = now.current;
      const edit = tools && pillEditBindings(row, text, tools.modules, u);
      if (!edit) { send(); return; }
      tools.run('module.edit', edit).then(() => window.setTimeout(send, 0), failure => { notice?.(failure.message); send(); });   // the pills read the module again once its new text is in
    };
    const onHidden = () => { shown = null; };
    const onRefresh = () => { if (shown) send(); };
    window.addEventListener('mt-feature-pills-refresh', onRefresh);
    window.addEventListener('mt-face-drag', onFaceDrag);
    window.addEventListener('mt-feature-dimensions', onDimensions);
    window.addEventListener('mt-feature-pill-edit', onPillEdit);
    window.addEventListener('mt-feature-pills-hidden', onHidden);
    return () => {
      window.removeEventListener('mt-face-drag', onFaceDrag); window.removeEventListener('mt-feature-dimensions', onDimensions);
      window.removeEventListener('mt-feature-pill-edit', onPillEdit); window.removeEventListener('mt-feature-pills-hidden', onHidden); window.removeEventListener('mt-feature-pills-refresh', onRefresh);
      if (shown) say('mt-feature-pills', null);
    };
  }, [active]);
  // the module list changes after an edit: pills on screen read their module again (a pill's value set from the Edit panel follows too)
  useEffect(() => { if (active) window.dispatchEvent(new CustomEvent('mt-feature-pills-refresh')); }, [active, moduleTools?.modules]);
}
