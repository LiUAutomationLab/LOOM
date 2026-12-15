// A STEP file attached in the Chat: the Studio's own import (every part kept exact) and Convert (one part rebuilt as editable MT, measured
// against the STEP). No language model takes part. The jobs are kept here, outside the panel, because opening the made project clears the
// conversation and the card must stay.
import { api } from '../model.js';

let jobs = [];
const listeners = new Set();
export const getJobs = () => jobs;
export const subscribe = listener => { listeners.add(listener); return () => listeners.delete(listener); };
const set = (id, change) => { jobs = jobs.map(job => job.id === id ? { ...job, ...(typeof change === 'function' ? change(job) : change) } : job); listeners.forEach(listener => listener()); };
export const dismiss = id => { jobs = jobs.filter(job => job.id !== id); listeners.forEach(listener => listener()); };

const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
async function follow(jobId, onMessage) {
  for (let misses = 0; ;) {
    await wait(1500);
    let reply;
    try { reply = await (await fetch(`/api/library/import/step/status?job=${jobId}`)).json(); misses = 0; }
    catch { if (++misses > 40) throw new Error('The Studio stopped answering'); continue; }
    if (reply.state === 'failed') throw new Error(reply.error || 'It failed');
    if (reply.error) throw new Error(reply.error);
    if (reply.state === 'done') return reply;
    onMessage(`${reply.message}${reply.seconds ? ` (${reply.seconds} s)` : ''}`);
  }
}

/** The part files of an imported project as the Studio gives them: the class name, the name the STEP file has for the part, and the library path. */
export const partRows = result => (result.part_files || []).map(part => ({ slug: part.name, original: part.original || '', path: part.source_path }));

export async function convert(id, slug) {
  const job = jobs.find(row => row.id === id);
  const part = job?.parts.find(row => row.slug === slug);
  if (!part || part.state === 'working') return;
  const change = values => set(id, current => ({ parts: current.parts.map(row => row.slug === slug ? { ...row, ...values } : row) }));
  change({ state: 'working', message: 'Starting', error: '' });
  try {
    const started = await api('/api/library/convert/step', { method: 'POST', body: JSON.stringify({ source_path: part.path }) });
    const done = await follow(started.job, message => change({ message }));
    change({ state: 'done', message: done.message, made: done.result.source_path, report: done.result.report });
  } catch (failure) { change({ state: 'failed', error: failure.message }); }
}

/** Rebuild, not convert: the part is measured and the request is put in the Chat's box, for the person to read, change and send. */
export async function rebuild(id, slug) {
  const part = jobs.find(row => row.id === id)?.parts.find(row => row.slug === slug);
  if (!part) return;
  const change = values => set(id, current => ({ parts: current.parts.map(row => row.slug === slug ? { ...row, ...values } : row) }));
  change({ measuring: true, rebuildError: '' });
  try {
    const found = await api('/api/library/rebuild/step', { method: 'POST', body: JSON.stringify({ source_path: part.path }) });
    change({ measuring: false, measured: { solids: found.solids, faces: found.faces } });
    window.dispatchEvent(new CustomEvent('mt-chat-command', { detail: { mode: 'draft', text: `Rebuild ${part.original || part.slug} as a clean parametric model.`, note: { label: 'Measurements from the STEP file', text: found.message }, at: Date.now() } }));
  } catch (failure) { change({ measuring: false, rebuildError: failure.message }); }
}

export async function convertAll(id) {
  for (const part of jobs.find(row => row.id === id)?.parts || []) if (part.state !== 'done' && !part.fixed) await convert(id, part.slug);
}

export async function start(file) {
  const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
  jobs = [...jobs, { id, name: file.name, state: 'working', message: 'Sending the file', parts: [] }];
  listeners.forEach(listener => listener());
  try {
    const response = await fetch('/api/library/import/step', { method: 'POST', body: file, headers: { 'X-File-Name': encodeURIComponent(file.name), 'X-Part-Names': 'product', 'X-Keep-Joints': 'true' } });
    const started = await response.json().catch(() => ({}));
    if (!response.ok || !started.job) throw new Error(started.error || 'The file was refused');
    const done = await follow(started.job, message => set(id, { message }));
    const result = done.result;
    const parts = partRows(result).map(part => ({ ...part, state: 'exact' }));
    set(id, { state: 'done', result, parts });
    window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: result.project, created_source_path: result.source_path } }));
    // the person chooses: Convert (traced from the faces) or Rebuild (modelled afresh)
  } catch (failure) { set(id, { state: 'failed', error: failure.message }); }
}
