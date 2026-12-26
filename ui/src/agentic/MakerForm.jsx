import React, { useEffect, useRef, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import './agentic.css';
import './agents.css';
import './proposals.css';
import { answersOf, chosenModel, keepModel, modelChoices, modelFields, MAKERS } from './makerModel.js';
import { everyWhileShown } from '../usePolling.js';
import { reveal } from '../reveal.js';

// New skill and New plugin: the person says what it should do, the model they pick asks what is missing and writes a draft, the Studio checks it
// (harness/skill_from_words.py, plugin_from_words.py), the person reads, changes, tries and saves it. Used on Agentic > Skills, Agentic > Plugins and
// as a card in the Chat. A draft is kept on the server until it is saved or discarded, so leaving the page loses nothing; no agent uses it before.
const post = (route, body) => api(route, { method: 'POST', body: JSON.stringify(body) });

/** The files of a draft, to read and change before saving; also used by Make a skill from runs. */
export function DraftFiles({ name, setName, files, setFiles, main }) {
  return <>
    {setName && <label className="ag-from-runs-name">Name <input value={name} onChange={event => setName(event.target.value.toLowerCase())} /></label>}
    {Object.keys(files).map(path => <details key={path} open={path === main}><summary><code>{path}</code></summary>
      <textarea className="ag-from-runs-file" aria-label={path} spellCheck={false} rows={path === main ? 18 : 10} value={files[path]}
        onChange={event => setFiles(current => ({ ...current, [path]: event.target.value }))} /></details>)}
  </>;
}

function ModelPick({ value, onChange, disabled }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    let live = true;
    Promise.all([api('/api/opencode').catch(() => null), api('/api/chat/model/models?base_url=http%3A%2F%2F127.0.0.1%3A11434').catch(() => null)])
      .then(([outside, local]) => { if (live) setRows(modelChoices(outside, local, value)); });
    return () => { live = false; };
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const groups = rows || modelChoices(null, null, value);
  return <label className="ag-maker-model">Model <select value={value} disabled={disabled} onChange={event => onChange(event.target.value)}>
    {groups.map(group => <optgroup key={group.label} label={group.label}>{group.rows.map(row => <option key={row.value} value={row.value}>{row.label}</option>)}</optgroup>)}
  </select></label>;
}

/** One question of the model's: its likely answers as buttons, and a box for any other. */
function Question({ row, value, onChange }) {
  return <div className="ag-question"><label><b>{row.question}</b>{row.why && <small className="ag-muted"> {row.why}</small>}
    <input value={value} onChange={event => onChange(event.target.value)} placeholder="Your answer, or leave it to the model" /></label>
    {row.options?.length > 0 && <div className="pr-row">{row.options.map(option => <button key={option} type="button" className={`ag-chip ${value === option ? 'on' : ''}`} aria-pressed={value === option}
      onClick={() => onChange(value === option ? '' : option)}>{option}</button>)}</div>}
  </div>;
}

const begun = new Set();   // the Chat cards that have started their model once: drawn again, a card does not start a second

/** `kind` 'skill' or 'plugin'. `words`: the description to begin with; `auto` (an id): write it at once, the person already sent it in the Chat; `draftId`:
 *  open a draft that is kept; `missingTool`: the note a skill is written for, marked resolved when the skill is saved. */
export default function MakerForm({ kind, project = '', words: given = '', auto = '', draftId = '', missingTool = null, inChat = false, onClose, onSaved, onDrafts }) {
  const text = MAKERS[kind];
  const [words, setWords] = useState(given), [model, setModel] = useState(chosenModel);
  const [job, setJob] = useState(null);       // { job, model, online, message, seconds, trying } while a model works
  const [questions, setQuestions] = useState([]), [answers, setAnswers] = useState({});
  const [draft, setDraft] = useState(null), [name, setName] = useState(''), [files, setFiles] = useState({});
  const [problems, setProblems] = useState([]), [notes, setNotes] = useState([]), [checkedAs, setCheckedAs] = useState('');
  const [task, setTask] = useState(''), [tried, setTried] = useState(null);
  const [saved, setSaved] = useState(null), [busy, setBusy] = useState(''), [error, setError] = useState('');
  const replaced = useRef('');   // the draft a new description is written for: dropped when the new one is in
  const box = useRef(null), alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => { if (!inChat) reveal(box.current, { block: 'nearest' }); }, [inChat, Boolean(draft)]);
  const act = (label, work) => { setBusy(label); setError(''); return work().catch(failure => setError(failure.message)).finally(() => { if (alive.current) setBusy(''); }); };
  const final = () => kind === 'skill' ? named(files, name) : files;
  const print = () => JSON.stringify(final()), where = draft?.project || project;
  const show = made => {
    if (replaced.current && replaced.current !== made.id) post('/api/harness/drafts/drop', { id: replaced.current }).catch(() => {});
    replaced.current = '';
    setDraft(made); setName(made.name); setFiles(made.files); setProblems(made.problems || []); setNotes(made.notes || []); setQuestions([]); setTried(null); setError('');
    setCheckedAs(JSON.stringify(kind === 'skill' ? named(made.files, made.name) : made.files));
    if (made.words && !words) setWords(made.words.split('\n\nAsked and answered:')[0]);
  };
  useEffect(() => { if (draftId) act('open', () => api(`/api/harness/drafts/read?id=${encodeURIComponent(draftId)}`).then(show)); }, [draftId]);   // eslint-disable-line react-hooks/exhaustive-deps
  const running = job?.job;
  useEffect(() => {
    if (!running) return undefined;
    let live = true;
    const look = () => api(`${text.route}?job=${encodeURIComponent(running)}`).then(state => {
      if (!live) return;
      if (state.status === 'done') {
        setJob(null);
        if (state.questions?.length) { setQuestions(state.questions); setAnswers({}); }
        else if (state.draft) { show(state.draft); onDrafts?.(state.draft.id); }
        else if (state.answer) setTried(current => ({ ...current, answer: state.answer }));
      } else if (state.status === 'failed') { setError(String(state.error || 'It stopped on an error.').replace("in the Chat's model menu", 'in the list')); setJob(null); }
      else if (state.status === 'cancelled') setJob(null);
      else setJob(now => now && { ...now, message: state.message, seconds: state.seconds });
    }).catch(failure => { if (live) { setError(failure.message); setJob(null); } });
    const stopTimer = everyWhileShown(look, 1000);   // not while the page is hidden (SPD-024)
    return () => { live = false; stopTimer(); };
  }, [running]);   // eslint-disable-line react-hooks/exhaustive-deps
  const write = given => act('write', async () => setJob(await post(`${text.route}/start`, { project, words, ...modelFields(model), ...(given ? { answers: given } : {}) })));
  useEffect(() => { if (auto && !begun.has(auto) && words.trim().length >= 15) { begun.add(auto); write(); } }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const check = async () => {
    const result = await post(`${text.route}/check`, { project: where, name, files: final() });
    if (result.files) setFiles(result.files);   // a plugin skill's example gets its measured volume written at its top
    setProblems(result.problems || []); setNotes(result.notes || []); setCheckedAs(result.files ? JSON.stringify(result.files) : print());
    return result.problems || [];
  };
  const save = () => act('save', async () => {
    if (print() !== checkedAs && (await check()).length) return;   // changed since it was checked: what is wrong is said before anything is saved; a second press saves it as it is
    const result = kind === 'skill' ? await post('/api/harness/skills/from-runs/save', { project: where, name, files: final(), draft: draft.id }) : await post('/api/plugins/from-words/save', { files: final(), draft: draft.id });
    if (missingTool) await api('/api/feedback/update', { method: 'POST', body: JSON.stringify({ id: missingTool.id, status: 'resolved', resolution: `The skill ${result.name} does this with the tools there are.` }) }).catch(() => {});
    window.dispatchEvent(new CustomEvent('mt-maker-saved', { detail: { kind, ...result } }));
    setSaved(result); onSaved?.(result);
  });
  const discard = () => act('drop', async () => { if (draft?.id) await post('/api/harness/drafts/drop', { id: draft.id }); setDraft(null); onDrafts?.(); onClose?.(); });
  const later = () => act('keep', async () => { if (draft.id && print() !== JSON.stringify(kind === 'skill' ? named(draft.files, draft.name) : draft.files)) await post('/api/harness/drafts/update', { id: draft.id, name, files: final(), problems }); onDrafts?.(); onClose(); });
  const attempt = () => act('try', async () => {
    const result = await post('/api/harness/skills/from-words/try', { project: where, name, files: final(), task, ...modelFields(model) });
    setTried({ picked: result.picked, skills: result.skills }); setJob({ ...result, trying: true });
  });
  const stop = () => act('stop', () => post(`${text.route}/stop`, { job: job.job }));
  const taken = print() === checkedAs && problems.some(row => /choose another name/.test(row));   // not a matter of opinion: it would take the place of the other one
  const working = job && <p className="ag-muted" role="status">{job.message || 'Waiting to start'} with {job.model}{job.online ? ' (online)' : ' (on this computer)'}{job.seconds ? ` · ${Math.round(job.seconds)} s` : ''}</p>;

  if (saved) return <div className="ag-from-runs ag-card ag-maker" ref={box} role="status">
    <h4>{text.saved(saved.name)}</h4>
    <p className="ag-muted">{text.next} <code>{saved.folder}</code></p>
    <div className="pr-row">{inChat && <button type="button" className="button" onClick={() => runAction(text.page)}>{text.open}</button>}
      {onClose && <button type="button" className="button" onClick={onClose}>Close</button>}</div></div>;
  return <div className="ag-from-runs ag-card ag-maker" ref={box} role="group" aria-label={text.title}>
    <h4>{text.title}</h4>
    {!draft ? <>
      <p className="ag-muted">{text.ask} <InfoTip about={text.about}>{text.info}</InfoTip></p>
      <textarea rows={5} className="ag-words" aria-label={text.ask} value={words} maxLength={4000} disabled={Boolean(job)} onChange={event => { setWords(event.target.value); setQuestions([]); }} placeholder={text.example} />
      {questions.length > 0 && <div className="ag-questions" role="group" aria-label="Questions first"><p><b>{questions.length === 1 ? 'One question first' : `${questions.length} questions first`}</b></p>
        {questions.map(row => <Question key={row.question} row={row} value={answers[row.question] || ''} onChange={value => setAnswers(current => ({ ...current, [row.question]: value }))} />)}</div>}
      {working}
      <div className="pr-row">
        {job ? <button type="button" className="button" onClick={stop}>Stop</button>
          : <button type="button" className="button primary" disabled={Boolean(busy) || words.trim().length < 15} onClick={() => write(questions.length ? answersOf(questions, answers) : null)}>{questions.length && !Object.values(answers).some(value => value.trim()) ? 'Write it anyway' : 'Write the draft'}</button>}
        {!job && onClose && <button type="button" className="button" onClick={onClose}>Cancel</button>}
        <ModelPick value={model} disabled={Boolean(job)} onChange={value => { setModel(value); keepModel(value); }} />
      </div>
    </> : <>
      <p className="ag-muted">Draft{draft.by && draft.by !== 'you' ? ` by ${draft.by}` : ''}. Read it, change what is wrong, then save: {text.until}.</p>
      {draft.near?.length > 0 && <p className="ag-muted">Skills that already fit part of this: {draft.near.map((row, index) => <React.Fragment key={row.name}>{index ? ', ' : ''}<span title={row.description}>{row.name}</span></React.Fragment>)}.</p>}
      {draft.assumed?.length > 0 && <div className="ag-muted"><b>Decided for you, check these</b><ul>{draft.assumed.map(row => <li key={row}>{row}</li>)}</ul></div>}
      {draft.left_out?.length > 0 && <p className="ag-muted">Left out because LOOM has no such thing: {draft.left_out.join(', ')}.</p>}
      {draft.stopped && <p className="ag-warning">The model stopped before it was done: {draft.stopped.replace("in the Chat's model menu", 'in the list')}</p>}
      {problems.length > 0 ? <div className="ag-warning" role="alert"><b>Still to fix</b><ul>{problems.map(row => <li key={row}>{row}</li>)}</ul></div>
        : <p className="ag-muted" role="status">Checked <InfoTip about="the check">{text.checked}</InfoTip></p>}
      {notes.length > 0 && <ul className="ag-muted">{notes.map(row => <li key={row}>{row}</li>)}</ul>}
      <DraftFiles name={name} setName={kind === 'skill' ? setName : null} files={files} setFiles={setFiles} main={text.main} />
      {kind === 'skill' && <div className="ag-try"><label><b>Try it on a task</b> <InfoTip about="trying a skill">Says which skill agents would pick for the task, and what the model would do with this one in hand. Nothing is built.</InfoTip>
        <input value={task} onChange={event => setTask(event.target.value)} placeholder="A task as you would ask it" onKeyDown={event => { if (event.key === 'Enter' && task.trim().length > 4 && !job && !busy) attempt(); }} /></label>
        <div className="pr-row">{job ? <button type="button" className="button" onClick={stop}>Stop</button> : <button type="button" className="button" disabled={Boolean(busy) || task.trim().length < 5} onClick={attempt}>Try it</button>}
          <ModelPick value={model} disabled={Boolean(job)} onChange={value => { setModel(value); keepModel(value); }} /></div>
        {tried && <p className={tried.picked ? 'ag-muted' : 'ag-warning'} role="status">{tried.picked ? 'Agents would pick this skill.' : `Agents would not pick it${tried.skills.length ? `: they would use ${tried.skills[0]}` : ': no skill fits the task'}.`}</p>}
        {working}
        {tried?.answer && <div className="ag-tried">{tried.answer}</div>}</div>}
      <div className="pr-row">
        <button type="button" className="button primary" disabled={Boolean(busy) || Boolean(job) || !name || taken} title={taken ? 'Choose another name first' : undefined} onClick={save}>{busy === 'save' ? 'Saving…' : problems.length && !taken && print() === checkedAs ? 'Save anyway' : text.save}</button>
        <button type="button" className="button" disabled={Boolean(busy) || Boolean(job)} onClick={() => act('check', check)}>{busy === 'check' ? 'Checking…' : 'Check again'}</button>
        <button type="button" className="button" disabled={Boolean(busy) || Boolean(job)} onClick={() => { replaced.current = draft.id || ''; setDraft(null); }}>Change the description</button>
        <button type="button" className="button" disabled={Boolean(busy) || Boolean(job)} onClick={discard}>Discard</button>
        {onClose && <button type="button" className="button" disabled={Boolean(busy)} onClick={later} title="Keeps the draft, with your changes, in the list">Keep for later</button>}
      </div>
    </>}
    {error && <p className="ag-warning" role="alert">{error}</p>}
  </div>;
}

/** The files with the name the person gave the skill, in every file that says it. */
export const named = (files, name) => ({ ...files, 'SKILL.md': (files['SKILL.md'] || '').replace(/^name: .*$/m, () => `name: ${name}`),
  ...Object.fromEntries(Object.entries(files).filter(([path]) => path.startsWith('evals/')).map(([path, text]) => [path, text.replace(/^(\s*"skill":\s*)"[^"]*"/m, (_, key) => `${key}"${name}"`)])) });

/** The drafts waiting for the person, by the form or by an agent. */
export function Drafts({ kind, project, version, open = '', onOpen }) {   // open: the one on screen already, left out
  const [all, setRows] = useState([]), rows = all.filter(row => row.id !== open);
  useEffect(() => {
    let live = true;
    const load = () => api(`/api/harness/drafts?kind=${kind}${kind === 'skill' ? `&project=${encodeURIComponent(project || '')}` : ''}`).then(result => { if (live) setRows(result.drafts || []); }).catch(() => {});
    load();
    window.addEventListener('mt-maker-saved', load);
    return () => { live = false; window.removeEventListener('mt-maker-saved', load); };
  }, [kind, project, version]);
  if (!rows.length) return null;
  return <div className="ag-missing ag-drafts"><h4 className="ag-group">Drafts to look at <small className="ag-muted">{rows.length}</small></h4>
    <ul>{rows.map(row => <li key={row.id}><span><b>{row.name}</b> <small className="ag-muted">{row.by === 'you' ? '' : `by ${row.by} · `}{String(row.created).slice(0, 10)}{row.problems ? ` · ${row.problems} to fix` : ''}</small></span>
      <button type="button" className="button" onClick={() => onOpen(row.id)}>Open the draft</button></li>)}</ul></div>;
}
