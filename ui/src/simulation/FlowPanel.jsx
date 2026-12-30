import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, Check, Pause, Play, Square, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { useFloatingPanel } from '../floatingPanel.jsx';
import { useDisplayUnits } from '../documentSettings.js';
import { formatLength } from '../format.js';
import { t } from '../i18n/index.js';
import { legendStops } from '../analysisOverlays.js';
import { simulate, usePaneLeft } from '../motion/MotionPlayer.jsx';
import { lasts } from '../motion/impactModel.js';
import { FLOW_UNITS, count, filmEnd, flowBody, flowOverlay, flowVerdict, forces, openingName, pressure, speedText } from './flowModel.js';
import { flowText } from './flowText.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './frameCheck.css';
import '../motion/motion.css';

// Simulation > Flow: OpenFOAM on the server (mtstudio/studio/flow.py), in the background with Stop, through the job of the motion runs.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const cancel = () => fetch('/api/motion/simulate/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).catch(() => {});
const PICTURES = 60, SECONDS = 6;

export default function FlowPanel({ path, where, lens, onClose }) {
  const float = useFloatingPanel('flow'), left = usePaneLeft(lens), inside = where === 'inside';
  const { units } = useDisplayUnits(), length = (metres, decimals = 2) => formatLength(metres, ['in', 'ft'].includes(units) ? 'in' : 'mm', decimals);
  const [inlet, setInlet] = useState(null), [outlets, setOutlets] = useState([]), [tool, setTool] = useState('');
  const [fluid, setFluid] = useState('water'), [own, setOwn] = useState({ density: '', viscosity: '', celsius: '20' });
  const [amount, setAmount] = useState(''), [unit, setUnit] = useState('L/min'), [arrives, setArrives] = useState('even'), [way, setWay] = useState('+x'), [size, setSize] = useState('');
  const [setup, setSetup] = useState(null), [agreed, setAgreed] = useState(false), [answer, setAnswer] = useState(null), [stage, setStage] = useState(''), [error, setError] = useState('');
  const [show, setShow] = useState('both'), [frame, setFrame] = useState(null), [playing, setPlaying] = useState(false);
  const asked = useRef(0), busy = Boolean(stage);
  const body = useMemo(() => flowBody({ path, where, inlet, outlets, fluid, own, amount, unit, arrives, way, size }), [path, where, inlet, outlets, fluid, own, amount, unit, arrives, way, size]);

  const start = (mode, more, done) => {
    const ticket = ++asked.current, live = () => ticket === asked.current;
    setError(''); setAnswer(null); setFrame(null); setPlaying(false); setStage(t('Starting…'));
    simulate({ ...body, mode, ...more }, text => { if (live()) setStage(text); }, live).then(found => { if (live()) done(found); })
      .catch(problem => { if (live()) setError(problem.message === 'Stopped' ? t('Stopped. Press Run to run it again.') : problem.message === 'replaced' ? t('Another motion run took over. Press Run to run it again.') : problem.message); })
      .finally(() => { if (live()) setStage(''); });
  };
  useEffect(() => {      // asked again whenever the set-up changes: the inner volume, the kind of flow and the time, no solve
    setSetup(null); setAgreed(false); setAnswer(null); setError(''); setFrame(null); setPlaying(false);
    if (!body) return undefined;
    const timer = window.setTimeout(() => start('flow-check', {}, setSetup), 600);
    return () => { window.clearTimeout(timer); asked.current += 1; setStage(''); };
  }, [body]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { asked.current += 1; cancel(); fire('mt-analysis-overlay', null); fire('mt-analysis-pick', { active: false }); }, []);

  useEffect(() => {
    if (!tool) return undefined;
    fire('mt-analysis-pick', { active: true });
    const onPick = event => {
      const at = event.detail.point.map(v => Math.round(v * 1e6) / 1e6);
      if (tool === 'inlet') { setInlet(at); setTool(outlets.length ? '' : 'outlet'); } else setOutlets(rows => [...rows, at]);
    };
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); fire('mt-analysis-pick', { active: false }); };
  }, [tool, outlets.length]);

  const end = useMemo(() => filmEnd(answer?.tracks), [answer]), moment = frame == null ? null : end * frame / (PICTURES - 1);
  const overlay = useMemo(() => flowOverlay({ setup, answer, inlet, outlets, show, moment }), [setup, answer, inlet, outlets, show, moment]);
  useEffect(() => { fire('mt-analysis-overlay', overlay); }, [overlay]);
  useEffect(() => {
    if (!playing) return undefined;
    const timer = window.setInterval(() => setFrame(now => ((now ?? -1) + 1) % PICTURES), 1000 * SECONDS / PICTURES);
    return () => window.clearInterval(timer);
  }, [playing]);

  const s = answer?.summary, about = s || setup, kind = about && (about.kind === 'laminar' ? t('Laminar flow') : t('Turbulent flow'));
  const field = (label, value, set, suffix) => <label>{label}<input type="number" min="0" step="any" aria-label={label} value={value} disabled={busy && Boolean(setup)} onChange={event => set(event.target.value)} />{suffix && <small>{suffix}</small>}</label>;
  return <aside ref={float.ref} className={`fold-player flight-player motion-player frame-check flow-panel ${float.className}`} aria-label={inside ? t('Flow inside') : t('Flow outside')} style={{ ...(left != null ? { left } : {}), ...float.style }}>
    <header {...float.grip}><b>{inside ? t('Flow inside') : t('Flow outside')}</b>{moment != null && <span>{Number(moment.toPrecision(2))} s</span>}
      {float.foldButton}<button type="button" aria-label={t('Close')} onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {!path && <p className="flight-error" role="alert">{t('Open a model first.')}</p>}
      {inside && <section aria-label={t('Openings')}>
        <div className="frame-tools">
          <button type="button" aria-pressed={tool === 'inlet'} onClick={() => setTool(tool === 'inlet' ? '' : 'inlet')}>{t('Pick the inlet')}</button>
          <button type="button" aria-pressed={tool === 'outlet'} onClick={() => setTool(tool === 'outlet' ? '' : 'outlet')}>{t('Pick an outlet')}</button></div>
        {tool && <small>{t('Click the flat face round the opening, close to its edge.')}</small>}
        <ul className="frame-picks">
          {inlet && <li>{t('Inlet')}<button type="button" aria-label={t('Remove')} onClick={() => setInlet(null)}><X size={11} /></button></li>}
          {outlets.map((_, k) => <li key={k}>{outlets.length > 1 ? t('Outlet {n}', { n: k + 1 }) : t('Outlet')}<button type="button" aria-label={t('Remove')} onClick={() => setOutlets(rows => rows.filter((_row, j) => j !== k))}><X size={11} /></button></li>)}
        </ul></section>}
      <section aria-label={t('Fluid')}>
        <label>{t('Fluid')}<select value={fluid} onChange={event => setFluid(event.target.value)}><option value="water">{t('Water at 20 °C')}</option><option value="air">{t('Air at 20 °C')}</option><option value="own">{t('Your own')}</option></select></label>
        {fluid === 'own' && <>{field(t('Density'), own.density, value => setOwn(old => ({ ...old, density: value })), 'kg/m³')}{field(t('Viscosity'), own.viscosity, value => setOwn(old => ({ ...old, viscosity: value })), 'mPa·s')}
          {field(t('At a temperature of'), own.celsius, value => setOwn(old => ({ ...old, celsius: value })), '°C')}</>}
        <div className="frame-force">{field(inside ? (unit === 'm/s' ? t('Mean speed') : t('Flow rate')) : t('Speed'), amount, setAmount, inside ? '' : 'm/s')}
          {inside && <label>{t('Unit')}<select value={unit} onChange={event => setUnit(event.target.value)}>{FLOW_UNITS.map(([name]) => <option key={name}>{name}</option>)}</select></label>}</div>
        {inside ? <label>{t('It comes in')}<select value={arrives} onChange={event => setArrives(event.target.value)}><option value="even">{t('evenly, as from a tank')}</option><option value="pipe">{t('as from a long round pipe')}</option></select></label>
          : <label>{t('It flows along')}<select value={way} onChange={event => setWay(event.target.value)}>{['+x', '-x', '+y', '-y', '+z', '-z'].map(name => <option key={name} value={name}>{name.toUpperCase()}</option>)}</select></label>}
        {field(t('Cell size'), size, setSize, t('mm, empty: chosen for you'))}
      </section>
      {error && <p className="flight-error" role="alert">{flowText(error)}</p>}
      {about && <dl className="flight-facts">
        <div><dt>{t('Kind of flow')}</dt><dd>{kind}</dd></div>
        <div><dt>{t('Reynolds number')} <InfoTip about={t('Reynolds number')}>{t('Speed times width over how thick the fluid is. In a channel the flow is calm (laminar) below about 2,300 and turbulent above about 4,000.')}</InfoTip></dt><dd>{count(about.reynolds)}</dd></div>
        {inside && <div><dt>{t('Inner volume')}</dt><dd>{Number((about.volume * 1e6).toPrecision(3))} cm³</dd></div>}
        <div><dt>{inside ? t('Mean speed at the inlet') : t('Speed')}</dt><dd>{speedText(about.speed)}</dd></div>
      </dl>}
      {setup && !busy && !answer && <p className="dialog-hint">{t('Takes {time}: {a} and then {b} cells.', { time: lasts(setup.minutes), a: count(setup.cells[0]), b: count(setup.cells[1]) })}</p>}
      {setup?.long && !busy && !answer && <label className="frame-inline"><input type="checkbox" checked={agreed} onChange={event => setAgreed(event.target.checked)} />{t('Run it anyway')}</label>}
      {busy ? <div className="motion-progress"><small aria-live="polite">{flowText(stage)}…</small><button type="button" onClick={cancel}><Square size={11} />{t('Stop')}</button></div>
        : setup && <button type="button" className="button primary" disabled={setup.long && !agreed} onClick={() => { setTool(''); start('flow', agreed ? { long: true } : {}, setAnswer); }}><Play size={13} /> {t('Run')}</button>}
      {s && <>
        <p className={`frame-verdict ${s.settled ? 'ok' : 'close'}`}>{flowVerdict(s)}</p>
        {!s.settled && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {t('Not settled: the answer changed {n} % between the two meshes. Give a smaller cell size.', { n: Math.abs(100 * s.change).toFixed(0) })}</p>}
        <dl className="flight-facts">
          {inside && <div><dt>{t('Difference in pressure')} <InfoTip about={t('Difference in pressure')}>{t('What two gauges on the wall would show. The pressure loss also counts the push of the moving fluid, so the two differ where the openings differ in size.')}</InfoTip></dt><dd>{pressure(s.loss)}</dd></div>}
          <div><dt>{t('Highest speed')}</dt><dd>{speedText(s.top_speed)}</dd></div>
          <div><dt>{inside ? t('Force on the walls') : t('Force on the part')}</dt><dd>{forces(s.force)} <small>{t('X, Y, Z')}</small></dd></div>
          <div><dt>{t('Change between meshes')}</dt><dd>{(100 * s.change).toFixed(1)} %</dd></div>
        </dl>
        {inside && s.split.length > 1 && <table className="motion-loads"><thead><tr><th>{t('Outlet')}</th><th>{t('Share of the flow')}</th></tr></thead>
          <tbody>{s.split.map((share, k) => <tr key={k}><td>{openingName(`outlet${k + 1}`, s.openings)}</td><td>{(100 * share).toFixed(1)} %</td></tr>)}</tbody></table>}
        <label>{t('Show')}<select value={show} onChange={event => { setShow(event.target.value); setFrame(null); setPlaying(false); }}><option value="both">{t('Speed map and streamlines')}</option><option value="map">{t('Speed map')}</option><option value="lines">{t('Streamlines')}</option></select></label>
        {answer.tracks.length > 0 && <div className="fold-time">
          <button type="button" className="fold-play" aria-label={playing ? t('Pause') : t('Play')} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label={t('Time')} min="0" max={PICTURES - 1} step="1" value={frame ?? PICTURES - 1} onChange={event => { setPlaying(false); setFrame(+event.target.value); }} /></div>}
        <div className="frame-legend" aria-label={t('Speed')}><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops({ type: 'range', min: 0, max: s.top_speed }).map(stop => stop.color).join(', ')})` }} /><span>0</span><span /><span>{speedText(s.top_speed)}</span></div>
        <details className="frame-hand"><summary>{t('Checks of this run')}</summary><table><tbody>{answer.checks.map(row => <tr key={row.check}><td>{t(row.check)}</td><td>{row.value}</td><td>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}</td></tr>)}</tbody></table></details>
      </>}
      <ul className="impact-assumed">{inside && <li>{t('Turbulent flow is only solved in a straight channel of one width with one outlet. Bends, branches and changes of width take laminar flow only.')}</li>}{!inside && <li>{t('Slow, calm flow only. Drag of turbulent flow is not given: in our own test on a car body it was about 35 % wrong.')}</li>}
        <li>{t('Smooth walls, one temperature, nothing moves. Rough walls, heat and compression (above Mach 0.3) are not included.')}</li><li>{t('Air bubbles, cavitation and leaks are not checked.')}</li></ul>
    </div>
  </aside>;
}
