import React, { useEffect, useMemo, useRef, useState } from 'react';
import { api } from './model.js';
import RenderPanel from './RenderPanel.jsx';
import Sketch3DEditor from './sketch3d/Sketch3DEditor.jsx';
import { SKETCH3D_CLASS, SKETCH_CLASS, builtPlanes, displayOf, resolvePlane, sketch3dDrawing, sketchDrawing } from './sketchProfiles.js';
import { sketchChoices } from './sketchDisplay.js';
import { evalAngle, evalDimension, listItems, stringsIn } from './sketch/sketchModel.js';

// Panels and drawings over the 3D view that belong to the open file: the render mode's panel (SC216), the 3D sketch editor (SC289) and
// the sketches drawn in 3D (CM052). ThreeWireframe mounts this once; the drawing itself is done in the scene (renderStudio.js,
// sketch3d/sketch3dView.js, sketchOverlay.js), which these talk to through window events.
export default function ViewerPanels({ active = true, moduleTools = null, path = '', wireframe = null }) {
  const [editing3d, setEditing3d] = useState(null);
  const planes = useMemo(() => builtPlanes(wireframe), [wireframe]);   // every built plane, not only the outputs (sketchProfiles.builtPlanes)
  useSketchOverlay({ modules: moduleTools?.modules, parameters: moduleTools?.parameters, planes, path, skip: editing3d });
  return <>
    <RenderPanel active={active} path={path} />
    <Sketch3DEditor active={active} moduleTools={moduleTools} path={path} onEditing={setEditing3d} />
  </>;
}

// The sketches of the open file, drawn in 3D as the Browser's sketch menu chose (sketchDisplay.js). A 2D sketch is drawn from the same solver
// the sketch editor uses (POST /api/sketch/solve), so fillets, solved positions and closed profiles are exactly what the model builds.
const solves = new Map();   // request text -> promise of the solver's answer (shared by every open file; the same sketch is solved once)
function solveSketch(module, parameters) {
  const entities = stringsIn(module.bindings?.entities), dimensions = listItems(module.bindings?.dimensions).map(text => evalDimension(text, parameters));
  const angles = listItems(module.bindings?.angles).map(text => evalAngle(text, parameters));
  if (!entities.length || dimensions.some(value => !Number.isFinite(value)) || angles.some(value => !Number.isFinite(value))) return Promise.resolve(null);
  const body = JSON.stringify({ entities, dimensions, angles });
  if (!solves.has(body)) {
    if (solves.size > 200) solves.delete(solves.keys().next().value);
    solves.set(body, api('/api/sketch/solve', { method: 'POST', body }).catch(() => { solves.delete(body); return null; }));
  }
  return solves.get(body);
}

export function useSketchOverlay({ modules, parameters = [], planes = [], path = '', skip = null }) {
  const [version, bump] = useState(0), sequence = useRef(0);
  useEffect(() => {
    const again = event => { if ((event.detail?.path || '') === (path || '')) bump(value => value + 1); };
    window.addEventListener('mt-sketch-display', again); window.addEventListener('mt-sketch-overlay-want', again);
    return () => { window.removeEventListener('mt-sketch-display', again); window.removeEventListener('mt-sketch-overlay-want', again); };
  }, [path]);
  useEffect(() => {
    if (!modules) return undefined;   // not the file on screen (its tools are not loaded): keep what is drawn
    const id = ++sequence.current, choices = sketchChoices(path);
    const sketches = modules.filter(module => !module.suppressed && (module.class === SKETCH_CLASS || module.class === SKETCH3D_CLASS) && module.name !== skip);
    Promise.all(sketches.map(async module => {
      const display = displayOf(module.name, modules, choices.get(module.name));
      if (!display.shown) return null;
      if (module.class === SKETCH3D_CLASS) return sketch3dDrawing(module);
      const plane = resolvePlane(module.bindings?.plane, modules, planes || []);
      if (!plane) return null;
      const drawing = sketchDrawing(module, plane, await solveSketch(module, parameters), parameters);
      return { ...drawing, regions: display.profile ? drawing.regions : [], dims: display.dims ? drawing.dims : [] };
    })).then(drawings => {
      if (id !== sequence.current) return;   // a newer drawing is on its way
      const detail = { path: path || '', sketches: drawings.filter(Boolean) };
      window.mtSketchOverlay = detail;      // the latest, for a sketch editor opened after it was sent (it draws the other sketches faintly)
      window.dispatchEvent(new CustomEvent('mt-sketch-overlay', { detail }));
    });
    return undefined;
  }, [modules, parameters, planes, path, skip, version]);
}
