import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Pause, Play, RefreshCw, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { DEFAULT_LAUNCH, flightPath, flightPoint, flightPoses, loopTime, plotScale, sampleAt } from './flightPose.js';
import '../forming/forming.css';
import './flight.css';

// Simulation > Flight: throw the open model as a glider and watch it fly in the 3D view. The server measures the model (mass, balance, wing)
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
  const [launch, setLaunch] = useState(() => ({ ...DEFAULT_LAUNCH, ...(startLaunch || {}) })), [flight, setFlight] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [time, setTime] = useState(0), [follow, setFollow] = useState(false), [build, setBuild] = useState(0);
  const [playing, setPlaying] = useState(() => !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  const plane = useRef(null), asked = useRef(0), began = useRef(0), fresh = useRef(false);
  const samples = flight?.samples, duration = samples ? samples[samples.length - 1][0] : 0, height = flight?.launch.height ?? launch.height;

  useEffect(() => { plane.current = null; }, [path, build]);   // another model, or Refresh: measure it again
  useEffect(() => {
    if (!path) { setFlight(null); setError('Open a model first: Simulation > Flight > Paper plane opens the example.'); return undefined; }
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
  return <aside className="fold-player flight-player" aria-label="Flight">
    <header><b>Flight</b><span>{time.toFixed(2)} s</span>
      <SaveStudyButton workspace="flight" path={path} disabled={!flight || busy} compact />
      <button type="button" title="Measure the saved model again" aria-label="Refresh" onClick={() => setBuild(value => value + 1)}><RefreshCw size={13} /></button>
      <button type="button" aria-label="Close flight" onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {error && <p className="flight-error" role="alert">{error}</p>}
      {!flight && !error && <small>{busy ? 'Measuring the model…' : ''}</small>}
      {flight && <>
        <div className="fold-time">
          <button type="button" className="fold-play" aria-label={playing ? 'Pause' : 'Play'} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label="Time" min="0" max={duration} step="0.01" value={time} onChange={event => { setPlaying(false); setTime(+event.target.value); }} />
        </div>
        <svg className="flight-plot" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Height against distance: ${summary.distance_m.toFixed(1)} metres in ${summary.time_s.toFixed(1)} seconds`}>
          <line className="ground" x1="0" x2={W} y1={scale.z(0)} y2={scale.z(0)} />
          <polyline className="path" points={samples.map(sample => `${scale.x(sample[1]).toFixed(1)},${scale.z(sample[2]).toFixed(1)}`).join(' ')} />
          {now && <g transform={`translate(${scale.x(now[1]).toFixed(1)} ${scale.z(now[2]).toFixed(1)}) rotate(${(-now[3]).toFixed(1)})`}><path className="plane" d="M7 0 L-6 -3.2 L-4 0 L-6 3.2 Z" /></g>}
        </svg>
        <dl className="flight-facts">
          <div><dt>Distance</dt><dd>{summary.distance_m.toFixed(2)} m</dd></div>
          <div><dt>Time aloft</dt><dd>{summary.time_s.toFixed(2)} s{summary.landed ? '' : '+'}</dd></div>
          <div><dt>Speed</dt><dd>{now ? now[4].toFixed(1) : '-'} m/s</dd></div>
          <div><dt>Angle of attack</dt><dd>{now ? now[5].toFixed(0) : '-'}°</dd></div>
        </dl>
        <p className={`flight-verdict ${summary.verdict}`}><b>{VERDICTS[summary.verdict]}.</b> {summary.why}</p>
      </>}
      <label>Throw speed {launch.speed.toFixed(1)} m/s<input type="range" min="1" max="14" step="0.5" value={launch.speed} onChange={set('speed')} /></label>
      <label>Throw angle {launch.angle.toFixed(0)}° {launch.angle < 0 ? 'down' : 'up'}<input type="range" min="-30" max="60" step="1" value={launch.angle} onChange={set('angle')} /></label>
      <label>Trailing edge bent up {launch.elevator.toFixed(1)}°<input type="range" min="0" max="12" step="0.5" value={launch.elevator} onChange={set('elevator')} /></label>
      <label>Thrown from {launch.height.toFixed(1)} m<input type="range" min="0.5" max="5" step="0.1" value={launch.height} onChange={set('height')} /></label>
      <label className="flight-check"><input type="checkbox" checked={follow} onChange={event => setFollow(event.target.checked)} />Camera follows the plane</label>
      {flight && <small>
        {(flight.plane.mass_kg * 1000).toFixed(1)} g · {trim.stable ? 'stable' : 'unstable'}{trim.glide_ratio ? ` · glides 1 in ${trim.glide_ratio.toFixed(1)}` : ''}{' '}
        <InfoTip about="the plane">Wing {(flight.plane.wing_area_m2 * 1e4).toFixed(0)} cm². Centre of mass {Math.abs(trim.static_margin_percent).toFixed(0)} % of the mean chord {trim.stable ? 'ahead of' : 'behind'} the neutral point. {trim.glide_ratio ? ` Steady glide: ${trim.speed_m_s.toFixed(1)} m/s, 1 m down for every ${trim.glide_ratio.toFixed(1)} m forward.` : ''} {flight.plane.notes.map(note => ` ${note}`)} {' '}Flies the saved model: after changing a parameter, save, then refresh here.</InfoTip>
      </small>}
    </div>
  </aside>;
}
