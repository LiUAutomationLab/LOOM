import React, { useEffect, useRef, useState } from 'react';
import { Pause, Play, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { DURATION, foldPoses, loopTime } from './foldPose.js';
import './forming.css';

// A small player over the 3D view for the DielessFolding model: the wheel drops, the cones turn and the sheet folds as time runs from 0 to 3 s.
// It only moves the picture; the model is not rebuilt, and closing the player puts everything back.
const send = poses => window.dispatchEvent(new CustomEvent('mt-body-pose', { detail: { poses } }));

export default function FoldPlayer({ onClose }) {
  const [time, setTime] = useState(0), [left, setLeft] = useState(-35), [right, setRight] = useState(35);
  const [playing, setPlaying] = useState(() => !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  const began = useRef(0);
  useEffect(() => {
    if (!playing) return undefined;
    let frame;
    began.current = performance.now() - (time / 0.75) * 1000;   // carry on from wherever the slider was left
    const tick = now => { setTime(loopTime(now - began.current)); frame = requestAnimationFrame(tick); };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);
  useEffect(() => { send(foldPoses(time, left, right)); }, [time, left, right]);
  useEffect(() => () => send(null), []);   // closing the player returns the model to how it was built

  return <aside className="fold-player" aria-label="Fold playback">
    <header><b>Fold playback</b><span>{time.toFixed(2)} s</span>
      <button type="button" aria-label="Close playback" onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      <div className="fold-time">
        <button type="button" className="fold-play" aria-label={playing ? 'Pause' : 'Play'} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
        <input type="range" aria-label="Time" min="0" max={DURATION} step="0.01" value={time} onChange={event => { setPlaying(false); setTime(+event.target.value); }} />
      </div>
      <label>Left cone {left.toFixed(0)} deg/s<input type="range" min="-45" max="-25" step="1" value={left} onChange={event => setLeft(+event.target.value)} /></label>
      <label>Right cone {right.toFixed(0)} deg/s<input type="range" min="25" max="45" step="1" value={right} onChange={event => setRight(+event.target.value)} /></label>
      <small>Works on the DielessFolding model. <InfoTip about="the folding">Open the model first. This moves its wheel, cones and sheet flaps. The rest of the study is in Train and Predict shape.</InfoTip></small>
    </div>
  </aside>;
}
