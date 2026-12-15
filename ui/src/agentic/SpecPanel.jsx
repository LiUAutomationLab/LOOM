import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Check, FileImage, Hammer, ScanText, Upload } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { getSetting } from '../settings.js';

// From a drawing: attach a drawing, a hand sketch or a photo; the agent model reads it into a part spec that the harness checks
// (outlines, views against each other, a stated volume); a person fixes what is misread and accepts it; an agent then builds the
// part from the spec, feature by feature, held to the size and volume the spec gives.

const fmt = value => (typeof value === 'number' ? Number(value.toFixed(3)).toString() : String(value ?? ''));

function profileText(feature) {
  if (!feature.profile) return feature.kind;
  const profile = feature.profile;
  if (profile.circle) return `circle Ø${fmt(profile.circle.diameter)} at (${profile.circle.centre.map(fmt).join(', ')})`;
  const points = profile.outline || [];
  return `${points.length}-point outline` + (points.some(row => !Array.isArray(row)) ? ' with arcs' : '');
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error(`Could not read ${file.name}`));
    reader.readAsDataURL(file);
  });
}

export default function SpecPanel({ project, sourcePath, inProject, agentReady, setNotice, setProblems, onStarted }) {
  const [attachments, setAttachments] = useState([]), [note, setNote] = useState(''), [data, setData] = useState(null), [busy, setBusy] = useState(false);
  const [edits, setEdits] = useState({});
  const alive = useRef(true);
  const currentProject = useRef(project);   // a reply for a project that is no longer open is dropped
  currentProject.current = project;
  useEffect(() => () => { alive.current = false; }, []);
  const load = useCallback(async () => {
    if (!project) { setData(null); return; }
    try { const result = await api(`/api/harness/spec?project=${encodeURIComponent(project)}&model=${encodeURIComponent(getSetting('assistant.readerModel') || '')}&agent_model=${encodeURIComponent(getSetting('assistant.agentModel') || '')}`); if (alive.current && currentProject.current === project) setData(result); }
    catch (failure) { if (currentProject.current === project) setProblems([failure.message]); }
  }, [project, setProblems]);
  // the attachments and note belong to the previous project: reading them into this one would mix two parts
  useEffect(() => { setData(null); setEdits({}); setAttachments([]); setNote(''); load(); }, [load]);
  const reading = data?.status?.status === 'reading';
  useEffect(() => {   // poll while the drawing is being read
    if (!reading) return undefined;
    const timer = window.setInterval(load, 2000);
    return () => window.clearInterval(timer);
  }, [reading, load]);
  useEffect(() => {   // the images the spec was read from are still attached when the page opens again
    const known = data?.status?.attachments?.length ? data.status.attachments : data?.spec?.sources || [];
    if (known.length && !attachments.length) setAttachments(known);
  }, [data?.status?.attachments, data?.spec?.sources]);   // eslint-disable-line react-hooks/exhaustive-deps
  const post = async (path, body, done) => {
    setBusy(true);
    try { const result = await api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) }); if (done) setNotice(done); await load(); return result; }
    catch (failure) { setProblems([failure.message]); return null; }
    finally { setBusy(false); }
  };
  const attach = async files => {
    const kept = [];
    for (const file of Array.from(files || []).slice(0, 4)) {
      try {
        // a PDF drawing: the Studio renders its first pages, and each page is kept as a picture (the reader reads pictures)
        const pages = /\.pdf$/i.test(file.name || '') ? (await api('/api/chat/drawing-pages', { method: 'POST', body: JSON.stringify({ data: await readFile(file) }) })).pages
          .map((data, i) => ({ name: file.name.replace(/\.pdf$/i, '') + `_p${i + 1}.png`, data })) : [{ name: file.name, data: await readFile(file) }];
        for (const page of pages) {
          const saved = await api('/api/harness/attachments/save', { method: 'POST', body: JSON.stringify({ project, name: page.name, data: page.data }) });
          kept.push(saved.path);
        }
      } catch (failure) { setProblems([failure.message]); }
    }
    if (kept.length) { setAttachments(current => [...current, ...kept].slice(-4)); setNotice(`Attached ${kept.length} image${kept.length === 1 ? '' : 's'} to ${project}.`); }
  };
  const reader = data?.reader;
  const readDrawing = () => post('/api/harness/spec/read', { attachments, note, model: getSetting('assistant.readerModel') || '', agent_model: getSetting('assistant.agentModel') || '', attempts: Number(getSetting('assistant.readerAttempts') || 1) },
    reader?.cloud ? `Reading the drawing with ${reader.model} on ollama.com. The spec appears here when it is done.` : 'Reading the drawing. The spec appears here when it is done.');
  const instructions = data?.instructions || [];
  const [chosenDoc, setChosenDoc] = useState('');
  const buildFromInstructions = () => post('/api/harness/spec/build', { document: chosenDoc || instructions[0]?.path, model: getSetting('assistant.agentModel') || '' },
    'The agent model is writing the spec from the build instructions, one step at a time, each checked against the volume the step gives.');
  const writeInstructions = () => post('/api/harness/instructions/draft', { attachments, note, model: getSetting('assistant.readerModel') || '', agent_model: getSetting('assistant.agentModel') || '' },
    'The reader is writing build instructions from the drawing. Check the draft in Documents, then build the spec from it.');
  const spec = data?.spec, found = spec?.check || {}, geometry = found.geometry;
  const save = async () => {
    const dimensions = (spec.dimensions || []).map(row => (edits[row.id] ? { ...row, ...edits[row.id] } : row));
    const result = await post('/api/harness/spec/save', { spec: { ...spec, dimensions } }, 'Saved and checked again.');
    if (result) setEdits({});
  };
  const accept = () => {
    const open = found.issues || [];
    if (open.length && !window.confirm(`The spec still has ${open.length} issue${open.length === 1 ? '' : 's'}:\n\n- ${open.join('\n- ')}\n\nAccept it anyway? The model will be held to the spec as it is, not to the drawing.`)) return null;
    return post('/api/harness/spec/accept', { by: 'You', anyway: open.length > 0 }, 'Accepted. The brief now holds the model to the spec: one solid, its size and its volume.');
  };
  const makeModel = async () => {
    const result = await post('/api/harness/spec/model', {}, null);
    if (result) setNotice(`Made ${result.name} in ${project} from the spec. Open it from the library.`);
  };
  const build = async () => {
    const result = await post('/api/harness/runs/start', { source_path: sourcePath, task: `Build the part from the part spec${spec.title ? ` (${spec.title})` : ''}.`, model: getSetting('assistant.agentModel') || '',
      escalate: true, attachments: spec.sources || attachments, spec: true, budget: { steps: Math.min(60, 8 + 6 * (spec.features || []).length), seconds: 1200 } },
    'The agent is building the part from the spec. Nothing is saved until you apply its proposal.');
    if (result) onStarted?.(result.id);
  };
  if (!project) return null;
  return <details className="sp-panel" open={Boolean(spec) || attachments.length > 0}>
    <summary><FileImage size={14} /> From a drawing or sketch</summary>
    <p className="ag-muted">Attach a drawing, a sketch or a photo. <InfoTip about="reading a drawing">The agent model reads it into a part spec first; the harness checks the spec (outlines, the views against each other, any volume the drawing states) and lists what it could not read. Fix and accept the spec, then let an agent build it.</InfoTip></p>
    <div className="pr-row">
      <label className="button"><Upload size={14} /> Attach drawings<input type="file" accept="image/png,image/jpeg,image/webp,application/pdf,.pdf" multiple hidden onChange={event => { attach(event.target.files); event.target.value = ''; }} /></label>
      {attachments.map(path => <span key={path} className="ag-chip" title={path}>{path.split('/').pop()}</span>)}
      {attachments.length > 0 && <button type="button" className="button" onClick={() => setAttachments([])}>Clear</button>}
    </div>
    <textarea rows={2} value={note} onChange={event => setNote(event.target.value)} placeholder="Anything the drawing does not say: units, which side is the front, what to ignore…" aria-label="Note for the reader" />
    <div className="pr-row">
      <button type="button" className="button primary" disabled={busy || reading || !reader?.ready || (!attachments.length && !note.trim())} onClick={readDrawing} title={reader?.ready ? `Read with ${reader.model} (${reader.source})` : reader?.note}><ScanText size={14} /> {reading ? 'Reading…' : 'Read into a spec'}</button>
      <button type="button" className="button" disabled={busy || reading || !reader?.ready || !attachments.length} onClick={writeInstructions} title="The reader writes the drawing up as build instructions: a document in this project, step by step, for you to check and edit before a model builds from it"><FileImage size={14} /> Write build instructions</button>
      {reader && <span className="ag-chip" title={`${reader.endpoint} · ${reader.source}${reader.cloud ? ' · the drawing is sent to ollama.com' : ''}`}>{reader.ready ? `Reader: ${reader.model}${reader.cloud ? ' (cloud)' : ''}` : 'No reader model'}</span>}
      {data?.status && data.status.status !== 'none' && <span className="ag-muted">{data.status.message}{data.status.model ? ` · ${data.status.model}` : ''}</span>}
    </div>
    {instructions.length > 0 && <div className="pr-row">
      <span className="ag-muted">Or build from instructions:</span>
      <select value={chosenDoc || instructions[0].path} onChange={event => setChosenDoc(event.target.value)} aria-label="Build instructions document">
        {instructions.map(row => <option key={row.path} value={row.path}>{row.title || row.name} ({row.steps} steps)</option>)}
      </select>
      <button type="button" className="button" disabled={busy || reading || !agentReady} onClick={buildFromInstructions} title="The agent model reads the build instructions (a document in this project) and writes the spec step by step; no drawing is read"><Hammer size={14} /> Build spec from instructions</button>
    </div>}
    {spec && <div className="sp-spec">
      <h4>{spec.title || 'Part spec'} {found.ok ? <span className="sp-ok"><Check size={13} /> checks pass</span> : <span className="sp-bad">{(found.issues || []).length} issue{(found.issues || []).length === 1 ? '' : 's'}</span>}
        {spec.accepted && <span className="ag-chip">accepted by {spec.accepted.by}{spec.accepted.open_issues?.length ? ` with ${spec.accepted.open_issues.length} open issue${spec.accepted.open_issues.length === 1 ? '' : 's'}` : ''}</span>}</h4>
      {spec.origin && <p className="ag-muted">Origin: {spec.origin}</p>}
      {(found.issues || []).length > 0 && <ul className="sp-issues">{found.issues.map(text => <li key={text}>{text}</li>)}</ul>}
      {(found.questions || []).length > 0 && <ul className="sp-questions">{found.questions.map(text => <li key={text}>{text}</li>)}</ul>}
      {geometry && <p>Built from the spec: <b>{geometry.size.map(fmt).join(' × ')} mm</b>, <b>{fmt(geometry.volume_mm3)} mm³</b>, {geometry.bodies} solid{geometry.bodies === 1 ? '' : 's'}.</p>}
      <table className="sp-table"><thead><tr><th>Feature</th><th>Kind</th><th>What it does</th><th>Volume after</th></tr></thead>
        <tbody>{(spec.features || []).map(feature => { const step = geometry?.steps?.find(row => row.feature === feature.id); return <tr key={feature.id}>
          <td>{feature.id}</td><td>{feature.kind}{feature.revolve ? ' (revolve)' : ''}</td><td title={JSON.stringify(feature)}>{data?.described?.[feature.id] || profileText(feature)}</td>
          <td>{step ? `${fmt(step.volume_mm3)} mm³` : ''}</td></tr>; })}</tbody></table>
      {(spec.dimensions || []).length > 0 && <table className="sp-table"><thead><tr><th>Dimension <InfoTip about="the dimensions">Changing a dimension here records what the drawing says; a wrong feature outline is fixed by reading again with a note, or in harness/spec.json.</InfoTip></th><th>View</th><th>Value (mm)</th><th>Sure?</th></tr></thead>
        <tbody>{spec.dimensions.map(row => { const edit = edits[row.id] || {}; return <tr key={row.id} className={(edit.confidence || row.confidence) === 'unsure' ? 'sp-unsure' : ''}>
          <td>{row.name || row.id}</td><td>{row.view}</td>
          <td><input type="number" step="any" value={edit.value ?? row.value} onChange={event => setEdits(current => ({ ...current, [row.id]: { ...current[row.id], value: Number(event.target.value) } }))} aria-label={`${row.name || row.id} value`} /></td>
          <td><input type="checkbox" checked={(edit.confidence || row.confidence) === 'sure'} onChange={event => setEdits(current => ({ ...current, [row.id]: { ...current[row.id], confidence: event.target.checked ? 'sure' : 'unsure' } }))} aria-label={`${row.name || row.id} is sure`} /></td></tr>; })}</tbody></table>}
      {(spec.notes || []).length > 0 && <ul className="ag-muted">{spec.notes.map(text => <li key={text}>Note: {text}</li>)}</ul>}
      {(spec.assumptions || []).length > 0 && <ul className="ag-muted">{spec.assumptions.map(text => <li key={text}>Assumed: {text}</li>)}</ul>}
      <div className="pr-row">
        <button type="button" className="button" disabled={busy || !Object.keys(edits).length} onClick={save}>Save and check</button>
        <button type="button" className="button" disabled={busy || !geometry} onClick={accept} title={found.ok ? 'Put one solid, its size and its volume into the brief as agreed requirements' : 'Accept with its issues on record, or fix them first'}><Check size={14} /> Accept spec</button>
        <button type="button" className="button" disabled={busy || !spec.accepted || !geometry} onClick={makeModel} title={spec.accepted ? 'Write the spec out as a model in this project, one Studio operation per feature (no agent)' : 'Accept the spec first'}><FileImage size={14} /> Make model from spec</button>
        <button type="button" className="button primary" disabled={busy || !found.ok || !agentReady || !inProject} onClick={build} title={!inProject ? 'Open a model of this project for the agent to build in' : 'An agent builds the spec feature by feature'}><Hammer size={14} /> Build from spec</button>
      </div>
    </div>}
  </details>;
}
