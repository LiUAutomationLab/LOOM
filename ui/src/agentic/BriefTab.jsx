import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { CheckCircle2, ClipboardCheck, Pencil, Plus, Save, ShieldCheck, Trash2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { PageActions } from './PageHead.jsx';
import { api } from '../model.js';
import useCommand from './useCommand.js';
import './brief.css';
import './brief-conditions.css';
import { t } from '../i18n/index.js';

// The Brief: what the project must achieve, written so that a check can pass or fail it. Requirements are measured by evaluators
// (mass, interference, stability, cost…). Verifying runs them on the open model and shows a verdict per requirement, with the value,
// its range and where the number came from. An agent may only propose a requirement; agreeing to one or waiving it is a person's.
const VERDICT = { pass: 'Pass', fail: 'Fail', uncertain: 'Uncertain', unknown: 'Unknown', unchecked: 'Not measured', error: 'Cannot compare', waived: 'Waived', not_applicable: 'Does not apply' };
const OVERALL = { blocked: 'Blocked', at_risk: 'At risk', unagreed: 'Needs agreement', ready: 'Ready', empty: 'No requirements' };
const OPS = { '<=': '≤', '>=': '≥', '<': '<', '>': '>', '==': '=', between: 'between', is_true: 'is true', is_false: 'is false' };
const BLANK = { id: '', title: '', statement: '', quantity: '', op: '<=', limit: '', limit_high: '', tolerance: '', unit: '', priority: 'must', source: { kind: 'person', reference: '' }, owner: '', status: 'agreed', check: null };

const number = value => typeof value === 'number' ? (Math.abs(value) >= 1000 || (Math.abs(value) < 0.01 && value !== 0) ? value.toExponential(3) : String(Math.round(value * 10000) / 10000)) : '—';
export const limitText = row => row.op === 'is_true' ? 'is true' : row.op === 'is_false' ? 'is false'
  : row.op === 'between' ? `between ${number(row.limit)} and ${number(row.limit_high)} ${row.unit || ''}`.trim()
    : `${OPS[row.op]} ${number(row.limit)}${row.op === '==' && row.tolerance ? ` ± ${number(row.tolerance)}` : ''} ${row.unit || ''}`.trim();

function RequirementForm({ initial, evaluators, units, onSave, onCancel }) {
  const [draft, setDraft] = useState(() => ({ ...BLANK, ...initial, limit: initial?.limit ?? '', limit_high: initial?.limit_high ?? '', tolerance: initial?.tolerance ?? '' }));
  const set = (key, value) => setDraft(current => ({ ...current, [key]: value }));
  const options = useMemo(() => evaluators.flatMap(item => item.outputs.map(output => ({ key: `${item.id}|${output.quantity}`, evaluator: item.id, quantity: output.quantity, unit: output.unit, kind: output.kind, label: `${item.label}: ${output.description || output.quantity}${output.unit ? ` (${output.unit})` : ''}` }))), [evaluators]);
  const chosen = draft.check ? `${draft.check.evaluator}|${draft.check.quantity || draft.quantity}` : '';
  const choose = key => {
    const option = options.find(row => row.key === key);
    if (!option) { set('check', null); return; }
    setDraft(current => ({ ...current, check: { evaluator: option.evaluator, quantity: option.quantity }, quantity: current.quantity || option.quantity, unit: option.unit, op: option.kind === 'bool' && !['is_true', 'is_false'].includes(current.op) ? 'is_true' : current.op,
      title: current.title || option.quantity.replace(/_/g, ' ') }));
  };
  const numeric = !['is_true', 'is_false'].includes(draft.op);
  const conditions = draft.applies_when || [];
  const setCondition = (index, patch) => set('applies_when', conditions.map((row, at) => at === index ? { ...row, ...patch } : row));
  const chooseCondition = (index, key) => { const option = options.find(row => row.key === key); const keep = conditions[index].op && !['is_true', 'is_false'].includes(conditions[index].op) ? conditions[index].op : '>='; setCondition(index, option ? { evaluator: option.evaluator, quantity: option.quantity, unit: option.unit, op: option.kind === 'bool' ? 'is_true' : keep } : { evaluator: '', quantity: '', unit: '', op: '' }); };
  const submit = event => {
    event.preventDefault();
    const row = { ...draft };
    row.applies_when = conditions.filter(item => item.text?.trim()).map(item => !item.evaluator ? { text: item.text.trim() }
      : { text: item.text.trim(), evaluator: item.evaluator, quantity: item.quantity, op: item.op, unit: item.unit, ...(['is_true', 'is_false'].includes(item.op) ? {} : { limit: Number(item.limit), ...(item.op === 'between' ? { limit_high: Number(item.limit_high) } : {}) }) });
    if (!row.applies_when.length) delete row.applies_when;
    if (numeric) { row.limit = Number(draft.limit); if (draft.op === 'between') row.limit_high = Number(draft.limit_high); else delete row.limit_high; if (draft.op === '==') row.tolerance = Number(draft.tolerance || 0); else delete row.tolerance; }
    else { delete row.limit; delete row.limit_high; delete row.tolerance; delete row.unit; }
    onSave(row);
  };
  return <form className="br-form" onSubmit={submit}>
    <div className="br-grid">
      <label className="wide">{t('What must be true (a short title)')}<input required value={draft.title} onChange={event => set('title', event.target.value)} placeholder={t('Light enough to carry')} /></label>
      <label className="wide">{t('Measured by')}<select value={chosen} onChange={event => choose(event.target.value)}>
        <option value="">{t('Nothing yet (a person checks it)')}</option>{options.map(row => <option key={row.key} value={row.key}>{row.label}</option>)}</select></label>
      <label>{t('Quantity')}<input required value={draft.quantity} onChange={event => set('quantity', event.target.value)} placeholder="mass" /></label>
      <label>{t('Is')}<select value={draft.op} onChange={event => set('op', event.target.value)}>{Object.entries(OPS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      {numeric && <label>{t('Limit')}<input required type="number" step="any" value={draft.limit} onChange={event => set('limit', event.target.value)} /></label>}
      {draft.op === 'between' && <label>{t('Upper limit')}<input required type="number" step="any" value={draft.limit_high} onChange={event => set('limit_high', event.target.value)} /></label>}
      {draft.op === '==' && <label>{t('Tolerance ±')}<input type="number" step="any" min="0" value={draft.tolerance} onChange={event => set('tolerance', event.target.value)} /></label>}
      {numeric && <label>{t('Unit')}<input list="br-units" value={draft.unit} onChange={event => set('unit', event.target.value)} placeholder="kg" /><datalist id="br-units">{units.map(unit => <option key={unit} value={unit} />)}</datalist></label>}
      <label>{t('Priority')}<select value={draft.priority} onChange={event => set('priority', event.target.value)}><option value="must">{t('Must')}</option><option value="should">{t('Should')}</option><option value="nice">{t('Nice to have')}</option></select></label>
      <label>{t('Comes from')}<select value={draft.source.kind} onChange={event => set('source', { ...draft.source, kind: event.target.value })}>
        {['person', 'customer', 'standard', 'regulation', 'other'].map(kind => <option key={kind} value={kind}>{kind[0].toUpperCase() + kind.slice(1)}</option>)}</select></label>
      <label className="wide">{t('Reference (a standard, a document, a name)')}<input value={draft.source.reference} onChange={event => set('source', { ...draft.source, reference: event.target.value })} placeholder={t('ISO 12100, or the customer\'s email of 4 March')} /></label>
      <label className="wide">{t('In plain words (optional)')}<textarea rows={2} value={draft.statement} onChange={event => set('statement', event.target.value)} /></label>
    </div>
    <fieldset className="br-conditions"><legend>{t('Applies when')} <small className="ag-muted">{t('optional: leave empty if it always applies')}</small></legend>
      {conditions.map((item, index) => <div key={index} className="br-condition">
        <input value={item.text || ''} onChange={event => setCondition(index, { text: event.target.value })} placeholder={t('the payload is over 5 kg, or: folded only')} aria-label={`Condition ${index + 1}`} />
        <select value={item.evaluator ? `${item.evaluator}|${item.quantity}` : ''} onChange={event => chooseCondition(index, event.target.value)} aria-label={t('Measured by')}><option value="">{t('A person says (yes or no)')}</option>{options.map(row => <option key={row.key} value={row.key}>{row.label}</option>)}</select>
        {item.evaluator && <><select value={item.op || '>='} onChange={event => setCondition(index, { op: event.target.value })} aria-label={t('Is')}>{Object.entries(OPS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
          {!['is_true', 'is_false'].includes(item.op) && <input type="number" step="any" value={item.limit ?? ''} onChange={event => setCondition(index, { limit: event.target.value })} placeholder="limit" aria-label={t('Condition limit')} />}
          {item.op === 'between' && <input type="number" step="any" value={item.limit_high ?? ''} onChange={event => setCondition(index, { limit_high: event.target.value })} placeholder="upper" aria-label={t('Condition upper limit')} />}
          <input value={item.unit || ''} onChange={event => setCondition(index, { unit: event.target.value })} placeholder="unit" aria-label={t('Condition unit')} /></>}
        <button type="button" className="button" onClick={() => set('applies_when', conditions.filter((_, at) => at !== index))} aria-label={`Remove condition ${index + 1}`}><X size={13} /></button></div>)}
      <button type="button" className="button" onClick={() => set('applies_when', [...conditions, { text: '' }])}><Plus size={14} /> {t('Add a condition')}</button>
      <p className="ag-muted">{t('If false, the requirement does not count.')} <InfoTip about="conditions">{t('A measured condition is judged by the same tools as a requirement. If it is false the requirement does not apply and is not counted; if it cannot be measured or nobody has answered, the requirement is still judged and you are asked. An agent cannot make a requirement stop applying.')}</InfoTip></p></fieldset>
    <div className="br-actions"><button type="submit" className="button primary"><Save size={14} /> {t('Save requirement')}</button><button type="button" className="button" onClick={onCancel}><X size={14} /> {t('Cancel')}</button></div>
  </form>;
}


// A set of verdicts as moves from the newest signed baseline: what is better, what is worse, what is new or gone.
const MOVE = { better: '▲ better', worse: '▼ worse', same: 'same', new: 'new', gone: 'gone' };
export function BaselineDelta({ delta }) {
  if (!delta) return null;
  return <div className="br-delta"><p className="ag-muted">{t('Against baseline')} {delta.baseline}{t(', signed by')} {delta.signed_by} on {String(delta.signed_at).replace('T', ' ').slice(0, 16)} {t('(revision')} <code>{delta.revision}</code>): {delta.worse} {t('worse,')} {delta.better} {t('better.')}</p>
    <table className="br-evidence"><thead><tr><th>{t('Requirement')}</th><th>{t('Signed')}</th><th>{t('Now')}</th><th></th></tr></thead><tbody>{delta.rows.map(row => <tr key={row.id} className={`br-move ${row.moved}`}><td><code>{row.id}</code> {row.title}</td>
      <td>{row.was ? `${VERDICT[row.was]}${row.was_value != null ? ` (${number(row.was_value)} ${row.unit})` : ''}` : '—'}</td><td>{row.now ? `${VERDICT[row.now]}${row.now_value != null ? ` (${number(row.now_value)} ${row.unit})` : ''}` : '—'}</td><td>{MOVE[row.moved]}</td></tr>)}</tbody></table></div>;
}

function Verdict({ row }) {
  if (!row) return null;
  const range = row.low !== null && row.high !== null && row.low !== row.high ? ` (${number(row.low)}–${number(row.high)})` : '';
  return <div className={`br-verdict ${row.verdict}`}>
    <b>{VERDICT[row.verdict]}</b>
    {row.value !== null && row.value !== undefined && <span>{typeof row.value === 'boolean' ? (row.value ? 'true' : 'false') : `${number(row.value)}${range} ${row.unit || ''}`}</span>}
    {row.margin !== null && row.margin !== undefined && row.verdict !== 'unknown' && <small>{row.margin >= 0 ? 'margin' : t('over by')} {number(Math.abs(row.margin))}</small>}
    {row.note && <small>{row.note}</small>}
    {row.conditions?.some(item => item.applies === null) && <span className="br-needs">{t('needs a person:')} {row.conditions.filter(item => item.applies === null).map(item => item.needs).join('; ')}</span>}
  </div>;
}

const TRUST_WORDS = { 'open-data': 'Open data', manufacturer: 'Manufacturer', 'standards-body': 'Standards body', unreviewed: 'Not reviewed yet' };

// Web data sources the agents may read (PG-019): a person declares them here; no agent tool can
function Sources({ project, setNotice, setProblems }) {
  const empty = { id: '', label: '', base_url: '', trust: 'unreviewed', licence: '', note: '' };
  const [data, setData] = useState(null), [form, setForm] = useState(null);
  const load = () => api(`/api/harness/sources?project=${encodeURIComponent(project)}`).then(setData).catch(failure => setProblems?.([failure.message]));
  const post = (path, body, said) => api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) }).then(() => { setNotice?.(said); setForm(null); load(); }).catch(failure => setProblems?.([failure.message]));
  const rows = Object.entries(data?.sources || {});
  return <details className="br-tools" onToggle={event => event.currentTarget.open && !data && load()}><summary>{t('Web data sources')}{data ? ` (${rows.length})` : ''}</summary>
    <p className="ag-muted">{t('Sites the agents may read data from, and how far to trust them. Only a person adds one here.')}</p>
    {rows.length > 0 && <table className="br-evidence"><thead><tr><th>{t('Id')}</th><th>{t('Name')}</th><th>{t('Address')}</th><th>{t('Trust')}</th><th>{t('Licence')}</th><th></th></tr></thead><tbody>
      {rows.map(([id, row]) => <tr key={id}><td><code>{id}</code></td><td>{row.label}</td><td><code>{row.base_url}</code></td><td>{TRUST_WORDS[row.trust] || row.trust}</td><td>{row.licence}</td>
        <td><button type="button" className="mtc-link-btn" onClick={() => { if (window.confirm(`Forget the source ${id}?`)) post('/api/harness/sources/remove', { id }, `Forgot ${id}.`); }}>{t('Forget')}</button></td></tr>)}</tbody></table>}
    {form ? <form className="br-source-form" onSubmit={event => { event.preventDefault(); post('/api/harness/sources/save', { source: form }, `Added ${form.id}.`); }}>
      {[['id', 'Id', 'matweb'], ['label', 'Name', 'MatWeb'], ['base_url', 'Address', 'https://www.matweb.com'], ['licence', 'Licence', ''], ['note', 'Note', '']].map(([key, label, hint]) =>
        <label key={key}>{label} <input value={form[key]} placeholder={hint} required={['id', 'base_url'].includes(key)} onChange={event => setForm({ ...form, [key]: event.target.value })} /></label>)}
      <label>{t('Trust')} <select value={form.trust} onChange={event => setForm({ ...form, trust: event.target.value })}>{(data?.trust || ['unreviewed']).map(level => <option key={level} value={level}>{TRUST_WORDS[level] || level}</option>)}</select></label>
      <button type="submit" className="button primary">{t('Add')}</button> <button type="button" className="button" onClick={() => setForm(null)}>{t('Cancel')}</button></form>
      : <button type="button" className="button" onClick={() => { setForm(empty); if (!data) load(); }}><Plus size={13} /> {t('Add a source')}</button>}
  </details>;
}

// A value a person states that nothing measured (PG-019): kept in the ledger as asserted, with their name, never as a measurement
function AssertValue({ project, sourcePath, onDone, setProblems }) {
  const [form, setForm] = useState({ quantity: '', value: '', unit: '', by: '', reason: '' });
  const send = event => {
    event.preventDefault();
    const number = Number(form.value), value = form.value.trim() === '' ? null : Number.isFinite(number) && /^-?[\d.]+(e-?\d+)?$/i.test(form.value.trim()) ? number : form.value.trim();
    api('/api/harness/evidence/assert', { method: 'POST', body: JSON.stringify({ project, ...form, value, source_path: sourcePath || '' }) })
      .then(() => { setForm({ ...form, quantity: '', value: '', reason: '' }); onDone?.(); }).catch(failure => setProblems?.([failure.message]));
  };
  return <details className="br-tools"><summary>{t('State a value nothing measured')}</summary>
    <p className="ag-muted">{t('For a figure from a supplier, a test or a datasheet: recorded as asserted with your name and reason, so it is never taken for a measurement.')}</p>
    <form className="br-source-form" onSubmit={send}>
      <label>{t('Quantity')} <input required value={form.quantity} placeholder="yield_strength" onChange={event => setForm({ ...form, quantity: event.target.value })} /></label>
      <label>{t('Value')} <input required value={form.value} placeholder="275" onChange={event => setForm({ ...form, value: event.target.value })} /></label>
      <label>{t('Unit')} <input value={form.unit} placeholder={t('MPa')} onChange={event => setForm({ ...form, unit: event.target.value })} /></label>
      <label>{t('Your name')} <input required value={form.by} onChange={event => setForm({ ...form, by: event.target.value })} /></label>
      <label>{t('Why it holds')} <input required value={form.reason} placeholder={t('supplier certificate 4411')} onChange={event => setForm({ ...form, reason: event.target.value })} /></label>
      <button type="submit" className="button">{t('Record')}</button></form>
  </details>;
}

export default function BriefTab({ projects, project, setProject, Picker, sourcePath, setNotice, setProblems, command }) {
  const [data, setData] = useState(null), [report, setReport] = useState(null), [editing, setEditing] = useState(null), [busy, setBusy] = useState(false);
  const [title, setTitle] = useState(''), [purpose, setPurpose] = useState(''), [note, setNote] = useState(''), [text, setText] = useState('');
  const [history, setHistory] = useState(null), [signed, setSigned] = useState(null);
  const loadSigned = useCallback(() => { if (project) api(`/api/harness/baselines?project=${encodeURIComponent(project)}`).then(setSigned).catch(() => setSigned(null)); }, [project]);
  useEffect(() => { setSigned(null); loadSigned(); }, [loadSigned]);
  const sign = async () => {
    if (!inThisProject) { setNotice('Open a model of this project first: that is the model that gets signed off.'); return; }
    const note = window.prompt('Sign off the open model as the baseline. A note for the record (optional):');
    if (note === null) return;
    setBusy(true); setNotice('Measuring the model, then signing…');
    try { setSigned(await api('/api/harness/baselines/sign', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, by: 'You', note }) })); setNotice('Baseline signed. Later measurements and proposals are shown as moves from it.'); }
    catch (failure) { setProblems([failure.message]); }
    finally { setBusy(false); }
  };
  const [cases, setCases] = useState(null), [caseName, setCaseName] = useState(''), [caseText, setCaseText] = useState('');
  const loadCases = useCallback(() => { if (project) api(`/api/harness/loadcases?project=${encodeURIComponent(project)}`).then(setCases).catch(() => setCases(null)); }, [project]);
  const saveCase = async () => {
    let parsed;
    try { parsed = JSON.parse(caseText); } catch { setProblems(['The load case is not valid JSON.']); return; }
    try { setCases(await api('/api/harness/loadcases/save', { method: 'POST', body: JSON.stringify({ project, name: caseName, case: parsed }) })); setNotice(`Load case ${caseName} saved.`); }
    catch (failure) { setProblems([failure.message]); }
  };
  const removeCase = async name => {
    try { setCases(await api('/api/harness/loadcases/remove', { method: 'POST', body: JSON.stringify({ project, name }) })); if (caseName === name) { setCaseName(''); setCaseText(''); } }
    catch (failure) { setProblems([failure.message]); }
  };
  const CASE_TEMPLATE = JSON.stringify({ supports: [{ at: [0, 0, 0], fixity: 'fixed' }], loads: [{ at: [0.4, 0.3, 0], force: [0, 0, -100] }], gravity: true, segments: 4, tolerance: 0.02 }, null, 2);
  const [rules, setRules] = useState(null), [protText, setProtText] = useState(''), [allowText, setAllowText] = useState('');
  const loadRules = useCallback(() => { if (project) api(`/api/harness/rules?project=${encodeURIComponent(project)}`).then(value => { setRules(value); setProtText(JSON.stringify(value.protected, null, 2)); setAllowText(JSON.stringify(value.allow, null, 2)); }).catch(() => setRules(null)); }, [project]);
  const saveRules = async () => {
    let protectedRules, allow;
    try { protectedRules = JSON.parse(protText || '[]'); allow = JSON.parse(allowText || '[]'); } catch { setProblems(['The rules are not valid JSON.']); return; }
    try { const value = await api('/api/harness/rules/save', { method: 'POST', body: JSON.stringify({ project, protected: protectedRules, allow }) }); setRules(value); setProtText(JSON.stringify(value.protected, null, 2)); setAllowText(JSON.stringify(value.allow, null, 2)); setNotice('Rules saved. Agents see them on their next run.'); }
    catch (failure) { setProblems([failure.message]); }
  };
  const removeLesson = async id => {
    try { setRules(await api('/api/harness/lessons/remove', { method: 'POST', body: JSON.stringify({ project, id }) })); setNotice('Forgotten. Agents will not be told about it again.'); }
    catch (failure) { setProblems([failure.message]); }
  };
  const PROTECTED_EXAMPLE = JSON.stringify([{ pattern: 'parameters.minBendRadius', reason: 'shop tooling' }, { pattern: '*.status', forbid: ['released'], reason: 'release is a person\'s decision' }], null, 2);
  const ALLOW_EXAMPLE = JSON.stringify([{ a: 'deckScrew*', b: 'underframe*', max_volume_m3: 4e-8, reason: 'screws engage the tube wall' }], null, 2);
  const loadHistory = useCallback(() => { if (project) api(`/api/harness/evidence?project=${encodeURIComponent(project)}${sourcePath?.startsWith(`User Library/${project}/`) ? `&source_path=${encodeURIComponent(sourcePath)}` : ''}&limit=40`).then(setHistory).catch(() => setHistory(null)); }, [project, sourcePath]);
  const load = useCallback(async () => {
    if (!project) { setData(null); return; }
    try { const result = await api(`/api/harness/brief?project=${encodeURIComponent(project)}`); setData(result); setTitle(result.brief.title); setPurpose(result.brief.purpose); setReport(null); }
    catch (failure) { setProblems([failure.message]); }
  }, [project, setProblems]);
  useEffect(() => { setData(null); setEditing(null); load(); }, [load]);
  const post = async (path, body, done) => {
    setBusy(true);
    try { const result = await api(path, { method: 'POST', body: JSON.stringify({ project, ...body }) }); setData(current => ({ ...current, ...result })); if (done) setNotice(done); return result; }
    catch (failure) { setProblems([failure.message]); return null; }
    finally { setBusy(false); }
  };
  const brief = data?.brief;
  const verdictOf = id => report?.verdicts?.find(row => row.id === id);
  const answer = async (id, number, said) => { const result = await post('/api/harness/requirement/answer', { id, number, answer: said, by: 'You' }, `Recorded: ${id} condition ${number} is ${said}. Verify again to see the effect.`); if (result) load(); };
  const inThisProject = sourcePath?.startsWith(`User Library/${project}/`) && sourcePath.endsWith('.mt');
  const verify = async () => {
    if (!inThisProject) { setNotice('Open a model of this project first: that is the model that gets measured.'); return; }
    if (!brief.requirements.length) { setNotice('Add a requirement first.'); return; }
    setBusy(true); setNotice('Measuring the model against the brief…');
    try { setReport(await api('/api/harness/verify', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath }) })); setNotice(''); loadHistory(); }
    catch (failure) { setProblems([failure.message]); }
    finally { setBusy(false); }
  };
  useCommand(command, Boolean(data) || !project, name => {   // the Brief ribbon tab
    if (!project) { setNotice('Choose a project first, at the top of the page.'); return; }
    if (name === 'add') setEditing(command?.text ? { statement: String(command.text).slice(0, 500) } : {});   // /brief <words> in the Chat: the words, to finish
    else if (name === 'verify') verify();
    else if (name === 'refresh') load();
  });
  const saveText = () => post('/api/harness/brief/save', { brief: { ...brief, title, purpose } }, 'Brief saved.');
  const saveList = (key, items) => post('/api/harness/brief/save', { brief: { ...brief, title, purpose, [key]: items } });
  const addNote = (key, kind) => { if (!text.trim() || note !== key) return; saveList(key, [...brief[key], { id: `${kind}${Date.now().toString(36).slice(-5)}`.replace(/^./, c => c.toUpperCase()), text: text.trim() }]).then(() => { setText(''); setNote(''); }); };
  if (!project) return <div className="ag-pane"><PageActions><Picker projects={projects} project={project} onChange={setProject} /></PageActions><p className="ag-muted">{t('Open a model from a User Library project, or choose a project.')}</p></div>;
  if (!data) return <div className="ag-pane"><PageActions><Picker projects={projects} project={project} onChange={setProject} /></PageActions><p className="ag-muted">{t('Reading the brief…')}</p></div>;
  const summary = report?.summary;
  const outdated = Boolean(report?.brief_hash && data.hash && report.brief_hash !== data.hash);   // a requirement was changed after the model was measured
  return <div className="ag-pane br-page">
    <PageActions>
      <Picker projects={projects} project={project} onChange={setProject} />
      <button type="button" className="button" onClick={() => setEditing({})} disabled={busy}><Plus size={14} /> {t('Add requirement')}</button>
      <button type="button" className="button" onClick={sign} disabled={busy || !brief.requirements.length} title={t('Record what the open model measures now, signed with your name, to compare later changes with')}><ShieldCheck size={14} /> {t('Sign off baseline')}</button>
      <button type="button" className="button primary" onClick={verify} disabled={busy || !brief.requirements.length} title={inThisProject ? t('Measure {value} against the brief', { value: sourcePath.split('/').pop() }) : t('Open a model of this project first')}><ShieldCheck size={14} /> {t('Verify the open model')}</button>
      {!data.exists && <span className="ag-chip">{t('No brief yet: it is created when you save')}</span>}
    </PageActions>
    {summary && <div className={`br-summary ${summary.overall}`} role="status"><ClipboardCheck size={18} /><div><b>{OVERALL[summary.overall]}</b> <span>{summary.explanation}</span>
      <small>{sourcePath.split('/').pop()} {t('at revision')} <code>{report.revision}</code> · {Object.entries(summary.counts).filter(([, count]) => count).map(([key, count]) => `${count} ${VERDICT[key].toLowerCase()}`).join(' · ')}</small></div></div>}
    {report?.baseline && <section aria-label={t('Against the baseline')}><h3>{t('Against the signed baseline')}</h3><BaselineDelta delta={report.baseline} /></section>}
    {summary && outdated && <p className="ag-warning" role="status">{t('The brief has changed since this measurement, so the verdicts below may be out of date. Verify again.')}</p>}
    <section className="br-intro">
      <label>{t('Title')}<input value={title} onChange={event => setTitle(event.target.value)} onBlur={() => (title !== brief.title || purpose !== brief.purpose) && saveText()} placeholder={t('Name of the design problem')} /></label>
      <label>{t('Purpose, in plain words')}<textarea rows={3} value={purpose} onChange={event => setPurpose(event.target.value)} onBlur={() => (title !== brief.title || purpose !== brief.purpose) && saveText()} placeholder={t('What is this for, who uses it, and what would make it a success?')} /></label>
    </section>
    {editing && <RequirementForm initial={editing.id || editing.statement ? editing : null} evaluators={data.evaluators} units={data.units} onCancel={() => setEditing(null)}
      onSave={async row => { const result = await post('/api/harness/requirement', { requirement: row }, 'Requirement saved.'); if (result) setEditing(null); }} />}
    <section aria-label={t('Requirements')}>
      <h3>{t('Requirements')} <small className="ag-muted">{brief.requirements.length}</small></h3>
      {brief.requirements.length === 0 ? <p className="ag-muted">{t('No requirements yet. Add one, or let an agent propose some.')} <InfoTip about="requirements">{t('A requirement says what must be true, how much, and what measures it. One from an agent stays')} <i>proposed</i> {t('until you agree.')}</InfoTip></p>
        : <ul className="br-list">{brief.requirements.map(row => <li key={row.id} className={`br-row ${row.status}`}>
          <div className="br-head"><code>{row.id}</code><b>{row.title}</b><span className={`br-chip ${row.priority}`}>{row.priority}</span><span className={`br-chip status ${row.status}`}>{row.status}</span></div>
          <p className="br-limit">{row.quantity} {limitText(row)}{row.check ? <span className="ag-muted">{t('· measured by {evaluator}', { evaluator: row.check.evaluator })}</span> : <span className="ag-muted"> {t('· not measured yet')}</span>}</p>
          {row.statement && <p className="ag-muted">{row.statement}</p>}
          {row.source?.reference && <p className="ag-muted br-source">{t('Source: {kind}, {reference}', { kind: row.source.kind, reference: row.source.reference })}</p>}
          {row.waiver && <p className="br-waiver">{t('Waived by {by}: {reason}', { by: row.waiver.by, reason: row.waiver.reason })}</p>}
          {row.applies_when?.length > 0 && <div className="br-when"><b>{t('Applies when')}</b><ul>{row.applies_when.map((item, index) => { const state = verdictOf(row.id)?.conditions?.find(entry => entry.number === index + 1); return <li key={index}>{item.text} {item.kind === 'check' && <small className="ag-muted">({item.evaluator} {OPS[item.op]} {item.limit ?? ''} {item.unit || ''})</small>} {state && <span className={`br-chip ${state.applies === true ? 'applies' : state.applies === false ? 'not-applies' : 'open'}`}>{state.applies === true ? 'yes' : state.applies === false ? 'no' : 'open'}</span>}
            {item.kind === 'person' && <> <button type="button" className="pr-link" disabled={busy} onClick={() => answer(row.id, index + 1, 'yes')}>{t('Yes')}</button> <button type="button" className="pr-link" disabled={busy} onClick={() => answer(row.id, index + 1, 'no')}>{t('No')}</button></>}</li>; })}</ul></div>}
          <Verdict row={verdictOf(row.id)} />
          <div className="br-buttons">
            {row.status !== 'agreed' && <button type="button" className="button" disabled={busy} onClick={() => post('/api/harness/requirement/decide', { id: row.id, status: 'agreed', by: 'You' }, `${row.id} agreed.`)}><CheckCircle2 size={14} /> {t('Agree')}</button>}
            {row.status !== 'waived' && <button type="button" className="button" disabled={busy} onClick={() => { const reason = window.prompt(`Why is ${row.id} set aside? The reason is kept with the brief.`); if (reason?.trim()) post('/api/harness/requirement/decide', { id: row.id, status: 'waived', by: 'You', reason }, `${row.id} waived.`); }}>{t('Waive…')}</button>}
            <button type="button" className="button" disabled={busy} onClick={() => setEditing(row)}><Pencil size={14} /> {t('Edit')}</button>
            <button type="button" className="button" disabled={busy} onClick={() => window.confirm(`Remove ${row.id}, ${row.title}?`) && post('/api/harness/requirement/remove', { id: row.id }, `${row.id} removed.`)}><Trash2 size={14} /> {t('Remove')}</button>
          </div></li>)}</ul>}
    </section>
    {signed?.baselines?.length > 0 && <details className="br-signed"><summary>{t('Signed baselines ({length})', { length: signed.baselines.length })}</summary>
      <ul className="br-lessons">{signed.baselines.map(row => <li key={row.n}>{row.damaged ? <><b>{t('Baseline {n}', { n: row.n })}</b> <small>{t('damaged: {damaged}', { damaged: row.damaged })}</small></> : <><b>{t('Baseline {n}', { n: row.n })}</b> {t('signed by')} {row.signed_by}, {String(row.signed_at).replace('T', ' ').slice(0, 16)} <small className="ag-muted">{row.source_path.split('/').pop()} at <code>{row.revision}</code>, {row.overall.replace('_', ' ')}{row.note ? `: ${row.note}` : ''}</small></>}</li>)}</ul>
      <p className="ag-muted">{t('Green means a tool checked a rule, not that the design is right.')} <InfoTip about="baselines">{t('The check was made on that revision. A signed baseline is never rewritten: signing again makes a new one.')}</InfoTip></p></details>}
    <div className="br-two">
      {[['assumptions', 'Assumptions', 'A', 'What was taken as given, for example “steel only”.'], ['questions', 'Open questions', 'Q', 'What is still undecided and may change a requirement.']].map(([key, heading, kind, hint]) => <section key={key}>
        <h3>{heading}</h3><ul className="br-notes">{brief[key].map(item => <li key={item.id}><span>{item.text}</span><button type="button" aria-label={t('Remove {text}', { text: item.text })} disabled={busy} onClick={() => saveList(key, brief[key].filter(row => row.id !== item.id))}><X size={13} /></button></li>)}
          {brief[key].length === 0 && <li className="ag-muted">{hint}</li>}</ul>
        <form className="ag-inline" onSubmit={event => { event.preventDefault(); addNote(key, kind); }}><input value={note === key ? text : ''} onFocus={() => setNote(key)} onChange={event => { setNote(key); setText(event.target.value); }} placeholder={t('Add to {value}…', { value: heading.toLowerCase() })} aria-label={t('Add to {heading}', { heading: heading })} />
          <button type="submit" className="button" aria-label={t('Add to {heading}', { heading: heading })} title={t('Add to {heading}', { heading: heading })} disabled={busy || note !== key || !text.trim()}><Plus size={14} /></button></form></section>)}
    </div>
    {report && <section aria-label={t('Evidence')}>
      <h3>{t('What was measured')} <small className="ag-muted">{t('{length} values', { length: report.results.length })}</small> <InfoTip about={t('the values')}>{t('Each number says which tool made it, on which revision of the model, with which settings. “Estimate” figures are indicative, never a quote.')}</InfoTip></h3>
      <table className="br-evidence"><thead><tr><th>{t('Quantity')}</th><th>{t('Value')}</th><th>{t('Range')}</th><th>{t('Tool')}</th><th>{t('Trust')}</th><th>{t('Took')}</th></tr></thead>
        <tbody>{report.results.map((row, index) => <tr key={index} className={row.status}><td>{row.quantity}</td>
          <td>{row.status !== 'ok' ? <i>{row.status.replace('_', ' ')}</i> : typeof row.value === 'boolean' ? String(row.value) : `${number(row.value)} ${row.unit}`}</td>
          <td>{row.low !== null && row.high !== null ? `${number(row.low)}–${number(row.high)}` : '—'}</td><td><code>{row.evaluator}</code> <small>v{row.provenance.version}</small></td>
          <td>{['rule', 'estimate', 'analytic', 'simulation'][row.fidelity]}</td><td>{row.provenance.seconds}s</td></tr>)}</tbody></table>
    </section>}
    <details className="br-tools" onToggle={event => event.currentTarget.open && loadCases()}><summary>{t('Load cases for structural checks')}{cases ? ` (${Object.keys(cases.cases).length})` : ''}</summary>
      <p className="ag-muted">{t('Where the frame is held and what it carries.')} <InfoTip about={t('load cases')}>{t('A load case says where a frame is held and what it carries, in metres and newtons. A requirement can then ask the Frame under load check for the largest stress, the deflection or the safety factor under a case, for example')} {'{'}{t('"case": "lift"')}{'}'}. Points can be anywhere on a member; fixity is fixed, pinned or a roller.</InfoTip></p>
      {cases && <ul className="br-notes">{Object.keys(cases.cases).map(name => <li key={name}><button type="button" className="pr-link" onClick={() => { setCaseName(name); setCaseText(JSON.stringify(cases.cases[name], null, 2)); }}>{name}</button><button type="button" aria-label={t('Remove load case {name}', { name: name })} onClick={() => removeCase(name)}><X size={13} /></button></li>)}{Object.keys(cases.cases).length === 0 && <li className="ag-muted">{t('None yet')}</li>}</ul>}
      <div className="ag-inline"><input value={caseName} onChange={event => setCaseName(event.target.value)} placeholder="lift" aria-label={t('Load case name')} /><button type="button" className="button" onClick={() => setCaseText(CASE_TEMPLATE)}>{t('Start from an example')}</button></div>
      <textarea className="br-case" rows={9} value={caseText} onChange={event => setCaseText(event.target.value)} spellCheck={false} aria-label={t('Load case as JSON')} placeholder={t('Choose a case, or start from an example')} />
      <div className="br-actions"><button type="button" className="button primary" disabled={!caseName.trim() || !caseText.trim()} onClick={saveCase}><Save size={14} /> {t('Save load case')}</button></div></details>
    <details className="br-tools" onToggle={event => event.currentTarget.open && loadRules()}><summary>{t('Rules the agent may not change')}{rules ? ` (${rules.protected.length} protected, ${rules.allow.length} allowed)` : ''}</summary>
      <p className="ag-muted">{t('Agents can read these, not change them.')} <InfoTip about={t('these rules')}>{t('These are yours. A step that touches a protected value is undone, and a clash you have allowed is not counted. Nothing the agent can call writes this page\'s rules.')}</InfoTip></p>
      <h4>{t('Protected values')} <InfoTip about={t('protected values')}>{t('A pattern over names in the model, such as')} <code>parameters.minBendRadius</code> or <code>hammer.sizeX</code>. With <code>forbid</code> {t('it refuses only those new values, for example')} <code>released</code>.</InfoTip></h4>
      <textarea className="br-case" rows={6} value={protText} onChange={event => setProtText(event.target.value)} spellCheck={false} aria-label={t('Protected values as JSON')} placeholder={PROTECTED_EXAMPLE} />
      <div className="ag-inline"><button type="button" className="button" onClick={() => setProtText(PROTECTED_EXAMPLE)}>{t('Start from an example')}</button></div>
      <h4>{t('Allowed engagements')}</h4>
      <p className="ag-muted">{t('Parts meant to overlap, such as a screw in a hole.')} <InfoTip about={t('allowed engagements')}>{t('Two part-name patterns and, optionally, the largest overlap allowed in cubic metres.')}</InfoTip></p>
      <textarea className="br-case" rows={6} value={allowText} onChange={event => setAllowText(event.target.value)} spellCheck={false} aria-label={t('Allowed engagements as JSON')} placeholder="[]" />
      <div className="ag-inline"><button type="button" className="button" onClick={() => setAllowText(ALLOW_EXAMPLE)}>{t('Start from an example')}</button></div>
      <div className="br-actions"><button type="button" className="button primary" disabled={!rules} onClick={saveRules}><Save size={14} /> {t('Save rules')}</button></div>
      <h4>{t('Rejected before')}{rules?.lessons?.length ? ` (${rules.lessons.length})` : ''}</h4>
      <p className="ag-muted">{t('What you asked agents not to propose again.')} <InfoTip about={t('rejected proposals')}>{t('What you chose to remember when you rejected a proposal. Agents are told, and a new proposal that touches the same things carries your reason. It persuades; it does not forbid. To forbid, use a protected value.')}</InfoTip></p>
      {rules?.lessons?.length ? <ul className="br-lessons">{rules.lessons.map(row => <li key={row.id}><b>{row.pattern}</b>{row.reason && <> <small>{t('because {reason}', { reason: row.reason })}</small></>} <small className="ag-muted">{row.by}{row.run ? t(', run {run}', { run: row.run }) : ''}{row.symbols?.length ? t(', about {value}', { value: row.symbols.slice(0, 3).join(', ') }) : ''}</small> <button type="button" className="pr-link" onClick={() => removeLesson(row.id)}>{t('Forget')}</button></li>)}</ul> : <p className="ag-muted">{t('Nothing yet. Reject a proposal and say what not to propose again.')}</p>}</details>
    <Sources project={project} setNotice={setNotice} setProblems={setProblems} />
    <AssertValue project={project} sourcePath={sourcePath} onDone={() => { setNotice?.('Recorded as asserted, with your name.'); loadHistory(); }} setProblems={setProblems} />
    <details className="br-tools" onToggle={event => event.currentTarget.open && loadHistory()}><summary>{t('History: what was measured, and when')}{history ? ` (${history.records.length} recent)` : ''}</summary>
      {!history ? <p className="ag-muted">{t('Reading the ledger…')}</p> : <>
        <p className="ag-muted">{history.chain.ok ? <>{t('Ledger intact (')}{history.chain.records} {t('records)')} <InfoTip about={t('the ledger')}>{t('Each record is chained to the one before, so an edit or a deletion would show here.')}</InfoTip></> : t('The ledger was changed after it was written, at {broken_at}: {reason}.', { broken_at: history.chain.broken_at, reason: history.chain.reason })}</p>
        {history.records.length === 0 ? <p className="ag-muted">{t('Nothing has been recorded yet. Verify the open model and its measurements and verdicts are kept here.')}</p> : <table className="br-evidence"><thead><tr><th>{t('When')}</th><th>{t('What')}</th><th>{t('Result')}</th><th>{t('Model')}</th><th>{t('Kind')}</th></tr></thead><tbody>
          {history.records.map(row => <tr key={row.id}><td>{row.at.replace('T', ' ').slice(0, 16)}</td><td><code>{row.quantity}</code></td>
            <td>{row.kind === 'verdict' ? <b>{VERDICT[row.verdict]}</b> : null} {typeof row.value === 'number' ? number(row.value) : row.value === null ? '' : String(row.value)} {row.unit}{history.known.find(item => item.id === row.id)?.stale ? <em className="br-stale"> {t('· out of date')}</em> : ''}</td>
            <td>{row.subject?.revision ? <code>{row.subject.revision.slice(0, 7)}</code> : ''}</td><td>{row.kind}</td></tr>)}</tbody></table>}</>}</details>
    <details className="br-tools"><summary>{t('What can measure things ({length} evaluators)', { length: data.evaluators.length })}</summary>
      <div className="ag-cards">{data.evaluators.map(item => <article key={item.id} className="ag-card"><h4>{item.label}</h4><code>{item.id}</code><p>{item.description}</p>
        <small>{t('Reports:')} {item.outputs.map(output => `${output.quantity}${output.unit ? ` (${output.unit})` : ''}`).join(', ')}</small><small>{t('Trust: {fidelity_name} · about {seconds}s', { fidelity_name: item.fidelity_name, seconds: item.cost.seconds })}</small></article>)}</div></details>
  </div>;
}
