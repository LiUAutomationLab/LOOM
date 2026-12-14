import React, { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { ArrowUp, ArrowUpRight, Paperclip, Check, ChevronDown, ChevronRight, Code2, Copy, ArrowDown, Crosshair, FileText, Brain, Download, History, Maximize2, Mic, Minimize2, Share2, Pencil, Layers, Loader2, MessageSquare, Network, PanelRightOpen, Plus, RotateCcw, Search, Settings2, Sigma, Square, SquarePen, Trash2, X } from 'lucide-react';
import { api } from './model.js';
import { runAction } from './actions.js';
import { getSetting, subscribe as subscribeSettings, updateSetting } from './settings.js';
import ChatMarkdown from './chat/ChatMarkdown.jsx';
import { CHAT_ROOM_EVENT, chatRoom, setChatRoom } from './chat/chatRoom.js';
import { plainToolError } from './chat/toolErrors.js';
import { saidAbove } from './chat/proposalText.js';
import MtCode from './MtCode.jsx';
import ProposedStudy from './chat/ProposedStudy.jsx';
import DocumentCard from './chat/DocumentCard.jsx';
import { PlanCard, RequestCard } from './chat/GuidedPart.jsx';
import QuestionCard from './chat/QuestionCard.jsx';
import { FailedTries, groupFailed } from './chat/FailedTries.jsx';
import { Working } from './chat/Working.jsx';
import AnswerFeedback from './chat/AnswerFeedback.jsx';
import StepCards from './chat/StepCard.jsx';
import AnswerView from './chat/AnswerView.jsx';
import ModelMenu from './chat/ModelMenu.jsx';
import DrawingReview from './chat/DrawingReview.jsx';
import { getJobs, subscribe as subscribeSteps, start as startStep } from './chat/stepRebuild.js';
import { getTasks, subscribe as subscribeTasks, stepTasks } from './chat/tasks.js';
import { greeting, scrollBehavior, starterQuestions } from './chat/welcome.js';
import NameAsk, { firstName, usePersonName } from './chat/NameAsk.jsx';
import HistoryPop from './chat/HistoryPop.jsx';
import ProjectNotes from './chat/ProjectNotes.jsx';
import AnswerSources, { answerLinks, goToName } from './chat/AnswerSources.jsx';
import { sourceNames, sourcesOf } from './chat/citations.js';
import { chatMarkdown, chatPage, fileNameFor, saveText } from './chat/exportChat.js';
import { ACCEPT, MAX_IMAGES, fileData, kindOf, pictureData } from './chat/attachments.js';
import './chat/chatCards.css';
import './chat/chatPanel.css';

function GroupBetweenEvidence({ result, payload, stale, onInsertDraft }) {
  const group = result.group_between;
  const suggestion = group.suggestion;
  const [alias, setAlias] = useState(suggestion?.alias || '');
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!suggestion || suggestion.existing_instance) return null;
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    try {
      setPreview(await api('/api/construction/group-between/preview', { method: 'POST', body: JSON.stringify({
        project: payload.project, source_path: payload.source_path, source: payload.source,
        template_path: result.methods[0].source_path, providers: suggestion.providers, alias
      }) }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="chat-methods chat-construction">
    <div className="chat-match"><strong>{group.requested[0]} → {group.requested[1]}</strong>
      <p>{result.methods[0].qualified_name}</p>
      <dl>{Object.entries(suggestion.bindings).map(([port, value]) =>
        <React.Fragment key={port}><dt>{port}</dt><dd><code>{value}</code></dd></React.Fragment>)}</dl>
    </div>
    <div className="chat-construction-fields"><label>Instance <input value={alias} onChange={event => { setAlias(event.target.value); setPreview(null); }} /></label></div>
    <p className="chat-hint">The preview checks four connecting lines and adds missing ribs and outputs to the production assembly when its existing group can identify it.</p>
    {error && <p className="chat-error" role="alert">{error}</p>}
    <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview group between ribs'}</button>
    {preview && <div className="chat-construction-preview"><MtCode text={preview.block} />
      <p>Compiled · {preview.verification.added_lines} new lines · existing wireframe preserved{preview.assembly_membership_added ? ' · ' + preview.assembly_members_added.length + ' assembly members added' : ' · no production assembly identified'}</p>
      <button className="button primary" disabled={stale || busy} onClick={() => onInsertDraft?.(preview)}>Add to MT draft</button>
    </div>}
  </div>;
}

function ConstructionEvidence({ result, payload, stale, onInsertDraft }) {
  const suggestion = result.suggestion;
  const [alias, setAlias] = useState(suggestion?.alias || '');
  const [label, setLabel] = useState(suggestion?.label || '');
  const [bindings, setBindings] = useState(suggestion?.bindings || {});
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!suggestion) return <p className="chat-hint">Select an existing instance of this method to copy its bindings.</p>;
  const update = (port, value) => { setBindings(current => ({ ...current, [port]: value })); setPreview(null); };
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    try {
      setPreview(await api('/api/construction/preview', { method: 'POST', body: JSON.stringify({
        project: payload.project, source_path: payload.source_path, source: payload.source,
        target_symbol: suggestion.source_symbol, alias, label, bindings
      }) }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="chat-methods chat-construction">
    <details className="chat-match"><summary>Existing {result.instances.length} instances <span>{result.methods[0]?.qualified_name}</span></summary>
      {result.instances.map(instance => <div className="chat-construction-instance" key={instance.symbol}>
        <strong>{instance.label}</strong><code>{instance.symbol}</code><span>{instance.bindings.ox || Object.entries(instance.bindings).find(([key]) => key.startsWith('o'))?.[1]}</span>
      </div>)}
      <p>Target bindings</p><dl>{Object.entries(result.instances.find(item => item.symbol === suggestion.source_symbol)?.bindings || {}).map(([port, value]) =>
        <React.Fragment key={port}><dt>{port}</dt><dd><code>{value}</code></dd></React.Fragment>)}</dl>
      <p className="chat-hint">Configuration: {suggestion.configuration_parameters.join(', ') || 'none'}. Existing connections: {result.instances.find(item => item.symbol === suggestion.source_symbol)?.consumers.join(', ') || 'none'}.</p>
    </details>
    <div className="chat-construction-fields"><label>Instance <input value={alias} onChange={event => { setAlias(event.target.value); setPreview(null); }} /></label>
      <label>Label <input value={label} onChange={event => { setLabel(event.target.value); setPreview(null); }} /></label>
      {Object.entries(bindings).map(([port, value]) => <label key={port}>{port}<input value={value} onChange={event => update(port, event.target.value)} /></label>)}
    </div>
    <p className="chat-hint">Only the profile is copied. Rails and assembly membership are unchanged.</p>
    {error && <p className="chat-error" role="alert">{error}</p>}
    <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview new instance'}</button>
    {preview && <div className="chat-construction-preview"><MtCode text={preview.block} />
      <p>Compiled · {preview.verification.added_points} new points · {preview.verification.added_lines} new lines · existing wireframe preserved</p>
      <button className="button primary" disabled={stale || busy} onClick={() => onInsertDraft?.(preview)}>Add to MT draft</button>
    </div>}
  </div>;
}

function ClarificationEvidence({ result, selectedSymbols, geometryItems, onRemoveSymbol, onClearSymbols, onClarify, canSend, stale }) {
  const method = result.methods.length === 1 ? result.methods[0] : null;
  const candidates = new Map(geometryItems.map(item => [item.symbol, item]));
  const selected = selectedSymbols.filter(symbol => candidates.has(symbol));
  return <div className="chat-methods chat-clarification">
    {method && <p><strong>{method.qualified_name}</strong> · {(method.signature.outputs || [method.signature.output]).filter(Boolean).map(port => `${port.name}: ${port.type}`).join(', ') || 'Method output'}</p>}
    <p>{result.candidate_count} existing geometry elements in this MT file.</p>
    <div className="chat-selected-heading"><strong>Selected geometry</strong>
      {selected.length > 0 && <button className="icon-button" title="Clear geometry selection" aria-label="Clear geometry selection" onClick={onClearSymbols}><X size={14} /></button>}</div>
    {selected.length ? <ol className="chat-selected-list">{selected.map(symbol => <li key={symbol}>
      <span><strong>{candidates.get(symbol).label}</strong><small>{candidates.get(symbol).type} · {symbol}</small></span>
      <button className="icon-button" title={`Remove ${symbol} from selection`} aria-label={`Remove ${symbol} from selection`} onClick={() => onRemoveSymbol(symbol)}><X size={13} /></button>
    </li>)}</ol> : <p className="chat-hint">Click points or lines in 3D, Node, or the current-MT knowledge graph.</p>}
    <button className="button" disabled={!canSend || stale || !selected.length} onClick={onClarify}>
      <Crosshair size={14} />{result.requested_operation === 'add' ? 'Review placement reference' : 'Review selected geometry'}
    </button>
    {result.selected && <details className="chat-match"><summary>References to {result.selected.display_name}</summary>
      {result.selected_consumers.length ? <ul>{result.selected_consumers.map((item, index) =>
        <li key={`${item.symbol}:${item.slot}:${index}`}><code>{item.symbol}</code> · {item.slot}</li>)}</ul>
        : <p>No referring bindings found in this indexed snapshot.</p>}
      {result.consumer_count > result.selected_consumers.length && <p>Showing the first {result.selected_consumers.length} of {result.consumer_count} bindings.</p>}
    </details>}
  </div>;
}

function CompletionEvidence({ result, selectedSymbols, onUseLoop, onInsertDraft, onProfileFocus, payload, sourceHash, stale }) {
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const selectionKey = selectedSymbols.join('|');
  useEffect(() => { setPreview(null); setError(''); onProfileFocus?.(null); }, [selectionKey, payload.source]);
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    try {
      setPreview(await api('/api/profile-replacement/preview', { method: 'POST', body: JSON.stringify({
        project: payload.project, source_path: payload.source_path, source: payload.source,
        source_hash: result.source_hash, selected_symbols: selectedSymbols
      }) }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="chat-methods chat-completion">
    {result.candidates.map((candidate, index) => {
      const members = [...candidate.lines, ...candidate.points];
      const allSelected = selectedSymbols.length === members.length && members.every(symbol => selectedSymbols.includes(symbol));
      return <article className="chat-match" key={candidate.lines.join(':')}>
      <strong>{result.selection_status === 'complete' ? 'Complete boundary' : `Profile loop ${index + 1}`}</strong>
      <span>{candidate.lines.length} lines · {candidate.points.length} points</span>
      <p>Selected here: {[...candidate.matched_lines, ...candidate.matched_points].map(value => value.replace('geometry.', '')).join(', ')}</p>
      {candidate.inferred_points.length > 0 && <p>Points from selected lines: {candidate.inferred_points.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {candidate.missing_lines.length > 0 && <p>Suggested lines: {candidate.missing_lines.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {candidate.missing_points.length > 0 && <p>Suggested points: {candidate.missing_points.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {!candidate.missing_lines.length && !candidate.missing_points.length && <p>No boundary members are missing.</p>}
      {candidate.outside_selection.length > 0 && <p>Outside this loop: {candidate.outside_selection.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {(candidate.missing_lines.length > 0 || candidate.missing_points.length > 0) && <details><summary>Producer dependencies</summary><ul>{[...candidate.missing_lines, ...candidate.missing_points].map(symbol =>
        <li key={symbol}><code>{symbol}</code> ← {[...(result.dependencies[symbol]?.inputs || []), ...(result.dependencies[symbol]?.references || [])].join(', ') || 'No indexed inputs'}</li>)}</ul></details>}
      {allSelected ? <div className="chat-completion-actions"><p className="chat-selection-confirmation" role="status">{members.length} loop members selected for review. MT source unchanged.</p>
        <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview RectangleProfile2 replacement'}</button></div>
        : <button className="button" disabled={stale} onClick={() => onUseLoop(candidate)}>Select all loop members</button>}
    </article>; })}
    {error && <p className="chat-error" role="alert">{error}</p>}
    {preview && <section className="chat-profile-plan" aria-label="RectangleProfile2 replacement preview">
      <strong>{preview.label} · {preview.plane} plane</strong>
      <p>The 3D line geometry is unchanged in {preview.verification.parameter_cases.length} parameter cases. Four template corner points coincide with the preserved originals.</p>
      <ol>{preview.steps.map((step, index) => <li key={step.id} onMouseEnter={() => onProfileFocus?.(step)} onMouseLeave={() => onProfileFocus?.(null)}>
        <span>{index + 1}</span><div><strong>{step.title}</strong><small>{step.detail}</small></div>
      </li>)}</ol>
      <details><summary>Bindings and exact MT diff</summary><dl>{Object.entries(preview.bindings).map(([port, value]) =>
        <React.Fragment key={port}><dt>{port}</dt><dd><code>{value}</code></dd></React.Fragment>)}</dl>
        <pre>{preview.diff}</pre></details>
      <p>Existing lines redirected: {Object.entries(preview.output_map).map(([old, replacement]) => `${old} → ${replacement}`).join('; ')}.</p>
      <button className="button primary" disabled={stale || busy || preview.source_hash !== sourceHash}
        onClick={() => { onProfileFocus?.(null); onInsertDraft?.(preview); }}>Add verified replacement to MT draft</button>
    </section>}
    {result.candidate_count > result.candidates.length && <p className="chat-hint">Showing {result.candidates.length} of {result.candidate_count} possible loops.</p>}
  </div>;
}

const MEASURES = [['volume_mm3', 'Volume', value => `${(value / 1e6).toLocaleString(undefined, { maximumFractionDigits: 3 })} L`],
  ['bodies', 'Solids', value => String(value)], ['holes', 'Round holes', value => String(value)],
  ['box_mm', 'Size', box => box ? [0, 1, 2].map(i => Math.round((box[i + 3] - box[i]) * 10) / 10).join(' × ') + ' mm' : '']];

/** A change the assistant proposed as MT text: checked, built and measured by the server, with the app commands it amounts to.
 *  Nothing is written until Apply puts it in the unsaved draft (saved as usual, or undone in the editor). */
/** The change in a line: "+1 round hole · volume −3.2 cm³ · size 60 × 28 × 75 mm". */
export function changeLine(before, after) {
  if (!after) return '';
  if (!before) return 'New part';
  const out = [], holes = (after.holes ?? 0) - (before.holes ?? 0), bodies = (after.bodies ?? 0) - (before.bodies ?? 0);
  if (holes) out.push(`${holes > 0 ? '+' : '−'}${Math.abs(holes)} round hole${Math.abs(holes) === 1 ? '' : 's'}`);
  if (bodies) out.push(`${bodies > 0 ? '+' : '−'}${Math.abs(bodies)} solid${Math.abs(bodies) === 1 ? '' : 's'}`);
  const volume = ((after.volume_mm3 ?? 0) - (before.volume_mm3 ?? 0)) / 1000;
  if (Math.abs(volume) >= 0.001) out.push(`volume ${volume > 0 ? '+' : '−'}${Math.abs(volume).toLocaleString(undefined, { maximumFractionDigits: 2 })} cm³`);
  const size = box => box ? [0, 1, 2].map(i => Math.round((box[i + 3] - box[i]) * 10) / 10).join(' × ') : '';
  if (size(before.box_mm) !== size(after.box_mm)) out.push(`size ${size(after.box_mm)} mm`);
  return out.length ? out.join(' · ') : 'No measurable change (volume, size, holes and solids as before)';
}

const sameText = (a, b) => String(a || '').replace(/\r\n/g, '\n').trim() === String(b || '').replace(/\r\n/g, '\n').trim();

// A Chat change is kept as a run beside the agents' (harness/runs, kind 'chat'): applying it here marks that run merged, and a change that
// failed can be handed to an agent run, which continues from it (resume). Both show on Agents > Proposals and Missions.
const markApplied = (run, auto = false) => run && api('/api/harness/runs/chat-applied', { method: 'POST', body: JSON.stringify({ project: run.project, id: run.id, by: 'You', auto }) }).catch(() => {});
const openProposals = () => runAction('agentic:proposals');

function HandToAgent({ run }) {
  const [state, setState] = useState(''), [problem, setProblem] = useState('');
  if (!run) return null;
  const start = async () => {
    setState('starting'); setProblem('');
    try {
      await api('/api/harness/runs/resume', { method: 'POST', body: JSON.stringify({ project: run.project, id: run.id, carry: true, model: getSetting('assistant.agentModel') || '' }) });
      setState('started');
    } catch (failure) { setState(''); setProblem(failure.message); }
  };
  return <div className="mtc-proposal-actions">
    {state === 'started' ? <><span className="chat-hint">An agent run is working on it.</span><button type="button" className="button" onClick={openProposals}>Open Proposals</button></>
      : <button type="button" className="button" disabled={state === 'starting'} onClick={start}
        title="Start an agent run on this ask: it works on a draft with the Studio's own commands, checks itself against the Brief and comes back on Agents > Proposals">
        {state === 'starting' ? 'Starting…' : 'Hand to an agent'}</button>}
    {problem && <p className="chat-error" role="alert">{problem}</p>}
  </div>;
}

function EditProposal({ result: proposed, reply = '', stale, onInsertDraft, sourcePath, autoApplied, always, onAlways, payload }) {
  const [result, setResult] = useState(proposed);   // a drawing answer rebuilds the part: the card then shows the new proposal
  const [applied, setApplied] = useState(Boolean(autoApplied));
  const [previous, setPrevious] = useState(autoApplied ? null : undefined);   // the draft before Apply: what Undo puts back
  const apply = async () => { const was = payload?.source ?? null; if (await onInsertDraft?.({ proposed_source: result.proposed_source, label: result.label || 'Proposed change' }) === false) return; setPrevious(was); setApplied(true); markApplied(result.run); };
  const canUndo = applied && previous != null && sameText(payload?.source, result.proposed_source);
  const undo = () => { onInsertDraft?.({ proposed_source: previous, label: `Undo of “${result.label || 'the change'}”`, undo: true }); setApplied(false); setPrevious(undefined); };
  const pointAtFix = () => window.dispatchEvent(new CustomEvent('mt-chat-point-fix'));
  // a whole new part can also be saved as a file of its own in this project, named as the assistant named it (editable)
  const project = String(sourcePath || '').startsWith('User Library/') ? sourcePath.split('/')[1] : '';
  const [partName, setPartName] = useState(result.suggested_name || '');
  const [saving, setSaving] = useState(false), [savedAs, setSavedAs] = useState(''), [saveError, setSaveError] = useState('');
  const saveAsPart = async () => {
    const name = partName.trim();
    if (!/^[A-Za-z_]\w*$/.test(name)) { setSaveError('A part name is letters, digits and _, starting with a letter.'); return; }
    setSaving(true); setSaveError('');
    try {
      const path = `User Library/${project}/${name}.mt`;
      const source = result.proposed_source.replace(/^(\s*MT\s+)[A-Za-z_]\w*/, `$1${name}`);
      const created = await api('/api/library/create', { method: 'POST', body: JSON.stringify({ source_path: path, source }) });
      const opened = created.entry?.source_path || path;
      setSavedAs(opened);
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: opened } }));
      window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: opened, created: true } }));
    } catch (failure) { setSaveError(failure.message); }
    finally { setSaving(false); }
  };
  if (!result.ok) return <div className="chat-methods mtc-proposal failed" role="group" aria-label="Proposed change that failed its checks">
    <p><X size={13} aria-hidden="true" /> <strong>The change did not pass its checks</strong></p>
    <ul>{(result.problems || []).map((problem, i) => <li key={i}>{problem}</li>)}</ul>
    <HandToAgent run={result.run} />
  </div>;
  const before = result.before || {}, after = result.after || {};
  const rows = MEASURES.map(([key, label, show]) => {
    const was = before[key] != null ? show(before[key]) : '', now = after[key] != null ? show(after[key]) : '';
    return { key, label, was, now, changed: was !== now };
  }).filter(row => row.now);
  return <div className="chat-methods mtc-proposal" role="group" aria-label="Proposed change">
    <p className="mtc-proposal-head"><Check size={13} aria-hidden="true" /><strong>{saidAbove(reply, result.summary) ? 'Proposed change' : result.summary}</strong></p>
    {result.before !== undefined && <p className="mtc-proposal-delta">{changeLine(result.before, result.after)}</p>}
    {(result.guards || []).map((row, i) => <p key={i} className="chat-hint mtc-guard" role="note"><strong>Check first:</strong> {row.message}</p>)}
    {result.drawing && <DrawingReview review={result.drawing} payload={payload} onRebuilt={next => { setResult(next); setApplied(false); setPrevious(undefined); }} />}
    <p className="chat-hint">Built and measured{result.replayable ? ` · ${result.steps.length} app command${result.steps.length === 1 ? '' : 's'}` : ''}. Nothing is saved until you apply and save.</p>
    {result.steps?.length > 0 && <ol className="mtc-proposal-steps">{result.steps.map((step, i) => <li key={i}>{step}</li>)}</ol>}
    <dl className="mtc-proposal-measures">{rows.map(row => <React.Fragment key={row.key}><dt>{row.label}</dt>
      <dd className={row.changed ? 'changed' : ''}>{row.changed && row.was ? <><s>{row.was}</s> → </> : null}{row.now}</dd></React.Fragment>)}</dl>
    {(result.notes || []).length > 0 && <p className="chat-hint">{result.notes.join(' ')}</p>}
    {result.run && <p className="chat-hint">Kept with the project's agent runs: <button type="button" className="mtc-link" onClick={openProposals}>Agents › Proposals</button></p>}
    <details><summary>Exact MT change</summary><pre className="mtc-diff">{result.diff}</pre></details>
    {stale && !applied && <p className="chat-hint">The model changed since this was proposed. Ask again to propose it on the current model.</p>}
    <div className="mtc-proposal-actions">
      <button type="button" className="button primary" disabled={stale || applied} onClick={apply}>
        {applied ? <><Check size={14} /> {autoApplied ? 'Applied automatically' : 'Applied to draft'}</> : result.kind === 'file' ? 'Replace this file’s draft' : 'Apply to draft'}</button>
      {result.kind !== 'file' && !applied && !always && onAlways && <button type="button" className="button" disabled={stale}
        title="Apply this change, and put every later change that passes every check in the draft without asking (change it by the Chat box)"
        onClick={() => { onAlways(); apply(); }}>Always put them in the draft</button>}
      {applied && previous != null && <button type="button" className="button" disabled={!canUndo} onClick={undo}
        title={canUndo ? 'Put the draft back as it was before this change' : 'The draft was changed after this was applied: undo in the editor instead'}><RotateCcw size={14} /> Undo</button>}
      {applied && <button type="button" className="button" onClick={pointAtFix} title="Click the face, edge or corner that is wrong, then say what it should be">
        <Crosshair size={14} /> Point at what’s wrong</button>}
    </div>
    {autoApplied && <p className="chat-hint">Put in the unsaved draft because changes are applied to the draft automatically. Undo it in the editor, or choose Ask before applying by the Chat box.</p>}
    {result.kind === 'file' && project && <div className="mtc-proposal-actions mtc-proposal-new">
      <label><span>New part</span><input aria-label="New part name" value={partName} spellCheck={false} disabled={Boolean(savedAs)}
        onChange={event => { setPartName(event.target.value); setSaveError(''); }} placeholder="PartName" /></label>
      <button type="button" className="button" disabled={saving || Boolean(savedAs) || !partName.trim()} onClick={saveAsPart}>
        {savedAs ? <><Check size={14} /> Saved and opened</> : saving ? 'Saving…' : 'Save as new part'}</button>
    </div>}
    {savedAs && <p className="chat-hint">Saved as {savedAs}.</p>}
    {saveError && <p className="chat-error" role="alert">{saveError}</p>}
  </div>;
}

function Evidence({ observation, question, reply, resolvePick, answered, onAsk, onDraftText, selectedSymbols, geometryItems, onRemoveSymbol, onClearSymbols, onUseLoop, onClarify, canSend, onPreview, onLocateReuse, onInsertDraft, onProfileFocus, previewBusy, sourceHash, stale, payload, autoApplied, always, onAlways }) {
  const { skill, result } = observation;
  if (result.error) return <p className="chat-error">{plainToolError(observation.label || skill, result.error)}</p>;
  if (skill === 'ask_person') return <QuestionCard result={result} canSend={canSend} onAsk={onAsk} resolvePick={resolvePick} answered={answered} />;
  if (skill === 'understand_request') return <RequestCard result={result} canSend={canSend} onAsk={onAsk} payload={payload} />;
  if (skill === 'plan_part') return <PlanCard result={result} payload={payload} canSend={canSend} onAsk={onAsk} onInsertDraft={onInsertDraft} onDraftText={onDraftText} />;
  if (skill === 'propose_edit') return <EditProposal result={result} reply={reply} stale={stale} onInsertDraft={onInsertDraft} sourcePath={payload.source_path} autoApplied={autoApplied} always={always} onAlways={onAlways} payload={payload} />;
  if (skill === 'propose_optimisation') return <ProposedStudy result={result} sourcePath={payload.source_path} stale={stale} />;
  if (skill.startsWith('doc_')) return <DocumentCard skill={skill} result={result} />;   // documents the assistant read, and its plans
  if (skill === 'match_group') return <div className="chat-matches">
    {(result.existing_instance_providers || []).length > 0 && <div className="chat-existing"><strong>Already in this model</strong>
      {result.existing_instance_providers.map(row => <div key={row.instance}><span>{row.instance.replace('geometry.', '')}<small>{row.providers.map(value => value.replace('geometry.', '')).join(' → ')}</small></span>
        <button className="icon-button" title={`Locate ${row.instance} in node modeller`} aria-label={`Locate ${row.instance} in node modeller`} disabled={stale} onClick={() => onLocateReuse?.(row.instance.replace('geometry.', ''), 'nodes')}><Network size={14} /></button>
        <button className="icon-button" title={`Locate ${row.instance} in MT source`} aria-label={`Locate ${row.instance} in MT source`} disabled={stale} onClick={() => onLocateReuse?.(row.instance.replace('geometry.', ''), 'source')}><Code2 size={14} /></button></div>)}</div>}
    {result.candidates.map(candidate => <article className="chat-match" key={candidate.candidate_id}>
      <strong>{candidate.providers.map(value => value.replace('geometry.', '')).join(' → ')}</strong>
      <span>{candidate.output_map.length} rails · {new Set(candidate.output_map.flatMap(output => output.consumers.map(consumer => consumer.target))).size} consumer</span>
      <button className="button chat-preview-button" disabled={stale || previewBusy} onClick={() => onPreview(result, candidate)}>{previewBusy ? 'Preparing…' : 'Preview plan'}</button>
    </article>)}
  </div>;
  if (skill === 'find_producers') return <div className="chat-methods">{result.methods.map(method => <details className="chat-match" key={method.qualified_name}>
    <summary>{method.qualified_name} <span>{method.execution_support || 'Definition only'}</span></summary>
    <p>{method.source_path}</p>
    <ul>{method.inputs.map(input => <li key={input.symbol_path}><code>{input.symbol_path.replace('methodSignature.', '')}</code>: {input.mt_type}{input.optional ? ' (optional)' : ''}
      {input.direction === 'Input' && result.prerequisites[input.mt_type] && <span> · Producers: {result.prerequisites[input.mt_type].map(row => row.qualified_name).join(', ')}</span>}
    </li>)}</ul>
    {method.runtime_requirements.map((requirement, index) => <p key={index}>{requirement.display_name}</p>)}
  </details>)}<p className="chat-hint">{result.limitation}{result.truncated ? ' Results are limited; narrow the requested type for further review.' : ''}</p></div>;
  if (skill === 'plan_construction') return result.group_between
    ? <GroupBetweenEvidence result={result} payload={payload} stale={stale} onInsertDraft={onInsertDraft} />
    : <ConstructionEvidence result={result} payload={payload} stale={stale} onInsertDraft={onInsertDraft} />;
  if (skill === 'clarify_geometry') return <ClarificationEvidence result={result} selectedSymbols={selectedSymbols}
    geometryItems={geometryItems} onRemoveSymbol={onRemoveSymbol} onClearSymbols={onClearSymbols} canSend={canSend} stale={stale}
    onClarify={() => onClarify(question, result.requested_operation === 'replace_existing' ? 'complete' : 'clarify')} />;
  if (skill === 'trace_geometry_completion') return <CompletionEvidence result={result} selectedSymbols={selectedSymbols} onUseLoop={onUseLoop}
    onInsertDraft={onInsertDraft} onProfileFocus={onProfileFocus} payload={payload} sourceHash={sourceHash} stale={stale} />;
  return <details className="chat-raw"><summary>Model objects and connections{result.truncated ? ' (limited view)' : ''}</summary>
    <pre>{JSON.stringify({ objects: result.objects, parameters: result.parameters, connections: result.connections }, null, 2)}</pre>
  </details>;
}

// the skills whose results are cards of their own under an answer; every other observation (the model inspection) is a step, shown inside the steps
const CARD_SKILLS = new Set(['ask_person', 'understand_request', 'plan_part', 'propose_edit', 'propose_optimisation', 'match_group', 'find_producers', 'plan_construction', 'clarify_geometry', 'trace_geometry_completion']);
/** One line for a folded card: what it was about, in the words its head shows. */
function cardTitle({ skill, result = {} }) {
  if (skill === 'plan_part') return `${result.title || 'Part'} · plan`;
  if (skill === 'understand_request') return `${result.record?.subject || 'Request'} · ${(result.questions || []).length ? 'questions' : 'request'}`;
  if (skill === 'propose_edit') return result.title || 'Proposed change';
  if (skill === 'propose_optimisation') return 'Proposed study';
  if (skill === 'ask_person') return `${(result.questions || []).length} question${(result.questions || []).length === 1 ? '' : 's'} for you`;
  if (skill.startsWith('doc_')) return 'Document';
  return skill.replace(/_/g, ' ');
}

const isCard = skill => CARD_SKILLS.has(skill) || skill.startsWith('doc_');
/** While an answer streams, its edit blocks (SEARCH / REPLACE) are shown as one line: the checked change arrives as a card. */
const hideEditBlocks = text => {
  const shown = text.replace(/<{5,9}\s*SEARCH[\s\S]*?>{5,9}\s*REPLACE/g, '').replace(/<{5,9}\s*SEARCH[\s\S]*$/, '');
  return shown === text ? text : `${shown.replace(/```[a-z-]*\s*$/i, '').trim()}\n\n_Writing the change…_`;
};
const shortSymbol = symbol => String(symbol || '').split('.').pop();

/** Copy the reply, with a tick for a moment after. */
function CopyButton({ text }) {
  const [done, setDone] = useState(false);
  return <button type="button" className="mtc-tool" title={done ? 'Copied' : 'Copy'} aria-label="Copy answer"
    onClick={() => navigator.clipboard?.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1400); }).catch(() => {})}>
    {done ? <Check size={14} /> : <Copy size={14} />}</button>;
}

/** Read a streamed chat turn (one JSON object per line): events go to onEvent, the saved reply is returned. */
async function streamChat(body, signal, onEvent) {
  const response = await fetch('/api/chat/message/stream', { method: 'POST', body: JSON.stringify(body), signal,
    headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' } });
  if (!response.ok || !response.body) {
    const value = await response.json().catch(() => ({}));
    throw new Error(value.error || `Request failed (${response.status})`);
  }
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let buffer = '', final = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let end;
    while ((end = buffer.indexOf('\n')) >= 0) {
      const line = buffer.slice(0, end).trim(); buffer = buffer.slice(end + 1);
      if (!line) continue;
      const event = JSON.parse(line);
      if (event.type === 'done') final = event.response;
      else if (event.type === 'error') throw new Error(event.error);
      else onEvent(event);
    }
  }
  if (!final) throw new Error('The answer stopped before it was finished. Try again.');
  return final;
}

export default function ChatPanel({ visible, compact = false, workspace, sourcePath, source, selectedSymbol, blocked, onShowObject,
  onSelectSymbol, onGeometrySelectionChange, geometryItems = [], reusePlan, onReusePlan, onReuseStep, onReuseApplied, onReuseUndone, onLocateReuse, onInsertDraft, onProfileFocus, moduleOfObject }) {
  const fileProject = sourcePath.startsWith('User Library/') ? sourcePath.split('/')[1] : '';
  const [room, setRoom] = useState(() => chatRoom.on);   // "More room": shared by every open file's chat (one dock, one ribbon)
  useEffect(() => { const follow = event => setRoom(Boolean(event.detail?.on)); window.addEventListener(CHAT_ROOM_EVENT, follow); return () => window.removeEventListener(CHAT_ROOM_EVENT, follow); }, []);
  const [status, setStatus] = useState(null), [project, setProject] = useState(fileProject);
  const [context, setContext] = useState(null), [template, setTemplate] = useState('');
  const [turns, setTurns] = useState([]), [threads, setThreads] = useState([]), [threadId, setThreadId] = useState(null);
  const [text, setText] = useState(''), [pending, setPending] = useState(false), [loading, setLoading] = useState(false);
  const [live, setLive] = useState(null);   // the turn on its way: { question, steps, text, status, started }
  const [restoring, setRestoring] = useState(false);
  const [error, setError] = useState(''), [contextError, setContextError] = useState('');
  const [outputType, setOutputType] = useState('Line');
  const [selectedSymbols, setSelectedSymbols] = useState([]);
  const [selectionActive, setSelectionActive] = useState(false);
  useEffect(() => { onGeometrySelectionChange?.(selectionActive ? selectedSymbols : []); }, [selectionActive, selectedSymbols, onGeometrySelectionChange]);
  const [unfolded, setUnfolded] = useState(() => new Set());   // older answers whose cards were opened again (thread:index)
  const [contextOpen, setContextOpen] = useState(false), [historyOpen, setHistoryOpen] = useState(false), [menuOpen, setMenuOpen] = useState(false), [modelsOpen, setModelsOpen] = useState(false);
  const [shareOpen, setShareOpen] = useState(false), [notesVersion, setNotesVersion] = useState(0);
  const [menuIndex, setMenuIndex] = useState(0);
  const [planBusy, setPlanBusy] = useState(false), [planError, setPlanError] = useState('');
  const [selectedStep, setSelectedStep] = useState(null);
  const [undoReceipt, setUndoReceipt] = useState(null);
  const [refreshAfterSave, setRefreshAfterSave] = useState('');
  const [files, setFiles] = useState([]), [dragging, setDragging] = useState(false);   // added to the next message: pictures and STEP files
  const fileRef = useRef(null);
  const addFiles = async list => {
    setError('');
    for (const file of [...(list || [])]) {
      const kind = kindOf(file);
      if (!kind) { setError(`${file.name}: the Chat takes pictures (PNG, JPEG), PDF drawings and STEP files.`); continue; }
      if (kind === 'pdf') {   // a drawing as a PDF: the Studio renders its first pages, which go to the model as pictures
        try {
          const { pages } = await api('/api/chat/drawing-pages', { method: 'POST', body: JSON.stringify({ data: await fileData(file) }) });
          const rows = pages.map((url, i) => ({ kind: 'image', name: pages.length > 1 ? `${file.name} p${i + 1}` : file.name, url }));
          setFiles(current => [...current.filter(item => !rows.some(row => row.name === item.name)), ...rows]);
        } catch (failure) { setError(`${file.name}: ${failure.message}`); }
        continue;
      }
      try {
        const row = kind === 'image' ? { kind, name: file.name || 'picture', url: await pictureData(file) } : { kind, name: file.name, file };
        setFiles(current => [...current.filter(item => item.name !== row.name), row]);
      } catch { setError(`${file.name} could not be read.`); }
    }
  };
  const stepJobs = useSyncExternalStore(subscribeSteps, getJobs);
  const messagesRef = useRef(null), scopeRef = useRef(''), rootRef = useRef(null), abortRef = useRef(null), textareaRef = useRef(null);
  const storageKey = `mt-chat:${project}:${sourcePath}`;
  const [openDocument, setOpenDocument] = useState('');
  useEffect(() => { const on = event => setOpenDocument(event.detail?.reference || ''); window.addEventListener('mt-docs-open', on); return () => window.removeEventListener('mt-docs-open', on); }, []);
  // "this edge": the person points at a face, edge or corner in 3D; it goes with the next message as the kernel's selector words for it
  const [pointing, setPointing] = useState(false), [pick, setPick] = useState(null);
  useEffect(() => {   // "Point at what's wrong" on a proposal card: aim at the part, and start the message that says what is wrong
    const start = () => { setPointing(true); setText(current => current.trim() ? current : 'This is wrong: '); textareaRef.current?.focus?.(); };
    window.addEventListener('mt-chat-point-fix', start);
    return () => window.removeEventListener('mt-chat-point-fix', start);
  }, []);
  useEffect(() => { setPick(null); setPointing(false); }, [sourcePath]);
  // A click in 3D as the kernel names it: the face, edge or corner, its feature, the selector words and the point in mm. Shared by the
  // crosshair above and the question cards, which take places as answers (chat/QuestionCard.jsx). Null for a click on nothing.
  const resolvePick = React.useCallback(async detail => {
    const { kind, point, direction, objectId } = detail || {};
    if (!['face', 'edge', 'vertex'].includes(kind)) return null;
    const owner = moduleOfObject?.(objectId) || '';
    const solid = owner ? `${owner}.solid` : '';
    const command = kind === 'edge' ? 'pick.edge_words' : kind === 'vertex' ? 'pick.corner_words' : 'pick.words';
    let found = null;
    if (solid) {
      try { found = await api('/api/library/command', { method: 'POST', body: JSON.stringify({ command, params: { solid, picks: [kind === 'face' ? { point, direction } : { point }] }, source_path: sourcePath, source }) }); }
      catch { /* no words: the point and the feature still go with the message */ }
    }
    const words = found?.words || [];
    return { kind: kind === 'vertex' ? 'corner' : kind, owner, solid, words, selector: words.length ? `${solid}[${words.join(',')}]` : '',
      meaning: words.map(word => found?.meanings?.[word] || word).join('; '), point_mm: (point || []).map(value => Math.round(value * 1e5) / 100),
      direction: direction || null };
  }, [moduleOfObject, sourcePath, source]);
  useEffect(() => {
    if (!pointing) return undefined;
    const aim = on => window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: on ? { active: true } : { active: false } }));
    aim(true);
    const cancel = event => { if (event.key === 'Escape') setPointing(false); };
    const got = async event => {
      if (!['face', 'edge', 'vertex'].includes(event.detail?.kind)) return;
      setPointing(false);
      setPick(await resolvePick(event.detail));
    };
    window.addEventListener('mt-point-picked', got); window.addEventListener('keydown', cancel);
    return () => { window.removeEventListener('mt-point-picked', got); window.removeEventListener('keydown', cancel); aim(false); };
  }, [pointing, resolvePick]);
  const payload = { project, source_path: sourcePath, source, selected_symbol: selectedSymbol, template_path: template };
  const enabledProjects = (status?.projects || []).filter(row => row.enabled);
  const remoteHost = (() => { try { const url = new URL(status?.endpoint || ''); return ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname) ? '' : url.hostname; } catch { return ''; } })();
  const starters = starterQuestions({ workspace, source, sourcePath, selectedSymbol });
  const enabled = enabledProjects.some(row => row.project_id === project);
  const modelName = (sourcePath || '').split('/').pop().replace(/\.mt$/, '') || 'No model', count = (pattern) => (String(source || '').match(pattern) || []).length;
  const modelFacts = [[count(/^\s*parameter\s/gm), 'parameter'], [count(/^\s*module\s/gm), 'feature'], [geometryItems.length, 'object']].filter(([n]) => n > 0).map(([n, word]) => `${n} ${word}${n === 1 ? '' : 's'}`);
  useEffect(() => {
    api('/api/chat/status').then(value => {
      setStatus(value);
      if (!fileProject) setProject(value.projects.find(row => row.enabled)?.project_id || '');
    }).catch(failure => setError(failure.message));
  }, [fileProject]);
  // a project in the library when the knowledge index was first built stays out of the assistant until the person turns it on here
  // (it had no switch, and its History read "No earlier conversations" though it had some)
  const [turningOn, setTurningOn] = useState(false);
  const turnOnProject = async () => {
    setTurningOn(true);
    try {
      await api('/api/knowledge/project-enabled', { method: 'POST', body: JSON.stringify({ project: fileProject, enabled: true }) });
      setStatus(await api('/api/chat/status')); setProject(fileProject); setError('');
    } catch (failure) { setError(failure.message); } finally { setTurningOn(false); }
  };
  // The model chip's dot: green while the chat model is in memory, a hollow ring when it is not (the first reply then loads it first).
  // Asked every 20 s and whenever a reply ends; null (not Ollama, or no answer) keeps the plain green dot.
  const [loaded, setLoaded] = useState(null);
  useEffect(() => { setLoaded(status?.loaded ?? null); }, [status]);
  useEffect(() => {
    if (status?.provider !== 'ollama' || !status?.model_configured) return undefined;
    const ask = () => { if (!document.hidden) api('/api/chat/loaded').then(value => setLoaded(value.loaded ?? null)).catch(() => {}); };
    const every = setInterval(ask, 20000);
    if (!pending) ask();
    return () => clearInterval(every);
  }, [status, pending]);
  useEffect(() => {   // the model was changed in Preferences: show the new one and read its state again
    const refresh = () => api('/api/chat/status').then(setStatus).catch(() => {});
    window.addEventListener('mt-chat-model-changed', refresh);
    return () => window.removeEventListener('mt-chat-model-changed', refresh);
  }, []);
  useEffect(() => {
    abortRef.current?.abort(); setLive(null);
    setTemplate(''); setContext(null); setContextError(''); setError('');
    setSelectedSymbols([]); setSelectionActive(false);
    setUndoReceipt(null);
    setRefreshAfterSave('');
    setTurns([]); setThreads([]); setThreadId(null);
    scopeRef.current = storageKey;
    if (!project || !enabled) return;
    setRestoring(true);
    const controller = new AbortController();
    const remembered = sessionStorage.getItem(storageKey);
    const list = api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath }), signal: controller.signal })
      .then(value => setThreads(value.threads)).catch(failure => { if (failure.name !== 'AbortError') setError(failure.message); });
    const restore = remembered ? api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: remembered }), signal: controller.signal })
      .then(value => { setThreadId(value.thread_id); setTurns(value.turns); })
      .catch(failure => { if (failure.name !== 'AbortError') sessionStorage.removeItem(storageKey); }) : Promise.resolve();
    Promise.all([list, restore]).finally(() => { if (!controller.signal.aborted) setRestoring(false); });
    return () => controller.abort();
  }, [project, sourcePath, enabled, storageKey]);
  useEffect(() => {   // popovers close on a click outside them and on Escape
    if (!historyOpen && !menuOpen && !contextOpen && !shareOpen && !modelsOpen) return undefined;
    const close = event => {
      if (event.type === 'keydown' && event.key !== 'Escape') return;
      if (event.type === 'mousedown' && event.target.closest?.('.mtc-pop, .mtc-pop-toggle')) return;
      setHistoryOpen(false); setMenuOpen(false); setContextOpen(false); setShareOpen(false); setModelsOpen(false);
    };
    document.addEventListener('mousedown', close); document.addEventListener('keydown', close);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close); };
  }, [historyOpen, menuOpen, contextOpen, shareOpen, modelsOpen]);
  useEffect(() => {   // the box grows with what is typed, up to a limit
    const box = textareaRef.current;
    if (!box) return;
    box.style.height = 'auto';
    box.style.height = `${Math.min(box.scrollHeight, 200)}px`;
  }, [text, visible]);
  const hasGeometrySelectionRequest = turns.at(-1)?.observations?.some(item =>
    ['clarify_geometry', 'trace_geometry_completion'].includes(item.skill) && !item.result?.error);
  useEffect(() => { setSelectionActive(false); setSelectedSymbols([]); }, [source]);
  useEffect(() => {
    if (!selectionActive || !selectedSymbol?.startsWith('geometry.')) return;
    if (geometryItems.some(item => item.symbol === selectedSymbol)) {
      setSelectedSymbols(current => current.includes(selectedSymbol) ? current : [...current, selectedSymbol]);
    }
  }, [selectedSymbol, selectionActive, storageKey, geometryItems]);
  useEffect(() => {
    if (!visible || !enabled || !status?.graph_available || blocked) return;
    const controller = new AbortController();
    setLoading(true); setContextError('');
    api('/api/chat/context', { method: 'POST', body: JSON.stringify(payload), signal: controller.signal })
      .then(setContext).catch(failure => { if (failure.name !== 'AbortError') { setContext(null); setContextError(failure.message); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [visible, project, sourcePath, source, selectedSymbol, template, enabled, status?.graph_available, blocked]);
  useEffect(() => {   // a new question goes to the top of the view, as in Claude: the answer then fills the space below it
    if (!visible || !messagesRef.current) return;
    const viewport = messagesRef.current;
    const target = viewport.querySelector('.mtc-live') || [...viewport.querySelectorAll('.chat-turn')].at(-1);
    if (target) viewport.scrollTop += target.getBoundingClientRect().top - viewport.getBoundingClientRect().top - 8;
  }, [turns.length, Boolean(live), visible]);
  useEffect(() => {   // while an answer is written, keep its newest part in view: text, thoughts, to-dos and tool rows alike. Only the
    // reader's own scroll up stops it (followRef), and scrolling back to the bottom or Jump to the latest starts it again
    const viewport = messagesRef.current;
    if (!live || !viewport) return;
    let timer = 0;   // a short timer, not an animation frame: frames stop in a window that is not drawn, and the follow must not
    const follow = () => { if (!timer) timer = window.setTimeout(() => { timer = 0; if (followRef.current) viewport.scrollTop = viewport.scrollHeight; }, 30); };
    const observer = new MutationObserver(follow);
    observer.observe(viewport, { childList: true, subtree: true, characterData: true });
    follow();
    return () => { observer.disconnect(); window.clearTimeout(timer); };
  }, [Boolean(live)]);   // eslint-disable-line react-hooks/exhaustive-deps

  const jobCount = useRef(0);
  useEffect(() => {   // a STEP card is at the end of the messages: show it when it appears; while it works, follow it only if the reader is at the bottom
    const viewport = messagesRef.current, added = stepJobs.length > jobCount.current;
    jobCount.current = stepJobs.length;
    if (viewport && stepJobs.length && (added || viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight < 80)) viewport.scrollTop = viewport.scrollHeight;
  }, [stepJobs, visible]);

  // What the Chat may do with a change it proposes (Preferences > Assistant > Changes the Chat proposes, also the chip by the Chat box):
  // 'ask' waits for Apply; 'draft' puts a change that passed every check in the unsaved draft. A change like one rejected before always waits.
  const changesMode = useSyncExternalStore(subscribeSettings, () => getSetting('assistant.chatChanges') || 'ask');
  const always = changesMode === 'draft';
  const chooseAlways = on => updateSetting('assistant.chatChanges', on ? 'draft' : 'ask');
  const taskRows = [...stepTasks(stepJobs), ...useSyncExternalStore(subscribeTasks, getTasks)];   // work running in the background, shown in the header
  const canSend = enabled && status?.graph_available && !blocked && !pending && !loading && !restoring && Boolean(context) && !contextError;
  const textRef = useRef(''); textRef.current = text;
  const [openSource, setOpenSource] = useState(null);   // { index, n }: the source of an answer shown under it
  const names = useMemo(() => sourceNames(source), [source]);   // module and parameter names of the open file: links in answers
  const [sideView, setSideView] = useState(null);   // { index } of an answer, or { picture }, open wide beside the chat
  const followRef = useRef(true), userScrollAt = useRef(0);   // keep the newest in view while an answer is written, until the reader scrolls up
  const personName = usePersonName();   // Preferences > General > Your name: the greeting uses the first name
  const [atBottom, setAtBottom] = useState(true), [listening, setListening] = useState(false), recognitionRef = useRef(null);
  // what a screen reader hears: that work started, then the start of the answer once it is written (the streamed words themselves stay quiet: the log is busy)
  const [spoken, setSpoken] = useState(''), wasPending = useRef(false);
  useEffect(() => {
    if (pending && !wasPending.current) setSpoken('Working on the answer');
    else if (!pending && wasPending.current) {
      const last = turns.at(-1);
      setSpoken(last?.reply ? `Answer: ${String(last.reply).replace(/[#*`_>|]/g, '').slice(0, 240)}` : last?.error ? `Failed: ${last.error}` : '');
    }
    wasPending.current = pending;
  }, [pending, turns]);
  const [note, setNote] = useState(null), [noteOpen, setNoteOpen] = useState(false), noteRef = useRef(null);   // facts that ride with the next message, shown as a chip
  noteRef.current = note;
  useEffect(() => { setText(sessionStorage.getItem(`${storageKey}:draft`) || ''); setSideView(null); }, [storageKey]);   // an unsent message waits for you when you come back
  const typeText = value => { setText(value); if (value) sessionStorage.setItem(`${storageKey}:draft`, value); else sessionStorage.removeItem(`${storageKey}:draft`); };
  const dictate = () => {   // speak instead of typing: the words land in the box to check before sending
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) { setError('Voice input is not available in this browser.'); return; }
    if (listening) { recognitionRef.current?.stop(); return; }
    const recognition = new Recognition(); recognitionRef.current = recognition;
    recognition.lang = navigator.language || 'en-US'; recognition.interimResults = false;
    recognition.onresult = event => { const said = [...event.results].map(row => row[0].transcript).join(' ').trim(); if (said) typeText(`${textRef.current ? `${textRef.current} ` : ''}${said}`); };
    recognition.onend = () => setListening(false); recognition.onerror = () => setListening(false);
    setListening(true); recognition.start();
  };
  const commandRef = useRef(null), [commandTick, setCommandTick] = useState(0);
  useEffect(() => {   // ribbon commands from the Agentic workspace
    const on = event => { commandRef.current = event.detail; setCommandTick(n => n + 1); };
    window.addEventListener('mt-chat-command', on);
    return () => window.removeEventListener('mt-chat-command', on);
  }, []);
  useEffect(() => {   // a command waits until this chat is the open one and ready, then asks or fills the box; an old one is dropped
    const command = commandRef.current;
    if (!command || !visible || (!canSend && command.mode !== 'draft')) return;   // filling the box needs no ready chat
    commandRef.current = null;
    if (Date.now() - (command.at || 0) > 15000) return;
    if (command.mode === 'ask' && command.text) send(command.text);
    else if (command.mode === 'draft') { typeText(command.text || ''); setNote(command.note || null); setNoteOpen(false); window.setTimeout(() => textareaRef.current?.focus(), 60); }
  }, [commandTick, canSend, visible]);
  const send = async (message, action, preserveDraft = false, attached = []) => {
    const steps = attached.filter(item => item.kind === 'step'), images = attached.filter(item => item.kind === 'image').slice(0, MAX_IMAGES);
    if (steps.length) {   // a STEP file needs no model: the Studio imports and rebuilds it, shown on its own card
      steps.forEach(item => startStep(item.file));
      setFiles(current => current.filter(item => item.kind !== 'step'));
      if (!images.length && !message.trim()) return;
      if (!images.length && !canSend) return;
    }
    if (!message.trim() && images.length) message = 'What is in this picture, and what sizes can you read from it?';
    if (!canSend || !message.trim()) return;
    if (images.length) setFiles([]);
    const pictures = images.map(item => item.url);
    const sentNote = noteRef.current; if (sentNote) setNote(null);
    const request = sentNote ? `${message}

${sentNote.text}`.slice(0, 7900) : message;
    const requestScope = storageKey;
    const controller = new AbortController(); abortRef.current = controller;
    setPending(true); setError(''); setMenuOpen(false); if (!preserveDraft) typeText('');
    window.dispatchEvent(new CustomEvent('mt-chat-follow', { detail: { on: false } }));   // the last answer's views stop being followed
    followRef.current = true;   // a new question: follow its answer as it is written
    const started = Date.now();
    let partial = { question: message, pictures, note: noteRef.current, steps: [], thoughts: [], text: '', status: 'Starting', started };
    setLive(partial);
    const update = change => { partial = { ...partial, ...change }; if (scopeRef.current === requestScope) setLive(partial); };
    try {
      const sentPick = pick; setPick(null);
      const value = await streamChat({ ...payload, selected_symbols: selectedSymbols, ...(sentPick ? { pick: sentPick } : {}),
        thread_id: threadId, message: request, action, ...(pictures.length ? { images: pictures } : {}), output_type: action === 'producers' ? outputType : undefined, workspace: workspace === 'documents' ? 'documents' : undefined, document: workspace === 'documents' && openDocument ? openDocument : undefined },
      controller.signal, event => {
        if (event.type === 'status') update({ status: event.text });
        else if (event.type === 'text') update({ text: partial.text + event.delta, status: 'Writing' });
        else if (event.type === 'text_reset') update({ text: '' });
        else if (event.type === 'thought') update({ thoughts: [...partial.thoughts, { text: event.text }] });   // what it wrote before a tool call
        else if (event.type === 'plan') update({ plan: event.stages });
        else if (event.type === 'step') {
          if (event.status === 'running' && /^view_(look|move|pick)$/.test(event.skill || '')) window.dispatchEvent(new CustomEvent('mt-chat-follow', { detail: { on: true } }));   // its views show in the 3D view
          const steps = [...partial.steps];
          const open = steps.findIndex(step => step.skill === event.skill && step.status === 'running');
          if (event.status === 'running' || open < 0) steps.push(event); else steps[open] = event;
          update({ steps, status: event.status === 'running' ? event.label : 'Thinking' });
        }
      });
      if (scopeRef.current !== requestScope) return;
      setThreadId(value.thread_id); sessionStorage.setItem(storageKey, value.thread_id);
      const change = getSetting('assistant.chatChanges') === 'draft'
        && value.observations?.find(item => item.skill === 'propose_edit' && item.result?.ok && item.result.kind !== 'file' && !(item.result.guards || []).length);   // a change a person rejected before waits for a click
      const autoApplied = Boolean(change) && await insertDraft({ proposed_source: change.result.proposed_source, label: change.result.label || 'Proposed change' });   // "Always for this chat" was chosen
      if (autoApplied) markApplied(change.result.run, true);
      setTurns(current => [...current, { question: message, pictures, note: sentNote, ...value, thoughts: value.thoughts || partial.thoughts, steps: partial.steps, ...(autoApplied ? { autoApplied: true } : {}) }]);
      setThreads(current => current.some(item => item.thread_id === value.thread_id) ? current : [{ thread_id: value.thread_id, title: message }, ...current]);
      api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath }) }).then(listed => { if (scopeRef.current === requestScope) setThreads(listed.threads); }).catch(() => {});   // the server's title for a new conversation, and the new order
      if (value.remembered) setNotesVersion(version => version + 1);
      const reviewRequested = value.observations?.some(item =>
        ['clarify_geometry', 'trace_geometry_completion'].includes(item.skill) && !item.result?.error);
      setSelectionActive(Boolean(reviewRequested));
      if (!reviewRequested) setSelectedSymbols([]);
    } catch (failure) {
      if (scopeRef.current !== requestScope) return;
      if (failure.name === 'AbortError') {   // Stop: keep what was written, marked as stopped (it is not saved)
        setTurns(current => [...current, { question: message, reply: partial.text, steps: partial.steps, thoughts: partial.thoughts, plan: partial.plan, stopped: true, action,
          seconds: Math.round((Date.now() - started) / 100) / 10, context: { source_hash: context?.source_hash, source_set_hash: context?.source_set_hash } }]);
      } else { setError(failure.message); typeText(message); if (images.length) setFiles(images); }
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      if (scopeRef.current === requestScope) { setLive(null); setPending(false); }
    }
  };
  const stop = () => abortRef.current?.abort();
  useEffect(() => {
    if (!refreshAfterSave || !canSend || context?.source_hash !== refreshAfterSave) return;
    setRefreshAfterSave('');
    send('Find remaining places where this reusable group can replace matching constructions.', 'match', true);
  }, [refreshAfterSave, canSend, context?.source_hash]);
  const previewReuse = async (matches, candidate) => {
    if (planBusy) return;
    setPlanBusy(true); setPlanError('');
    try {
      const plan = await api('/api/reuse/preview', { method: 'POST', body: JSON.stringify({ ...payload,
        template_path: matches.template_path, candidate_id: candidate.candidate_id }) });
      onReusePlan(plan); setSelectedStep(plan.steps[0]?.id || null);
    } catch (failure) { setPlanError(failure.message); }
    finally { setPlanBusy(false); }
  };
  const applyReuse = async () => {
    if (!reusePlan || planBusy || !window.confirm(`Apply ${reusePlan.candidate_id}? This will remove ${reusePlan.removed_symbols.length} redundant rail declarations and save the MT file.`)) return;
    setPlanBusy(true); setPlanError('');
    try {
      const result = await api('/api/reuse/apply', { method: 'POST', body: JSON.stringify({ ...payload,
        template_path: reusePlan.template_path, candidate_id: reusePlan.candidate_id,
        plan_id: reusePlan.plan_id, approved: true }) });
      onReuseApplied(result, reusePlan.candidate_id); setSelectedStep(null);
      setUndoReceipt({ undo_id: result.undo_id, content_hash: result.content_hash, source_path: result.source_path, alias: reusePlan.candidate_id });
      setRefreshAfterSave(result.content_hash);
    } catch (failure) { setPlanError(failure.message); }
    finally { setPlanBusy(false); }
  };
  const undoReuse = async () => {
    if (!undoReceipt || planBusy) return;
    setPlanBusy(true); setPlanError('');
    try {
      const result = await api('/api/reuse/undo', { method: 'POST', body: JSON.stringify({
        project, source_path: sourcePath, undo_id: undoReceipt.undo_id }) });
      onReuseUndone(result); setUndoReceipt(null);
      setRefreshAfterSave(result.content_hash);
    } catch (failure) { setPlanError(failure.message); }
    finally { setPlanBusy(false); }
  };
  const planStale = Boolean(reusePlan && (reusePlan.source_hash !== context?.source_hash || reusePlan.source_set_hash !== context?.source_set_hash));
  const chooseThread = async id => {
    setHistoryOpen(false);
    setSelectedSymbols([]); setSelectionActive(false); onSelectSymbol?.(null);
    setError('');
    if (!id) { setThreadId(null); setTurns([]); sessionStorage.removeItem(storageKey); textareaRef.current?.focus(); return; }
    setPending(true);
    try {
      const value = await api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: id }) });
      setThreadId(value.thread_id); setTurns(value.turns); sessionStorage.setItem(storageKey, value.thread_id);
    } catch (failure) { setError(failure.message); }
    finally { setPending(false); }
  };
  const removeThread = async (id, all = false) => {
    if (!window.confirm(all ? 'Delete every conversation of this file?' : 'Delete this conversation?')) return;
    setError('');
    try {
      await api('/api/chat/delete', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: all ? undefined : id, all: all || undefined }) });
      setThreads(current => all ? [] : current.filter(item => item.thread_id !== id));
      if (all || id === threadId) { setThreadId(null); setTurns([]); sessionStorage.removeItem(storageKey); }
    } catch (failure) { setError(failure.message); }
  };
  const endGeometrySelection = () => {
    setSelectionActive(false); setSelectedSymbols([]);
    onSelectSymbol?.(null); onProfileFocus?.(null);
  };
  // Every Chat card puts text in the draft through here, so a person's rules for the project (protected values, allowed engagements) hold
  // whichever card it is: the same check agent runs meet (harness/guards.py). false when nothing was put in. An Undo puts back the
  // person's own earlier text and is not checked.
  // A fact the Chat saved from "Remember that ..." can be taken back at once, where it was said (the full list is in the context panel).
  const [forgotten, setForgotten] = useState(() => new Set());
  const forgetFact = async text => {
    try {
      const notes = await api('/api/chat/notes', { method: 'POST', body: JSON.stringify({ project }) });
      const memory = (notes.memory || []).filter(row => row.text !== text);
      await api('/api/chat/notes/save', { method: 'POST', body: JSON.stringify({ project, instructions: notes.instructions || '', memory }) });
      setNotesVersion(version => version + 1); setForgotten(current => new Set([...current, text]));
    } catch (failure) { setError(failure.message); }
  };
  const insertDraft = async plan => {
    if (!plan.undo && fileProject) {
      try {
        const { guards = [] } = await api('/api/harness/guard', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, before: source, after: plan.proposed_source }) });
        const failed = guards.filter(row => row.level === 'fail');
        if (failed.length) { setError(`Not put in the draft: ${failed[0].message}`); return false; }
      } catch (failure) { setError(`Not put in the draft: the project's rules could not be checked (${failure.message}).`); return false; }
    }
    setError(''); endGeometrySelection(); onInsertDraft?.(plan); return true;
  };

  // the + menu and the / commands: the same list
  // The + menu opens on what most people want (a new chat, the object picked in 3D, how changes are applied), as in Claude; the library
  // tools (inspect, find methods, find similar groups) are folded under one heading. Typing / lists every command, the tools too.
  const libraryTools = [
    { name: 'inspect', label: 'Inspect model', icon: Search, run: () => send('Inspect the active model and its connections.', 'inspect') },
    { name: 'methods', label: `Find methods → ${outputType}`, icon: Sigma, run: () => send(`Find methods producing ${outputType}.`, 'producers') },
    { name: 'similar', label: 'Find similar groups', icon: Layers, run: () => send('Find where this group can replace similar constructions.', 'match') },
  ];
  const everyday = [
    ...(selectedSymbol ? [{ name: 'selected', label: `Ask about ${shortSymbol(selectedSymbol)}`, icon: Crosshair, run: () => send('How is the selected object connected?') }] : []),
    { name: 'new', label: 'New chat', icon: SquarePen, local: true, run: () => chooseThread('') },
    { name: 'room', label: room ? 'Back to the usual layout' : 'More room for the chat', icon: room ? Minimize2 : Maximize2, local: true, run: () => setChatRoom(!room) },
  ];
  const commands = [...everyday, ...libraryTools];
  const slash = /^\/\S*$/.test(text) ? text.slice(1).toLowerCase() : null;
  const shown = slash === null ? everyday : commands.filter(command => command.name.startsWith(slash) || command.label.toLowerCase().includes(slash));
  const showMenu = menuOpen || (slash !== null && shown.length > 0);
  useEffect(() => { setMenuIndex(0); }, [slash, menuOpen]);
  const runCommand = command => { if (!command || (!canSend && !command.local)) return; setText(''); setMenuOpen(false); command.run(); };
  const onKeyDown = event => {
    if (event.key === 'Escape' && pending && live) { event.preventDefault(); stop(); return; }   // Escape stops an answer on its way, as in other chats
    if (showMenu && shown.length && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault();
      setMenuIndex(index => (index + (event.key === 'ArrowDown' ? 1 : shown.length - 1)) % shown.length);
      return;
    }
    if (event.key === 'ArrowUp' && !text && !showMenu && !event.shiftKey && turns.length) { event.preventDefault(); const last = turns.at(-1); typeText(last.question); setNote(last.note || null); return; }   // the last message again, to change and resend
    if (event.key === 'Escape' && showMenu) { event.preventDefault(); setMenuOpen(false); if (slash !== null) setText(''); return; }
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (showMenu && slash !== null) runCommand(shown[menuIndex]);
      else send(text, undefined, false, files);
    }
  };
  const retry = turn => { setNote(turn.note || null); noteRef.current = turn.note || null; return send(turn.question, turn.action || undefined, true); };
  const notice = !status ? 'Loading the assistant…'
    : !status.graph_available ? 'Install the chat dependencies to enable the assistant.'
    : !enabled ? 'This project is excluded from the assistant’s knowledge.'
    : blocked ? 'Finish and validate the current MT edit before asking.'
    : contextError || (loading && !context ? 'Reading the current model…' : '');
  // after an answer: the server's follow-ups for what it did (none when its card has the next step); older turns fall back to the starters
  const asked = new Set(turns.map(turn => turn.question));
  const followUps = Array.isArray(turns.at(-1)?.follow_ups) ? turns.at(-1).follow_ups : starters.filter(question => !asked.has(question));
  const earlier = !threadId && !turns.length ? threads[0] : null;   // the empty chat offers to carry on with the latest conversation of this file
  const threadTitle = threads.find(item => item.thread_id === threadId)?.title || (turns.length ? turns[0].question : 'New chat');
  const shareAs = async kind => {   // Markdown to the clipboard or a file, or one HTML page with the answers as the panel draws them
    setShareOpen(false);
    const what = { title: threadTitle, model: modelName, turns };
    try {
      if (kind === 'copy') { await navigator.clipboard.writeText(chatMarkdown(what)); return; }
      if (kind === 'md') { saveText(chatMarkdown(what), fileNameFor(threadTitle, 'md'), 'text/markdown'); return; }
      const drawn = [...(messagesRef.current?.querySelectorAll('.chat-turn') || [])].map(node => {
        const copy = node.querySelector('.chat-answer .chat-md')?.cloneNode(true);
        copy?.querySelectorAll('.chat-table-tools, .chat-md-tool, svg').forEach(item => item.remove());
        copy?.querySelectorAll('button').forEach(item => {   // a citation stays as [n]; a sortable column head and a linked name keep their text
          if (item.classList.contains('mtc-cite')) item.replaceWith(Object.assign(document.createElement('sup'), { textContent: `[${item.textContent}]` }));
          else item.replaceWith(...item.childNodes);
        });
        return copy?.innerHTML || '';
      });
      saveText(chatPage({ ...what, render: (text, index) => drawn[index] || undefined }), fileNameFor(threadTitle, 'html'), 'text/html');
    } catch (failure) { setError(failure.message); }
  };
  const modelLabel = status?.model_configured ? status.model : 'Library tools';
  const evidenceProps = turn => {
    const stale = turn.context?.source_hash !== context?.source_hash || turn.context?.source_set_hash !== context?.source_set_hash;
    return { question: turn.question, resolvePick, selectedSymbols, geometryItems,
      onRemoveSymbol: symbol => { setSelectedSymbols(current => current.filter(item => item !== symbol)); if (selectedSymbol === symbol) onSelectSymbol?.(null); },
      onClearSymbols: () => { setSelectedSymbols([]); onSelectSymbol?.(null); },
      onUseLoop: candidate => setSelectedSymbols(current => {
        const members = [...candidate.lines, ...candidate.points];
        return [...current.filter(symbol => members.includes(symbol)), ...members.filter(symbol => !current.includes(symbol))];
      }),
      onClarify: (question, action) => send(question, action, true), canSend,
      onAsk: message => send(message), onDraftText: value => { setText(value); window.setTimeout(() => textareaRef.current?.focus(), 30); }, stale, payload, sourceHash: context?.source_hash,
      onPreview: previewReuse, onLocateReuse, onProfileFocus, onInsertDraft: insertDraft, previewBusy: planBusy,
      autoApplied: turn.autoApplied, always, onAlways: () => chooseAlways(true) };
  };

  return <section ref={rootRef} className={`mt-chat mtc ${compact ? 'compact' : ''}`} data-ready={canSend ? 'true' : 'false'} style={visible ? undefined : { display: 'none' }} aria-label="MT project chat"
    onKeyDown={event => {
      if (event.key === 'Escape' && pending && live && event.target?.tagName !== 'TEXTAREA') stop();
      else if ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === 'o' && !pending && !restoring) { event.preventDefault(); chooseThread(''); window.setTimeout(() => textareaRef.current?.focus(), 60); }
      else if ((event.ctrlKey || event.metaKey) && event.key === '/') { event.preventDefault(); textareaRef.current?.focus(); }
    }}>
    {sideView && visible && <AnswerView anchor={rootRef} turns={turns} view={sideView} onView={setSideView} />}
    <section className="chat-conversation">
      <header className="chat-heading mtc-head">
        <h2 title={threadTitle}>{threadTitle}</h2>
        {taskRows.length > 0 && <button type="button" className="mtc-chip mtc-task" title={taskRows.map(row => `${row.label}${row.detail ? `: ${row.detail}` : ''}`).join('\n')}
          aria-label={`${taskRows.length} running in the background: show`} onClick={() => {
            const card = messagesRef.current?.querySelector(`[data-task="${taskRows[0].id}"]`);
            card?.scrollIntoView({ behavior: scrollBehavior(), block: 'nearest' });
          }}><Loader2 size={12} className="mtc-spin" aria-hidden="true" />{taskRows.length === 1 ? taskRows[0].label : `${taskRows.length} running`}</button>}
        {always && <span className="mtc-chip mtc-always" title="Changes that pass every check go into the unsaved draft without asking (the Changes choice by the Chat box)">Auto-apply
          <button type="button" aria-label="Stop applying changes automatically" title="Ask before applying again" onClick={() => chooseAlways(false)}><X size={11} /></button></span>}
        {selectionActive ? <button className="mtc-icon" title="Finish geometry selection" aria-label="Finish geometry selection" onClick={endGeometrySelection}><X size={16} /></button>
          : hasGeometrySelectionRequest && turns.at(-1)?.context?.source_hash === context?.source_hash
            ? <button className="mtc-icon" title="Resume geometry selection" aria-label="Resume geometry selection" onClick={() => setSelectionActive(true)}><Crosshair size={16} /></button> : null}
        {turns.length > 0 && <button type="button" className={`mtc-icon mtc-pop-toggle ${shareOpen ? 'on' : ''}`} title="Share or save this conversation" aria-label="Share or save this conversation" aria-haspopup="menu" aria-expanded={shareOpen}
          onClick={() => { setShareOpen(value => !value); setHistoryOpen(false); setContextOpen(false); }}><Share2 size={15} /></button>}
        <button type="button" className={`mtc-icon mtc-pop-toggle ${historyOpen ? 'on' : ''}`} title="Conversations" aria-label="Conversations" aria-expanded={historyOpen}
          disabled={restoring} onClick={() => { setHistoryOpen(value => !value); setContextOpen(false); setShareOpen(false); }}><History size={16} /></button>
        <button type="button" className="mtc-icon" title="New chat" aria-label="New chat" disabled={pending || restoring} onClick={() => chooseThread('')}><SquarePen size={16} /></button>
        <button type="button" className={`mtc-icon ${room ? 'on' : ''}`} title={room ? 'Back to the usual layout' : 'More room for the chat: a wider panel, the ribbon folded to its tabs'}
          aria-label={room ? 'Back to the usual layout' : 'More room for the chat'} aria-pressed={room} onClick={() => setChatRoom(!room)}>{room ? <Minimize2 size={15} /> : <Maximize2 size={15} />}</button>
        <button type="button" className={`mtc-icon mtc-pop-toggle ${contextOpen ? 'on' : ''}`} title="Chat context and tools" aria-label="Chat context and tools" aria-expanded={contextOpen}
          onClick={() => { setContextOpen(value => !value); setHistoryOpen(false); setShareOpen(false); }}><Settings2 size={16} /></button>
        {historyOpen && <HistoryPop excluded={Boolean(status && fileProject && !enabled)} project={project} sourcePath={sourcePath} threads={threads} setThreads={setThreads} threadId={threadId} pending={pending}
          onChoose={id => chooseThread(id)} onRemove={removeThread} onError={setError} />}
        {shareOpen && <div className="mtc-pop mtc-share" role="menu" aria-label="Share this conversation">
          <button type="button" role="menuitem" className="mtc-row" onClick={() => shareAs('copy')}><Share2 size={14} /><span>Copy as Markdown</span></button>
          <button type="button" role="menuitem" className="mtc-row" onClick={() => shareAs('md')}><Download size={14} /><span>Save as Markdown (.md)</span></button>
          <button type="button" role="menuitem" className="mtc-row" onClick={() => shareAs('html')}><Download size={14} /><span>Save as a page (.html)</span></button>
          <p className="mtc-dim mtc-small mtc-pad">The page holds the answers and the attached pictures, to send or keep.</p>
        </div>}
      </header>
      <p className="mtc-sr" role="status" aria-live="polite">{spoken}</p>
      <div ref={messagesRef} className="chat-messages mtc-messages" role="log" aria-label="Conversation messages" aria-busy={pending ? 'true' : 'false'}
        onWheel={event => { userScrollAt.current = Date.now(); if (event.deltaY < 0) followRef.current = false; }}   // scrolling up: stop following at once
        onTouchMove={() => { userScrollAt.current = Date.now(); }} onPointerDown={() => { userScrollAt.current = Date.now(); }}
        onKeyDown={event => { if (['ArrowUp', 'PageUp', 'Home'].includes(event.key)) { userScrollAt.current = Date.now(); followRef.current = false; } }}
        onScroll={event => { const box = event.currentTarget, near = box.scrollHeight - box.scrollTop - box.clientHeight < 80; setAtBottom(near);
          if (Date.now() - userScrollAt.current < 700) followRef.current = near; }}>
        {!turns.length && !live && !stepJobs.length && <div className="chat-empty mtc-empty">
          <h3>{greeting(new Date(), firstName(personName))}</h3>
          <NameAsk />
          <p>{workspace === 'documents' ? 'Ask about the documents of this project.' : sourcePath ? <>Ask about <strong>{modelName}</strong>, change it, or make something new.</> : 'Open a model, or describe a part to make.'}</p>
          {modelFacts.length > 0 && workspace !== 'documents' && <p className="mtc-dim mtc-small">{modelFacts.join(' · ')}</p>}
          {status && !status.model_configured && <p className="mtc-dim mtc-small">{status.message}</p>}
          <div className="chat-starters mtc-starters" role="group" aria-label="Suggested questions">{starters.map(question =>
            <button key={question} type="button" className="chat-starter" disabled={!canSend} onClick={() => send(question)}><span>{question}</span><ArrowUpRight size={14} aria-hidden="true" /></button>)}
            {earlier && <button type="button" className="chat-starter mtc-resume" disabled={pending} onClick={() => chooseThread(earlier.thread_id)}><span><History size={13} aria-hidden="true" /> Carry on: {earlier.title?.slice(0, 60) || 'the last conversation'}</span><ArrowUpRight size={14} aria-hidden="true" /></button>}</div>
        </div>}
        {turns.map((turn, index) => {
          const props = { ...evidenceProps(turn), answered: index < turns.length - 1, reply: turn.reply || '' };   // a question card answered by a later turn shows as answered
          const observations = (turn.observations || []).filter(observation => observation.skill !== 'propose_optimisation' || observation === (turn.observations || []).filter(item => item.skill === 'propose_optimisation').at(-1))   // only the last proposal: earlier tries were the assistant correcting itself
            .filter(observation => observation.skill !== 'inspect_model' ||
              !(turn.observations || []).some(item => ['match_group', 'trace_geometry_completion'].includes(item.skill) && !item.result.error));
          const cards = observations.filter(item => isCard(item.skill)), details = observations.filter(item => !isCard(item.skill));
          const steps = turn.steps || (turn.trace || []).map(item => ({ skill: item.skill, label: item.label, status: item.status === 'error' ? 'error' : 'done' }));
          const last = index === turns.length - 1;
          const foldKey = `${threadId || 'new'}:${index}`, older = (!last || Boolean(live)) && cards.length > 0, folded = older && !unfolded.has(foldKey);
          const sources = sourcesOf(turn);
          const showSource = n => setOpenSource(n ? { index, n } : null);
          const links = answerLinks({ sources, names, onCite: showSource, onName: (text, name) => goToName(text, name, sourcePath) });
          return <div className="chat-turn" key={index}>
            {turn.note && <div className="mtc-question-files"><span className="mtc-chip"><FileText size={12} aria-hidden="true" />{turn.note.label}</span></div>}
            {turn.pictures?.length > 0 && <div className="mtc-question-files">{turn.pictures.map((url, i) => <button type="button" key={i} className="mtc-thumb" title="Open the picture" aria-label={`Open attached picture ${i + 1}`} onClick={() => setSideView({ picture: url })}><img src={url} alt="" /></button>)}</div>}
            <div className="chat-question"><p>{turn.question}</p></div>
            <article className="chat-answer" data-mode={turn.mode || ''}>
              <Working steps={steps} seconds={turn.seconds} metrics={turn.metrics} plan={turn.plan} thoughts={turn.thoughts}>{details.map((observation, i) => <Evidence key={i} observation={observation} {...props} />)}</Working>
              <ChatMarkdown text={turn.reply || (turn.stopped ? '' : 'No answer.')} links={links} />
              <AnswerSources sources={sources} open={openSource?.index === index ? openSource.n : null} onOpen={showSource} />
              {older && <button type="button" className="mtc-fold" aria-expanded={!folded} title={folded ? 'Show the cards of this answer' : 'Fold them again'}
                onClick={() => setUnfolded(current => { const next = new Set(current); if (next.has(foldKey)) next.delete(foldKey); else next.add(foldKey); return next; })}>
                <ChevronRight size={13} aria-hidden="true" className="mtc-chev" /><span>{groupFailed(cards).map(item => item.tries ? 'Change did not build' : cardTitle(item.observation)).join(' · ')}</span></button>}
              <div className="mtc-cards" hidden={folded}>{groupFailed(cards).map((item, i) => item.tries ? <FailedTries key={i} tries={item.tries} onInsertDraft={props.onInsertDraft} stale={props.stale} /> : <Evidence key={i} observation={item.observation} {...props} />)}</div>
              {turn.read_picture && last && turn.reply && <button type="button" className="button" disabled={!canSend} title="Use the sizes above to plan the part"
                onClick={() => send(`Make this part. These are its sizes, read from a picture and checked by me:\n${turn.reply}`.slice(0, 7900))}>Build from these sizes</button>}
              {turn.remembered && <p className="mtc-remembered"><Brain size={13} aria-hidden="true" /><span>Saved to memory: {turn.remembered}</span>
                <button type="button" className="mtc-link-btn" onClick={() => { setContextOpen(true); setHistoryOpen(false); }}>Manage</button>
                {forgotten.has(turn.remembered) ? <span className="mtc-dim"> Forgotten</span>
                  : <button type="button" className="mtc-link-btn" title="Take this fact out of the project's memory" onClick={() => forgetFact(turn.remembered)}>Forget</button>}</p>}
              <div className="mtc-tools">
                {turn.reply && <CopyButton text={turn.reply} />}
                {turn.reply && <button type="button" className={`mtc-tool ${sideView?.index === index ? 'on' : ''}`} title="Open beside the chat" aria-label="Open the answer beside the chat" onClick={() => setSideView(current => current?.index === index ? null : { index })}><PanelRightOpen size={14} /></button>}
                <button type="button" className="mtc-tool" title="Edit your message and send it again" aria-label="Edit your message" disabled={pending}
                  onClick={() => { typeText(turn.question); setNote(turn.note || null); window.setTimeout(() => textareaRef.current?.focus(), 30); }}><Pencil size={14} /></button>
                {last && turn.stopped && <button type="button" className="mtc-link-btn" disabled={!canSend} onClick={() => send('Please continue from where you stopped.')}>Continue</button>}
                {last && <button type="button" className="mtc-tool" title="Ask again" aria-label="Ask again" disabled={!canSend} onClick={() => retry(turn)}><RotateCcw size={14} /></button>}
                {turn.reply && !turn.stopped && <AnswerFeedback turn={{ ...turn, thread_id: turn.thread_id || threadId }} sourcePath={sourcePath} />}
                <span className="mtc-dim">{turn.stopped ? 'Stopped' : props.stale ? 'Earlier snapshot' : turn.context?.unsaved ? 'Unsaved draft' : turn.mode === 'library_tools' ? 'Library tools' : ''}</span>
                {turn.model && turn.model !== status?.model && <span className="mtc-dim" title="The model that wrote this answer (the chip below shows the model used now)">· {turn.model}</span>}
              </div>
            </article></div>;
        })}
        {live && <div className="chat-turn mtc-live">
          <div className="chat-question"><p>{live.question}</p></div>
          <article className="chat-answer">
            <Working steps={live.steps} plan={live.plan} thoughts={live.thoughts} live={live.text ? 'Writing' : `${live.status}…`} started={live.started} />
            {live.text && <div className="mtc-streaming"><ChatMarkdown text={hideEditBlocks(live.text)} /></div>}
          </article></div>}
        <StepCards />
      </div>
      {reusePlan && <div className="chat-plan-dock"><section className="chat-plan" aria-label="Proposed MT replacement plan">
          <header><div><strong>{reusePlan.candidate_id}</strong><small>{reusePlan.template_path.split('/').pop()} · {reusePlan.verification.lines} lines preserved</small></div>
            <button className="icon-button" title="Close plan" aria-label="Close plan" onClick={() => { onReusePlan(null); setSelectedStep(null); }}><X size={15} /></button></header>
          <div className="chat-plan-scroll"><ol>{reusePlan.steps.map((step, index) => <li key={step.id}>
            <button className={`chat-plan-step ${selectedStep === step.id ? 'active' : ''} plan-${step.effect}`}
              onMouseEnter={() => onReuseStep(step.id)} onMouseLeave={() => onReuseStep(selectedStep || reusePlan.steps[0]?.id)}
              onFocus={() => onReuseStep(step.id)} onClick={() => { setSelectedStep(step.id); onReuseStep(step.id); }}
              title={`${step.symbols.length} affected MT symbols`}><span>{index + 1}</span><strong>{step.title}</strong><small>{step.detail}</small></button>
          </li>)}</ol>
            <details className="chat-plan-map"><summary>Exact MT changes</summary>
              <strong>Input bindings</strong><dl>{Object.entries(reusePlan.input_map).map(([port, value]) => <React.Fragment key={port}><dt>{port}</dt><dd>{value}</dd></React.Fragment>)}</dl>
              <strong>Replace and remove</strong>{reusePlan.output_map.map(output => <p key={output.old_symbol}><code>{output.old_symbol}</code> → <code>{output.replacement_reference}</code></p>)}
            </details>
          </div>
          <div className="chat-plan-check"><Check size={14} />Compiled · Wireframe unchanged in {reusePlan.verification.parameter_cases.length} parameter cases</div>
          {planStale && <p className="chat-error">The source or library changed. Preview this replacement again.</p>}
          {context?.unsaved && <p className="chat-hint">Save the current MT draft before applying this plan.</p>}
          <button className="button primary" disabled={planBusy || planStale || context?.unsaved || blocked} onClick={applyReuse}>Apply verified plan</button>
        </section></div>}
      {undoReceipt && !reusePlan && <div className="chat-undo"><span>Saved <strong>{undoReceipt.alias}</strong> in this MT file.</span>
        <div className="chat-undo-actions"><button className="button" title="Locate the saved instance in the node modeller" onClick={() => onLocateReuse?.(undoReceipt.alias, 'nodes')}><Network size={14} />Nodes</button>
          <button className="button" title="Locate the saved instance in MT source" onClick={() => onLocateReuse?.(undoReceipt.alias, 'source')}><Code2 size={14} />Source</button>
          <button className="button" disabled={planBusy || blocked || undoReceipt.content_hash !== context?.source_hash} onClick={undoReuse}><RotateCcw size={14} />Undo</button></div></div>}
      <div className="chat-composer mtc-composer">
        {!atBottom && <button type="button" className="mtc-down" title="Jump to the latest" aria-label="Jump to the latest"
          onClick={() => { followRef.current = true; messagesRef.current?.scrollTo({ top: messagesRef.current.scrollHeight, behavior: scrollBehavior() }); }}><ArrowDown size={15} /></button>}
        {planError && <p className="chat-error" role="alert">{planError}</p>}
        {error && <p className="chat-error" role="alert">{error}</p>}
        {notice && <p className="mtc-notice" role="status">{notice}
          {status?.graph_available && !enabled && fileProject && <button type="button" className="button mtc-turn-on" disabled={turningOn} onClick={turnOnProject}>
            {turningOn ? 'Turning it on…' : `Turn on the assistant for ${fileProject}`}</button>}</p>}
        {modelsOpen && <ModelMenu status={status} disabled={pending} onClose={() => setModelsOpen(false)} />}
        {showMenu && <div className="mtc-pop mtc-menu" role="menu" aria-label="Actions and context">
          {slash !== null && <small className="mtc-menu-head">Commands</small>}
          <div className="chat-actions">{shown.map((command, i) => { const Icon = command.icon; return <button key={command.name} type="button" role="menuitem"
            className={`mtc-row ${i === menuIndex ? 'on' : ''}`} disabled={!canSend && !command.local} onMouseEnter={() => setMenuIndex(i)} onClick={() => runCommand(command)}>
            <Icon size={14} aria-hidden="true" /><span>{command.label}</span><kbd>/{command.name}</kbd></button>; })}</div>
          {slash === null && <>
            <small className="mtc-menu-head" title="Every change is checked against the project's rules first; nothing is saved until you save">Changes the Chat proposes</small>
            <div className="chat-actions" role="group" aria-label="Changes the Chat proposes">{[['ask', 'Ask before applying'], ['draft', 'Apply to draft']].map(([mode, label]) =>
              <button key={mode} type="button" role="menuitemradio" aria-checked={changesMode === mode} className={`mtc-row mtc-choice-row${changesMode === mode ? ' on' : ''}`}
                onClick={() => { chooseAlways(mode === 'draft'); setMenuOpen(false); }}>
                {changesMode === mode ? <Check size={14} aria-hidden="true" /> : <span className="mtc-row-gap" aria-hidden="true" />}<span>{label}</span></button>)}</div>
            <details className="mtc-menu-more"><summary>Library tools</summary>
            <div className="chat-actions">{libraryTools.map(command => { const Icon = command.icon; return <button key={command.name} type="button" role="menuitem"
              className="mtc-row" disabled={!canSend} onClick={() => runCommand(command)}><Icon size={14} aria-hidden="true" /><span>{command.label}</span><kbd>/{command.name}</kbd></button>; })}</div>
            <label className="mtc-field"><span>Find methods output</span><select aria-label="Required output type" value={outputType} disabled={pending} onChange={event => setOutputType(event.target.value)}>{['Point', 'Line', 'Plane', 'Profile', 'SplineCurve', 'GeometryCollection', 'Surface'].map(type => <option key={type}>{type}</option>)}</select></label>
            <label className="mtc-field"><span>Reusable group</span><select aria-label="Reusable group" value={template} disabled={!enabled || pending || blocked} onChange={event => setTemplate(event.target.value)}><option value="">{context?.template_path ? `Auto: ${context.template_path.split('/').pop()}` : 'Choose a group'}</option>{context?.templates.map(item => <option key={item.source_path} value={item.source_path}>{item.name}</option>)}</select></label>
            </details>
          </>}
        </div>}
        {turns.length > 0 && !live && !pending && !text && !files.length && canSend && followUps.length > 0 && <div className="mtc-suggest" role="group" aria-label="Suggested next questions">{followUps.map(question =>
          <button key={question} type="button" onClick={() => send(question)}>{question}</button>)}</div>}
        <form className={`mtc-box ${dragging ? 'mtc-drop' : ''}`} onSubmit={event => { event.preventDefault(); send(text, undefined, false, files); }}
          onDragOver={event => { if ([...event.dataTransfer.types].includes('Files')) { event.preventDefault(); event.stopPropagation(); setDragging(true); } }}
          onDragLeave={() => setDragging(false)}
          onDrop={event => { if (!event.dataTransfer.files.length) return; event.preventDefault(); event.stopPropagation(); setDragging(false); addFiles(event.dataTransfer.files); }}
          onPaste={event => { if (event.clipboardData.files.length) { event.preventDefault(); addFiles(event.clipboardData.files); } }}>
          {(files.length > 0 || note) && <div className="mtc-files">{note && <span className="mtc-chip mtc-note" title={note.label}><FileText size={12} aria-hidden="true" />{note.label}
            <button type="button" aria-label="Show or hide the measurements" onClick={() => setNoteOpen(value => !value)}><ChevronDown size={11} /></button>
            <button type="button" aria-label="Remove the measurements" onClick={() => setNote(null)}><X size={11} /></button></span>}
          {noteOpen && note && <pre className="mtc-note-text">{note.text}</pre>}{files.map(item => <span className="mtc-chip" key={item.name}>{item.kind === 'image' && <img src={item.url} alt="" />}{item.name}
            <button type="button" aria-label={`Remove ${item.name}`} onClick={() => setFiles(current => current.filter(other => other !== item))}><X size={11} /></button></span>)}</div>}
          <input ref={fileRef} type="file" accept={ACCEPT} multiple hidden onChange={event => { addFiles(event.target.files); event.target.value = ''; }} />
          <textarea ref={textareaRef} rows={1} aria-label="Chat message" placeholder={turns.length || live ? 'Reply to the assistant' : 'Ask about this model, or type / for actions'}
            value={text} onChange={event => typeText(event.target.value)} maxLength={8000} onKeyDown={onKeyDown} />
          <div className="mtc-bar">
            <button type="button" className={`mtc-plus mtc-pop-toggle ${menuOpen ? 'on' : ''}`} title="Actions and context" aria-label="Actions and context" aria-expanded={menuOpen}
              onClick={() => setMenuOpen(value => !value)}><Plus size={16} /></button>
            <button type="button" className="mtc-plus" title="Add a picture or a STEP file (or drop or paste it here)" aria-label="Add a file" onClick={() => fileRef.current?.click()}><Paperclip size={15} /></button>
            <button type="button" className={`mtc-plus ${pointing ? 'on' : ''}`} title={pointing ? 'Click a face, edge or corner in 3D (Esc cancels); click here to stop' : 'Point at a face, edge or corner in 3D for this message'}
              aria-label="Point at a face, edge or corner" aria-pressed={pointing} onClick={() => setPointing(value => !value)}><Crosshair size={15} /></button>
            {pick && <span className="mtc-chip mtc-pick" title={pick.selector ? `${pick.selector}: ${pick.meaning}` : `${pick.kind} at ${pick.point_mm.join(', ')} mm`}>
              {pick.kind[0].toUpperCase() + pick.kind.slice(1)} · {pick.words.length ? `${pick.words.join(', ')} of ${pick.owner}` : pick.owner || `${pick.point_mm.join(', ')} mm`}
              <button type="button" aria-label="Clear the pointed face, edge or corner" onClick={() => setPick(null)}><X size={11} /></button></span>}
            {selectedSymbol && <span className="mtc-chip" title={selectedSymbol}><Crosshair size={12} aria-hidden="true" />{shortSymbol(selectedSymbol)}
              <button type="button" aria-label="Clear the selected object" onClick={() => onSelectSymbol?.(null)}><X size={11} /></button></span>}
            <button type="button" className={`mtc-plus ${listening ? 'on' : ''}`} title={listening ? 'Listening: click to stop' : 'Speak your message'} aria-label="Voice input" aria-pressed={listening} onClick={dictate}><Mic size={15} /></button>
            <span className="mtc-grow" />
            <button type="button" className={`mtc-chip mtc-model mtc-pop-toggle ${modelsOpen ? 'on' : ''}`} aria-haspopup="menu" aria-expanded={modelsOpen}
              title={status?.model_configured ? `${status.model}${remoteHost ? ` on ${status.endpoint}` : ' on this PC'}${loaded === true ? ' · loaded' : loaded === false ? ' · not loaded: the next reply loads it first' : ''} · click to switch` : 'No language model is set: library tools only. Click to choose one.'}
              onClick={() => { setMenuOpen(false); setModelsOpen(value => !value); }}>
              <i className="chat-dot" data-on={status?.model_configured ? (loaded === false ? 'cold' : 'model') : 'tools'} aria-hidden="true" />{modelLabel}{remoteHost ? ' · remote' : ''}<ChevronDown size={12} aria-hidden="true" /></button>
            {pending && live ? <button type="button" className="mtc-send mtc-stop" aria-label="Stop" title="Stop" onClick={stop}><Square size={12} /></button>
              : <button type="submit" className="mtc-send" aria-label="Send message" title="Send (Enter) · new line (Shift+Enter)" disabled={files.some(item => item.kind === 'step') ? pending : !canSend || (!text.trim() && !files.length)}><ArrowUp size={17} /></button>}
          </div>
        </form>
      </div>
    </section>
    <aside className={`chat-context mtc-pop ${contextOpen ? 'open' : ''}`} aria-label="Chat context"><h3>Working context</h3>
      <label className="field"><span>Project</span><select aria-label="Chat project" disabled={Boolean(fileProject) || pending} value={project} onChange={event => setProject(event.target.value)}>
        {fileProject && !enabled && <option value={fileProject}>{fileProject} (excluded)</option>}{enabledProjects.map(row => <option key={row.project_id} value={row.project_id}>{row.project_id}</option>)}</select></label>
      <p className="library-path">{sourcePath}</p><p>{context?.unsaved ? 'Using the unsaved MT draft' : 'Using the current MT source'}</p>
      <p className="chat-hint">{selectedSymbol ? `Selected: ${selectedSymbol.replace('geometryObjects.', 'geometry.')}` : 'Select an object in the modeller or 3D view to focus inspection.'}</p>
      {!enabled && status && <p className="chat-error">This existing project is excluded from agent knowledge queries.</p>}
      {!status?.graph_available && status && <p className="chat-error">Install the chat dependencies to enable the assistant.</p>}
      {blocked && <p className="chat-error">Finish and validate the current MT edit before asking the assistant.</p>}
      {contextError && <p className="chat-error" role="alert">{contextError}</p>}
      {loading && <p role="status">Reading current model…</p>}
      {enabled && <ProjectNotes project={project} version={notesVersion} onError={setError} />}
      <h3>Available skills</h3><ol className="chat-skills">{status?.skills.map(skill => <li key={skill.name}><strong>{skill.label}</strong><span>{skill.description}</span></li>)}</ol>
    </aside>
  </section>;
}
