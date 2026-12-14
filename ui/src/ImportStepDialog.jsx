import React, { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';

// Import STEP: the file is sent as it is (it can be 100 MB), then the Studio splits it into parts and places them; this follows the work.
// Nothing is rebuilt here: every part is the exact STEP body, and Convert (right-click a part) rebuilds one as editable MT when you ask.
export default function ImportStepDialog({ onClose, onDone, file: given = null }) {   // given: the file Exchange > Import was handed
  const [file, setFile] = useState(given), [phase, setPhase] = useState('choose'), [percent, setPercent] = useState(0), [message, setMessage] = useState(''), [error, setError] = useState('');
  const timer = useRef(null), alive = useRef(true);
  const [names, setNames] = useState('product'), [keepJoints, setKeepJoints] = useState(true), [result, setResult] = useState(null);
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
          if (reply.result.joints?.length) { setResult(reply.result); setPhase('done'); }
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
  if (result) return <div className="modal-backdrop"><section className="modal" role="dialog" aria-label="Imported STEP joints">
    <h2>Imported STEP joints</h2><div className="modal-body"><p>{result.instances} placed parts. Joint frames, limits and motion records are saved in the project's original STEP file.</p>
      <ul>{result.joints.map(joint => <li key={joint.id}><strong>{joint.name || '#' + joint.id}</strong> · {joint.links.join(' ↔ ')} · {joint.pairs.flatMap(pair => pair.types).join(', ').toLowerCase().replaceAll('_', ' ')}</li>)}</ul></div>
    <div className="modal-actions"><button className="button primary" onClick={() => onDone(result)}>Open assembly</button></div></section></div>;
  return <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="import-step-title" onSubmit={submit}>
    <div className="modal-heading"><h2 id="import-step-title">Import STEP</h2><button type="button" className="icon-button" title="Close" disabled={busy} onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <p>A STEP file from CATIA, SolidWorks, NX or any CAD program, a part or a whole assembly. Every part comes in exact, as its own body; surface-only bodies such as fasteners are made into solids. Nothing is rebuilt until you ask: right-click a part and choose Convert to editable MT.</p>
      {given ? <p className="field"><span>STEP file</span> <b>{given.name}</b></p> : <label className="field"><span>STEP file</span><input type="file" accept=".stp,.step" aria-label="STEP file" required disabled={busy} onChange={event => setFile(event.target.files?.[0] || null)} /></label>}
      <label className="field">Part names from<select value={names} disabled={busy} onChange={event => setNames(event.target.value)}>
        <option value="product">Product</option><option value="solid">Solid</option><option value="instance">Instance</option></select></label>
      <label><input type="checkbox" checked={keepJoints} disabled={busy} onChange={event => setKeepJoints(event.target.checked)} /> Keep STEP joints and original motion data</label>
      {busy && <div role="status"><div className="progress-track" style={{ height: 6, borderRadius: 3, background: 'var(--sc-rule, #3a4046)', overflow: 'hidden' }}><div style={{ width: `${percent}%`, height: '100%', background: 'var(--ws-accent, var(--sc-accent, #3fb79c))', transition: 'width .4s' }} /></div><small>{message}</small></div>}
      {error && <p role="alert" className="three-group-error">{error}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={onClose}>Cancel</button><button className="button primary" disabled={busy || !file}>{busy ? 'Importing…' : 'Import'}</button></div>
  </form></div>;
}
