// Couple joints (gap audit AS-062, AS-053): click two joints in the Browser or two parts in the 3D view, choose how they move together, and the second follows
// the first. The rules are in coupleJoints.js.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { ASKS, FIRST, RELATIONS, askedValues, asksOf, coupleWords, jointOf, relationsFor } from './coupleJoints.js';
import { STEP_EVENT } from './selectedStep.js';
import { t } from './i18n/index.js';
import { useFloatingPanel } from './floatingPanel.jsx';

export default function CoupleJoints({ tools, onNotice = () => {} }) {
  const float = useFloatingPanel('couple-joints');   // moved by its header, folded to it (floatingPanel.jsx)
  const [joints, setJoints] = useState(null), [picked, setPicked] = useState([]), [relation, setRelation] = useState(''), [values, setValues] = useState(FIRST), [fromParts, setFromParts] = useState(false);
  const [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const run = useRef(null); run.current = tools?.run;
  const close = useCallback(() => { setJoints(null); setPicked([]); setRelation(''); setError(''); }, []);
  useEffect(() => { close(); }, [tools?.path, close]);
  useEffect(() => {
    const open = () => { close(); Promise.resolve(run.current?.('joint.list', {})).then(found => setJoints(found?.joints || [])).catch(failure => { setJoints([]); setError(failure.message); }); };
    window.addEventListener('mt-couple-joints', open);
    return () => window.removeEventListener('mt-couple-joints', open);
  }, [close]);
  useEffect(() => {
    if (!joints) return undefined;
    const heard = event => {
      const joint = jointOf(joints, event.detail?.module);
      if (joint) setPicked(rows => (rows.includes(joint.name) ? rows : rows.length === 1 ? [...rows, joint.name] : rows.length ? rows : [joint.name]));
    };
    const key = event => { if (event.key === 'Escape') { event.stopPropagation(); close(); } };
    window.addEventListener(STEP_EVENT, heard); window.addEventListener('keydown', key, true);
    return () => { window.removeEventListener(STEP_EVENT, heard); window.removeEventListener('keydown', key, true); };
  }, [joints, close]);
  if (!joints || !tools) return null;
  const [driver, follower] = picked.map(name => joints.find(row => row.name === name)), kinds = relationsFor(driver, follower);
  const kind = kinds.find(row => row.id === relation) || kinds[0], words = joints.length < 2 ? 'This assembly has fewer than two joints that move.' : coupleWords(driver, follower);
  const choose = place => event => setPicked(rows => { const next = [...rows]; next[place] = event.target.value; return place === 0 && !rows.length ? [event.target.value] : next; });
  const couple = async event => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const result = await run.current('joint.couple', { driver: driver.name, follower: follower.name, relation: kind.id, ...askedValues(kind, values, fromParts) });
      if (result?.summary) onNotice(result.summary);
      close();
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  const list = (label, place, joint) => <label>{label} <select value={joint?.name || ''} disabled={place === 1 && !driver} onChange={choose(place)}><option value="" disabled>{t('Click it, or choose')}</option>
    {joints.filter(row => row.name !== picked[1 - place]).map(row => <option key={row.name} value={row.name}>{row.name}</option>)}</select></label>;
  return createPortal(<form ref={float.ref} style={float.style} className={`edit-in-context part-work ${float.className}`} role="dialog" aria-label={t('Couple joints')} onSubmit={couple}>
    <div className="edit-in-context-head" {...float.grip}><strong>{t('Couple joints')}</strong>{float.foldButton}<button type="button" className="icon-button" title={t('Close (Esc)')} aria-label={t('Close')} onClick={close}><X size={14} /></button></div>
    {error && <p role="alert" className="three-group-error">{error}</p>}
    {words && <p className="dialog-hint" role="status">{words}</p>}
    {list('Drives', 0, driver)}{list('Follows', 1, follower)}
    {kind && <label>{t('Coupling')} <select value={kind.id} onChange={event => setRelation(event.target.value)}>{RELATIONS.filter(row => kinds.includes(row)).map(row => <option key={row.id} value={row.id}>{row.label}</option>)}</select></label>}
    {kind?.asks.includes('driverTeeth') && <label title={t('Change the teeth of a gear later and the motion follows.')}><input type="checkbox" checked={fromParts} onChange={event => setFromParts(event.target.checked)} /> {t('Read the teeth from the two parts')}</label>}
    {asksOf(kind, fromParts).map(ask => <label key={ask}>{ASKS[ask]} <input inputMode="decimal" value={values[ask]} onChange={event => setValues(row => ({ ...row, [ask]: event.target.value }))} /></label>)}
    <div className="row-actions"><button type="submit" className="button primary" disabled={busy || !kind || Boolean(words)}>{t('Couple')}</button></div>
  </form>, document.body);
}
