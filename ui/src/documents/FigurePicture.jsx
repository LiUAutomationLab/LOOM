import React, { useEffect, useRef, useState } from 'react';
import { Camera, Upload } from 'lucide-react';
import { api } from '../model.js';
import { Card } from './Card.jsx';
import { smaller } from './figurePicture.js';

// The 3D view as it is now, without the grid (ThreeWireframe's capture): a data: URL, null when it failed, undefined when no view answered.
const picture = wait => new Promise(resolve => {
  let answered = false;
  window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'capture', width: 1600, done: url => { answered = true; resolve(url || null); } } }));
  window.setTimeout(() => { if (!answered) resolve(undefined); }, wait);
});

// The picture of a figure (DOC-057): one already in the project (the document's Figures folder, the Presentations shots), a file from this
// computer, or the 3D view as it is now. A new picture is kept in the document's Figures folder (mtstudio/documents/figures.py keep_picture);
// choosing one writes `from "..."` on the figure's line, which the person saves like any other change.
export default function FigurePicture({ unit, doc, choose, setNotice, setProblems }) {
  const [pictures, setPictures] = useState(null), [busy, setBusy] = useState(''), input = useRef(null);
  const read = () => api('/api/docs/pictures', { method: 'POST', body: JSON.stringify({ path: doc.path }) }).then(found => setPictures(found.pictures || [])).catch(() => setPictures([]));
  useEffect(() => { read(); }, [doc.path]);   // eslint-disable-line react-hooks/exhaustive-deps
  const keep = async (name, data) => {
    const made = await api('/api/docs/keep-picture', { method: 'POST', body: JSON.stringify({ path: doc.path, name, data }) });
    choose(made.from); read(); setNotice?.(`The figure shows ${made.from}. Save the document to keep the change.`);
  };
  const upload = async file => {
    if (!file) return;
    setBusy('upload');
    try { const data = await smaller(file); await keep(file.name, data); }
    catch (error) { setProblems?.([error.message]); } finally { setBusy(''); if (input.current) input.current.value = ''; }
  };
  const view = async () => {   // the 3D view draws only while it is on screen: behind Documents it is shown for a moment and Documents comes back
    setBusy('view');
    try {
      let url = await picture(300);
      if (url === undefined) {
        window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'design' } }));
        await new Promise(done => window.setTimeout(done, 1500));
        try { url = await picture(4000); } finally { window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'documents' } })); }
      }
      if (!url) throw new Error('The 3D view could not be pictured. Open the model in Design, then try again.');
      await keep(`${unit.anchor}-view.jpg`, url);
    } catch (error) { setProblems?.([error.message]); } finally { setBusy(''); }
  };
  const groups = ['Figures', 'Presentations'].map(group => [group, (pictures || []).filter(row => row.group === group)]).filter(([, rows]) => rows.length);
  return <Card title="Picture">
    <p className="dc-muted">Now: <code>{unit.from || 'no file'}</code></p>
    <div className="dc-pic-actions">
      <button type="button" className="button" disabled={Boolean(busy)} onClick={() => input.current?.click()}><Upload size={13} /> {busy === 'upload' ? 'Keeping…' : 'Upload a picture'}</button>
      <button type="button" className="button" disabled={Boolean(busy)} onClick={view} title="The model as the 3D view shows it now, without the grid"><Camera size={13} /> {busy === 'view' ? 'Picturing…' : 'Use the 3D view'}</button>
      <input ref={input} type="file" accept="image/png,image/jpeg,image/svg+xml" hidden aria-label="Choose a picture file" onChange={event => upload(event.target.files?.[0])} />
    </div>
    {pictures === null ? <p className="dc-muted">Looking for pictures…</p> : !groups.length ? <p className="dc-muted">No pictures in this project yet: upload one, or make shots with View &gt; Render &gt; Shots.</p>
      : groups.map(([group, rows]) => <div key={group}><div className="dc-muted">{group === 'Figures' ? 'In this folder' : 'Presentation shots'}</div>
        <ul className="dc-pics">{rows.map(row => <li key={row.from}><button type="button" aria-pressed={row.from === unit.from} title={row.from} onClick={() => { choose(row.from); setNotice?.(`The figure shows ${row.from}. Save the document to keep the change.`); }}>{row.name}</button></li>)}</ul></div>)}
  </Card>;
}
