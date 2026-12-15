import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../model.js';
import { downloadFile } from '../downloadFile.js';
import { addView, annotationOn, freeLetter, freeViewName, removeView, setSheetField, standardViews, withAnnotation } from './drawingSource.js';

const RENDER_DELAY = 700;

/** The drawing open in Documents: its sheet drawn by the server from the text on screen (saved or not), and what a person can do with it.
 *  Every change is an edit of the source through `edit(text)`, so undo, Split and Save are the document's own. */
export default function useDrawing({ path, text, changed, active, released, descriptor, edit, opened, setNotice, setProblems }) {
  const [result, setResult] = useState(null), [busy, setBusy] = useState(false), [marked, setMarked] = useState(null), [picked, setPicked] = useState(null);
  const [critique, setCritique] = useState(null), [proposals, setProposals] = useState(null), [trip, setTrip] = useState(null), [working, setWorking] = useState(''), [today, setToday] = useState(null);
  const [form, setForm] = useState('');   // '', 'section' or 'detail': the small form open in Inspect
  const [tool, setTool] = useState(null), [sizing, setSizing] = useState(null);   // the size or symbol a click puts on the sheet (SheetTools.jsx), and the size of the model being changed (SheetSize.jsx)
  const ticket = useRef(0), helper = useRef(0), drawnText = useRef(null);
  const render = useCallback(async (target, source) => {
    const mine = ++ticket.current;
    setBusy(true); drawnText.current = source;
    try {
      const reply = await api('/api/drawings/render', { method: 'POST', body: JSON.stringify({ source_path: target, source }) });
      if (mine === ticket.current) setResult(old => reply.svg ? reply : { ...reply, svg: old?.svg, sheet: old?.sheet, kept: Boolean(old?.svg) });   // a source with a fault keeps the last sheet that could be drawn
    } catch (error) { if (mine === ticket.current) setResult(old => ({ ...(old || {}), kept: Boolean(old?.svg), problems: [error.message] })); } finally { if (mine === ticket.current) setBusy(false); }
  }, []);
  useEffect(() => {   // another drawing: nothing of the last one stays, and a late answer for it is dropped
    ticket.current += 1; helper.current += 1; drawnText.current = null;
    setResult(null); setBusy(false); setMarked(null); setPicked(null); setCritique(null); setProposals(null); setTrip(null); setToday(null); setWorking(''); setForm(''); setTool(null); setSizing(null);
  }, [path]);
  useEffect(() => {
    if (!active || !path || typeof text !== 'string' || drawnText.current === text) return undefined;
    const timer = window.setTimeout(() => render(path, text), drawnText.current === null ? 0 : RENDER_DELAY);
    return () => window.clearTimeout(timer);
  }, [active, path, text, render]);

  const write = next => { if (next === null) setNotice('This drawing does not have that block in its code yet. Add it in Split or Code.'); else if (next !== text) edit(next); };
  const ask = async (name, route, put) => {   // the helpers use a local model, so they only run when a person asks
    const mine = helper.current;
    setWorking(name);
    try { const reply = await api(route, { method: 'POST', body: JSON.stringify({ source_path: path, source: text }) }); if (mine === helper.current) put(reply); }
    catch (error) { if (mine === helper.current) put({ available: false, reason: error.message }); } finally { if (mine === helper.current) setWorking(''); }
  };
  return {
    path, text, canEdit: !released && !result?.release, tool, setTool, sizing, setSizing, result, busy, marked, setMarked, picked, critique, proposals, trip, today, working, form, setForm,
    pick: roles => setPicked(now => JSON.stringify(now) === JSON.stringify(roles) ? null : roles),
    put: write,
    sized: said => { setSizing(null); setNotice(said); render(path, text); },
    numbers: () => write(withAnnotation(text, `inspection ${annotationOn(text, 'inspection') ? 'off' : 'on'}`, 'inspection')),   // a number beside every size, the same as in the size list
    again: () => path && render(path, text),
    set: (key, value) => write(setSheetField(text, key, value)),
    remove: statement => write(removeView(text, statement)),
    addDirection: direction => write(addView(text, `view ${freeViewName(text)} ${direction};`)),
    addSection: (parent, axis, at) => { write(addView(text, `section ${freeLetter(text)} of ${parent} at ${axis} ${at} mm;`)); setForm(''); },
    addDetail: (parent, centre, radius) => { write(addView(text, `detail ${freeLetter(text)} of ${parent} at (${centre.map(value => `${value} mm`).join(', ')}) radius ${radius} mm;`)); setForm(''); },
    standard: () => write(standardViews(text)),
    askModel: () => ask('look', '/api/drawings/critique', setCritique),
    askAgents: () => ask('agents', '/api/drawings/propose', setProposals),
    roundTrip: () => ask('trip', '/api/drawings/roundtrip', setTrip),
    compareToday: () => ask('today', '/api/drawings/today', setToday),
    revise: async change => {   // the next revision of a released drawing, as a draft in a file of its own
      setWorking('revise');
      try { const made = await api('/api/drawings/revision', { method: 'POST', body: JSON.stringify({ source_path: path, change }) }); setNotice(`Made ${made.reference} as a draft. ${made.supersedes} stays as it was released.`); opened(made.source_path); }
      catch (error) { setProblems([error.message]); } finally { setWorking(''); }
    },
    bake: async () => {
      const mine = helper.current;
      setWorking('bake');
      try {
        const reply = await api('/api/drawings/bake', { method: 'POST', body: JSON.stringify({ source_path: path, source: text }) });
        if (mine !== helper.current) return;
        if (reply.changed) { edit(reply.source); setNotice(`Wrote ${reply.statements.length} choices into the drawing's code. Save to keep them.`); } else setNotice('The choices are already written in the code.');
      } catch (error) { setProblems([error.message]); } finally { if (mine === helper.current) setWorking(''); }
    },
    apply: found => { if (!found.source) return; edit(found.source); setProposals(null); setCritique(null); setNotice(`${found.label}: applied. Save the drawing to keep it.`); },
    download: format => {
      if (changed) { setNotice('Save the drawing first: the file is made from the saved drawing.'); return; }
      downloadFile(`/api/drawings/render?${new URLSearchParams({ path, format })}`, `${descriptor?.id || path.split('/').pop().replace(/\.mt$/, '')}${format === 'inspection' ? '_inspection.csv' : `.${format}`}`, { notify: setNotice, fail: message => setProblems([message]) });
    },
  };
}
