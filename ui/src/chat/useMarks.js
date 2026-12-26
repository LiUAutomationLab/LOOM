// The marks of the message being written (MarkOverlay.jsx draws them): which part each is on, its words from the server, and whether only that part may change.
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../model.js';
import { bodiesUnder, placesOn } from '../markShapes.js';
import { bodyName, markForSend, tellView } from './viewRecord.js';

export const MAX_MARKS = 3;
export const covers = (body, moduleOfObject) => ({ body, part: moduleOfObject?.(body) || '', name: /\[\d+\]$/.test(body) ? bodyName(body) : moduleOfObject?.(body) || bodyName(body) });
const ask = (sourcePath, source, body) => api('/api/library/mark', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source, ...body }) });

/** The face under one click, by its steady name and size: { face, about }, or {} when it cannot be told. */
export async function faceAt(sourcePath, source, body, point, direction) {
  if (!body || !point) return {};
  try { const found = await ask(sourcePath, source, { mesh_id: body, shape: 'spot', points: { centre: point, direction } }); return { face: found.face || '', about: found.about || '' }; } catch { return {}; }
}

export default function useMarks({ sourcePath, source, moduleOfObject }) {
  const [marks, setMarks] = useState([]), marksRef = useRef(marks), next = useRef(1);
  const put = change => { marksRef.current = typeof change === 'function' ? change(marksRef.current) : change; setMarks(marksRef.current); };
  const change = (id, values) => put(rows => rows.map(row => row.id === id ? { ...row, ...values } : row));
  useEffect(() => put([]), [sourcePath]);
  const drawn = marks.length;
  useEffect(() => {   // the faces of the marks stay lit until the message has gone
    if (!sourcePath || !drawn) return undefined;
    tellView(sourcePath, { clear: true, light: marks.filter(row => row.body && row.places && !row.lost && (!row.source || row.source === source)).map(row => ({ body: row.body, triangle: row.places.triangle,
      rim: row.shape === 'circle' ? [...row.places.rim, row.places.rim[0]].filter(Boolean) : row.places.rim })) });
    return () => tellView(sourcePath, { clear: true });
  }, [marks, sourcePath, drawn, source]);   // a changed model has other triangles: the light goes out, and the face is found again by its name on sending
  // the person's choice of the part, or the one nearly all of the mark is on: the server says the rest
  const choose = useCallback(async (id, body) => {
    const mark = marksRef.current.find(row => row.id === id);
    if (!mark) return;
    const middle = [mark.hits.centre, ...mark.hits.inside].find(hit => hit?.body === body), on = placesOn(body, mark.hits);
    if (!on) return;
    const places = { ...on, triangle: middle.triangle };
    change(id, { body, places, record: null, lost: '' });
    try {
      const record = await ask(sourcePath, source, { mesh_id: body, shape: mark.shape, points: on, part: moduleOfObject?.(body) || '' });
      change(id, { record, source });
    } catch (failure) { change(id, { lost: failure.message }); }
  }, [sourcePath, source, moduleOfObject]);
  const add = useCallback(hits => {
    const id = next.current++, under = bodiesUnder([hits.centre, ...hits.inside]);
    put(rows => [...rows, { id, shape: hits.shape, hits, bodies: under.map(row => covers(row.body, moduleOfObject)), body: '', record: null, only: true, lost: '' }].slice(-MAX_MARKS));
    if (under.length && under[0].share >= 0.85) choose(id, under[0].body);
  }, [choose, moduleOfObject]);
  // As they go with a message: { marks } or { problem }. A mark made before the model changed is looked for again by the name of its face; one that is gone is marked again.
  const ready = async () => {
    const out = [];
    for (const mark of marksRef.current) {
      if (mark.lost) return { problem: `One mark cannot be used (${mark.lost}). Remove it and mark the place again.` };
      if (!mark.body) return { problem: 'A mark covers more than one part: click the one you mean above the message.' };
      if (!mark.record) return { problem: 'The mark is still being measured: send again in a moment.' };
      let { record } = mark;
      if (mark.source !== source) {
        let found;
        try { found = await ask(sourcePath, source, { mesh_id: mark.body, shape: mark.shape, points: record.points, part: moduleOfObject?.(mark.body) || record.part, face: record.face }); }
        catch (failure) { found = { found: false, why: failure.message }; }
        if (!found.found) { change(mark.id, { lost: found.why }); return { problem: `The model changed after you marked it: ${found.why}. Remove the mark and mark the place again.` }; }
        record = found; change(mark.id, { record, source });
      }
      out.push(markForSend({ ...mark, record }));
    }
    return { marks: out };
  };
  return { marks, add, choose, ready, remove: id => put(rows => rows.filter(row => row.id !== id)), lock: (id, only) => change(id, { only }), clear: () => put([]), restore: rows => put(rows), now: () => marksRef.current };
}
