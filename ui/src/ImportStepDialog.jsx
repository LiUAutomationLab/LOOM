import React, { useEffect, useRef, useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';

// Import STEP: the file is sent as it is (it can be 100 MB), then the Studio splits it into parts and places them; this follows the work.
// Nothing is rebuilt here: every part is the exact STEP body, and Convert (right-click a part) rebuilds one as editable MT when you ask.
export default function ImportStepDialog({ onClose, onDone, file: given = null }) {   // given: the file Exchange > Import was handed
  const [file, setFile] = useState(given), [phase, setPhase] = useState('choose'), [percent, setPercent] = useState(0), [message, setMessage] = useState(''), [error, setError] = useState('');
  const timer = useRef(null), alive = useRef(true);
  const [names, setNames] = useState('product'), [keepJoints, setKeepJoints] = useState(true), [result, setResult] = useState(null);
  const [projects, setProjects] = useState([]), [update, setUpdate] = useState('');   // the imported projects a newer file can update; '': a new project
  useEffect(() => { fetch('/api/library/import/step/projects').then(reply => reply.json()).then(reply => { if (alive.current) setProjects(reply.projects || []); }).catch(() => {}); }, []);
  useEffect(() => () => { alive.current = false; clearTimeout(timer.current); }, []);
  const follow = job => {
    const poll = async () => {
      try {
        const reply = await (await fetch(`/api/library/import/step/status?job=${job}`)).json();
        if (!alive.current) return;
        if (reply.error && reply.state !== 'failed') { setError(reply.error); setPhase('choose'); return; }
        setMessage(`${reply.message}${reply.seconds ? ` (${reply.seconds} s)` : ''}`); setPercent(reply.percent || 0);
        if (reply.state === 'failed') { setError(reply.error || 'The import failed'); setPhase('choose'); return; }
        if (reply.state === 'done') {
          if (reply.result.joints?.length || reply.result.notes?.length) { setResult(reply.result); setPhase('done'); }
          else onDone(reply.result);
          return;
        }
      } catch { /* the Studio may be busy: ask again */ }
      timer.current = setTimeout(poll, 1500);
    };
    poll();
  };
  const submit = event => {
    event.preventDefault();
    if (!file) return;
    setError(''); setPhase('upload'); setPercent(0); setMessage('Sending the file');
    const request = new XMLHttpRequest();
    request.open('POST', '/api/library/import/step');
    request.setRequestHeader('X-File-Name', encodeURIComponent(file.name));
    request.setRequestHeader('X-Part-Names', names);
    request.setRequestHeader('X-Keep-Joints', String(keepJoints));
    if (update) request.setRequestHeader('X-Update-Project', encodeURIComponent(update));
    request.upload.onprogress = e => { if (e.lengthComputable) { setPercent(Math.round(e.loaded / e.total * 4)); setMessage(`Sending the file (${Math.round(e.loaded / 1e6)} of ${Math.round(e.total / 1e6)} MB)`); } };
    request.onerror = () => { setError('The file could not be sent'); setPhase('choose'); };
    request.onload = () => {
      let reply = {};
      try { reply = JSON.parse(request.responseText); } catch { /* not JSON */ }
      if (request.status !== 200 || !reply.job) { setError(reply.error || 'The file was refused'); setPhase('choose'); return; }
      setPhase('work'); follow(reply.job);
    };
    request.send(file);
  };
  const busy = phase !== 'choose';
  if (result) return <div className="modal-backdrop" onKeyDown={escCloses}><section className="modal" role="dialog" aria-label="Imported STEP file">
    <h2>{result.updated ? `${result.project} updated` : `Imported into ${result.project}`}</h2><div className="modal-body"><p>{result.parts} part{result.parts === 1 ? '' : 's'}, {result.instances} placed{result.assemblies ? `, ${result.assemblies} sub-assembl${result.assemblies === 1 ? 'y' : 'ies'}` : ''}.</p>
      {(result.notes || []).map(note => <p key={note}>{note}</p>)}
      {result.joints?.length > 0 && <p>Joint frames, limits and motion records are saved in the project's original STEP file.</p>}
      <ul>{(result.joints || []).map(joint => <li key={joint.id}><strong>{joint.name || '#' + joint.id}</strong> · {joint.links.join(' ↔ ')} · {joint.pairs.flatMap(pair => pair.types).join(', ').toLowerCase().replaceAll('_', ' ')}</li>)}</ul></div>
    <div className="modal-actions"><button className="button primary" onClick={() => onDone(result)}>Open {result.instances > 1 ? 'assembly' : 'part'}</button></div></section></div>;
  return <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal" role="dialog" aria-modal="true" aria-labelledby="import-step-title" onSubmit={submit}>
    <div className="modal-heading"><h2 id="import-step-title">Import STEP</h2><button type="button" className="icon-button" title="Close" disabled={busy} onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <p>Every part comes in exact. <InfoTip about="the import">A part or a whole assembly from CATIA, SolidWorks, NX or any CAD program. Each different part gets one file and is placed as often as the STEP file places it; each sub-assembly gets a file of its own. Surface-only bodies such as fasteners are made into solids. Nothing is rebuilt until you ask: right-click a part and choose Convert to editable MT.</InfoTip></p>
      {given ? <p className="field"><span>STEP file</span> <b>{given.name}</b></p> : <label className="field"><span>STEP file</span><input type="file" accept=".stp,.step" aria-label="STEP file" required disabled={busy} onChange={event => setFile(event.target.files?.[0] || null)} /></label>}
      {projects.length > 0 && <label className="field" title="An update reads the parts again and keeps your mates and changes">Import into<select value={update} disabled={busy} onChange={event => setUpdate(event.target.value)}>
        <option value="">A new project</option>{projects.map(name => <option key={name} value={name}>Update {name}</option>)}</select></label>}
      <label className="field">Part names from<select value={names} disabled={busy || Boolean(update)} onChange={event => setNames(event.target.value)}>
        <option value="product">Product</option><option value="solid">Solid</option><option value="instance">Instance</option></select></label>
      <label><input type="checkbox" checked={keepJoints} disabled={busy} onChange={event => setKeepJoints(event.target.checked)} /> Keep STEP joints and original motion data</label>
      {busy && <div role="status"><div className="progress-track" style={{ height: 6, borderRadius: 3, background: 'var(--sc-rule, #3a4046)', overflow: 'hidden' }}><div style={{ width: `${percent}%`, height: '100%', background: 'var(--ws-accent, var(--sc-accent, #3fb79c))', transition: 'width .4s' }} /></div><small>{message}</small></div>}
      {error && <p role="alert" className="three-group-error">{error}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={onClose}>Cancel</button><button className="button primary" disabled={busy || !file}>{busy ? (update ? 'Updating…' : 'Importing…') : update ? 'Update' : 'Import'}</button></div>
  </form></div>;
}
