import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, ArrowDownToLine, Check, Pause, Play, Square, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { useFloatingPanel } from '../floatingPanel.jsx';
import { useDisplayUnits } from '../documentSettings.js';
import { formatLength } from '../format.js';
import { t } from '../i18n/index.js';
import { stressText } from '../simulation/frameCheckModel.js';
import { simulate, usePaneLeft } from './MotionPlayer.jsx';
import { colourTop, forcePlot, impactOverlay, impactVerdict, lasts, micro, newtons, unpack, verdictClass } from './impactModel.js';
import { legendStops } from '../analysisOverlays.js';
import '../forming/forming.css';
import '../flight/flight.css';
import '../simulation/frameCheck.css';
import './motion.css';

// Simulation > Dynamics > Impact: the landing of the last Drop run, solved by OpenCourant on the server (mtstudio/studio/impact.py). The model is hidden while the result shows, and comes back when
// the panel closes.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const W = 276, H = 90, SECONDS = 6;      // the playback takes this long, however short the landing
const cancel = () => fetch('/api/motion/simulate/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).catch(() => {});

export default function ImpactPanel({ path, lens, onClose }) {
  const float = useFloatingPanel('impact'), left = usePaneLeft(lens);
  const [setup, setSetup] = useState(null), [size, setSize] = useState(''), [agreed, setAgreed] = useState(false), [answer, setAnswer] = useState(null);
  const [stage, setStage] = useState(''), [error, setError] = useState(''), [frame, setFrame] = useState(null), [playing, setPlaying] = useState(false);
  const { units } = useDisplayUnits(), length = (metres, decimals = 2) => formatLength(metres, ['in', 'ft'].includes(units) ? 'in' : 'mm', decimals);
  const asked = useRef(0), busy = Boolean(stage);
  const finer = Number(size) > 0 ? { size: Number(size) / 1000 } : {};
  const start = (mode, more, done) => {
    const ticket = ++asked.current, live = () => ticket === asked.current;
    setError(''); setAnswer(null); setFrame(null); setPlaying(false); setStage(t('Starting…'));
    simulate({ source_path: path, mode, ...finer, ...more }, text => { if (live()) setStage(text); }, live).then(found => { if (live()) done(found); })
      .catch(problem => { if (live()) setError(problem.message === 'Stopped' ? t('Stopped. Press Run to run it again.') : problem.message === 'replaced' ? t('Another motion run took over. Press Run to run it again.') : problem.message); })
      .finally(() => { if (live()) setStage(''); });
  };
  useEffect(() => {
    setSetup(null); setAgreed(false);
    if (!path) { setError(t('Open a model first.')); return undefined; }
    const timer = window.setTimeout(() => start('impact-check', {}, setSetup), size ? 700 : 0);
    return () => { window.clearTimeout(timer); asked.current += 1; };
  }, [path, size]);
  useEffect(() => () => { cancel(); fire('mt-body-pose', { poses: null }); fire('mt-analysis-overlay', null); }, []);

  const summary = answer?.summary, film = useMemo(() => (answer?.playback ? unpack(answer.playback) : null), [answer]), pictures = film?.times_us.length || 0;
  const overlay = useMemo(() => impactOverlay(answer, film, frame), [answer, film, frame]);
  useEffect(() => { fire('mt-body-pose', { poses: null, only: film ? [''] : null }); }, [film]);
  useEffect(() => { fire('mt-analysis-overlay', overlay); }, [overlay]);
  useEffect(() => {
    if (!playing || !pictures) return undefined;
    const timer = window.setInterval(() => setFrame(now => ((now ?? -1) + 1) % pictures), 1000 * SECONDS / pictures);
    return () => window.clearInterval(timer);
  }, [playing, pictures]);
  const plot = useMemo(() => forcePlot(answer?.force, W, H), [answer]), now = frame == null || !film ? null : film.times_us[frame];
  const shown = summary && !summary.yields, bend = film ? Math.round(film.scale) : 1;

  return <aside ref={float.ref} className={`fold-player flight-player motion-player impact-panel ${float.className}`} aria-label={t('Impact')} style={{ ...(left != null ? { left } : {}), ...float.style }}>
    <header {...float.grip}><b>{t('Impact')}</b>{now != null && <span>{micro(now)}</span>}
      {float.foldButton}<button type="button" aria-label={t('Close')} onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {error && <p className="flight-error" role="alert">{t(error)}</p>}
      {setup && <>
        <dl className="flight-facts">
          <div><dt>{t('Drop height')}</dt><dd>{length(setup.height_m, 0)}</dd></div>
          <div><dt>{t('Start angle')}</dt><dd>{setup.tilt_x.toFixed(0)}° / {setup.tilt_y.toFixed(0)}°</dd></div>
          <div><dt>{t('Speed at contact')}</dt><dd>{setup.speed_ms.toFixed(2)} m/s</dd></div>
          <div><dt>{t('Mass')}</dt><dd>{setup.mass_kg.toPrecision(3)} kg</dd></div>
        </dl>
        <small>{t('{name}, from the last drop.', { name: setup.label })}</small>
      </>}
      <button type="button" className="motion-step" disabled={busy} onClick={() => fire('mt-motion', { command: 'drop' })}><ArrowDownToLine size={12} /> {t('Change the drop')}</button>
      {(setup || size) && <label>{t('Element size')}<input aria-label={t('Element size in mm')} type="number" min="0" step="any" placeholder={t('auto')} value={size} disabled={busy} onChange={event => setSize(event.target.value)} /><small>mm</small></label>}
      {setup && !busy && <p className="dialog-hint">{t('Takes {time}: {a} and then {b} elements.', { time: lasts(setup.minutes), a: setup.elements[0].toLocaleString(), b: setup.elements[1].toLocaleString() })}</p>}
      {setup?.long && !busy && <label className="joint-stress-long"><input type="checkbox" checked={agreed} onChange={event => setAgreed(event.target.checked)} />{t('Run it anyway')}</label>}
      {busy ? <div className="motion-progress"><small aria-live="polite">{stage}…</small><button type="button" onClick={cancel}><Square size={11} />{t('Stop')}</button></div>
        : setup && <button type="button" className="button primary" disabled={setup.long && !agreed} onClick={() => start('impact', agreed ? { long: true } : {}, setAnswer)}><Play size={13} /> {t('Run')}</button>}
      {summary && <p className={`frame-verdict ${verdictClass(summary)}`}>{impactVerdict(summary)}</p>}
      {summary?.yields && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {t('This calculation is elastic, so nothing it says after that moment holds and no stress is shown. The part would bend or crack there. Try a lower height, a stronger material or more of it.')}</p>}
      {shown && <>
        {!summary.settled && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {summary.near_corner ? t('The stress has not settled: it changed {n} % between the two meshes. It is at a sharp inside corner, which has no true peak. Round the corner in the model.', { n: Math.abs(100 * (summary.change ?? 1)).toFixed(0) })
          : t('The stress has not settled: it changed {n} % between the two meshes. Give a smaller element size.', { n: Math.abs(100 * (summary.change ?? 1)).toFixed(0) })}</p>}
        <dl className="flight-facts">
          <div><dt>{t('Most stress')}</dt><dd>{stressText(summary.max_mpa)} MPa</dd></div>
          <div><dt>{t('At')}</dt><dd>{micro(summary.time_us)}</dd></div>
          <div><dt>{t('Peak floor force')}</dt><dd>{newtons(summary.force_n)}</dd></div>
          <div><dt>{t('Contact time')}</dt><dd>{summary.left ? micro(summary.contact_us) : `> ${micro(summary.contact_us)}`}</dd></div>
          <div><dt>{t('Highest acceleration')}</dt><dd>{Number(summary.acceleration_g.toPrecision(3)).toLocaleString()} g <InfoTip about={t('Highest acceleration')}>{t('Of the whole part: the peak floor force over its mass. A place inside the part can feel more.')}</InfoTip></dd></div>
          <div><dt>{t('Change between meshes')}</dt><dd>{summary.change == null ? '-' : `${(100 * summary.change).toFixed(1)} %`}</dd></div>
        </dl>
        {plot && <svg className="flight-plot motion-plot" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Force of the floor over time; the most is {value}', { value: newtons(summary.force_n) })}>
          <line className="ground" x1="0" x2={W} y1={H - 8} y2={H - 8} /><polyline className="path" points={plot.points} />
          {now != null && <line className="cursor" x1={plot.x(now)} x2={plot.x(now)} y1="4" y2={H - 4} />}
          <text className="tick" x="3" y="10">{newtons(plot.top)}</text><text className="tick" x={W - 3} y={H - 11} textAnchor="end">{micro(plot.end)}</text></svg>}
        <div className="fold-time">
          <button type="button" className="fold-play" aria-label={playing ? t('Pause') : t('Play')} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label={t('Time')} min="0" max={pictures - 1} step="1" value={frame ?? 0} onChange={event => { setPlaying(false); setFrame(+event.target.value); }} />
        </div>
        <button type="button" className="motion-step" disabled={frame == null} onClick={() => { setPlaying(false); setFrame(null); }}>{t('Show the most stress each place reached')}</button>
        <div className="frame-legend" aria-label="Von Mises stress, MPa"><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops({ type: 'range', min: 0, max: colourTop(summary) }).map(stop => stop.color).join(', ')})` }} /><span>0</span><span>{stressText(colourTop(summary))} MPa</span></div>
        {frame != null && bend > 1 && <small>{t('Bending is drawn {n} times larger than it is.', { n: bend })}</small>}
        <p className="motion-warning" role="note">{t('Where it hits the floor: {stress} MPa, not reliable. Within {reach} of a place that touched, the peak depends on the mesh.', { stress: stressText(summary.contact_mpa), reach: length(summary.near_mm / 1000, 1) })}{summary.dents ? ` ${t('It is above the yield strength, so expect a small dent there.')}` : ''}</p>
        {summary.parts.length > 1 && <table className="motion-loads"><thead><tr><th>{t('Part')}</th><th>{t('Most stress')}</th><th>{t('Safety factor')}</th></tr></thead>
          <tbody>{summary.parts.map(row => <tr key={row.part}><td>{row.label}</td><td>{row.max_mpa == null ? '-' : `${stressText(row.max_mpa)} MPa`}</td><td>{row.safety_factor == null ? '-' : row.safety_factor.toFixed(2)}</td></tr>)}</tbody></table>}
        <details className="frame-hand"><summary>{t('Checks of this run')}</summary><table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{t(row.check)}</td><td>{row.hand}</td><td>{row.solver}</td><td>{row.ok && <Check size={12} />}</td></tr>)}</tbody></table></details>
        {summary.notes.length > 0 && <details><summary>{t(summary.notes.length === 1 ? '1 note' : '{n} notes', { n: summary.notes.length })}</summary><ul>{summary.notes.map(note => <li key={note}>{t(note)}</li>)}</ul></details>}
      </>}
      {setup && <ul className="impact-assumed">{setup.assumed.map(row => <li key={row}>{t(row)}</li>)}</ul>}
    </div>
  </aside>;
}
