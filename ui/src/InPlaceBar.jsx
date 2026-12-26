// The bar of a part edited in its place (inPlace.js): which part, Bring in, the links waiting, and Finish (gap audit 2026-12-13: AS-010, AS-011, SK-135, DM-134).
import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from './model.js';
import { broughtBefore, inPlace, isNeighbour, placeNotes, READS, referenceOf, setInPlace, toLink, useInPlace } from './inPlace.js';
import { inSmallWindow } from './dialogEscape.js';
import { t } from './i18n/index.js';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const ask = (place, command, params) => api('/api/library/command', { method: 'POST', body: JSON.stringify({ command, params: { name: place.name, ...params }, source: place.source, source_path: place.assembly }) });

export default function InPlaceBar({ tools, dirty, onNotice = () => {} }) {
  const place = useInPlace(), [busy, setBusy] = useState(''), [error, setError] = useState(''), [picking, setPicking] = useState(false), [refused, setRefused] = useState([]);
  const now = useRef({}); now.current = { tools, dirty };
  const sketching = useRef(false);
  const here = Boolean(place && tools?.path === place.file);

  useEffect(() => {
    const until = async (ready, seconds) => { for (let tries = 0; tries < seconds * 10; tries++) { if (ready()) return true; await new Promise(resolve => window.setTimeout(resolve, 100)); } return false; };
    const start = async event => {
      const { tools: assembly } = now.current, { name } = event.detail || {};
      if (!assembly || !name) return;
      setError(''); setRefused([]); setBusy(`Opening ${name} in its place…`);
      try {
        let found = await assembly.run('in_place.open', { name });
        if (found.links.some(row => row.stale)) {      // the part drawn alone must be the part drawn here
          const kept = await assembly.run('links.keep', { name });
          if (kept?.held?.length) setError(kept.summary || kept.message);
          found = await assembly.run('in_place.open', { name });
        }
        setInPlace({ ...found, file: found.source_path, source: assembly.source, pending: [] });
        fire('mt-open-model', { path: found.source_path, created: true });
        fire('mt-refresh-model');
      } catch (failure) { onNotice(failure.message); } finally { setBusy(''); }
    };
    // what was clicked becomes an input of the part: { take, input, reference, reads, source }. The sketch editor and the face pick wait for the answer.
    const bring = async event => {
      const { pick, reply } = event.detail, current = inPlace(), { tools: part } = now.current;
      try {
        if (!current || part?.path !== current.file) throw new Error('Open the part from its assembly first: Edit here');
        const picked = await ask(current, 'in_place.pick', pick), before = broughtBefore(current, picked, part.source);
        if (before && !before.linked) setInPlace({ ...inPlace(), pending: [...inPlace().pending, { input: before.input, picked }] });
        if (before) { if (before.linked) onNotice(`${before.input} is ${picked.words} already.`); reply?.({ ok: true, take: picked.take, points: picked.points, words: picked.words, input: before.input, reference: referenceOf(picked.take, before.input), reads: READS[picked.take], source: part.source }); return; }
        const made = await part.run('part.bring_in', picked);
        setInPlace({ ...inPlace(), pending: [...inPlace().pending, { input: made.input, picked }] });
        onNotice(`${made.summary || `Brought in ${picked.words}`}`);
        reply?.({ ok: true, take: picked.take, points: picked.points, words: picked.words, input: made.input, reference: made.reference, reads: made.reads, source: made.source });
      } catch (failure) { if (reply) reply({ ok: false, error: failure.message }); else setError(failure.message); }
    };
    const finish = async () => {
      const current = inPlace(), { tools: part } = now.current;
      if (!current || !part || part.path !== current.file) return;
      setError(''); setPicking(false); setBusy('Saving the part…');
      try {
        if (sketching.current) {      // the open sketch goes into the part first, as its own Finish does
          fire('mt-sketch-command', { command: 'finish' });
          if (!await until(() => !sketching.current, 60)) throw new Error('The open sketch is not finished. Finish or cancel it first.');
          await new Promise(resolve => window.setTimeout(resolve, 400));
        }
        const links = toLink(current, now.current.tools.source);
        if (now.current.dirty) {
          fire('mt-save');
          if (!await until(() => !now.current.dirty, 60)) throw new Error('The part could not be saved, so the assembly was left as it is.');
        }
        setInPlace(null);
        fire('mt-open-model', { path: current.assembly, created: true });
        if (!await until(() => now.current.tools?.path === current.assembly, 20)) return;
        setBusy('Updating the assembly…');
        const left = [];
        for (const row of links) {
          const { neighbour, part: owner, take, faces, near, target } = row.picked;
          try { await now.current.tools.run('links.add', { name: current.name, input: row.input, ...(target ? { target } : { neighbour, part: owner, take, faces, ...(near ? { near } : {}) }) }); }
          catch (failure) { left.push({ input: row.input, why: failure.message }); }
          await new Promise(resolve => window.setTimeout(resolve, 30));      // the next link is written into the text of this one
        }
        fire('mt-refresh-model'); setRefused(left);
        onNotice(links.length > left.length ? `${current.name} follows ${links.length - left.length === 1 ? 'the part it was drawn to' : `${links.length - left.length} places on the other parts`}.` : `Back in the assembly.`);
      } catch (failure) { setError(failure.message); } finally { setBusy(''); }
    };
    const sketch = event => { sketching.current = Boolean(event.detail?.active); };
    window.addEventListener('mt-sketch-state', sketch);
    window.addEventListener('mt-in-place', start); window.addEventListener('mt-bring-in', bring); window.addEventListener('mt-in-place-finish', finish);
    return () => { window.removeEventListener('mt-sketch-state', sketch); window.removeEventListener('mt-in-place', start); window.removeEventListener('mt-bring-in', bring); window.removeEventListener('mt-in-place-finish', finish); };
  }, [onNotice]);

  useEffect(() => { setPicking(false); }, [here]);
  useEffect(() => {
    if (!picking || !here) return undefined;
    const picked = event => {
      const { objectId, point, kind } = event.detail || {};
      if (!isNeighbour(objectId)) { setError('Click one of the faded parts.'); return; }
      setPicking(false); setError(''); setBusy('Bringing it in…');
      fire('mt-bring-in', { pick: { mesh: objectId, point, kind }, reply: answer => { setBusy(''); if (!answer.ok) setError(answer.error); } });
    };
    const key = event => { if (event.key === 'Escape' && !inSmallWindow(event.target)) { event.stopPropagation(); setPicking(false); } };
    window.addEventListener('mt-point-picked', picked); window.addEventListener('keydown', key, true);
    fire('mt-pick-points', { active: true });
    return () => { window.removeEventListener('mt-point-picked', picked); window.removeEventListener('keydown', key, true); fire('mt-pick-points', { active: false, close: true }); };
  }, [picking, here]);

  if (!here && refused.length) return createPortal(<div className="in-place-bar" role="alert">
    <div><strong>{refused.length === 1 ? t('One place is') : t('{length} places are', { length: refused.length })} {t('kept as a fixed copy')}</strong>{refused.map(row => <p key={row.input} className="dialog-hint">{row.why}</p>)}</div>
    <button type="button" className="button" onClick={() => setRefused([])}>{t('Close')}</button></div>, document.body);
  if (!here) return busy || error ? createPortal(<div className="in-place-bar" role="status"><div>{busy || error}</div>{!busy && <button type="button" className="button" onClick={() => setError('')}>{t('Close')}</button>}</div>, document.body) : null;
  const waiting = toLink(place, tools.source), notes = placeNotes(place), targets = (place.targets || []).filter(row => !waiting.some(item => item.picked.target === row.target));
  return createPortal(<div className="in-place-bar" role="region" aria-label={t('Editing {name} in its place', { name: place.name })}>
    <div>
      <strong>{place.name}</strong> <span className="dialog-hint">in {place.assembly.split('/').pop().replace(/\.mt$/, '')}</span>
      {notes.map(text => <p key={text} className="dialog-hint">{text}</p>)}
      {picking && <p className="dialog-hint" role="status">{t('Click an edge, a corner or a face of a faded part. Esc stops.')}</p>}
      {waiting.length > 0 && <p className="dialog-hint" title={waiting.map(row => row.picked.words).join('\n')}>{t('Linked on Finish:')} {waiting.map(row => row.input).join(', ')}</p>}
      {busy && <p className="dialog-hint" role="status">{busy}</p>}
      {error && <p role="alert" className="three-group-error">{error}</p>}
    </div>
    <button type="button" className={`button ${picking ? 'primary' : ''}`} aria-pressed={picking} disabled={Boolean(busy)} title={t('An edge, corner or face of another part as a curve, point or plane of this one. It follows the other part.')} onClick={() => { setError(''); setPicking(!picking); }}>{t('Bring in')}</button>
    {targets.length > 0 && <select aria-label={t('Bring in from the layout')} value="" disabled={Boolean(busy)} onChange={event => fire('mt-bring-in', { pick: { target: event.target.value } })}>
      <option value="">{t('Layout…')}</option>{targets.map(row => <option key={row.target} value={row.target}>{row.target} ({row.kind})</option>)}</select>}
    <button type="button" className="button primary" disabled={Boolean(busy)} title={t('Save the part and go back to the assembly')} onClick={() => fire('mt-in-place-finish')}>{t('Finish part')}</button>
  </div>, document.body);
}

/** One thing of a neighbour brought into the part, as a promise. */
export const bringIn = pick => new Promise((resolve, reject) => fire('mt-bring-in', { pick, reply: answer => (answer.ok ? resolve(answer) : reject(new Error(answer.error))) }));
