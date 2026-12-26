import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Crosshair, Download, Pause, Play, Square, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import JointTimeline from '../JointTimeline.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import FilmButton from '../FilmButton.jsx';
import { useFloatingPanel } from '../floatingPanel.jsx';
import { useViewBodies } from '../viewBodies.js';
import { t } from '../i18n/index.js';
import { simulate, usePaneLeft } from './MotionPlayer.jsx';
import { loopTime } from './motionPose.js';
import { graphsOf, kinematicsRequest, momentAt, overlayOf, plotPaths, posesOf, rangeOf, short, volumeText } from './kinematicsModel.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './motion.css';

// Simulation > Kinematics: how the open model moves over time, with no mass and no force. Graphs shows the position, speed and acceleration of the driven
// joint, a picked point or a part's turn; Traced path draws where a picked point goes; Swept space shows the room a part needs and what it hits. The saved
// file is rebuilt on the server at each frame (mtstudio/motion/kinematics.py), so mates, stops and closed loops count. The model file does not change.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const TOOLS = [['graphs', 'Graphs'], ['path', 'Traced path'], ['swept', 'Swept space']];
const W = 276, H = 64, COLOURS = ['var(--sc-accent)', '#e8590c', '#2f9e44'];
const EMPTY = { motion: 'smooth', parameter: '', from: '', to: '', duration: '2', frames: '49', steps: '13', tracks: [], follow: 'joint', cell: '' };

export function Graph({ graph, at, times }) {
  const { paths, zero } = plotPaths(graph, W, H, 6, times), end = times[times.length - 1] || 1;
  return <figure className="kin-graph">
    <figcaption>{t(graph.title)} <small>{graph.unit}</small><output>{graph.lines.map(line => `${line.name ? `${line.name} ` : ''}${short(line.values[at])}`).join('  ')}</output></figcaption>
    <svg className="flight-plot" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('{title} against time, largest {peak} {unit}', { title: t(graph.title), peak: short(graph.peak), unit: graph.unit })}>
      <line className="ground" x1="0" x2={W} y1={zero} y2={zero} />
      {paths.map((d, i) => <path key={i} d={d} fill="none" stroke={COLOURS[i]} strokeWidth="1.6" strokeLinejoin="round" />)}
      <line className="kin-cursor" x1={6 + (times[at] / end) * (W - 12)} x2={6 + (times[at] / end) * (W - 12)} y1="3" y2={H - 3} />
      <text className="tick" x="3" y="9">{short(graph.high)}</text><text className="tick" x="3" y={H - 2}>{short(graph.low)}</text>
      <text className="tick" x={W - 3} y={H - 2} textAnchor="end">{short(end)} s</text>
    </svg>
    {graph.lines.length > 1 && <p className="kin-key">{graph.lines.map((line, i) => <span key={line.name}><i style={{ background: COLOURS[i] }} />{line.name}</span>)}</p>}
  </figure>;
}

