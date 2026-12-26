import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Pause, Play, RefreshCw, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { useDisplayUnits } from '../documentSettings.js';
import { DEFAULT_LAUNCH, flightPath, flightPoint, flightPoses, loopTime, plotScale, sampleAt } from './flightPose.js';
import '../forming/forming.css';
import './flight.css';
import { t } from '../i18n/index.js';
import { useFloatingPanel } from '../floatingPanel.jsx';

// Simulation > Motion > Flight (an optional tool): throw the open model as a glider and watch it fly in the 3D view. The server measures the model (mass, balance, wing)
// and steps the flight through time; this panel sets the throw, plays the result and plots height against distance.
// Only the picture moves: the model is not rebuilt, and closing the panel puts it back.
const pose = poses => window.dispatchEvent(new CustomEvent('mt-body-pose', { detail: { poses } }));
const view = detail => window.dispatchEvent(new CustomEvent('mt-flight-view', { detail }));
const VERDICTS = { glides: 'Glides', stalls: 'Stalls', dives: 'Dives', tumbles: 'Tumbles' };
const W = 276, H = 96;

async function simulate(body) {
  const response = await fetch('/api/flight/simulate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

export default function FlightPlayer({ path, onClose, startLaunch = null }) {
  const float = useFloatingPanel('flight');   // moved by its header, folded to it (floatingPanel.jsx)
  const { units } = useDisplayUnits(), imperial = units === 'in' || units === 'ft';   // a document in inches shows the flight in feet (audit SIM-026)
  const [launch, setLaunch] = useState(() => ({ ...DEFAULT_LAUNCH, ...(startLaunch || {}) })), [flight, setFlight] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [time, setTime] = useState(0), [follow, setFollow] = useState(false), [build, setBuild] = useState(0);
  const [playing, setPlaying] = useState(() => !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  const plane = useRef(null), asked = useRef(0), began = useRef(0), fresh = useRef(false);
  const samples = flight?.samples, duration = samples ? samples[samples.length - 1][0] : 0, height = flight?.launch.height ?? launch.height;

  useEffect(() => { plane.current = null; }, [path, build]);   // another model, or Refresh: measure it again
  useEffect(() => {
    if (!path) { setFlight(null); setError('Open a model first, for example PaperPlane in the Model Library.'); return undefined; }
    const ticket = ++asked.current;
    const timer = window.setTimeout(async () => {   // a short wait, so dragging a slider asks once
      setBusy(true);
      try {
        const answer = await simulate(plane.current ? { plane: plane.current, launch, source_path: path } : { source_path: path, launch });
        if (ticket !== asked.current) return;
        plane.current = answer.plane; setFlight(answer); setError('');
      } catch (problem) { if (ticket === asked.current) { setFlight(null); setError(problem.message); } }
      finally { if (ticket === asked.current) setBusy(false); }
    }, plane.current ? 120 : 0);
    return () => window.clearTimeout(timer);
  }, [path, launch, build]);

  useEffect(() => {   // a new flight starts from the throw
    setTime(0); fresh.current = true;
  }, [flight]);
  useEffect(() => {
    if (!playing || !duration) return undefined;
    let frame;
    began.current = performance.now() - (fresh.current ? 0 : time * 1000);   // carry on from wherever the slider was left
    fresh.current = false;
    const tick = now => { setTime(loopTime(now - began.current, duration)); frame = requestAnimationFrame(tick); };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, duration, flight]);

  const now = useMemo(() => sampleAt(samples, time), [samples, time]);
  const scene = useMemo(() => flight ? flightPath(flight.plane, flight.samples, height) : null, [flight]);
  useEffect(() => { pose(flight && now ? flightPoses(flight.plane, now, height) : null); }, [flight, now]);
  useEffect(() => { view(scene ? { ...scene, at: follow && now ? flightPoint(flight.plane, now, height) : null } : null); }, [scene, follow, follow ? now : null]);
  useEffect(() => () => { pose(null); view(null); }, []);   // closing the panel returns the model and the camera to where they were

  const set = key => event => setLaunch(value => ({ ...value, [key]: +event.target.value }));
  const scale = samples ? plotScale(samples, W, H) : null, summary = flight?.summary, trim = flight?.trim;
  return <aside ref={float.ref} style={float.style} className={`fold-player flight-player ${float.className}`} aria-label={t('Flight')}>
    <header {...float.grip}><b>{t('Flight')}</b><span>{time.toFixed(2)} s</span>
      <SaveStudyButton workspace="flight" path={path} disabled={!flight || busy} compact />
      <button type="button" title={t('Measure the saved model again')} aria-label={t('Refresh')} onClick={() => setBuild(value => value + 1)}><RefreshCw size={13} /></button>
      {float.foldButton}<button type="button" aria-label={t('Close flight')} onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {error && <p className="flight-error" role="alert">{error}</p>}
      {!flight && !error && <small>{busy ? t('Measuring the model…') : ''}</small>}
      {flight && <>
        <div className="fold-time">
          <button type="button" className="fold-play" aria-label={playing ? t('Pause') : t('Play')} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label={t('Time')} min="0" max={duration} step="0.01" value={time} onChange={event => { setPlaying(false); setTime(+event.target.value); }} />
        </div>
        <svg className="flight-plot" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Height against distance: {value} metres in {value2} seconds', { value: summary.distance_m.toFixed(1), value2: summary.time_s.toFixed(1) })}>
          <line className="ground" x1="0" x2={W} y1={scale.z(0)} y2={scale.z(0)} />
          <line className="axis" x1={scale.x(0)} x2={scale.x(0)} y1={scale.z(scale.z1)} y2={scale.z(0)} />
          <text className="tick" x={scale.x(0) + 3} y={scale.z(scale.z1) + 8}>{scale.z1.toFixed(1)} {t('m high')}</text>
          <text className="tick" x={W - 3} y={scale.z(0) - 3} textAnchor="end">{scale.x1.toFixed(1)} m</text>
          <polyline className="path" points={samples.map(sample => `${scale.x(sample[1]).toFixed(1)},${scale.z(sample[2]).toFixed(1)}`).join(' ')} />
          {now && <g transform={`translate(${scale.x(now[1]).toFixed(1)} ${scale.z(now[2]).toFixed(1)}) rotate(${(-now[3]).toFixed(1)})`}><path className="plane" d="M7 0 L-6 -3.2 L-4 0 L-6 3.2 Z" /></g>}
        </svg>
        <dl className="flight-facts">
          <div><dt>{t('Distance')}</dt><dd>{imperial ? t('{value} ft', { value: (summary.distance_m / 0.3048).toFixed(1) }) : `${summary.distance_m.toFixed(2)} m`}</dd></div>
          <div><dt>{t('Time aloft')}</dt><dd>{summary.time_s.toFixed(2)} s{summary.landed ? '' : '+'}</dd></div>
          <div><dt>{t('Speed')}</dt><dd>{now ? now[4].toFixed(1) : '-'} m/s</dd></div>
          <div><dt>{t('Angle of attack')}</dt><dd>{now ? now[5].toFixed(0) : '-'}°</dd></div>
        </dl>
        <p className={`flight-verdict ${summary.verdict}`}><b>{VERDICTS[summary.verdict]}.</b> {summary.why}</p>
      </>}
      <label>{t('Throw speed')} {launch.speed.toFixed(1)} m/s<input type="range" min="1" max="14" step="0.5" value={launch.speed} onChange={set('speed')} /></label>
      <label>{t('Throw angle')} {launch.angle.toFixed(0)}° {launch.angle < 0 ? 'down' : 'up'}<input type="range" min="-30" max="60" step="1" value={launch.angle} onChange={set('angle')} /></label>
      <label>{t('Trailing edge bent up')} {launch.elevator.toFixed(1)}°<input type="range" min="0" max="12" step="0.5" value={launch.elevator} onChange={set('elevator')} /></label>
      <label>{t('Thrown from')} {launch.height.toFixed(1)} m<input type="range" min="0.5" max="5" step="0.1" value={launch.height} onChange={set('height')} /></label>
      <label>{t('Wind')} {(launch.wind || 0) === 0 ? 'none' : `${Math.abs(launch.wind).toFixed(1)} m/s ${launch.wind > 0 ? 'against' : 'behind'}`}<input type="range" min="-5" max="5" step="0.5" value={launch.wind || 0} onChange={set('wind')} /></label>
      <label className="flight-check"><input type="checkbox" checked={follow} onChange={event => setFollow(event.target.checked)} />{t('Camera follows the plane')}</label>
      {flight && <p className="flight-balance" aria-label={t('Balance')}>{t('Balance: centre of mass')} {Math.abs(trim.static_margin_percent).toFixed(0)} {t('% of the chord')} {trim.stable ? t('ahead of') : 'behind'} {t('the neutral point')}
        {trim.glide_ratio ? ` · steady glide ${trim.speed_m_s.toFixed(1)} m/s, glide ratio ${trim.glide_ratio.toFixed(1)}` : ` · ${trim.stable ? 'no steady glide at this trailing edge' : 'it tumbles'}`}</p>}
      {flight && <small>
        {(flight.plane.mass_kg * 1000).toFixed(1)} g · {trim.stable ? 'stable' : 'unstable'}{' '}
        <InfoTip about={t('the plane')}>{t('Wing')} {(flight.plane.wing_area_m2 * 1e4).toFixed(0)} {t('cm². Centre of mass')} {Math.abs(trim.static_margin_percent).toFixed(0)} {t('% of the mean chord')} {trim.stable ? t('ahead of') : 'behind'} {t('the neutral point.')} {trim.glide_ratio ? ` Steady glide: ${trim.speed_m_s.toFixed(1)} m/s, 1 m down for every ${trim.glide_ratio.toFixed(1)} m forward.` : ''} {flight.plane.notes.map(note => ` ${note}`)} {' '}{t('Flies the saved model: after changing a parameter, save, then refresh here.')}</InfoTip>
      </small>}
    </div>
  </aside>;
}
