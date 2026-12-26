import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, Crosshair, Play, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { SolidResult } from '../simulation/FrameCheck.jsx';
import { useDisplayUnits } from '../documentSettings.js';
import { formatLength } from '../format.js';
import { stressText } from '../simulation/frameCheckModel.js';
import { t } from '../i18n/index.js';
import { boltForce, boltText, facesOverlay, frictionOf, meetText, pairKey, pairText, said, size, sizeText, stressOverlay, stressRequest, threadKey, threadText, three } from './jointStressModel.js';
import '../simulation/frameCheck.css';

// Joint forces > Send to Solid stress: one part of the run at one moment, with its joint forces on the faces that carry them, held by nothing.
// The model goes back to how it is drawn and shows this part alone, so its holes can be seen and picked.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
async function post(what, body) {
  const response = await fetch(`/api/simulation/joint-stress${what}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

// A peak with no true value moves with every mesh: what counts there is the stress away from it.
const moved = row => Math.abs((row.near_glue || row.near_corner || row.near_edge) && row.clear_change != null ? row.clear_change : row.change) > 0.05;

export default function JointStress({ path, now, onClose }) {
  const [parts, setParts] = useState(null), [part, setPart] = useState(''), [time, setTime] = useState(null), [faces, setFaces] = useState({});
  const [leave, setLeave] = useState([]), [meet, setMeet] = useState(null), [agreed, setAgreed] = useState(false), [pairs, setPairs] = useState([]), [pressing, setPressing] = useState({}), [bolts, setBolts] = useState({}), [looks, setLooks] = useState([]), [seats, setSeats] = useState([]), [threads, setThreads] = useState({});
  const [setup, setSetup] = useState(null), [picking, setPicking] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [answer, setAnswer] = useState(null), [show, setShow] = useState('stress');
  const { units } = useDisplayUnits(), length = (metres, decimals = 2) => formatLength(metres, ['in', 'ft'].includes(units) ? 'in' : 'mm', decimals);
  const ticket = useRef(0);

  useEffect(() => {
    post('/parts', { path }).then(found => { setParts(found.parts); setPart(found.parts[0]?.part || ''); }).catch(problem => setError(problem.message));
    return () => { ticket.current += 1; fire('mt-body-pose', { poses: null }); fire('mt-analysis-overlay', null); };
  }, [path]);
  useEffect(() => {
    if (!part) return;
    const mine = ++ticket.current;
    setAnswer(null); setError('');
    post('/check', stressRequest(path, part, time, faces, leave)).then(found => { if (mine === ticket.current) setSetup(found); })
      .catch(problem => { if (mine === ticket.current) { setError(problem.message); setSetup(null); } });
  }, [path, part, time, faces, leave]);
  const members = setup?.members || [], group = members.length > 1, meshed = group ? members.filter(row => !row.out).map(row => row.part) : part ? [part] : [], alone = meshed.join('|'), able = group && !setup.problem;
  const asked = useRef('');
  const marked = Object.keys(bolts), loose = marked.some(key => boltForce(bolts[key]) == null);
  const contact = Object.values(pressing), untyped = contact.some(row => frictionOf(row.friction) == null), chosen = `${alone}#${contact.map(row => `${pairKey(row)}:${row.friction}`).join(',')}#${marked.join(',')}#${Object.keys(threads).join(',')}`;
  useEffect(() => { setPairs([]); setPressing({}); setBolts({}); setLooks([]); setSeats([]); setThreads({}); }, [alone]);
  useEffect(() => { setMeet(null); setAgreed(false); setAnswer(null); asked.current = chosen; }, [chosen]);
  const look = () => {      // how the parts of a group meet, and how large its mesh is, before anything is solved. On a button: a large group takes minutes to mesh
    const mine = chosen, tell = found => { if (asked.current === mine) { setMeet(found); if (found.pairs) setPairs(found.pairs); if (found.bolts) setLooks(found.bolts); if (found.threads) setSeats(found.threads); } };
    setMeet({ busy: true });
    post('/glue', stressRequest(path, part, time, {}, leave, pressing, bolts, threads)).then(tell).catch(problem => tell({ stopped: problem.message }));
  };
  useEffect(() => { fire('mt-body-pose', { poses: null, only: alone ? alone.split('|') : null }); }, [alone]);
  const overlay = useMemo(() => (answer ? stressOverlay(answer, show) : facesOverlay(setup, picking)), [answer, show, setup, picking]);
  useEffect(() => { fire('mt-analysis-overlay', overlay); }, [overlay]);
  useEffect(() => {
    if (!picking) return undefined;
    const on = event => {
      if (!alone.split('|').includes(String(event.detail.body))) { setError(t('That is another part. Pick a face of the part itself.')); return; }
      setFaces(old => ({ ...old, [picking]: event.detail.point })); setPicking('');
    };
    fire('mt-analysis-pick', { active: true }); window.addEventListener('mt-measure-pick', on);
    return () => { window.removeEventListener('mt-measure-pick', on); fire('mt-analysis-pick', { active: false }); };
  }, [picking, alone]);

  const run = () => {
    const mine = ++ticket.current;
    setBusy(true); setError(''); setPicking('');
    post('', { ...stressRequest(path, part, time, faces, leave, pressing, bolts, threads), ...(agreed ? { long: true } : {}) }).then(found => { if (mine === ticket.current) { setAnswer(found); setShow('stress'); } })
      .catch(problem => { if (mine === ticket.current) setError(problem.message); }).finally(() => setBusy(false));
  };
  const setPair = (row, friction) => setPressing(old => { const next = { ...old }; if (friction == null) delete next[pairKey(row)]; else next[pairKey(row)] = { a: row.a, b: row.b, friction }; return next; });
  const setBolt = (key, row) => { setAnswer(null); setBolts(old => { const next = { ...old }; if (row) next[key] = { ...next[key], ...row }; else delete next[key]; return next; }); if (!row) seat(seats.filter(one => one.screw === key), false); };
  const seat = (rows, on) => setThreads(old => { const next = { ...old }; for (const row of rows) if (on) next[threadKey(row)] = { screw: row.screw, hole: row.hole }; else delete next[threadKey(row)]; return next; });
  const unseated = seats.filter(row => bolts[row.screw] && !threads[threadKey(row)]);
  const clamp = rows => setPressing(old => ({ ...old, ...Object.fromEntries(rows.filter(row => !old[pairKey(row)]).map(row => [pairKey(row), { a: row.a, b: row.b, friction: '' }])) }));
  const nameOf = key => members.find(row => row.part === key)?.label || key;
  const bare = (meet?.unbolted || []).filter(row => pressing[pairKey(row)]).map(row => `${nameOf(row.a)} / ${nameOf(row.b)}`);
  const drop = (keys, out) => { setLeave(old => (out ? [...new Set([...old, ...keys])] : old.filter(key => !keys.includes(key)))); setFaces({}); setPicking(''); };
  const small = members.filter(row => row.small && !row.out).map(row => row.part), stopped = meetText(meet);
  const go = setup?.ready && (!group || (meet && !meet.busy && !stopped && !untyped && !loose && (!meet.long || agreed)));
  const free = answer?.summary.free, answers = answer?.summary.parts;
  return <section className="joint-stress" aria-label={t('Solid stress of one part')}>
    <header><b>{group ? t('Solid stress of one group') : t('Solid stress of one part')}</b>{answer && <SaveStudyButton workspace="solid" path={path} compact />}
      <button type="button" aria-label={t('Back to the motion')} title={t('Back to the motion')} onClick={onClose} disabled={busy}><X size={14} /></button></header>
    {parts && !parts.length && <p className="motion-warning" role="note">{t('No part of this model moves.')}</p>}
    {parts?.length > 0 && <fieldset className="kin-set" disabled={busy}>
      <label className="dyn-directions">{t('Part')}<select value={part} onChange={event => { setPart(event.target.value); setTime(null); setFaces({}); setLeave([]); setPicking(''); setSetup(null); }}>{parts.map(row => <option key={row.part} value={row.part}>{row.count > 1 ? t('{part}, group of {n}', { part: row.first, n: row.count }) : row.label}</option>)}</select></label>
      <div className="motion-modes" role="radiogroup" aria-label={t('Moment')}>
        <button type="button" role="radio" aria-checked={time == null} className={time == null ? 'active' : ''} onClick={() => setTime(null)}>{t('Largest joint force')}</button>
        <button type="button" role="radio" aria-checked={time != null} className={time != null ? 'active' : ''} onClick={() => setTime(now)}>{t('Moment shown, {time} s', { time: (time ?? now).toFixed(3) })}</button></div>
      {setup && <>
        <small>{t('At {time} s. Blue faces carry the forces.', { time: setup.time.toFixed(4) })}</small>
        {setup.forces.filter(row => !row.none).map(row => <div key={row.name} className={`joint-stress-row${row.ask ? ' ask' : ''}`}>
          <b>{row.name}</b><span>{three(size(row.force))} N{size(row.moment) > 1e-9 ? `, ${three(size(row.moment))} N m` : ''}</span>
          <small>{row.face ? `${said(row.face.words)}: ${said(row.face.why)}` : said(row.ask)}</small>
          <button type="button" className="button" aria-pressed={picking === row.name} onClick={() => setPicking(picking === row.name ? '' : row.name)}><Crosshair size={13} />{picking === row.name ? t('Click it in the 3D view') : row.face ? t('Change face') : t('Pick a face')}</button></div>)}
        {group && <><details className="joint-stress-members"><summary>{t(contact.length ? '{n} parts, pairs in contact: {pairs}' : '{n} parts glued into one', { n: meshed.length, pairs: contact.length })}{leave.length ? `, ${t('{n} left out', { n: leave.length })}` : ''}</summary>
          <ul>{members.map(row => <li key={row.part}><label><input type="checkbox" checked={!row.out} disabled={!row.out && meshed.length < 2} onChange={event => drop([row.part], !event.target.checked)} />{row.label}</label>
            <small>{row.material || t('no material')}, {three(row.mass_kg)} kg</small></li>)}</ul></details>
          {small.length > 0 && <button type="button" className="button" onClick={() => drop(small, true)}>{t('Leave out {n} small parts, keep their mass', { n: small.length })}</button>}
          {pairs.length > 0 && <details className="joint-stress-members joint-stress-pairs" open={contact.length > 0 || undefined}><summary>{t('Pairs of parts that touch: {n}', { n: pairs.length })} <InfoTip about={t('Glued or Contact')}>{t('Glued: the two parts are one piece. Contact: they press, come apart, and slide when the force along the face is more than friction times the force on it.')}</InfoTip></summary>
            <ul>{pairs.map(row => { const mine = pressing[pairKey(row)]; return <li key={pairKey(row)}><span>{row.labels[0]} / {row.labels[1]}</span>
              <small>{row.point ? t('at a point or along a line') : `${three(row.area_mm2)} mm²`}</small>
              <select aria-label={t('How {a} and {b} meet', { a: row.labels[0], b: row.labels[1] })} value={mine ? 'contact' : 'glued'} onChange={event => setPair(row, event.target.value === 'contact' ? '' : null)}><option value="glued">{t('Glued')}</option><option value="contact">{t('Contact')}</option></select>
              {mine && <label>{t('Friction')}<input type="text" inputMode="decimal" size={5} value={mine.friction} placeholder="?" aria-invalid={frictionOf(mine.friction) == null} onChange={event => setPair(row, event.target.value)} /></label>}</li>; })}</ul></details>}
          {untyped && <p className="motion-warning" role="note">{t('Type a friction value for every pair in contact. 0 slides freely.')}</p>}
          {pairs.length > 0 && <details className="joint-stress-members joint-stress-bolts" open={marked.length > 0 || looks.length > 0 || undefined}><summary>{t('Tightened bolts: {n}', { n: marked.length })} <InfoTip about={t('Tightened bolts')}>{t('A marked bolt is tightened first. Then its length is locked and the forces of the moment come on. The thread is glued where the bolt touches it, and thread stress is not checked.')}</InfoTip></summary>
            {looks.some(row => !bolts[row.part]) && <small>{t('These parts look like bolts. Tick the ones that are tightened.')}</small>}
            <ul>{[...looks.map(row => row.part), ...marked.filter(key => !looks.some(row => row.part === key))].map(key => { const mine = bolts[key], glued = (looks.find(row => row.part === key)?.clamps || []).filter(row => !pressing[pairKey(row)]), force = mine && boltForce(mine);
              const field = (what, label) => <label>{label}<input type="text" inputMode="decimal" size={6} value={mine[what] || ''} placeholder="?" aria-label={`${nameOf(key)}: ${label}`} onChange={event => setBolt(key, { [what]: event.target.value })} /></label>;
              return <li key={key}><label><input type="checkbox" checked={!!mine} onChange={event => setBolt(key, event.target.checked ? {} : null)} />{nameOf(key)}</label>
                {seats.filter(row => row.screw === key).map(row => <label key={threadKey(row)} className="joint-stress-thread"><input type="checkbox" checked={!!threads[threadKey(row)]} disabled={!mine} onChange={event => seat([row], event.target.checked)} /><small>{t('This is its thread.')} {threadText(row)}</small></label>)}
                {mine && <><select aria-label={t('How {part} is tightened', { part: nameOf(key) })} value={mine.torqued ? 'torque' : 'force'} onChange={event => setBolt(key, { torqued: event.target.value === 'torque' })}><option value="force">{t('Type the force')}</option><option value="torque">{t('Type the torque')}</option></select>
                  {mine.torqued ? <>{field('torque', t('Torque, N m'))}{field('diameter', t('Thread diameter, mm'))}{field('k', t('Friction factor K'))}<small>{force ? t('Tightening force T / (K d) = {force} N', { force: three(force) }) : t('Force = T / (K d)')}</small></> : field('force', t('Tightening force, N'))}
                  {glued.length > 0 && <button type="button" className="button" onClick={() => clamp(glued)}>{t('Set the {n} pairs it clamps to Contact', { n: glued.length })}</button>}</>}</li>; })}</ul>
            {unseated.length > 1 && <button type="button" className="button" onClick={() => seat(unseated, true)}>{t('Confirm all {n} threads listed', { n: unseated.length })}</button>}
            {seats.length > 0 && <small>{t('For the calculation only, the hole of a confirmed thread is cut to the screw and glued along the thread. Your model is not changed. Thread stress and stripping are not checked.')}</small>}
            <select aria-label={t('Mark another part as a bolt')} value="" onChange={event => setBolt(event.target.value, {})}><option value="">{t('Mark another part as a bolt')}</option>{members.filter(row => !row.out && !bolts[row.part] && !looks.some(one => one.part === row.part)).map(row => <option key={row.part} value={row.part}>{row.label}</option>)}</select></details>}
          {loose && <p className="motion-warning" role="note">{t('Type what tightens every marked bolt. Nothing is filled in for you.')}</p>}
          {marked.length > 0 && !contact.length && <p className="motion-warning" role="note">{t('Set the pairs that the bolts press together to Contact: glued parts do not feel the tightening.')}</p>}
          {bare.length > 0 && <p className="motion-warning" role="note">{t('No bolt part in the model holds {pairs} together. If it is bolted in reality, choose Glued.', { pairs: bare.join(', ') })}</p>}
          <small>{marked.length ? t('Loosening, fatigue, thread stress and thread stripping are not checked.') : contact.length ? t('Bolts are not tightened: nothing presses the parts together before the forces act.') : t('Bolts, welds and contact inside the group are not checked, so the real joints may be weaker and more flexible.')}</small>
          {able && !meet && <button type="button" className="button" onClick={look} disabled={untyped || loose || (marked.length > 0 && !contact.length)}>{t('Check how the parts meet and the mesh size')}</button>}
          {meet?.busy && <small aria-live="polite">{t('Checking how the parts meet and how large the mesh is…')}</small>}
          {stopped ? <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {stopped}</p> : meet && !meet.busy && <small>{sizeText(meet)}</small>}
          {meet?.long && !stopped && <label className="joint-stress-long"><input type="checkbox" checked={agreed} onChange={event => setAgreed(event.target.checked)} />{t('This is a long run. Start it anyway')}</label>}</>}
        {setup.problem && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {said(setup.problem)}</p>}
        <small>{t('Held by nothing: weight and acceleration balance the joint forces.')} <InfoTip about={t('this study')}>{t('The part is taken as rigid while it moves, and each force is spread over the whole face shown..')}</InfoTip></small>
        <button type="button" className="button primary" onClick={run} disabled={!go}><Play size={13} />{busy ? t('Solving on two meshes…') : t('Find the stress')}</button></>}
    </fieldset>}
    {error && <p className="flight-error" role="alert">{error}</p>}
    {answer && <>
      <p className="joint-stress-free">{t('In balance: {left} N left of {largest} N, and the holds carry {hold} N.', { left: three(free.force_error_n), largest: three(free.largest_force_n), hold: three(free.hold_n) })}</p>
      {answers && <><table className="motion-loads joint-stress-answers"><thead><tr><th>{t('Part')}</th><th>{t('Most stress')}</th><th>{t('Safety factor')}</th></tr></thead>
        <tbody>{answers.map(row => <tr key={row.part} className={row.label === answer.summary.nearest && row === answers[0] ? 'active' : ''}><td>{row.label}<small>{row.material}</small></td><td>{stressText(row.max_von_mises_mpa)} MPa{row.near_glue ? ' *' : row.near_edge ? ' §' : row.near_corner ? ' ‡' : ''}{moved(row) ? ' †' : ''}{(row.near_glue || row.near_corner || row.near_edge) && row.clear_mpa ? <small>{t('{stress} MPa away from it', { stress: stressText(row.clear_mpa) })}</small> : null}</td>
          <td>{row.safety_factor == null ? '-' : row.safety_factor >= 100 ? row.safety_factor.toFixed(0) : row.safety_factor.toFixed(2)}</td></tr>)}</tbody></table>
        {answer.summary.nearest && <small>{t('Nearest its limit: {part}.', { part: answer.summary.nearest })}</small>}
        {answer.summary.around > 0 && answer.summary.around < 12 && <small>{t('Small roundings have only about {n} elements round a circle. The mesh is finer round the highest stresses of each part; elsewhere the stress on a rounding can be too low.', { n: answer.summary.around })}</small>}
        {answers.some(row => row.near_glue) && <small>{t('* At a glued boundary, where the peak is not reliable.')}</small>}
        {answers.some(row => row.near_edge && !row.near_glue) && <small>{t('§ At the edge of a contact, where the peak is not reliable.')}</small>}
        {answers.some(row => row.near_corner && !row.near_edge) && <small>{t('‡ At a sharp inside corner, which has no true peak without a fillet.')}</small>}
        {answers.some(row => moved(row)) && <small>{t('† Moved more than 5 % between the last two meshes: not settled.')}</small>}</>}
      {answer.summary.bolts && <><table className="motion-loads joint-stress-touch"><thead><tr><th>{t('Bolt')}</th><th>{t('Force under load')}</th><th>{t('Safety factor')}</th></tr></thead>
        <tbody>{answer.summary.bolts.map(row => <tr key={row.part}><td>{row.label}<small>{boltText(row)}</small></td><td>{three(row.force_n)} N</td><td>{row.safety_factor == null ? '-' : row.safety_factor.toFixed(2)}</td></tr>)}</tbody></table>
        <small>{t('Safety factor of the bolt: yield against the average stress in the shank as drawn. Peaks under the head and at the threads are not reliable.')}</small></>}
      {answer.summary.pairs && <table className="motion-loads joint-stress-touch"><thead><tr><th>{t('In contact')}</th><th>{t('Most pressure')}</th><th>{t('Force')}</th></tr></thead>
        <tbody>{answer.summary.pairs.map(row => <tr key={pairKey(row)}><td>{row.labels[0]} / {row.labels[1]}<small>{pairText(row)}</small></td><td>{row.state === 'open' ? '-' : `${stressText(row.pressure_mpa)} MPa`}</td>
          <td>{three(row.normal_n)} N{row.tightened_n > 0 && <small>{t('{force} N after tightening', { force: three(row.tightened_n) })}</small>}{row.friction > 0 && <small>{t('friction {force} N', { force: three(row.friction_n) })}</small>}</td></tr>)}</tbody></table>}
      <SolidResult answer={answer} show={show} setShow={setShow} small={length} /></>}
  </section>;
}
