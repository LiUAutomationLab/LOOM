import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Hand, RotateCcw, Square } from 'lucide-react';
import { componentsOf } from '../explodedViews.js';
import { simulate } from '../motion/MotionPlayer.jsx';
import { useViewBodies } from '../viewBodies.js';
import { publishWorkspaceTab } from '../workspaceTabs.js';
import { t } from '../i18n/index.js';
import { nameOf, sliderOf, tryHandles, tryPoses } from './tryModel.js';
import './tryit.css';

// Simulation > Motion > By hand: take the open model apart with one slider, and move its joints by hand, by slider or by dragging a part. Only the picture
// moves; leaving Simulation puts everything back. It is Simulation's own tab in the Browser (workspaceTabs.js), so no window lies over the model;
// what is moved stays so while the Browser shows the model's own tab. The joints are read when they are asked for, as it takes a while the first time: they come from the saved file (mtstudio/motion/discover.py, kept until the file changes).
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

export default function TryItPanel({ path, start }) {
  const bodies = useViewBodies(componentsOf), [host, setHost] = useState(null), [wanted, setWanted] = useState(false);
  const [amount, setAmount] = useState(0), [offsets, setOffsets] = useState({}), [found, setFound] = useState(null), [stage, setStage] = useState(''), [error, setError] = useState(''), [turn, setTurn] = useState(0);
  const slider = useRef(null), joints = found?.joints || [];
  const reset = () => { setAmount(0); setOffsets({}); };
  useEffect(() => { if (start?.command === 'reset') reset(); else if (start?.command === 'move') setWanted(true); }, [start]);
  useEffect(() => { if (host && start?.command === 'explode') slider.current?.focus(); }, [host, start]);
  useEffect(() => { publishWorkspaceTab('simulation', { label: t('Motion'), icon: 'Hand', host: setHost }); return () => publishWorkspaceTab('simulation', null); }, []);
  const built = bodies.length > 0, shape = useMemo(() => bodies.map(body => `${body.id}:${body.box}`).join('|'), [bodies]);
  useEffect(reset, [path, shape]);      // a model opened or built again starts from where it is drawn, with its joints read again
  useEffect(() => {
    let live = true;
    setFound(null); setError('');
    if (!path || !built || !wanted) return undefined;
    setStage(t('Finding what moves'));
    simulate({ source_path: path, mode: 'try' }, text => { if (live) setStage(text); }, () => live)
      .then(result => { if (live) setFound(result); }, failure => { if (live && failure.message !== 'replaced') setError(failure.message); })
      .finally(() => { if (live) setStage(''); });
    return () => { live = false; };
  }, [path, built, shape, turn, wanted]);
  const stop = () => fetch('/api/motion/simulate/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).catch(() => {});
  const searching = useRef(false); searching.current = Boolean(stage);

  const posed = useRef(false);      // nothing is sent until something moves, so another panel's picture is left alone
  useEffect(() => { const poses = tryPoses(bodies, joints, offsets, amount); if (poses || posed.current) fire('mt-body-pose', { poses }); posed.current = Boolean(poses); }, [bodies, found, offsets, amount]);
  useEffect(() => { fire('mt-joint-drag', { handles: amount || !joints.length ? null : tryHandles(joints, offsets) }); }, [found, offsets, amount]);
  useEffect(() => {
    const on = event => setOffsets(old => ({ ...old, [event.detail.parameter]: event.detail.value }));
    window.addEventListener('mt-try-dragging', on);
    return () => { window.removeEventListener('mt-try-dragging', on); fire('mt-joint-drag', null); if (posed.current) fire('mt-body-pose', { poses: null }); if (searching.current) stop(); };
  }, []);

  const moved = amount > 0 || Object.values(offsets).some(Boolean);
  if (!host) return null;
  return createPortal(<div className="tryit-panel" role="group" aria-label={t('Motion by hand')}>
    <p className="dialog-hint">{t('Only the picture moves. The model file does not change.')}</p>
    <label className="tryit-row"><span>{t('Take apart')}</span><output>{Math.round(amount * 100)} %</output>
      <input ref={slider} type="range" min="0" max="1" step="0.005" value={amount} disabled={bodies.length < 2} onChange={event => setAmount(Number(event.target.value))} /></label>
    {built && bodies.length < 2 && <p className="dialog-hint">{t('This model is one part, so there is nothing to take apart.')}</p>}
    <h4>{t('Movements')}</h4>
    {!wanted && <button type="button" className="button tryit-wide" disabled={!built} onClick={() => setWanted(true)}><Hand size={13} />{t('Find what moves')}</button>}
    {stage && <p className="dialog-hint tryit-stage" role="status">{stage}<button type="button" className="icon-button" title={t('Stop')} aria-label={t('Stop')} onClick={stop}><Square size={12} /></button></p>}
    {error && <p role="alert">{error} <button type="button" className="link-button" onClick={() => setTurn(turn + 1)}>{t('Try again')}</button></p>}
    {joints.map(joint => { const row = sliderOf(joint, offsets[joint.parameter]); return <label className="tryit-row" key={joint.parameter}><span>{nameOf(joint.parameter)}</span><output>{row.value} {row.unit}</output>
      <input type="range" min={row.min} max={row.max} step={row.unit === 'mm' ? 0.5 : 0.1} value={row.value} onChange={event => { const value = row.offsetOf(event.target.value); setOffsets(old => ({ ...old, [joint.parameter]: value })); }} />
      {joint.flexes?.length > 0 && <small>{t('{names} changes shape here, so it is not shown moving.', { names: joint.flexes.join(', ') })}</small>}</label>; })}
    {found && !joints.length && <p className="dialog-hint">{t('Nothing in this model moves. A part moves when an angle or a length with limits places it.')}</p>}
    {joints.length > 0 && <p className="dialog-hint">{amount ? t('Put the parts back together to drag them in the 3D view.') : t('Drag a part in the 3D view, or use the sliders. Drag beside the model to turn the view.')}</p>}
    <button type="button" className="button tryit-wide" disabled={!moved} onClick={reset}><RotateCcw size={13} />{t('Put everything back')}</button>
  </div>, host);
}
