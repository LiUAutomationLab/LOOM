// The solver behind the open 3D sketch (POST /api/sketch/solve with `sketch3d`): asks again after every change, one question at a time and always
// the latest, and puts the solved places in the sketch. A plain path (no size, no relation) is not asked about.
import { useEffect, useRef, useState } from 'react';
import { api } from '../model.js';
import { writeSketch3D } from './sketch3dModel.js';
import { placed, ruled3D, values3D, withAnswer3D, writeRule } from './sketch3dRules.js';
import { DATUM_LISTS } from './sketch3dDatums.js';
import { solveOnce } from '../sketch/solveOnce.js';

const solve = body => api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ sketch3d: true, ...body }) });
// What the server is asked for a sketch, or { unread } when a size cannot be read. `held`: the point the mouse holds, { name: place }.
export function question3D(model, parameters, { path = '', source = '' } = {}, held = null) {
  const { dimensions, angles, unread } = values3D(model, parameters);
  if (unread) return { unread };
  const datums = Object.fromEntries(Object.values(DATUM_LISTS).filter(list => model[list]?.length).map(list => [list, model[list]]));
  const linked = model.items.some(item => item.t === 'link' || placed(item));      // the model's text goes along only when a part or a work plane is asked about
  return { body: { entities: writeSketch3D(model), dimensions, angles, ...(linked ? { references: model.references || [], picks: model.picks || [], ...datums, source_path: path, source } : {}), ...(held ? { drag: held } : {}) } };
}
const shown = solveOnce(text => solve(JSON.parse(text)));
// One sketch solved once, for the drawing of a sketch that is not being edited: the answer, or null. A refused one is not asked again until it changes (HS-012).
export async function solvedSketch3D(model, parameters, file, ask = shown) {
  const asked = question3D(model, parameters, file);
  return asked.body ? ask(JSON.stringify(asked.body)) : null;
}

// What a size has in the drawing where only the kernel can say it (along a spline, to a curved face): metres, or NaN.
export async function measuredOnServer(model, row, parameters, file, ask = solve) {
  const item = { t: 'dim', kind: row.kind, refs: row.refs, driven: true }, asked = question3D({ ...model, items: [...model.items, item] }, parameters, file);
  const answer = asked.body && await ask(asked.body).catch(() => null);
  return answer?.measured?.find(one => one.text === writeRule(item))?.value ?? NaN;
}

// `change(value => value)`: how the hook puts the solved places in the session. -> { answer, problem }
export default function useSketch3DSolve({ session, change, parameters, path, source, active }) {
  const [answer, setAnswer] = useState(null), [problem, setProblem] = useState('');
  const state = useRef({}), latest = useRef(null), file = useRef(null);
  latest.current = session; file.current = { path, source, parameters };
  const on = Boolean(session) && active;
  if (session?.dragFrom) state.current.held = session.selected[0];
  const ask = async () => {
    const own = state.current;
    if (own.busy) { own.again = true; return; }
    own.busy = true;
    do {
      own.again = false;
      const now = latest.current, model = now?.model;
      if (!model || model === own.settled || !ruled3D(model)) break;
      const point = own.held && model.items.find(item => item.t === 'point' && item.name === own.held);
      const asked = question3D(model, file.current.parameters, file.current, point ? { [point.name]: point.at } : null);
      if (!now.dragFrom) own.held = null;
      if (asked.unread) { setProblem(`The size "${asked.unread}" could not be read.`); break; }
      try {
        const found = await solve(asked.body), current = latest.current;
        if (!current) break;
        const same = current.model === model;
        if (!same && !current.dragFrom) { own.again = true; continue; }
        // during a drag the mouse has moved on: the rest of the sketch still follows, the point stays with the mouse
        const points = found.solved ? { ...found.points } : {};
        if (!same) delete points[current.selected[0]];
        const next = withAnswer3D(current.model, { ...found, points });
        if (same) own.settled = next;
        if (next !== current.model) change(value => value.model === current.model ? { ...value, model: next } : value);
        setAnswer(found); setProblem('');
        if (same && !found.solved && point && !current.dragFrom) { own.settled = null; own.again = true; }      // the drop does not fit: once more without the mouse, for what is in the way
      } catch (failure) {
        if (latest.current?.model === model) { own.settled = model; setAnswer(null); setProblem(failure.message || String(failure)); } else own.again = true;
      }
    } while (own.again);
    own.busy = false;
  };
  useEffect(() => {
    if (!on || !ruled3D(session.model)) { state.current.settled = null; state.current.held = null; setAnswer(null); setProblem(''); return; }
    if (session.model !== state.current.settled) ask();
  }, [on, session?.model]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (on && ruled3D(session.model)) { state.current.settled = null; ask(); } }, [parameters]);   // eslint-disable-line react-hooks/exhaustive-deps
  return { answer: on ? answer : null, problem };
}

// The picks a click on a part stands for, trying the nearest thing first: { kind, snap, answer } or null. `snap`: what the view found under the mouse.
// A drawn corner of a round face is no corner of the part, so each try must come out where the click was.
const TRIES = { vertex: [['corner', 1e-5], ['edge', 1e-5], ['face', 1e-3]], midpoint: [['edge', 1e-3], ['face', 1e-3]], edge: [['corner', 1e-5], ['edge', 1e-3], ['face', 1e-3]], face: [['face', 1e-3]] };
export async function pickOnPart3D(solid, at, snap, file, ask = solve) {
  for (const [kind, reach] of TRIES[snap.kind] || []) {
    const answer = await ask({ click: { solid, kind, at, way: snap.way }, source_path: file.path, source: file.source }).catch(() => null);
    if (answer && Math.hypot(...answer.at.map((value, axis) => value - at[axis])) <= reach) return { kind, snap: kind === 'corner' ? 'vertex' : kind === 'face' ? 'face' : snap.kind === 'midpoint' ? 'midpoint' : 'edge', answer };
  }
  return null;
}