export default function KinematicsPanel({ path, start, lens, onClose }) {
  const float = useFloatingPanel('kinematics'), left = usePaneLeft(lens), bodies = useViewBodies();
  const [tool, setTool] = useState(start?.tool || 'graphs'), [set, setSet] = useState({ ...EMPTY, ...start?.set }), [pick, setPick] = useState(start?.pick || null), [picking, setPicking] = useState(false);
  const [joints, setJoints] = useState(null), [run, setRun] = useState(null), [stage, setStage] = useState(''), [error, setError] = useState('');
  const [time, setTime] = useState(0), [playing, setPlaying] = useState(false);
  const asked = useRef(0), busy = Boolean(stage), kept = useRef(start?.set ? path : '');
  const change = more => setSet(old => ({ ...old, ...more }));
  const stop = () => fetch('/api/motion/simulate/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).catch(() => {});
  const show = wanted => { setTool(wanted); setError(''); setPicking(false); };

  useEffect(() => { if (start?.tool) show(start.tool); }, [start]);
  useEffect(() => {      // another model: its own joints and nothing picked; a study opened again keeps its settings
    const ticket = ++asked.current, live = () => ticket === asked.current;
    setRun(null); setJoints(null); setError(''); setPicking(false);
    if (kept.current !== path) { setPick(null); setSet(EMPTY); }
    kept.current = '';
    if (!path) { setError(t('Open a model with a joint first.')); return undefined; }
    setStage(t('Reading the joints'));
    simulate({ source_path: path, mode: 'driven' }, () => {}, live).then(answer => {
      if (!live()) return;
      setJoints(answer.joints);
      setSet(old => (old.parameter || !answer.joints.length ? old : { ...old, parameter: answer.joints[0].name, ...rangeOf(answer.joints[0]) }));
    }).catch(problem => { if (live()) setError(problem.message === 'replaced' ? t('Another motion run took over. Close this panel and open it again.') : problem.message); }).finally(() => { if (live()) setStage(''); });
    return () => { asked.current += 1; };
  }, [path]);

  const go = () => {
    const request = kinematicsRequest(tool, set, pick);
    if (request.error) { setError(t(request.error)); return; }
    const ticket = ++asked.current, live = () => ticket === asked.current;
    setError(''); setRun(null); setPlaying(false); setTime(0); setPicking(false); setStage(t('Starting…'));
    simulate({ source_path: path, ...request }, text => { if (live()) setStage(text); }, live)
      .then(answer => { if (live()) setRun({ ...answer, tool }); })
      .catch(problem => { if (live()) setError(problem.message === 'Stopped' ? t('Stopped. Press Run to run it again.') : problem.message === 'replaced' ? t('Another motion run took over. Press Run to run it again.') : problem.message); })
      .finally(() => { if (live()) setStage(''); });
  };

  // A pick is on the model as it is drawn, so the picture goes back there first. A click on a part gives the part and the point.
  useEffect(() => {
    if (!picking) return undefined;
    setPlaying(false); setRun(null);
    const on = event => { setPick({ body: event.detail.body, point: event.detail.point }); setPicking(false); setError(''); };
    fire('mt-analysis-pick', { active: true }); window.addEventListener('mt-measure-pick', on);
    return () => { window.removeEventListener('mt-measure-pick', on); fire('mt-analysis-pick', { active: false }); };
  }, [picking]);

  const shown = run && (run.tool === tool) ? run : null, duration = shown?.play.time.at(-1) || 0;
  const moment = useMemo(() => momentAt(shown?.play, time), [shown, time]);
  useEffect(() => {
    if (!playing || !duration) return undefined;
    const began = performance.now() - time * 1000;
    let frame;
    const tick = now => { setTime(loopTime(now - began, duration)); frame = requestAnimationFrame(tick); };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, duration]);
  useEffect(() => { fire('mt-body-pose', { poses: posesOf(moment?.frame) }); }, [moment?.frame]);
  const overlay = useMemo(() => {
    if (shown) return overlayOf(shown);
    return pick?.point && tool !== 'swept' && (tool === 'path' || set.follow === 'point') ? { xray: true, markers: [{ at: pick.point, color: '#e8590c' }] } : null;
  }, [shown, pick, tool, set.follow]);
  useEffect(() => { fire('mt-analysis-overlay', overlay); }, [overlay]);
  const working = useRef(false); working.current = busy;
  useEffect(() => () => { fire('mt-body-pose', { poses: null }); fire('mt-analysis-overlay', null); if (working.current) stop(); }, []);

  const saveCsv = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([`﻿${run.csv}`], { type: 'text/csv;charset=utf-8' }));
    link.download = `${path.split('/').pop().replace(/\.mt$/, '')} ${run.followed[0]?.label || 'motion'}.csv`; link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  const joint = joints?.find(row => row.name === set.parameter), nameOf = id => { const body = bodies.find(row => String(row.id) === String(id)); return body?.label || String(id).split('.').pop(); };
  const needs = tool === 'swept' ? 'part' : tool === 'path' ? 'point' : set.follow === 'joint' ? '' : set.follow, one = shown?.followed?.[0];
  return <aside ref={float.ref} className={`fold-player flight-player motion-player kin-player ${float.className}`} aria-label={t('Kinematics')} style={{ ...(left != null ? { left } : {}), ...float.style }}>
    <header {...float.grip}><b>{t('Kinematics')}</b><span>{time.toFixed(2)} s</span>
      <SaveStudyButton workspace="motion" path={path} disabled={!shown || busy} compact />
      <FilmButton compact className="" name={`${(path || 'model').split('/').pop().replace(/\.mt$/, '')} ${tool}`} seconds={duration} disabled={!shown || busy} before={() => setPlaying(false)} fail={setError} show={setTime} />
      {float.foldButton}<button type="button" aria-label={t('Close kinematics')} onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      <div className="motion-modes" role="radiogroup" aria-label={t('Tool')}>{TOOLS.map(([value, label]) =>
        <button key={value} type="button" role="radio" aria-checked={tool === value} className={tool === value ? 'active' : ''} disabled={busy} onClick={() => show(value)}>{t(label)}</button>)}</div>
      {joints && !joints.length && <p className="motion-warning" role="note">{t('This model has no joint to drive. A joint, a mate or a coupling must read its angle or offset from a parameter.')}</p>}
      {joints?.length > 0 && <fieldset className="kin-set" disabled={busy}>
        <label>{t('Motion')}<select value={set.motion} onChange={event => change({ motion: event.target.value })}>
          <option value="smooth">{t('Smooth, out and back')}</option><option value="timeline">{t('Timeline with keys')}</option></select></label>
        {set.motion === 'smooth' ? <>
          <label>{t('Joint')}<select value={set.parameter} onChange={event => { const row = joints.find(item => item.name === event.target.value); change({ parameter: row.name, ...rangeOf(row) }); }}>
            {joints.map(row => <option key={row.name}>{row.name}</option>)}</select></label>
          <div className="kin-ends"><label>{t('From')}<input type="number" step="any" value={set.from} onChange={event => change({ from: event.target.value })} /></label>
            <label>{t('To')}<input type="number" step="any" value={set.to} onChange={event => change({ to: event.target.value })} /></label><small>{joint?.unit}</small></div>
        </> : <><label>{t('Steps')}<input type="number" min="2" max="121" value={set.steps} onChange={event => change({ steps: event.target.value })} /></label>
          <JointTimeline joints={joints} rows={set.tracks} setRows={tracks => change({ tracks })} steps={Number(set.steps) || 13} /></>}
        <div className="kin-ends"><label>{t('Time')}<input type="number" min="0.01" step="0.5" value={set.duration} onChange={event => change({ duration: event.target.value })} /></label><small>s</small>
          <label>{t('Frames')}<input type="number" min="7" max="121" value={set.frames} onChange={event => change({ frames: event.target.value })} /></label>
          <InfoTip about={t('the frames')}>{t('The model is rebuilt once for each frame, so a large model takes minutes. More frames give a truer speed and acceleration; the run says when there are too few.')}</InfoTip></div>
        {tool === 'graphs' && <label>{t('Follow')}<select value={set.follow} onChange={event => change({ follow: event.target.value })}>
          <option value="joint">{t('The driven joint')}</option><option value="point">{t('A point on a part')}</option><option value="part">{t('How a part turns')}</option></select></label>}
        {needs && <div className="kin-pick"><button type="button" className="button" aria-pressed={picking} onClick={() => setPicking(!picking)}><Crosshair size={13} />{picking ? t('Click it in the 3D view') : needs === 'point' ? t('Pick a point') : t('Pick a part')}</button>
          {pick && <small>{nameOf(pick.body)}{needs === 'point' && pick.point ? ` (${pick.point.map(v => short(v * 1000)).join(', ')} mm)` : ''}</small>}</div>}
        {tool === 'swept' && <div className="kin-ends"><label>{t('Cell size')}<input type="number" min="0" step="any" placeholder={t('auto')} value={set.cell} onChange={event => change({ cell: event.target.value })} /></label><small>mm</small></div>}
        <button type="button" className="button primary" onClick={go}><Play size={13} />{t('Run')}</button>
      </fieldset>}
      {busy && <div className="motion-progress"><small aria-live="polite">{stage}</small><button type="button" onClick={stop}><Square size={11} />{t('Stop')}</button></div>}
      {error && <p className="flight-error" role="alert">{error}</p>}
      {shown && <>
        <div className="fold-time"><button type="button" className="fold-play" aria-label={playing ? t('Pause') : t('Play')} onClick={() => setPlaying(!playing)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label={t('Time')} min="0" max={duration} step={duration / 120 || 0.01} value={time} onChange={event => { setPlaying(false); setTime(+event.target.value); }} /></div>
        <p className="dialog-hint">{moment?.frame?.text}{moment?.frame?.ok === false ? ` (${t('does not build')})` : ''}</p>
        {one && tool === 'graphs' && graphsOf(one).map(graph => <Graph key={graph.key} graph={graph} at={moment.index} times={one.time} />)}
        {one?.travel != null && <dl className="flight-facts"><div><dt>{t('Way travelled')}</dt><dd>{short(one.travel * 1000)} mm</dd></div>
          <div><dt>{t('Largest speed')}</dt><dd>{short(graphsOf(one)[1].peak)} mm/s</dd></div></dl>}
        {one && <button type="button" className="button" title={t('Save the graphs as a CSV file: time in s, lengths in m, angles in degrees')} onClick={saveCsv}><Download size={13} />{t('Save CSV')}</button>}
        {shown.mode === 'swept' && <><dl className="flight-facts"><div><dt>{t('Swept volume')}</dt><dd>{volumeText(shown.volume_m3)}</dd></div>
          <div><dt>{t('The part itself')}</dt><dd>{volumeText(shown.part_volume_m3)}</dd></div>
          <div><dt>{t('Cell size')}</dt><dd>{short(shown.cell_m * 1000)} mm</dd></div></dl>
          {shown.hits.length ? <table className="motion-loads"><thead><tr><th>{t('Runs into')}</th><th>{t('First at')}</th></tr></thead>
            <tbody>{shown.hits.map(row => <tr key={row.mesh}><td>{row.part}</td><td>{row.first || t('between two frames')}</td></tr>)}</tbody></table>
            : <p className="dialog-hint">{t('It runs into no other part.')}</p>}</>}
        {shown.notes.map(note => <p key={note} className="motion-warning" role="note">{note}</p>)}
        <small>{t('No mass and no force: only where the parts go.')}</small>
      </>}
    </div>
  </aside>;
}
