import React, { useCallback, useEffect, useRef, useState } from 'react';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import './forming.css';

// The dieless folding case study (after Kheirandish, Jonsson and Tarkian, Production Engineering 20:37, 2026): sample cone speeds, run the
// stand-in simulator, train a random forest, and see how well it predicts the sheet. The study runs in its own low-priority process.
const TABS = [['study', 'Train'], ['accuracy', 'Accuracy'], ['compare', 'Compare'], ['predict', 'Predict shape']];
const DIRS = ['X', 'Y', 'Z'];
const pct = value => `${(value * 100).toFixed(2)} %`;

async function call(url, body) {
  const response = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function Section({ title, times, time, tone }) {
  // The sheet seen from the side along y = 0: the real deformed outline (solid) and the surrogate's (dashed).
  // between two snapshots the outline is blended, so a looping playback moves smoothly (the study itself only knows the five snapshots)
  const next = Math.max(1, times.findIndex(entry => entry.time >= time)), before = times[next - 1], after = times[next] || before;
  const mix = after.time > before.time ? Math.min(1, Math.max(0, (time - before.time) / (after.time - before.time))) : 0;
  const blend = key => before[key].map((row, i) => row.map((v, d) => v + (after[key][i][d] - v) * mix));
  const at = { x: before.x, actual: blend('actual'), predicted: blend('predicted') };
  const W = 440, H = 210, sx = x => 15 + (x + 105) * (410 / 210), sz = z => H - 22 - (z + 15) * 1.72;
  const outline = key => at.x.map((x, i) => `${sx(x + at[key][i][0]).toFixed(1)},${sz(at[key][i][2]).toFixed(1)}`).join(' ');
  return <figure className="forming-plot" style={{ '--tone': tone }}>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}: sheet profile at ${time} seconds`}>
      <line className="axis" x1="15" x2={W - 15} y1={sz(0)} y2={sz(0)} />
      <polyline className="truth" points={outline('actual')} />
      <polyline className="guess" points={outline('predicted')} />
    </svg>
    <figcaption><b>{title}</b> <span className="swatch truth" /> simulated <span className="swatch guess" /> surrogate</figcaption>
  </figure>;
}

function Scatter({ points, label }) {
  const values = points.flat(), lo = Math.min(...values), hi = Math.max(...values), pad = (hi - lo) * 0.06 || 1;
  const map = v => 8 + ((v - lo + pad) / (hi - lo + 2 * pad)) * 144;
  return <figure className="forming-plot small">
    <svg viewBox="0 0 160 160" role="img" aria-label={`Predicted against simulated displacement in ${label}`}>
      <line className="axis" x1="8" y1="152" x2="152" y2="8" />
      {points.map(([a, p], i) => <circle key={i} cx={map(a)} cy={160 - map(p)} r="1.6" />)}
    </svg>
    <figcaption><b>{label}</b> mm: simulated → predicted</figcaption>
  </figure>;
}

export default function FormingDialog({ startTab = 'study', study = null, onClose }) {
  const [tab, setTab] = useState(startTab), [state, setState] = useState({ state: 'idle' }), [error, setError] = useState('');
  const [cases, setCases] = useState(75), [trees, setTrees] = useState(60), [grid, setGrid] = useState(15);
  const [left, setLeft] = useState(-35), [right, setRight] = useState(35), [time, setTime] = useState(3), [guess, setGuess] = useState(null), [shown, setShown] = useState('median');
  const [loop, setLoop] = useState(() => !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  const timer = useRef(null);
  const [saved, setSaved] = useState(study);   // a study opened from Studies: its own result is shown until a new training runs
  const result = saved?.result || state.result;

  const misses = useRef(0);
  const refresh = useCallback(async () => {
    try { const next = await call('/api/forming/status'); misses.current = 0; setError(''); setState(next); return next; } catch (problem) {
      // the server may be restarting: keep asking for a few seconds, then say so and let the study be run again
      misses.current += 1;
      if (misses.current >= 6) { setState({ state: 'error', message: 'Lost contact with the server (it may have been restarted). Run the study again.' }); setError(''); }
      else setState(previous => ({ ...previous }));
      return null;
    }
  }, []);
  useEffect(() => { refresh(); return () => window.clearTimeout(timer.current); }, [refresh]);
  useEffect(() => {
    if (state.state !== 'running') return undefined;
    timer.current = window.setTimeout(refresh, 350);
    return () => window.clearTimeout(timer.current);
  }, [state, refresh]);
  useEffect(() => {   // predictions follow the sliders once there is a trained model
    if (tab !== 'predict' || state.state !== 'done') return undefined;
    let live = true;   // an older prediction that arrives late must not replace the one for the sliders now
    const wait = window.setTimeout(() => call('/api/forming/predict', { left, right }).then(value => { if (live) setGuess(value); }).catch(problem => { if (live) setError(problem.message); }), 120);
    return () => { live = false; window.clearTimeout(wait); };
  }, [tab, state.state, left, right]);

  useEffect(() => {   // looping playback: 0 to 3 s over four seconds, a short hold at the end, then again; it keeps going while the sliders move
    if (tab !== 'predict' || !loop || state.state !== 'done') return undefined;
    let frame;
    const began = performance.now();
    const tick = now => {
      setTime(Math.min(3, (((now - began) / 1000) % 5) * 0.75));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [tab, loop, state.state]);

  const start = async () => {
    setError('');
    setSaved(null);
    try { setState(await call('/api/forming/start', { cases, trees, grid })); } catch (problem) { setError(problem.message); }
  };
  const running = state.state === 'running';
  const needsResult = tab !== 'study' && !result;

  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal forming-dialog" role="dialog" aria-modal="true" aria-labelledby="forming-title" onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="forming-title">Dieless folding <small>time-dependent surrogate</small></h2>
        <button type="button" className="icon-button" aria-label="Close" onClick={onClose}><X size={16} /></button></div>
      <div className="dialog-tabs" role="tablist">{TABS.map(([id, label]) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div>
      <div className="modal-body forming-body">
        {error && <p role="alert" className="three-group-error">{error}</p>}
        {saved && <p className="dialog-hint">Saved study <b>{saved.title}</b>.{tab === 'predict' ? ' Predict shape uses the newest model.' : ''} <InfoTip about="the saved study">Predict shape uses the model trained last on this computer, not the saved study. Run study trains a new model.</InfoTip></p>}
        {needsResult && <p className="dialog-hint">Nothing trained yet. Open the Train tab and press Run study; it takes a few seconds.</p>}

        {tab === 'study' && <>
          <p className="dialog-hint">Simulates cases and trains a model on them. <InfoTip about="the study">Spreads cases over the cone speeds (Latin hypercube, left −40 to −30 and right +30 to +40 deg/s as in the paper), simulates the sheet at five times (0, 0.1, 1, 2, 3 s), trains a random forest on 80 % of the cases and checks it on the other 20 %. The simulator here is a <b>stand-in hinge model, not finite elements</b>: swap in real LS-DYNA results and the rest stays.</InfoTip></p>
          <div className="forming-fields">
            <label>Cases<input type="number" min="10" max="400" value={cases} onChange={event => setCases(+event.target.value)} /></label>
            <label>Trees<input type="number" min="5" max="300" value={trees} onChange={event => setTrees(+event.target.value)} /></label>
            <label>Nodes per side<input type="number" min="5" max="41" value={grid} onChange={event => setGrid(+event.target.value)} /></label>
            <button type="button" className="primary" onClick={start} disabled={running}>{running ? 'Running…' : result ? 'Run again' : 'Run study'}</button>
            {result && !running && <SaveStudyButton workspace="forming" project="DielessFolding" />}
          </div>
          {running && <div className="forming-progress" role="status"><i style={{ width: `${Math.round(100 * (state.done || 0) / (state.total || 1))}%` }} /><span>{state.stage} {state.done}/{state.total}</span></div>}
          {state.state === 'error' && <p role="alert" className="three-group-error">{state.message}</p>}
          {result && <div className="forming-cards">
            <div className="forming-card"><h3>Error</h3><p className="big">{pct(result.nrmse.overall)}</p><small>average NRMSE on unseen cases (the paper reports 2.1 %)</small></div>
            <div className="forming-card"><h3>Data</h3><p className="big">{result.cases.length}</p><small>cases × {result.nodes} nodes × {result.times.length} times; {result.rows.toLocaleString()} training rows</small></div>
            <div className="forming-card"><h3>Speed</h3><p className="big">{result.seconds.predictPerCaseMs} ms</p><small>to predict a whole case; training took {result.seconds.train} s in a separate process</small></div>
          </div>}
        </>}

        {tab === 'accuracy' && result && <>
          <p className="dialog-hint">NRMSE on unseen cases <InfoTip about="NRMSE">The root-mean-square error divided by the range of that displacement, averaged over the held-out cases ({result.cases.filter(c => c.role === 'validation').length} of {result.cases.length}).</InfoTip></p>
          <table className="parameter-table"><thead><tr><th>Time (s)</th>{DIRS.map(d => <th key={d}>{d}</th>)}</tr></thead><tbody>
            {result.nrmseByTime.map(row => <tr key={row.time}><td>{row.time}</td>{DIRS.map(d => <td key={d}><code>{pct(row[d])}</code></td>)}</tr>)}
            <tr className="forming-total"><td>All times</td>{DIRS.map(d => <td key={d}><code>{pct(result.nrmse[d])}</code></td>)}</tr></tbody></table>
          <h3 className="forming-h">What the forest relies on</h3>
          <div className="forming-bars">{Object.entries(result.importance).sort((a, b) => b[1] - a[1]).map(([name, value]) =>
            <div key={name}><span>{name}</span><i><b style={{ width: `${Math.max(1, value * 100)}%` }} /></i><code>{(value * 100).toFixed(0)} %</code></div>)}</div>
          <p className="dialog-hint">How much each input matters <InfoTip about="the bars">Measured by shuffling each input and seeing how much worse the prediction gets. Time and position dominate; the speeds matter little here because only a narrow band of speeds is sampled.</InfoTip></p>
        </>}

        {tab === 'compare' && result && <>
          <p className="dialog-hint">Simulated against predicted <InfoTip about="the plots">Held-out points: the simulated value on one axis, the forest&apos;s prediction on the other. A perfect surrogate lies on the diagonal.</InfoTip></p>
          <div className="forming-scatters">{DIRS.map(d => <Scatter key={d} label={d} points={result.scatter[d]} />)}</div>
          <h3 className="forming-h">A held-out case in profile</h3>
          <div className="forming-row">{['best', 'median', 'worst'].map(k => <button key={k} type="button" className={`forming-chip ${shown === k ? 'active' : ''}`} onClick={() => setShown(k)}>{k} ({pct(result.showcase[k].nrmse)})</button>)}
            {result.times.map(t => <button key={t} type="button" className={`forming-chip ${time === t ? 'active' : ''}`} onClick={() => setTime(t)}>{t} s</button>)}</div>
          <Section title={`Left ${result.showcase[shown].left.toFixed(1)}, right ${result.showcase[shown].right.toFixed(1)} deg/s at ${time} s`} times={result.showcase[shown].times} time={time} tone="var(--sc-accent)" />
        </>}

        {tab === 'predict' && result && <>
          <p className="dialog-hint">Dashed: model. Solid: simulator. <InfoTip about="the prediction">Move the cone speeds: the forest predicts the whole sheet at once. The solid line is what the stand-in simulator gives for the same speeds.</InfoTip></p>
          <div className="forming-fields">
            <label>Left cone {left.toFixed(1)} deg/s<input type="range" min="-45" max="-25" step="0.5" value={left} onChange={event => setLeft(+event.target.value)} /></label>
            <label>Right cone {right.toFixed(1)} deg/s<input type="range" min="25" max="45" step="0.5" value={right} onChange={event => setRight(+event.target.value)} /></label>
          </div>
          <div className="forming-row"><button type="button" className={`forming-chip ${loop ? 'active' : ''}`} aria-pressed={loop} onClick={() => setLoop(value => !value)}>{loop ? 'Looping ⏸' : 'Loop ▶'}</button>
            {result.times.map(t => <button key={t} type="button" className={`forming-chip ${!loop && time === t ? 'active' : ''}`} onClick={() => { setLoop(false); setTime(t); }}>{t} s</button>)}
            <span className="forming-clock">{time.toFixed(2)} s</span></div>
          {guess && <><Section title={`Sheet profile at ${time.toFixed(2)} s`} times={guess.times} time={time} tone="var(--sc-accent)" />
            <p className="dialog-hint">Predicted in {guess.predictMs} ms <InfoTip about="the prediction">Frames between the five trained snapshots are blended. Speeds outside −40 to −30 and +30 to +40 deg/s are outside what it was trained on, so expect it to flatten out there.</InfoTip></p></>}
        </>}
      </div>
    </div>
  </div>;
}
