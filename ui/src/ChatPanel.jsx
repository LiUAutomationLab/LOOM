import React, { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { ArrowUp, ArrowUpRight, Paperclip, Check, ChevronDown, ChevronRight, Code2, Copy, ArrowDown, Crosshair, FileText, Brain, Download, History, Maximize2, Mic, Minimize2, Share2, Pencil, Layers, Loader2, MessageSquare, Network, PanelRightOpen, Plus, RotateCcw, Search, Settings2, Sigma, Square, SquarePen, Trash2, X, CircleHelp, ListChecks, Ruler, SlidersHorizontal, GitCompare, Undo2, Redo2, BookOpen, ClipboardList, Bot, Shuffle, Target, ToggleLeft, BookmarkPlus, BookmarkMinus, Bookmark, Boxes, Link2, Info, Cpu, Activity, Gauge, TriangleAlert } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { wordOf } from './mtWords.js';
import { api } from './model.js';
import { runAction } from './actions.js';
import { getSetting, subscribe as subscribeSettings, updateSetting } from './settings.js';
import ChatMarkdown from './chat/ChatMarkdown.jsx';
import { CHAT_ROOM_EVENT, chatRoom, setChatRoom } from './chat/chatRoom.js';
import { plainToolError } from './chat/toolErrors.js';
import { saidAbove } from './chat/proposalText.js';
import { modelPath } from './chat/livePart.js';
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
import ModelMenu, { listModels } from './chat/ModelMenu.jsx';
import { LOCAL_URL } from './chatModel.js';
import { diffHunks, withHunks } from './chat/diffHunks.js';
import { CHOICE_EVENT, agentName, conversationModel, earlierSession, openCodeLabel, openCodeMessage, pickedModel } from './chat/openCodeChoice.js';
import DrawingReview from './chat/DrawingReview.jsx';
import WebPageCard from './chat/WebPageCard.jsx';
import { getJobs, subscribe as subscribeSteps, start as startStep } from './chat/stepRebuild.js';
import { getTasks, subscribe as subscribeTasks, stepTasks } from './chat/tasks.js';
import { greeting, scrollBehavior, starterQuestions } from './chat/welcome.js';
import { chime } from './chat/sound.js';
import NameAsk, { firstName, usePersonName } from './chat/NameAsk.jsx';
import HistoryPop from './chat/HistoryPop.jsx';
import ProjectNotes from './chat/ProjectNotes.jsx';
import AnswerSources, { answerLinks, goToName } from './chat/AnswerSources.jsx';
import DocumentActions, { ReferenceChip } from './chat/DocumentSources.jsx';
import { sourceNames, sourcesOf } from './chat/citations.js';
import { insertMention, mentionKey, mentionMenu, mentionRows, mentionsIn } from './chat/mentions.js';
import SlashCard from './chat/SlashCard.jsx';
import GoalActions from './chat/GoalActions.jsx';
import LiveBuildCard, { LIVE_EVENT, LIVE_STOP_EVENT, liveBuildOf, liveBuildsElsewhere, measuredText } from './chat/LiveBuildCard.jsx';
import { LATEST } from './chat/BuildTimeline.jsx';
import SaveAsCommand from './chat/SaveCommandForm.jsx';
import { SLASH_HELP, addRedo, answeredByStudio, groupedMenu, cardText, checkpointRetry, completeWith, contextTurns, enterCompletes, helpCard, helpOf, parseMode, parseSlash, parseVariant, projectCommands, promptChecks, pushChange, redoStep, recapCards, rewindTo, skillCommands, slashMenu, undoStep } from './chat/slashCommands.js';
import { openNewDocument, openNewFile } from './chat/newFlows.js';
import { buildInBlank, createPartFile, fileWhenBuilt, firstTime, leaveHandoff, onwardTask, takeHandoff } from './chat/liveHandoff.js';
import { Box, FilePlus, PenLine } from 'lucide-react';   // /part, /document (Boxes, for /assembly, is imported above)
import { Library, PackageSearch, Palette, Plug } from 'lucide-react';   // /find, /class, /material, /new-plugin
import { FoldVertical, Save, ScrollText } from 'lucide-react';   // /checkpoint, /compact, /recap
import { chatMarkdown, chatPage, fileNameFor, saveText } from './chat/exportChat.js';
import { ACCEPT, MAX_IMAGES, addRows, droppedText, earlierPictures, fileData, kindOf, pictureData } from './chat/attachments.js';
import { pickFromTurn, turnPickChips } from './chat/picks.js';
import { viewNow } from './chat/viewRecord.js';
import useMarks, { faceAt } from './chat/useMarks.js';
import MarkChips, { SentMarks } from './chat/MarkChips.jsx';
import MarkOverlay from './MarkOverlay.jsx';
import { CUT_TEXT, summaryCut } from './chat/threadCut.js';
import BugReportCard from './chat/BugReportCard.jsx';
import MakerForm from './agentic/MakerForm.jsx';
import { askedToMake, MAKERS } from './agentic/makerModel.js';
import { ABOUT_A_BUG, recentTrouble } from './help/ReportForm.jsx';
import FactsToRemember, { noteFactsProposed } from './chat/FactSuggestions.jsx';
import RestoreBeforeChange from './chat/RestoreBeforeChange.jsx';
import { offersRestore, projectFile } from './chat/rewindSaves.js';
import { WAIT_TEXT, answeredLater, appliedRecord, autoApplyDecision, cardRecord, cardUndo, restoreBeforeOffer, turnKey, withRecord } from './chat/autoApply.js';
import { asClassOf } from './draftClass.js';
import { solidNameOf } from './solidName.js';
import './chat/chatCards.css';
import './chat/chatPanel.css';
import { reveal } from './reveal.js';

// The faces, edges and corners pointed at in 3D that went with a question, as chips above it (live, saved and reloaded alike)
function PickChips({ turn }) {
  const chips = turnPickChips(turn);
  if (!chips.length && !turn.marks?.length) return null;
  return <div className="mtc-question-files mtc-question-picks" aria-label="Pointed at in 3D">{chips.map((chip, i) =>
    <span key={i} className="mtc-chip mtc-pick" title={chip.title}><Crosshair size={12} aria-hidden="true" />{chip.label}</span>)}<SentMarks marks={turn.marks} /></div>;
}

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
    {error && <p className="chat-error" role="alert">{error}</p>}
    <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview group between ribs'}</button> <InfoTip about="the preview">The preview checks four connecting lines and adds missing ribs and outputs to the production assembly when its existing group can identify it.</InfoTip>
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
        <strong>{instance.label}</strong><code>{wordOf(instance.symbol)}</code><span>{instance.bindings.ox || Object.entries(instance.bindings).find(([key]) => key.startsWith('o'))?.[1]}</span>
      </div>)}
      <p>Target bindings</p><dl>{Object.entries(result.instances.find(item => item.symbol === suggestion.source_symbol)?.bindings || {}).map(([port, value]) =>
        <React.Fragment key={port}><dt>{port}</dt><dd><code>{value}</code></dd></React.Fragment>)}</dl>
      <p className="chat-hint">Configuration: {suggestion.configuration_parameters.join(', ') || 'none'}. Existing connections: {result.instances.find(item => item.symbol === suggestion.source_symbol)?.consumers.join(', ') || 'none'}.</p>
    </details>
    <div className="chat-construction-fields"><label>Instance <input value={alias} onChange={event => { setAlias(event.target.value); setPreview(null); }} /></label>
      <label>Label <input value={label} onChange={event => { setLabel(event.target.value); setPreview(null); }} /></label>
      {Object.entries(bindings).map(([port, value]) => <label key={port}>{port}<input value={value} onChange={event => update(port, event.target.value)} /></label>)}
    </div>
    <p className="chat-hint">Only the profile is copied. <InfoTip about="the copy">The rails and the assembly membership do not change.</InfoTip></p>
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
      <span><strong>{candidates.get(symbol).label}</strong><small>{candidates.get(symbol).type} · {wordOf(symbol)}</small></span>
      <button className="icon-button" title={`Remove ${symbol} from selection`} aria-label={`Remove ${symbol} from selection`} onClick={() => onRemoveSymbol(symbol)}><X size={13} /></button>
    </li>)}</ol> : <p className="chat-hint">Click points or lines in 3D, Node, or the current-MT knowledge graph.</p>}
    <button className="button" disabled={!canSend || stale || !selected.length} onClick={onClarify}>
      <Crosshair size={14} />{result.requested_operation === 'add' ? 'Review placement reference' : 'Review selected geometry'}
    </button>
    {result.selected && <details className="chat-match"><summary>References to {result.selected.display_name}</summary>
      {result.selected_consumers.length ? <ul>{result.selected_consumers.map((item, index) =>
        <li key={`${item.symbol}:${item.slot}:${index}`}><code>{wordOf(item.symbol)}</code> · {item.slot}</li>)}</ul>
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
        <li key={symbol}><code>{wordOf(symbol)}</code> ← {[...(result.dependencies[symbol]?.inputs || []), ...(result.dependencies[symbol]?.references || [])].join(', ') || 'No indexed inputs'}</li>)}</ul></details>}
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
// failed can be handed to an agent run, which continues from it (resume). Both show on Agentic > Proposals.
const markApplied = (run, auto = false) => run && api('/api/harness/runs/chat-applied', { method: 'POST', body: JSON.stringify({ project: run.project, id: run.id, by: 'You', auto }) }).then(value => noteFactsProposed(run, value)).catch(() => {});
// the card's Undo, /undo and Go back to here tell the change's run it left the draft; /redo marks it applied again (CU-016)
const markUndone = run => run && api('/api/harness/runs/chat-applied', { method: 'POST', body: JSON.stringify({ project: run.project, id: run.id, by: 'You', undo: true }) }).catch(() => {});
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

// The exact MT change, coloured, one tick per changed run of lines (CH-012): "Apply selected" puts only the ticked ones in the draft, where
// it is built as any applied change is (a part that no longer builds shows there, and the card's Undo takes it back). Without the text the
// proposal was built on, the plain diff is shown as before.
function HunkDiff({ base, result, disabled, onApplySome }) {
  const view = useMemo(() => (typeof base === 'string' && result.proposed_source ? diffHunks(base, result.proposed_source, 2) : null), [base, result.proposed_source]);
  const [ticked, setTicked] = useState(() => new Set());
  if (!view || !view.count) return <details><summary>Exact MT change</summary><pre className="mtc-diff">{result.diff}</pre></details>;
  const toggle = hunk => setTicked(current => { const next = new Set(current); if (next.has(hunk)) next.delete(hunk); else next.add(hunk); return next; });
  const shownTick = new Set();
  return <details><summary>Exact MT change{view.count > 1 ? ` (${view.count} parts)` : ''}</summary>
    <div className="mtc-diff mtc-diff-hunks" role="table" aria-label="The MT change, line by line">
      {view.rows.map((row, i) => {
        const first = row.hunk !== undefined && !shownTick.has(row.hunk);
        if (first) shownTick.add(row.hunk);
        return <div key={i} role="row" className={`mtc-diff-line ${row.type}`}>
          <span className="mtc-diff-tick">{first && view.count > 1 && <input type="checkbox" aria-label={`Part ${row.hunk + 1} of the change`} checked={ticked.has(row.hunk)} disabled={disabled} onChange={() => toggle(row.hunk)} />}</span>
          <code>{row.type === 'gap' ? `… ${row.count} unchanged line${row.count === 1 ? '' : 's'}` : `${row.type === 'add' ? '+' : row.type === 'del' ? '-' : ' '} ${row.text}`}</code></div>;
      })}
    </div>
    {view.count > 1 && <p className="mtc-proposal-actions"><button type="button" className="button" disabled={disabled || !ticked.size || ticked.size === view.count}
      title="Put only the ticked parts in the draft"
      onClick={() => onApplySome({ ...result, proposed_source: withHunks(base, result.proposed_source, ticked), label: `${result.label || 'Proposed change'} (part)`, partial: [...ticked].sort() })}>
      Apply selected ({ticked.size} of {view.count})</button></p>}
  </details>;
}

function EditProposal({ result: proposed, reply = '', stale: turnStale, sourcePath, record, wait, always, onAlways, payload, onRewind, canRewind, onApplyCard, onUndoCard, undoState, onInsertDraft }) {
  // The card's state comes from the turn (turn.applied, saved on the server): it is the same after a thread switch or a reload, and
  // only the card that went in says so (audit CU-002, 003, 023). A drawing answer rebuilds the part: the card then shows the new proposal.
  const [result, setResult] = useState(proposed);
  const [rebuiltOn, setRebuiltOn] = useState(null);   // the draft a rebuilt proposal was built on: judged stale against it, not the turn's
  const stale = rebuiltOn != null ? !sameText(rebuiltOn, payload?.source) : turnStale;
  const applied = Boolean(record) && rebuiltOn == null, autoApplied = record?.how === 'auto';
  const apply = async () => { if (await onApplyCard?.(result, 'manual')) setRebuiltOn(null); };
  // Rewind across saves (chat/rewindSaves.js): the file's newest version and the time when the change went in (both on the record), so
  // once it is saved the card can offer the version saved just before it
  const where = projectFile(sourcePath);
  const [restore, setRestore] = useState({ step: 'idle' });
  const undo = undoState?.(result) || 'changed', undoable = applied && undo === 'undo';
  const undoTitle = undo === 'later' ? 'Later Chat changes are in the draft on top of this one: Go back to here takes them all back'
    : 'The draft was changed after this was applied: undo in the editor (Ctrl+Z) instead';
  // the draft as it was before this change went in (kept on the turn, CU-030): when Undo cannot take the change back alone because the draft
  // changed since, this puts that whole draft back, every edit since included, after a second click
  const restoreBefore = restoreBeforeOffer({ applied, undoable, record, source: payload?.source });
  const [restoreAsk, setRestoreAsk] = useState(false);
  const pointAtFix = () => window.dispatchEvent(new CustomEvent('mt-chat-point-fix', { detail: { path: sourcePath } }));
  // a whole new part can also be saved as a file of its own in this project, named as the assistant named it (editable)
  const project = String(sourcePath || '').startsWith('User Library/') ? sourcePath.split('/')[1] : '';
  const [partName, setPartName] = useState(result.suggested_name || '');
  const [saving, setSaving] = useState(false), [savedAs, setSavedAs] = useState(''), [saveError, setSaveError] = useState('');
  const saveAsPart = async () => {
    const name = partName.trim();
    if (!/^[A-Za-z_]\w*$/.test(name)) { setSaveError('A part name is letters, digits and _, starting with a letter.'); return; }
    setSaving(true); setSaveError('');
    try {
      const path = modelPath(project, name);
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
    <p className="mtc-proposal-head">{result.drawing?.verdict?.ok === false ? <TriangleAlert size={13} aria-hidden="true" className="mtc-warn-text" /> : <Check size={13} aria-hidden="true" />}<strong>{saidAbove(reply, result.summary) ? 'Proposed change' : result.summary}</strong></p>
    {result.before !== undefined && <p className="mtc-proposal-delta">{changeLine(result.before, result.after)}</p>}
    {(result.guards || []).map((row, i) => <p key={i} className="chat-hint mtc-guard" role="note"><strong>Check first:</strong> {row.message}</p>)}
    {result.looked?.said && <p className="chat-hint mtc-looked" role="note" title="The Chat took one view of the built change (not the open model) and compared it with the request"><strong>Looked at the result:</strong> {result.looked.said}</p>}
    {result.drawing && <DrawingReview review={result.drawing} payload={payload} onRebuilt={next => { setResult(next); setRebuiltOn(payload?.source ?? ''); }} />}
    <p className="chat-hint">Built and measured{result.replayable ? ` · ${result.steps.length} app command${result.steps.length === 1 ? '' : 's'}` : ''}. Not saved.{result.run && <> <InfoTip about="where this change is kept">Kept with the project's agent runs: <button type="button" className="mtc-link" onClick={openProposals}>Agents › Proposals</button></InfoTip></>}</p>
    {result.steps?.length > 0 && <details className="mtc-proposal-built"><summary>How it was built ({plainSteps(result.steps).length} steps)</summary>
      <ol className="mtc-proposal-steps">{plainSteps(result.steps).map((step, i) => <li key={i}>{step}</li>)}</ol>
      {(result.notes || []).length > 0 && <p className="chat-hint">{result.notes.join(' ')}</p>}</details>}
    <dl className="mtc-proposal-measures">{rows.map(row => <React.Fragment key={row.key}><dt>{row.label}</dt>
      <dd className={row.changed ? 'changed' : ''}>{row.changed && row.was ? <><s>{row.was}</s> → </> : null}{row.now}</dd></React.Fragment>)}</dl>
    {!(result.steps?.length > 0) && (result.notes || []).length > 0 && <p className="chat-hint">{result.notes.join(' ')}</p>}
    <HunkDiff base={payload?.source} result={result} disabled={stale || applied} onApplySome={async partial => { if (await onApplyCard?.(partial, 'manual')) { setResult(partial); setRebuiltOn(null); } }} />
    {wait && !applied && <p className="chat-hint" role="note">{wait}</p>}
    {stale && !applied && !wait && <p className="chat-hint">The model changed since this was proposed. Ask again to propose it on the current model.</p>}
    <div className="mtc-proposal-actions">
      <button type="button" className="button primary" disabled={stale || applied} onClick={apply}>
        {applied ? <><Check size={14} /> {autoApplied ? 'Applied automatically' : 'Applied to draft'}</> : result.kind === 'file' ? 'Replace this file’s draft' : 'Apply to draft'}</button>
      {result.kind !== 'file' && !applied && !always && onAlways && <button type="button" className="button" disabled={stale}
        title="Apply this change, and put every later change that passes every check in the draft without asking (change it by the Chat box)"
        onClick={() => { onAlways(); apply(); }}>Always put them in the draft</button>}
      {applied && <button type="button" className="button" disabled={!undoable} onClick={() => onUndoCard?.(result)}
        title={undoable ? 'Put the draft back as it was before this change (/redo puts it back)' : undoTitle}><RotateCcw size={14} /> Undo</button>}
      {applied && onRewind && result.kind !== 'file' && <button type="button" className="button" onClick={() => onRewind(result.proposed_source, result.label || 'Proposed change')}
        title="Take back this change and every Chat change after it (/redo puts them back)"><History size={14} /> Go back to here</button>}
      {applied && <button type="button" className="button" onClick={pointAtFix} title="Click the face, edge or corner that is wrong, then say what it should be">
        <Crosshair size={14} /> Point at what’s wrong</button>}
      {restoreBefore && !restoreAsk && <button type="button" className="button" onClick={() => setRestoreAsk(true)}
        title="The draft changed after this change went in, so Undo cannot take it back alone. This puts back the whole draft as it was just before it."><RotateCcw size={14} /> Restore the draft before this change</button>}
    </div>
    {restoreBefore && restoreAsk && <div className="mtc-proposal-actions mtc-restore-ask" role="group" aria-label="Restore the draft before this change">
      <span className="chat-hint">This puts back the draft as it was before “{result.label || 'this change'}”, and every edit made since goes with it (Ctrl+Z in the editor gets them back). Nothing is saved.</span>
      <button type="button" className="button primary" onClick={() => { setRestoreAsk(false); onInsertDraft?.({ proposed_source: record.before, label: `Back to the draft before “${result.label || 'Proposed change'}”`, undo: true }); }}>Restore it</button>
      <button type="button" className="button" onClick={() => setRestoreAsk(false)}>Keep the draft</button></div>}
    {offersRestore({ applied, kind: result.kind, project: where?.project, canUndo: undoable, canRewind: canRewind?.(result.proposed_source), state: restore }) &&
      <RestoreBeforeChange project={where.project} path={where.path} versionBefore={record?.version_before || ''} appliedAt={record?.at || ''} label={result.label || 'Proposed change'}
        state={restore} onState={setRestore} onRestore={(source, label) => onInsertDraft?.({ proposed_source: source, label, undo: true })} />}
    {applied && <FactsToRemember run={result.run} />}
    {applied && autoApplied && <p className="chat-hint">Put in the draft by itself. Undo takes it back. <InfoTip about="automatic changes">Changes go into the unsaved draft without asking. /undo also takes one back. To look at each change first, choose Ask before applying by the Chat box.</InfoTip></p>}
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

/** A message is shown as it was written, except the answers sent from a question card ("Answers to your questions:" / "My answers:",
 *  one "- [0] question → answer" line each): those read as a short list, the question quiet and the answer plain, with no [0] (the Chat
 *  look review, 2026-12-11: "[0] How should the pipe be held in the bracket? → bolt" read like code). The text sent is unchanged. */
const ANSWER_HEAD = /^\s*(Answers to your questions|My answers):\s*$/i;
function QuestionText({ text }) {
  const lines = String(text || '').split('\n');
  if (!ANSWER_HEAD.test(lines[0] || '')) return <p>{text}</p>;
  const rows = [], rest = [];
  for (const line of lines.slice(1)) {
    const match = /^\s*[-*]?\s*(?:\[\d+\]\s*)?(.+?)\s*(?:→|->)\s*(.+)$/.exec(line);
    if (match) rows.push({ asked: match[1], answer: match[2] }); else if (line.trim()) rest.push(line.replace(/^\s*-\s*/, ''));
  }
  return <div className="mtc-answers"><p className="mtc-answers-head">Your answers</p>
    <ul>{rows.map((row, i) => <li key={i}><span className="mtc-dim">{row.asked}</span> <strong>{row.answer}</strong></li>)}</ul>
    {rest.length > 0 && <p>{rest.join(' · ')}</p>}</div>;
}

/** A change's steps in plain words, folded away on the card: "Inserted Geometry.Solids.RevolveProfile as revolve2" reads "Revolve profile
 *  (revolve2)"; the points, lines and planes a feature is built on are left out (the clevis card listed 27 rows of them, 2026-12-11). */
const CONSTRUCTION = /^Geometry\.(Points|Curves|Planes|Sketches\.SketchPoints)\./;
export const plainSteps = steps => (steps || []).flatMap(step => {
  const text = String(step || '');
  const inserted = /^Inserted ([\w.]+) as (\w+)$/.exec(text);
  if (!inserted) return [text];
  if (CONSTRUCTION.test(inserted[1])) return [];
  const words = inserted[1].split('.').pop().replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase();
  return [`${words.charAt(0).toUpperCase()}${words.slice(1)} (${inserted[2]})`];
});

function Evidence({ observation, question, reply, resolvePick, answered, fresh, onAsk, onDraftText, selectedSymbols, geometryItems, onRemoveSymbol, onClearSymbols, onUseLoop, onClarify, canSend, onPreview, onLocateReuse, onInsertDraft, onUndoInsert, onProfileFocus, previewBusy, sourceHash, stale, payload, cardProps, always, onAlways, onRewind, canRewind }) {
  const { skill, result } = observation;
  if (result.error) return <p className="chat-error">{plainToolError(observation.label || skill, result.error)}</p>;
  if (skill === 'ask_person') return <QuestionCard result={result} canSend={canSend} onAsk={onAsk} resolvePick={resolvePick} answered={answered} fresh={fresh} />;
  if (skill === 'understand_request') return <RequestCard result={result} canSend={canSend} onAsk={onAsk} payload={payload} answered={answered} />;
  if (skill === 'plan_part') return <PlanCard result={result} payload={payload} canSend={canSend} onAsk={onAsk} onInsertDraft={onInsertDraft} onUndoInsert={onUndoInsert} onDraftText={onDraftText} answered={answered} />;
  if (skill === 'propose_edit') return <EditProposal result={result} reply={reply} stale={stale} sourcePath={payload.source_path} always={always} onAlways={onAlways} payload={payload} onRewind={onRewind} canRewind={canRewind} onInsertDraft={onInsertDraft} {...cardProps?.(observation)} />;
  if (skill === 'propose_optimisation') return <ProposedStudy result={result} sourcePath={payload.source_path} stale={stale} />;
  if (skill.startsWith('doc_')) return <DocumentCard skill={skill} result={result} />;   // documents the assistant read, and its plans
  if (skill === 'ask_helper') return <HelperStep result={result} />;
  if (skill === 'feedback_draft') return <BugReportCard draft={result} />;   // a person's click saves it, never the Chat (harness/feedback_tools.py)
  if (skill === 'feedback_find') return <KnownReports result={result} />;
  if (skill === 'web_open' || skill === 'web_search') return <WebPageCard skill={skill} result={result} canSend={canSend} />;   // a page read for a build (harness/web_tools.py)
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

/** What was looked through before a bug report: pages that may explain it, and reports already here. */
function KnownReports({ result }) {
  return <details className="chat-raw"><summary>{(result.reports || []).length ? `${result.reports.length} report${result.reports.length === 1 ? '' : 's'} like this` : 'Not reported yet'}</summary>
    <ul>{(result.reports || []).map(row => <li key={row.id}>{row.title} <small>({row.status}, {row.created})</small>{row.resolution && <small> {row.resolution}</small>}</li>)}
      {(result.how_it_works || []).map(row => <li key={row.title}>{row.title} <small>({row.where})</small></li>)}</ul></details>;
}

/** A question the Chat delegated to a read-only helper: one line, its answer and evidence folded, marked as the helper's. */
function HelperStep({ result }) {
  return <details className="chat-raw chat-helper">
    <summary>asked a helper: {result.task}</summary>
    <p><b>The helper's answer</b> ({result.model || 'same model'}, {result.steps} step{result.steps === 1 ? '' : 's'}, {Math.round(result.seconds || 0)} s): {result.answer}</p>
    {(result.evidence || []).length > 0 && <ul>{result.evidence.map((row, i) => <li key={i}><code>{row.tool}</code> {row.ok ? '' : '(refused) '}{row.result}</li>)}</ul>}
    <p className="chat-hint">{result.note}</p>
  </details>;
}

// the skills whose results are cards of their own under an answer; every other observation (the model inspection) is a step, shown inside the steps
const CARD_SKILLS = new Set(['web_open', 'web_search', 'feedback_draft', 'ask_person', 'understand_request', 'plan_part', 'propose_edit', 'propose_optimisation', 'match_group', 'find_producers', 'plan_construction', 'clarify_geometry', 'trace_geometry_completion']);
/** One line for a folded card: what it was about, in the words its head shows. */
function cardTitle({ skill, result = {} }) {
  if (skill === 'plan_part') return `${result.title || 'Part'} · plan`;
  if (skill === 'understand_request') return `${result.record?.subject || 'Request'} · ${(result.questions || []).length ? 'questions' : 'request'}`;
  if (skill === 'propose_edit') return result.title || 'Proposed change';
  if (skill === 'propose_optimisation') return 'Proposed study';
  if (skill === 'feedback_draft') return `Draft bug report: ${result.title || ''}`;
  if (skill === 'ask_person') return `${(result.questions || []).length} question${(result.questions || []).length === 1 ? '' : 's'} for you`;
  if (skill.startsWith('doc_')) return 'Document';
  return skill.replace(/_/g, ' ');
}

const lastAnswerAbout = (turns, prefix) => (turns.at(-1)?.observations || []).some(item => String(item.skill || '').startsWith(prefix));   // the turn before this one was about it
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

// The line under an answer, as OpenCode writes it: what the turn did, the model, the time and the speed (assistant.chatColour colours it)
export function answerFoot(turn) {
  const metrics = turn.metrics || {}, parts = [];
  parts.push(turn.live || turn.build ? 'Build' : turn.mode === 'change' || turn.proposal ? 'Change' : 'Answer');
  if (turn.model) parts.push(turn.model);
  const start = { pipeline: 'request read first', router: 'route picked first' }[metrics.start];   // how the message started, when not the model's own choice (CH-013)
  if (start) parts.push(start);
  const seconds = Number(turn.seconds || 0);
  if (seconds > 0) parts.push(seconds >= 60 ? `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s` : `${seconds.toFixed(seconds < 10 ? 1 : 0)}s`);
  if (metrics.output_tokens > 0 && metrics.model_s > 0) parts.push(`${(metrics.output_tokens / metrics.model_s).toFixed(1)} tok/s`);
  const thousands = value => value >= 1000 ? `${(value / 1000).toFixed(value >= 10000 ? 0 : 1)}k` : String(value);
  if (metrics.input_tokens > 0 || metrics.output_tokens > 0) parts.push(`${thousands(metrics.input_tokens || 0)} in · ${thousands(metrics.output_tokens || 0)} out`);   // CH-026
  return parts.length > 1 ? parts : [];
}
// Ask again with another local model, for this one answer (CH-023): the chip's model stays as it is
function RetryWith({ current, address, disabled, onPick }) {
  const [rows, setRows] = useState(null), [open, setOpen] = useState(false);
  const toggle = () => {
    setOpen(value => !value);
    if (rows === null) listModels(address).then(listing => setRows((listing.models || []).map(row => row.name).filter(name => name && name !== current && !/[:-]cloud$/.test(name))))
      .catch(() => setRows([]));
  };
  return <span className="mtc-retry-with">
    <button type="button" className="mtc-tool" title="Ask again with another model" aria-label="Ask again with another model" aria-haspopup="menu" aria-expanded={open} disabled={disabled} onClick={toggle}><ChevronDown size={12} /></button>
    {open && <div className="mtc-pop mtc-menu" role="menu" aria-label="Ask again with">
      <small className="mtc-menu-head">Ask again with</small>
      {rows === null ? <p className="mtc-dim mtc-small mtc-pad">Reading the models…</p> : !rows.length ? <p className="mtc-dim mtc-small mtc-pad">No other local model is installed.</p>
        : <div className="chat-actions">{rows.map(name => <button key={name} type="button" role="menuitem" className="mtc-row" onClick={() => { setOpen(false); onPick(name); }}><span>{name}</span></button>)}</div>}
      <p className="mtc-dim mtc-small mtc-pad">For this answer only; the chip keeps {current}.</p>
    </div>}
  </span>;
}

// How full the conversation is for the local model (CH-019): a ring, amber from 60 %, red past the budget; a click shows /context
function ContextRing({ fill, onClick }) {
  const share = Math.max(0, Math.min(1, fill.used / fill.budget)), round = 2 * Math.PI * 6;
  const tone = fill.used > fill.budget ? 'over' : share >= 0.6 ? 'high' : 'ok';
  return <button type="button" className={`mtc-context-ring ${tone}`} onClick={onClick} aria-label={`Conversation ${Math.round(share * 100)} % full`}
    title={`About ${fill.used.toLocaleString('en-US')} of ${fill.budget.toLocaleString('en-US')} tokens (${Math.round(share * 100)} %). Older turns are folded into a summary when it is full. Click for /context.`}>
    <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" className="track" /><circle cx="8" cy="8" r="6" className="bar" strokeDasharray={`${share * round} ${round}`} transform="rotate(-90 8 8)" /></svg></button>;
}

function AnswerFoot({ turn }) {
  const parts = answerFoot(turn);
  if (!parts.length) return null;
  return <p className="mtc-answer-foot"><b>{parts[0]}</b>{parts.slice(1).map(part => ` · ${part}`).join('')}</p>;
}

export default function ChatPanel({ visible, active = true, onShowDraft, compact = false, workspace, sourcePath, source, selectedSymbol, blocked, draftError = '', onShowObject,
  onSelectSymbol, onGeometrySelectionChange, geometryItems = [], reusePlan, onReusePlan, onReuseStep, onReuseApplied, onReuseUndone, onLocateReuse, onInsertDraft, onProfileFocus, moduleOfObject, marker = '' }) {
  const fileProject = sourcePath.startsWith('User Library/') ? sourcePath.split('/')[1] : '';
  const [room, setRoom] = useState(() => chatRoom.on);   // "More room": shared by every open file's chat (one dock, one ribbon)
  useEffect(() => { const follow = event => setRoom(Boolean(event.detail?.on)); window.addEventListener(CHAT_ROOM_EVENT, follow); return () => window.removeEventListener(CHAT_ROOM_EVENT, follow); }, []);
  const [status, setStatus] = useState(null), [project, setProject] = useState(fileProject);
  const [context, setContext] = useState(null), [template, setTemplate] = useState('');
  const [turns, setTurns] = useState([]), [threads, setThreads] = useState([]), [threadId, setThreadId] = useState(null);
  const [openCode, setOpenCode] = useState(pickedModel);   // the OpenCode model this conversation goes to, '' for the Studio assistant
  const turnsRef = useRef(turns); turnsRef.current = turns;   // the conversation so far, for a live build started after an await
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
  const filesRef = useRef([]); filesRef.current = files;
  const addRowsToBox = rows => {   // pictures beyond MAX_IMAGES are said, not dropped silently when the message is sent
    const next = addRows(filesRef.current, rows);
    filesRef.current = next.files; setFiles(next.files);
    if (next.dropped.length) setError(droppedText(next.dropped));
  };
  // a picture or PDF is read before it is in the box: a message sent meanwhile waits for it, or went without it (2026-12-11)
  const readingRef = useRef(new Set()), [reading, setReading] = useState(0);
  const waitForFiles = async () => { while (readingRef.current.size) await Promise.allSettled([...readingRef.current]); };
  const addFiles = list => {
    const job = readFiles(list);
    readingRef.current.add(job); setReading(readingRef.current.size);
    return job.finally(() => { readingRef.current.delete(job); setReading(readingRef.current.size); });
  };
  const readFiles = async list => {
    setError('');
    for (const file of [...(list || [])]) {
      const kind = kindOf(file);
      if (!kind) { setError(`${file.name}: the Chat takes pictures (PNG, JPEG), PDF drawings and STEP files.`); continue; }
      if (kind === 'pdf') {   // a drawing as a PDF: the Studio renders its first pages, which go to the model as pictures
        try {
          const { pages } = await api('/api/chat/drawing-pages', { method: 'POST', body: JSON.stringify({ data: await fileData(file) }) });
          const rows = pages.map((url, i) => ({ kind: 'image', name: pages.length > 1 ? `${file.name} p${i + 1}` : file.name, url }));
          addRowsToBox(rows);
        } catch (failure) { setError(`${file.name}: ${failure.message}`); }
        continue;
      }
      try {
        const row = kind === 'image' ? { kind, name: file.name || 'picture', url: await pictureData(file) } : { kind, name: file.name, file };
        addRowsToBox([row]);
      } catch { setError(`${file.name} could not be read.`); }
    }
  };
  const stepJobs = useSyncExternalStore(subscribeSteps, getJobs);
  // The draft and its state as they are now, for code that runs after an await (an answer arrives a minute after its question was sent:
  // the closure of that render holds the draft of then, CU-001)
  const sourceRef = useRef(source), blockedRef = useRef(blocked), pendingRef = useRef(false), activeRef = useRef(active);
  // A change never goes in by itself over a draft that does not build. Keep each update on a line of its own: code after a // never runs (CH-001)
  sourceRef.current = source;
  blockedRef.current = blocked || Boolean(draftError);
  pendingRef.current = pending;
  activeRef.current = active;
  const pickingRef = useRef(false);   // some card or the crosshair is pointing in 3D: its Escape is not Stop
  useEffect(() => { const on = event => { pickingRef.current = Boolean(event.detail?.active); }; window.addEventListener('mt-pick-points', on); return () => window.removeEventListener('mt-pick-points', on); }, []);
  const [epoch, setEpoch] = useState(0);   // the thread shown: a new one gives every turn a new key, so no card keeps another thread's state
  const [receipt, setReceipt] = useState(null);   // { turn, index, label, line, warning }: a change put in the draft by itself, above the box
  const [hint, setHint] = useState('');   // a quiet note above the box (a project rule that only warns), not an error
  const messagesRef = useRef(null), scopeRef = useRef(''), rootRef = useRef(null), abortRef = useRef(null), textareaRef = useRef(null), contextSourceRef = useRef(null);
  const storageKey = `mt-chat:${project}:${sourcePath}`;
  const [openDocument, setOpenDocument] = useState('');
  useEffect(() => { const on = event => setOpenDocument(event.detail?.reference || ''); window.addEventListener('mt-docs-open', on); return () => window.removeEventListener('mt-docs-open', on); }, []);
  // "this edge": the person points at a face, edge or corner in 3D; it goes with the next message as the kernel's selector words for it
  const [pointing, setPointing] = useState(false), [pick, setPick] = useState(null);
  const pickTrail = useRef([]);   // the last two picks, for /measure between them
  useEffect(() => {   // "Point at what's wrong" on a proposal card: aim at the part, and start the message that says what is wrong
    const start = event => {   // only the chat of the card's own file (every open tab keeps its chat mounted)
      if (event.detail?.path != null && event.detail.path !== sourcePath) return;
      setPointing(true); setText(current => current.trim() ? current : 'This is wrong: '); textareaRef.current?.focus?.(); };
    window.addEventListener('mt-chat-point-fix', start);
    return () => window.removeEventListener('mt-chat-point-fix', start);
  }, [sourcePath]);
  useEffect(() => { setPick(null); setPointing(false); pickTrail.current = []; }, [sourcePath]);
  // A click in 3D as the kernel names it: the face, edge or corner, its feature, the selector words and the point in mm. Shared by the
  // crosshair above and the question cards, which take places as answers (chat/QuestionCard.jsx). Null for a click on nothing.
  const resolvePick = React.useCallback(async detail => {
    const { kind, point, direction, objectId } = detail || {};
    if (!['face', 'edge', 'vertex'].includes(kind)) return null;
    const owner = moduleOfObject?.(objectId) || '';
    const solid = solidNameOf(source, owner);
    const command = kind === 'edge' ? 'pick.edge_words' : kind === 'vertex' ? 'pick.corner_words' : 'pick.words';
    let found = null;
    const named = kind === 'face' ? faceAt(sourcePath, source, objectId, point, direction) : null;   // the name and size the message gives it
    if (solid) {
      try { found = await api('/api/library/command', { method: 'POST', body: JSON.stringify({ command, params: { solid, picks: [kind === 'face' ? { point, direction } : { point }] }, source_path: sourcePath, source }) }); }
      catch { /* no words: the point and the feature still go with the message */ }
    }
    const words = found?.words || [];
    return { kind: kind === 'vertex' ? 'corner' : kind, owner, solid, words, selector: words.length ? `${solid}[${words.join(',')}]` : '',
      meaning: words.map(word => found?.meanings?.[word] || word).join('; '), point_mm: (point || []).map(value => Math.round(value * 1e5) / 100),
      direction: direction || null, body: objectId || '', at_m: point || null, ...await named };
  }, [moduleOfObject, sourcePath, source]);
  const marking = useMarks({ sourcePath, source, moduleOfObject }), [drawing, setDrawing] = useState(false);   // a spot, circle, line or arrow drawn on the view
  const stopDrawing = React.useCallback(() => setDrawing(false), []);
  useEffect(() => { if (!active || !visible) setDrawing(false); }, [active, visible]);
  // what the person looks at and points at, for a build that starts without a turn of the Chat (/live, OpenCode): the server writes the lines (live_build.py)
  const lookingAt = (sentPick, marks) => ({ view: viewNow(sourcePath, { marker }), ...(sentPick ? { pick: sentPick } : {}), ...(marks.length ? { marks } : {}), selected_symbols: selectedSymbols.length ? selectedSymbols : selectedSymbol ? [selectedSymbol] : [] });
  useEffect(() => {
    if (!pointing) return undefined;
    const aim = on => window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: on ? { active: true } : { active: false } }));
    aim(true);
    const cancel = event => { if (event.key === 'Escape') setPointing(false); };
    const got = async event => {
      if (!['face', 'edge', 'vertex'].includes(event.detail?.kind)) return;
      setPointing(false);
      const found = await resolvePick(event.detail);
      setPick(found);
      if (found) pickTrail.current = [...pickTrail.current, found].slice(-2);
    };
    window.addEventListener('mt-point-picked', got); window.addEventListener('keydown', cancel);
    return () => { window.removeEventListener('mt-point-picked', got); window.removeEventListener('keydown', cancel); aim(false); };
  }, [pointing, resolvePick]);
  // a draft that does not build (CU-021): the Chat still answers, with the build error, so the person can ask it to fix the draft
  const payload = { project, source_path: sourcePath, source, selected_symbol: selectedSymbol, template_path: template, ...(draftError ? { draft_error: String(draftError).slice(0, 1500) } : {}) };
  const enabledProjects = (status?.projects || []).filter(row => row.enabled);
  const remoteHost = (() => { try { const url = new URL(status?.endpoint || ''); return ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname) ? '' : url.hostname; } catch { return ''; } })();
  const starters = starterQuestions({ workspace, source, sourcePath, selectedSymbol });
  const enabled = enabledProjects.some(row => row.project_id === project);
  const modelName = (sourcePath || '').split('/').filter(Boolean).pop()?.replace(/\.mt$/, '').trim() || (sourcePath ? 'this model' : 'No model'),   // never empty: "Ask about , change it" on a new draft (#15, 2026-12-22)
    count = (pattern) => (String(source || '').match(pattern) || []).length;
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
    setTurns([]); setThreads([]); setThreadId(null); setEpoch(n => n + 1); setReceipt(null);
    scopeRef.current = storageKey;
    if (!project || !enabled) return;
    setRestoring(true);
    const controller = new AbortController();
    const remembered = sessionStorage.getItem(storageKey);
    const list = api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath }), signal: controller.signal })
      .then(value => setThreads(value.threads)).catch(failure => { if (failure.name !== 'AbortError') setError(failure.message); });
    const restore = remembered ? api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: remembered }), signal: controller.signal })
      .then(value => { setThreadId(value.thread_id); setTurns(value.turns); setOpenCode(current => conversationModel(value.turns) ?? current); })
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
  const [building, setBuilding] = useState(false);   // an agent builds in this file: its card grows as an answer does, and is followed the same way
  useEffect(() => {
    if (!visible || !active || !enabled || !status?.graph_available || blocked) return;   // a hidden tab's chat does not read the model on every edit
    if (building) return;   // nor while an agent builds: the draft changes every step and each read was cancelled by the next (#16, 2026-12-22); it reads once at the end
    const controller = new AbortController();
    // typing in the code changes `source` on every key: the context is read 1 s after the last one, not per key (SPD-014). Other changes read at once.
    const typed = contextSourceRef.current?.sourcePath === sourcePath && contextSourceRef.current.source !== source;
    contextSourceRef.current = { source, sourcePath };
    // a read replaced by a newer one is cancelled, and a connection the busy server reset during a live build is read once more: neither is
    // shown as "Failed to fetch" (2026-12-11, seen under a /live build)
    const read = () => api('/api/chat/context', { method: 'POST', body: JSON.stringify(payload), signal: controller.signal });
    const start = () => {
      setLoading(true); setContextError('');
      read().catch(failure => controller.signal.aborted || failure.name === 'AbortError' || !/failed to fetch|network|reset/i.test(failure.message || '') ? Promise.reject(failure)
        : new Promise(resolve => setTimeout(resolve, 800)).then(() => { if (controller.signal.aborted) throw failure; return read(); }))
        .then(setContext).catch(failure => { if (failure.name !== 'AbortError' && !controller.signal.aborted) { setContext(null); setContextError(failure.message); } })
        .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    };
    const timer = typed ? setTimeout(start, 1000) : (start(), 0);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [visible, active, project, sourcePath, source, selectedSymbol, template, enabled, status?.graph_available, blocked, draftError, building]);
  useEffect(() => {   // a new question goes to the top of the view, as in Claude: the answer then fills the space below it
    if (!visible || !messagesRef.current) return;
    const viewport = messagesRef.current;
    const target = viewport.querySelector('.mtc-live') || [...viewport.querySelectorAll('.chat-turn')].at(-1);
    if (target) viewport.scrollTop += target.getBoundingClientRect().top - viewport.getBoundingClientRect().top - 8;
  }, [turns.length, Boolean(live), visible]);
  const [queued, setQueued] = useState([]);
  const branchFrom = useRef(null), [branching, setBranching] = useState(false);   // Edit on an earlier message (CH-010)   // messages typed while an answer is written, sent in turn when it ends (CH-009)
  useEffect(() => {
    let timer = 0;
    const change = event => {
      if (event.detail?.path !== sourcePath) return;
      window.clearTimeout(timer);
      if (event.detail.running) { followRef.current = true; setBuilding(true); } else timer = window.setTimeout(() => setBuilding(false), 1500);   // its last words come with the end
    };
    setBuilding(Boolean(liveBuildOf(sourcePath)));
    window.addEventListener(LIVE_EVENT, change);
    return () => { window.clearTimeout(timer); window.removeEventListener(LIVE_EVENT, change); };
  }, [sourcePath]);
  useEffect(() => {   // a build still working on this file from before a reload, a closed tab or Save as: its card comes back, with Stop (CH-004)
    if (!fileProject || !sourcePath || restoring || liveBuildOf(sourcePath)) return undefined;   // after the thread is read back, which replaces the turns
    let alive = true;
    api('/api/harness/live/running', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath }) }).then(found => {
      const run = found?.running?.[0];
      if (!alive || !run || liveBuildOf(sourcePath) || turnsRef.current.some(turn => (turn.slash?.live?.id || turn.slash?.rejoin?.id || turn.live?.id) === run.id)) return;
      // asked first (CH-022): following it puts its steps into the draft from now on, over any edit made since
      addSlash(`/live ${run.task}`.slice(0, 300), { command: 'live', title: `${run.agent ? agentName(run.agent) : 'An agent'} is still building this file`, ok: true,
        lines: [`“${String(run.task || '').slice(0, 160)}”. Follow it to see its steps go into the draft from now on, or stop it.`],
        rejoin: { id: run.id, project: run.project, path: run.path, task: run.task, before: run.before ?? sourceRef.current, ...(run.agent ? { agent: run.agent, model: run.model } : {}) } });
    }).catch(() => {});
    return () => { alive = false; };
  }, [fileProject, sourcePath, restoring]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // while an answer is written or an agent builds, keep its newest part in view: text, thoughts, to-dos and tool rows alike. Only the
    // reader's own scroll up stops it (followRef), and scrolling back to the bottom or Jump to the latest starts it again
    const viewport = messagesRef.current;
    if (!(live || building) || !viewport) return;
    let timer = 0;   // a short timer, not an animation frame: frames stop in a window that is not drawn, and the follow must not
    const follow = () => { if (!timer) timer = window.setTimeout(() => { timer = 0; if (followRef.current) viewport.scrollTop = viewport.scrollHeight; }, 30); };
    const observer = new MutationObserver(follow);
    observer.observe(viewport, { childList: true, subtree: true, characterData: true });
    follow();
    return () => { observer.disconnect(); window.clearTimeout(timer); };
  }, [Boolean(live) || building]);   // eslint-disable-line react-hooks/exhaustive-deps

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
  useEffect(() => {   // an unsent message waits for you when you come back; pictures, STEP files and a note belong to the chat they were added to
    setText(sessionStorage.getItem(`${storageKey}:draft`) || ''); setSideView(null); setOpenSource(null);
    setFiles([]); filesRef.current = []; setNote(null); noteRef.current = null; setNoteOpen(false);
  }, [storageKey]);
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
    const on = event => { if (!activeRef.current) return; commandRef.current = event.detail; setCommandTick(n => n + 1); };   // another tab's chat leaves it
    window.addEventListener('mt-chat-command', on);
    return () => window.removeEventListener('mt-chat-command', on);
  }, []);
  useEffect(() => {   // a command waits until this chat is the open one and ready, then asks or fills the box; an old one is dropped
    const command = commandRef.current;
    // only the chat of the tab on screen: every open file keeps its chat mounted, and one ribbon click must not ask in each of them
    if (!command || !visible || !active || (!canSend && command.mode !== 'draft')) return;   // filling the box needs no ready chat
    commandRef.current = null;
    if (Date.now() - (command.at || 0) > 15000) return;
    if (command.mode === 'ask' && command.text) send(command.text, undefined, false,   // a card may send the drawing again with its answers
      (command.images || []).slice(0, MAX_IMAGES).map((url, i) => ({ kind: 'image', url, name: `drawing-${i + 1}.png` })));
    else if (command.mode === 'draft') { typeText(command.text || ''); setNote(command.note || null); setNoteOpen(false); window.setTimeout(() => textareaRef.current?.focus(), 60); }
  }, [commandTick, canSend, visible, active]);
  // attached: the box's files ({ kind: 'image' | 'step' }) and, for Ask again, the turn's pick ({ kind: 'pick', pick })
  const send = async (message, action, preserveDraft = false, attached = [], extra = {}) => {   // extra: { skill } or { plan_only } from a / command
    window.dispatchEvent(new CustomEvent('mt-walkthrough', { detail: { step: 'ask' } }));   // ticks "Ask the Chat" on the Start page
    const steps = attached.filter(item => item.kind === 'step'), images = attached.filter(item => item.kind === 'image').slice(0, MAX_IMAGES);
    const givenPick = attached.find(item => item.kind === 'pick')?.pick || null, givenMarks = attached.find(item => item.kind === 'marks')?.marks || null;
    if (steps.length) {   // a STEP file needs no model: the Studio imports and rebuilds it, shown on its own card
      steps.forEach(item => startStep(item.file));
      setFiles(current => current.filter(item => item.kind !== 'step'));
      if (!images.length && !message.trim()) return;
      if (!images.length && !canSend) return;
    }
    if (openCode && !action && !extra.plan_only) {   // a / command's skill goes with it: it once sent the turn to the Studio's own model instead (2026-12-22)
      if (!message.trim() && !images.length) return;
      sendOpenCode(message.trim() || 'Build the part in this picture.', images, givenPick || pick, extra.skill || '', givenMarks);
      return;
    }
    if (!message.trim() && images.length) message = 'What is in this picture, and what sizes can you read from it?';
    if (!canSend || !message.trim()) return;
    const ready = givenMarks ? { marks: givenMarks } : await marking.ready();
    if (ready.problem) { setError(ready.problem); return; }   // a mark whose face is gone is asked for again, never guessed
    const marks = ready.marks, drawnMarks = marking.now();
    if (images.length) setFiles(current => current.filter(item => !images.includes(item)));
    const pictures = images.map(item => item.url);
    const sentNote = noteRef.current; if (sentNote) setNote(null);
    const branch = !action && !extra.plan_only && branchFrom.current ? branchFrom.current : null;
    if (branch) {   // the turns from the edited one on are kept, greyed, and no longer sent to the model
      extra = { ...extra, branch_from_turn: branch }; branchFrom.current = null; setBranching(false);
      setTurns(current => current.map(row => row.turn_id >= branch ? { ...row, branched_out: true } : row));
    }
    const request = sentNote ? `${message}

${sentNote.text}`.slice(0, 7900) : message;
    const requestScope = storageKey;
    const controller = new AbortController(); abortRef.current = controller;
    setPending(true); pendingRef.current = true; setError(''); setHint(''); setReceipt(null); setMenuOpen(false); if (!preserveDraft) typeText('');
    const sentSource = source;   // the draft this question is about: an answer's change goes in by itself only onto this same draft
    window.dispatchEvent(new CustomEvent('mt-chat-follow', { detail: { on: false } }));   // the last answer's views stop being followed
    followRef.current = true;   // a new question: follow its answer as it is written
    const started = Date.now();
    const sentPick = givenPick || pick, picks = sentPick ? [sentPick] : []; if (!givenPick) setPick(null);   // the pointed face, edge or corner goes with this message, shown on it
    setDrawing(false); if (!givenMarks) marking.clear();
    let partial = { question: message, pictures, picks, marks, note: noteRef.current, steps: [], thoughts: [], text: '', status: 'Starting', started };
    setLive(partial);
    const update = change => { partial = { ...partial, ...change }; if (scopeRef.current === requestScope) setLive(partial); };
    try {
      const mentions = mentionsIn(message, mentionable);   // the @labels that name something: a context line each (chat/mentions.py)
      const value = await streamChat({ ...payload, selected_symbols: selectedSymbols, ...(sentPick ? { pick: sentPick } : {}), ...(marks.length ? { marks } : {}), view: viewNow(sourcePath, { marker }), ...(mentions.length ? { mentions } : {}),
        thread_id: threadId, message: request, action, changes: getSetting('assistant.chatChanges') || 'ask', build_with: getSetting('assistant.chatBuild') || 'agent',
        ...(ABOUT_A_BUG.test(message) || extra.skill === 'report-a-bug' || lastAnswerAbout(turnsRef.current, 'feedback_') ? { recent: recentTrouble() } : {}),
        reader_model: getSetting('assistant.readerModel') || '', agent_model: getSetting('assistant.agentModel') || '', web: getSetting('assistant.chatWeb') !== 'off', ...extra, ...(pictures.length ? { images: pictures } : {}), output_type: action === 'producers' ? outputType : undefined, workspace: workspace === 'documents' ? 'documents' : undefined, document: workspace === 'documents' && openDocument ? openDocument : undefined },
      controller.signal, event => {
        if (event.type === 'thread') partial = { ...partial, thread: event.thread_id };   // a new conversation's id: a stopped turn is saved in it (CU-014)
        else if (event.type === 'status') update({ status: event.text });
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
      // Apply to draft: the first change that passed every check goes in by itself, but only onto the draft the question was sent with
      // and never over an edit made while the answer was written, nor into a draft that does not build (chat/autoApply.js, CU-001)
      const decision = autoApplyDecision({ mode: getSetting('assistant.chatChanges'), observations: value.observations, sentSource, currentSource: sourceRef.current, blocked: blockedRef.current, live: Boolean(liveBuildOf(sourcePath)) });
      let turn = { question: message, pictures, picks, note: sentNote, ...value, thoughts: value.thoughts || partial.thoughts, steps: partial.steps, fresh: true };
      if (decision.action === 'wait') turn = { ...turn, autoWait: { index: decision.index, reason: decision.reason } };
      let record = null;
      if (decision.action === 'apply') {
        const change = value.observations[decision.index].result;
        const done = await insertDraft({ proposed_source: change.proposed_source, label: change.label || 'Proposed change', auto: true, run: change.run });
        if (done) {
          record = appliedRecord({ how: 'auto', before: done.before, after: done.after, label: change.label });
          turn = withRecord(turn, decision.index, record);
          markApplied(change.run, true);
          setReceipt({ turnId: turn.turn_id, index: decision.index, label: change.label || 'Proposed change', line: changeLine(change.before, change.after), warning: done.warning });
        }
      }
      setTurns(current => [...current, turn]);
      if (!value.build?.task) chime(value.observations?.some(row => row.skill === 'ask_person') ? 'ask' : 'done', (Date.now() - started) / 1000);   // a build that follows makes its own
      if (record) keepRecord(turn, decision.index, record);
      if (value.build?.task) buildLive(turn, value.build, sentSource);   // the change was handed to the design agent: it builds live under this answer
      setThreads(current => current.some(item => item.thread_id === value.thread_id) ? current : [{ thread_id: value.thread_id, title: message }, ...current]);
      api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath }) }).then(listed => { if (scopeRef.current === requestScope) setThreads(listed.threads); }).catch(() => {});   // the server's title for a new conversation, and the new order
      if (value.remembered) setNotesVersion(version => version + 1);
      const reviewRequested = value.observations?.some(item =>
        ['clarify_geometry', 'trace_geometry_completion'].includes(item.skill) && !item.result?.error);
      setSelectionActive(Boolean(reviewRequested));
      if (!reviewRequested) setSelectedSymbols([]);
      return true;   // answered (a project command then runs its checks)
    } catch (failure) {
      if (scopeRef.current !== requestScope) return;
      const cut = failure.name !== 'AbortError' && (partial.text || partial.steps?.length);   // it failed part way: keep what came, as for Stop (CH-008)
      if (failure.name === 'AbortError' || cut) {   // Stop: keep what was written, marked as stopped; the server saves it so too, in this conversation (CU-014)
        if (partial.thread && !threadId) { setThreadId(partial.thread); sessionStorage.setItem(storageKey, partial.thread); }
        setTurns(current => [...current, { question: message, pictures, picks, marks, note: sentNote, reply: partial.text, steps: partial.steps, thoughts: partial.thoughts, plan: partial.plan, stopped: true, ...(cut ? { interrupted: failure.message || 'The connection dropped.' } : {}), action,
          seconds: Math.round((Date.now() - started) / 100) / 10, context: { source_hash: context?.source_hash, source_set_hash: context?.source_set_hash } }]);
        if (cut) { setError(`${failure.message} What came before it is kept above: Continue, or send the question again.`); chime('error', (Date.now() - started) / 1000); }
      } else {   // nothing was sent: the message comes back as it was, with its pictures, pick and note (the STEP measurements)
        setError(failure.message); typeText(message); chime('error', (Date.now() - started) / 1000);
        if (images.length) setFiles(current => [...images, ...current.filter(item => !images.some(image => image.name === item.name))]);
        if (sentPick) setPick(sentPick);
        if (!givenMarks) marking.restore(drawnMarks);
        if (sentNote) { setNote(sentNote); noteRef.current = sentNote; }
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      if (scopeRef.current === requestScope) { setLive(null); setPending(false); pendingRef.current = false; }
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
  // Another conversation, or a new one. Not while an answer is on its way (Stop first): the answer would land in the other thread and
  // Send would come back on under the running answer (CU-006, CU-007). Loading a thread is `restoring`, not `pending`.
  const chooseThread = async id => {
    branchFrom.current = null; setBranching(false);   // an edit's branch belongs to the conversation it was made in
    if (pendingRef.current) return false;
    if (Boolean(liveBuildOf(sourcePath))) { setHint('A build is working in this file: press Stop on its card first.'); return false; }   // its card would go and the build go on with no Stop (CH-003)
    setHistoryOpen(false);
    setSelectedSymbols([]); setSelectionActive(false); onSelectSymbol?.(null);
    setError(''); setHint(''); setReceipt(null); setSideView(null); setOpenSource(null);
    if (!id) { setOpenCode(pickedModel()); setThreadId(null); setTurns([]); setEpoch(n => n + 1); sessionStorage.removeItem(storageKey); textareaRef.current?.focus(); return true; }
    setRestoring(true);
    try {
      const value = await api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: id }) });
      setOpenCode(current => conversationModel(value.turns) ?? current); setThreadId(value.thread_id); setTurns(value.turns); setEpoch(n => n + 1); sessionStorage.setItem(storageKey, value.thread_id);
    } catch (failure) { setError(failure.message); }
    finally { setRestoring(false); }
    return true;
  };
  useEffect(() => {   // a pick in the model menu. The other side has not heard this conversation, so going over to it starts a new one
    const on = event => {
      const model = event.detail?.model || '';
      if (visible && Boolean(liveBuildOf(sourcePath))) { setHint('A build is working in this file: press Stop on its card before you change the model.'); return; }   // CH-003
      if (visible && Boolean(model) !== Boolean(openCode) && turnsRef.current.length) chooseThread(null);
      if (visible || !turnsRef.current.length) setOpenCode(model);
    };
    window.addEventListener(CHOICE_EVENT, on);
    return () => window.removeEventListener(CHOICE_EVENT, on);
  });
  useEffect(() => {   // a History search result in another file that is already open in a tab (its chat is mounted: CU-028)
    const on = event => {
      const { path, project: wanted, thread_id: id } = event.detail || {};
      if (path === sourcePath && wanted === project && id) chooseThread(id);
    };
    window.addEventListener('mt-chat-open-thread', on);
    return () => window.removeEventListener('mt-chat-open-thread', on);
  });
  const removeThread = async (id, all = false) => {
    if ((all || id === threadId) && Boolean(liveBuildOf(sourcePath))) { setHint('A build is working in this conversation: press Stop on its card first.'); return; }   // CH-003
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
  // Returns false when nothing was put in, else { before, after, warning }: the draft as it was and the text the editor takes (named after
  // this file's class, as LibraryWorkspace puts it in), for the card's Undo. It reads the draft as it is now (sourceRef), never a closure's.
  const insertDraft = async plan => {
    const before = sourceRef.current, after = asClassOf(plan.proposed_source, sourcePath);
    if (Boolean(liveBuildOf(sourcePath))) { setHint('Not put in the draft: a live build is changing this file. Apply it when the build ends.'); return false; }   // the editor would refuse it, and the card must not say Applied (CH-005)
    let hookWarning = '';   // a before_apply automation that only warns (harness/automations.py): the change goes in and the warning shows
    if (!plan.undo && fileProject) {
      try {
        const { guards = [] } = await api('/api/harness/guard', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, before, after }) });
        const failed = guards.filter(row => row.level === 'fail');
        if (failed.length) { setError(`Not put in the draft: ${failed[0].message}`); return false; }
        hookWarning = guards.find(row => row.code === 'hook-warn')?.message || '';
      } catch (failure) { setError(`Not put in the draft: the project's rules could not be checked (${failure.message}).`); return false; }
    }
    setError(''); setHint(hookWarning ? `Put in the draft. ${hookWarning}` : '');   // a rule that only warns is a note, not a failure
    endGeometrySelection();
    if (onInsertDraft?.(plan) === false) {   // the editor refused it (a live build started meanwhile): nothing went in, so no /undo step either (CH-005)
      setHint('Not put in the draft: the editor did not take the change (a live build may be changing this file).');
      return false;
    }
    if (!plan.undo) changesRef.current.set(storageKey, pushChange(changesRef.current.get(storageKey), { before, proposed: after, label: plan.label, run: plan.run }));   // for /undo (and its run, CU-016)
    if (!plan.undo && !plan.redo) redoRef.current.set(storageKey, []);   // a new change: what /undo took back can no longer be put back
    sourceRef.current = after;
    return { before, after, warning: hookWarning };
  };
  // What happened to a change card (chat/autoApply.js): set on the turn, and saved on the server's copy of the turn with the file's newest
  // version at that moment, so the card keeps Applied, Undo and Restore the version before after a thread switch or a reload (CU-003)
  const sameTurn = (a, b) => (a.turn_id != null && b.turn_id != null ? a.turn_id === b.turn_id : a === b);
  const keepRecord = async (turn, index, record) => {
    setTurns(current => current.map(item => sameTurn(item, turn) ? withRecord(item, index, record) : item));
    let full = record;
    const where = projectFile(sourcePath);
    if (where && record.how !== 'undone' && !record.version_before) {
      const version = await api(`/api/versions/history?project=${encodeURIComponent(where.project)}&path=${encodeURIComponent(where.path)}&limit=1`)
        .then(value => value?.commits?.[0]?.short || '').catch(() => '');
      if (version) { full = { ...record, version_before: version }; setTurns(current => current.map(item => sameTurn(item, turn) ? withRecord(item, index, full) : item)); }
    }
    const thread = turn.thread_id || threadId;
    if (turn.turn_id != null && thread) api('/api/chat/thread', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: thread, turn_id: turn.turn_id, observation: index, applied: full }) }).catch(() => {});
  };
  const applyCard = async (turn, index, result) => {   // Apply on a change card
    const done = await insertDraft({ proposed_source: result.proposed_source, label: result.label || 'Proposed change', run: result.run });
    if (!done) return false;
    keepRecord(turn, index, appliedRecord({ how: 'manual', before: done.before, after: done.after, label: result.label }));
    markApplied(result.run);
    return true;
  };
  // A card's own Undo: its change only, never a later Chat change or an edit made after it; /redo puts it back (CU-002, 004, 015, 016)
  const undoOwn = (proposed, label, record, run = null) => {
    const step = cardUndo({ stack: changesRef.current.get(storageKey) || [], source: sourceRef.current, proposed: asClassOf(proposed, sourcePath), record });
    if (step.action !== 'undo') {
      addSlash('Undo', { command: 'undo', title: `Not undone: ${label}`, ok: false, lines: [step.action === 'later'
        ? 'Later Chat changes are in the draft on top of it. Go back to here takes them all back, or /undo takes the newest first.'
        : 'The draft was edited after that change, so putting it back would lose the edit. Undo in the editor (Ctrl+Z) instead.'] });
      return false;
    }
    changesRef.current.set(storageKey, step.stack);
    insertDraft({ proposed_source: step.before, label: `Undo of “${label}”`, undo: true });
    redoRef.current.set(storageKey, addRedo(redoRef.current.get(storageKey), [{ ...step.change, after: step.change.after ?? asClassOf(proposed, sourcePath) }]));
    markUndone(step.change.run || run);
    return true;
  };
  const undoCard = (turn, index, result) => {
    const record = cardRecord(turn, index), label = result.label || 'Proposed change';
    if (!undoOwn(result.proposed_source, label, record, result.run)) return;
    keepRecord(turn, index, { ...(record || appliedRecord({ how: 'manual', label })), how: 'undone', undone_at: new Date().toISOString() });
    setReceipt(current => current && current.turnId === turn.turn_id && current.index === index ? null : current);
  };
  const undoState = (turn, index) => result => cardUndo({ stack: changesRef.current.get(storageKey) || [], source, proposed: asClassOf(result.proposed_source, sourcePath), record: cardRecord(turn, index) }).action;
  // The Chat's changes to this file's draft, newest last (chat/slashCommands.js): /undo puts the last one back. `after` is the draft as the
  // editor took it, filled in when the source changes.
  const changesRef = useRef(new Map()), redoRef = useRef(new Map());   // redoRef: the changes /undo and Go back to here took back, for /redo
  useEffect(() => {
    const top = changesRef.current.get(storageKey)?.at(-1);
    if (top && top.after == null && !sameText(top.before, source)) top.after = source;
  }, [source, storageKey]);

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
  // Commands answered without a model (chat/slashCommands.js; /check, /measure, /param and /diff by the Studio, chat/slash.py)
  const slashTools = [
    { name: 'help', label: 'Commands and examples', icon: CircleHelp, local: true, run: () => addSlash('/help', helpCard(commands)) },
    { name: 'check', label: 'Check the Brief', icon: ListChecks, local: true, server: true },
    { name: 'measure', label: 'Measure the model', icon: Ruler, local: true, server: true },
    { name: 'param', label: 'Set a parameter', icon: SlidersHorizontal, local: true, server: true },
    { name: 'diff', label: 'Changes against the saved file', icon: GitCompare, local: true, server: true },
    { name: 'undo', label: 'Undo the last Chat change', icon: Undo2, local: true, run: () => undoLast('/undo') },
    { name: 'redo', label: 'Redo what /undo took back', icon: Redo2, local: true, run: () => redoLast('/redo') },
    { name: 'brief', label: 'The Brief, or add a requirement', icon: Target, local: true, server: true, run: (args, typed) => openBriefForm(args, typed) },
    { name: 'goal', label: 'A goal: a requirement, then a run until it passes', icon: Target, local: true, run: (args, typed) => startGoal(args, typed) },
    { name: 'skills', label: 'The skills the Chat can use', icon: BookOpen, local: true, server: true },
    { name: 'remember', label: 'Remember a fact for this project', icon: BookmarkPlus, local: true, server: true },
    { name: 'forget', label: 'Forget a remembered fact', icon: BookmarkMinus, local: true, server: true },
    { name: 'memory', label: 'What this project remembers', icon: Bookmark, local: true, server: true },
    { name: 'clash', label: 'Parts that overlap', icon: Boxes, local: true, server: true },
    { name: 'mates', label: 'How the assembly is mated', icon: Link2, local: true, server: true },
    { name: 'explain', label: 'Explain a module', icon: Info, local: true, server: true },
    { name: 'model', label: 'Which models answer', icon: Cpu, local: true, server: true },
    { name: 'status', label: 'Ollama, the GPU queue and runs', icon: Activity, local: true, server: true },
    { name: 'context', label: 'How full this conversation is', icon: Gauge, local: true, server: true },
    { name: 'checkpoint', label: 'Save a named version of the file', icon: Save, local: true, server: true },
    { name: 'compact', label: 'Fold older turns for the model', icon: FoldVertical, local: true, server: true },
    { name: 'recap', label: 'Recap this conversation', icon: ScrollText, local: true, server: true },
    { name: 'plan', label: 'Plan a task, change nothing', icon: ClipboardList, run: args => send(`Plan: ${args}`, undefined, false, [], { plan_only: true }) },
    { name: 'mode', label: `Changes: ${always ? 'apply to draft' : 'ask before applying'}`, icon: ToggleLeft, local: true, run: (args, typed) => switchMode(args, typed) },
    { name: 'live', label: 'Build live in this draft', icon: Bot, local: true, run: (args, typed) => startLive(args, typed) },
    { name: 'proposal', label: 'Hand a task to a design agent', icon: Bot, local: true, run: (args, typed) => startAgentRun(args, typed) },
    { name: 'agent', label: 'Hand a task to a design agent', icon: Bot, local: true, run: (args, typed) => startAgentRun(args, typed) },
    { name: 'variant', label: 'Design-agent proposals to compare', icon: Shuffle, local: true, run: (args, typed) => startAgentRun(args, typed, true) },
    { name: 'part', label: 'New part (New MT file)', icon: Box, local: true, run: (args = '', typed = '/part') => addSlash(typed, openNewFile('part', args)) },
    { name: 'assembly', label: 'New assembly (New MT file)', icon: Boxes, local: true, run: (args = '', typed = '/assembly') => addSlash(typed, openNewFile('assembly', args)) },
    { name: 'document', label: 'New document (Documents)', icon: FilePlus, local: true, run: (args = '', typed = '/document') => addSlash(typed, openNewDocument(args, { sourcePath, project: fileProject })) },
    { name: 'new-skill', label: 'Make a skill', icon: BookOpen, local: true, run: (args = '', typed = '/new-skill') => startMaker('skill', args, typed) },
    { name: 'new-plugin', label: 'Make a plugin', icon: Plug, local: true, run: (args = '', typed = '/new-plugin') => startMaker('plugin', args, typed) },
    { name: 'find', label: 'Find library classes', icon: PackageSearch, local: true, server: true },
    { name: 'class', label: 'A library class: inputs and outputs', icon: Library, local: true, server: true },
    { name: 'material', label: 'Materials, or change the material', icon: Palette, local: true, server: true },
  ];
  // every skill a person may name (not the reference ones) is also /<skill> <task>: a chat turn with that skill's how-to (chat/slash.py)
  const [skillRows, setSkillRows] = useState(null), [promptRows, setPromptRows] = useState([]);   // promptRows: the project's own commands
  useEffect(() => { setSkillRows(null); setPromptRows([]); }, [fileProject]);
  useEffect(() => {   // read once the box starts a command
    if (skillRows !== null || !text.startsWith('/')) return;
    setSkillRows([]);
    api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: 'skills', source_path: sourcePath }) }).then(card => { setSkillRows(card.skills || []); setPromptRows(card.commands || []); }).catch(() => {});
  }, [text, skillRows]);   // eslint-disable-line react-hooks/exhaustive-deps
  const skillTools = skillCommands(skillRows || []).map(row => ({ ...row, icon: BookOpen, run: args => send(args, undefined, false, [], { skill: row.skill }) }));
  // a project's own commands (<project>/harness/commands/<name>.md): the Studio fills the file in, the Chat sends it, then its checks run
  const promptTools = projectCommands(promptRows, [...everyday, ...slashTools, ...libraryTools].map(row => row.name))
    .map(row => ({ ...row, icon: FileText, run: (args, typed) => runPrompt(row.name, args || '', typed || `/${row.name}`) }));
  const commands = [...everyday, ...slashTools, ...libraryTools, ...promptTools, ...skillTools];
  const [evaluatorRows, setEvaluatorRows] = useState(null), [menuHiddenAt, setMenuHiddenAt] = useState(null);
  const [lookupNames, setLookupNames] = useState({});   // the names /class and /material complete (chat/slash.py completion), read once each
  const menu = slashMenu(text, { commands, source, evaluators: evaluatorRows || [], names: lookupNames });
  const slash = menu?.mode === 'commands' ? text.slice(1).toLowerCase() : null;
  const argMenu = menu?.mode === 'args' && text !== menuHiddenAt ? menu : null;   // after a command: what it takes, and the names to complete
  useEffect(() => {   // the evaluators /check can run, read once when /check is typed
    if (argMenu?.command !== 'check' || evaluatorRows !== null) return;
    setEvaluatorRows([]);
    api('/api/harness/evaluators').then(value => setEvaluatorRows(value.evaluators || [])).catch(() => {});
  }, [argMenu?.command]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // the Standard Library classes (/class) or the material table (/material), read once when the command is typed
    const kind = SLASH_HELP[argMenu?.command]?.complete;
    if (!['classes', 'materials'].includes(kind) || lookupNames[kind]) return;
    setLookupNames(current => ({ ...current, [kind]: [] }));
    api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: argMenu.command, complete: kind }) })
      .then(card => setLookupNames(current => ({ ...current, [kind]: card.names || [] })))
      .catch(() => setLookupNames(current => { const next = { ...current }; delete next[kind]; return next; }));
  }, [argMenu?.command]);   // eslint-disable-line react-hooks/exhaustive-deps
  // How full the conversation is (CH-019): the /context numbers, read quietly after each answer, as a ring beside the model chip
  const [fill, setFill] = useState(null);
  useEffect(() => {
    if (!turns.length || openCode) { setFill(null); return undefined; }
    let gone = false;
    api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: 'context', source_path: sourcePath, source, project: project || fileProject || '', turns: contextTurns(turns), thread_id: threadId || undefined }) })
      .then(card => { if (!gone && card?.budget) setFill({ used: card.tokens, budget: card.budget, window: card.window }); }).catch(() => {});
    return () => { gone = true; };
  }, [turns.length, threadId, openCode]);   // eslint-disable-line react-hooks/exhaustive-deps
  const shown = slash === null ? everyday : groupedMenu(menu.items, slash);   // in groups, skills folded until a letter is typed (LD-003)
  const menuRows = argMenu ? argMenu.items : shown;
  const showMenu = menuOpen || (slash !== null && shown.length > 0) || Boolean(argMenu);
  useEffect(() => { setMenuIndex(0); }, [slash, menuOpen, argMenu?.command, argMenu?.partial]);
  // @ mentions (chat/mentions.js): the project's models, this model's modules and parameters, and the picks in 3D
  const [caret, setCaret] = useState(0), [mentionIndex, setMentionIndex] = useState(0), [mentionHiddenAt, setMentionHiddenAt] = useState(null);
  const mentionable = useMemo(() => mentionRows({ source, sourcePath, models: context?.mention_models || [], picks: [pick, ...pickTrail.current],
    more: { ...(context?.mention_more || {}), classes: lookupNames.classes || [] } }), [source, sourcePath, context?.mention_models, context?.mention_more, lookupNames.classes, pick]);
  const atMenu = slash === null && !argMenu && !menuOpen && text !== mentionHiddenAt ? mentionMenu(text, Math.min(caret, text.length), mentionable) : null;
  useEffect(() => {   // the Standard Library classes for @ (CH-024), read once when the @ menu first opens
    if (!atMenu || lookupNames.classes) return;
    setLookupNames(current => ({ ...current, classes: [] }));
    api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: 'class', complete: 'classes' }) })
      .then(card => setLookupNames(current => ({ ...current, classes: card.names || [] }))).catch(() => {});
  }, [Boolean(atMenu)]);   // eslint-disable-line react-hooks/exhaustive-deps
  const typedMentions = useMemo(() => mentionsIn(text, mentionable), [text, mentionable]);
  useEffect(() => { setMentionIndex(0); }, [atMenu?.query, atMenu?.start]);
  const chooseMention = row => {
    const next = insertMention(text, Math.min(caret, text.length), row);
    typeText(next.text); setCaret(next.caret);
    window.setTimeout(() => { const box = textareaRef.current; if (box) { box.focus(); box.setSelectionRange(next.caret, next.caret); } }, 0);
  };
  const runCommand = command => {
    if (!command || (!canSend && !command.local) || (command.name === 'new' && pending)) return;   // a new chat waits for Stop
    setMenuOpen(false);
    if (helpOf(command.name, commands)?.needsArgs || command.name === 'mode') { typeText(`/${command.name} `); textareaRef.current?.focus(); return; }   // /param: type what it takes
    if (command.server) { runSlash(`/${command.name}`); return; }
    typeText(''); command.run();   // typeText: the kept text goes too, or a reload brings the command back
  };
  // A / command's answer is a turn of its own in the thread, kept in this window only (the assistant does not see it)
  const addSlash = (question, card) => {
    const id = `slash-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setTurns(current => [...current, { question, slash: card, reply: cardText(card), slashId: id }]);
    return id;
  };
  const updateSlash = (id, change) => setTurns(current => current.map(turn => turn.slashId === id ? { ...turn, ...change, ...(change.slash ? { reply: cardText(change.slash) } : {}) } : turn));
  // /new-skill, /new-plugin, or a message that asks for one: the same form as on their pages, as a card here (agentic/MakerForm.jsx)
  const startMaker = (kind, words, typed, asked = false) => {
    const where = project || fileProject || '';
    if (kind === 'skill' && !where) { addSlash(typed, { command: 'new-skill', title: 'A skill is saved in a project: open a model of that project first.', ok: false }); return; }
    addSlash(typed, { command: `new-${kind}`, title: MAKERS[kind].title, ok: true, maker: { kind, words, project: where, asked: asked ? typed : '', at: `${Date.now()}` } });
  };
  const undoLast = typed => {
    const step = undoStep(changesRef.current.get(storageKey) || [], source);
    changesRef.current.set(storageKey, step.stack);
    if (step.action === 'nothing') addSlash(typed, { command: 'undo', title: 'Nothing to undo', ok: true, lines: ['The Chat has put no change in this draft since the file was opened, or each was taken back.'] });
    else if (step.action === 'changed') addSlash(typed, { command: 'undo', title: `Not undone: ${step.change.label}`, ok: false, lines: ['The draft was edited after that change, so putting it back would lose the edit. Undo in the editor (Ctrl+Z) instead.'] });
    else {
      insertDraft({ proposed_source: step.change.before, label: `Undo of “${step.change.label}”`, undo: true });
      redoRef.current.set(storageKey, addRedo(redoRef.current.get(storageKey), [{ ...step.change, after: step.change.after ?? source }]));
      markUndone(step.change.run);
      addSlash(typed, { command: 'undo', title: `Undid ${step.change.label}`, ok: true, lines: ['The draft is as it was before that change. /redo puts it back. Nothing is saved until you save.'] });
    }
  };
  const redoLast = async typed => {   // /redo: the last change /undo took back, checked against the project's rules again
    const step = redoStep(redoRef.current.get(storageKey) || [], source);
    if (step.action === 'nothing') { addSlash(typed, { command: 'redo', title: 'Nothing to redo', ok: true, lines: ['/redo puts back a change that /undo or Go back to here took back.'] }); return; }
    if (step.action === 'changed') { addSlash(typed, { command: 'redo', title: `Not redone: ${step.change.label}`, ok: false, lines: ['The draft was edited after the undo, so putting the change back would lose that edit. Ask the Chat for the change again.'] }); redoRef.current.set(storageKey, []); return; }
    if (!await insertDraft({ proposed_source: step.change.after ?? step.change.proposed, label: step.change.label, redo: true, run: step.change.run })) return;
    redoRef.current.set(storageKey, step.redo);
    markApplied(step.change.run);   // the run is applied again (CU-016)
    addSlash(typed, { command: 'redo', title: `Redid ${step.change.label}`, ok: true, lines: [step.redo.length ? `${step.redo.length} more can be put back with /redo.` : 'Nothing is saved until you save.'] });
  };
  // Go back to here, on a Chat change card: every Chat change from the newest back to that one is taken back at once
  const rewind = (proposed, label) => {
    const step = rewindTo(changesRef.current.get(storageKey) || [], source, asClassOf(proposed, sourcePath));
    if (step.action === 'nothing') { addSlash('Go back to here', { command: 'rewind', title: 'Nothing to go back to', ok: true, lines: [`“${label}” is not in the draft any more: it was taken back, or the file was opened again since.`] }); return; }
    if (step.action === 'changed') { addSlash('Go back to here', { command: 'rewind', title: `Not gone back: ${label}`, ok: false, lines: ['The draft was edited after the last Chat change, so going back would lose that edit. Undo in the editor (Ctrl+Z) instead.'] }); return; }
    changesRef.current.set(storageKey, step.stack);
    insertDraft({ proposed_source: step.change.before, label: `Back to before “${step.change.label}”`, undo: true });
    step.undone.forEach(change => markUndone(change.run));
    redoRef.current.set(storageKey, addRedo(redoRef.current.get(storageKey), step.undone.map((change, i) => ({ ...change, after: change.after ?? (i === step.undone.length - 1 ? source : null) }))));
    addSlash('Go back to here', { command: 'rewind', title: `Back to before ${step.change.label}`, ok: true,
      lines: [`${step.undone.length} Chat change${step.undone.length === 1 ? '' : 's'} taken back. /redo puts them back one at a time. Nothing is saved until you save.`] });
  };
  const switchMode = (args, typed) => {   // /mode ask|draft: the Changes choice by the Chat box
    const mode = parseMode(args);
    if (mode === null) { addSlash(typed, { command: 'mode', title: `${args} is not a mode: type /mode ask or /mode draft.`, ok: false }); return; }
    if (mode) chooseAlways(mode === 'draft');
    const now = mode || changesMode;
    addSlash(typed, { command: 'mode', title: now === 'draft' ? 'Changes: Apply to draft' : 'Changes: Ask before applying', ok: true,
      lines: [now === 'draft' ? 'A change that passes every check goes into the unsaved draft at once; /undo takes it back.' : 'A change waits on its card for Apply.', mode ? '' : 'Type /mode ask or /mode draft to switch.'].filter(Boolean) });
  };
  const openBriefForm = (args, typed) => {   // /brief <words>: the Brief's Add requirement form, holding the words; the person picks the measure and saves
    if (!fileProject) { addSlash(typed, { command: 'brief', title: 'Only a model in a User Library project has a Brief.', ok: false, lines: ['Open a model of a project, then type /brief and the requirement in words.'] }); return; }
    try { window.localStorage.setItem('mt-agentic.tab', 'brief'); } catch { /* not remembered */ }
    window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'agentic' } }));
    window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-agentic', { detail: { tab: 'brief', command: 'add', text: args, at: Date.now() } })), 300);
    addSlash(typed, { command: 'brief', title: 'A new requirement is open on the Brief', ok: true, open: { label: 'Open the Brief', action: 'agentic:brief' },
      lines: [`Its words are “${args}”. Choose what measures it and the limit, then Save. The Chat does not write the Brief: you do.`] });
  };
  const openBriefWith = text => {   // the Brief's Add requirement form holding `text` (as /brief <words>)
    try { window.localStorage.setItem('mt-agentic.tab', 'brief'); } catch { /* not remembered */ }
    window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'agentic' } }));
    window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-agentic', { detail: { tab: 'brief', command: 'add', text, at: Date.now() } })), 300);
  };
  const startGoal = async (args, typed) => {   // /goal <sentence>: the Studio reads it as a requirement and measures it; the card's buttons add it and start the run
    if (!fileProject) { addSlash(typed, { command: 'goal', title: 'Only a model in a User Library project has a Brief.', ok: false, lines: ['Open a model of a project, then type /goal and the requirement in words.'] }); return; }
    const id = addSlash(typed, { command: 'goal', title: 'Reading the goal…', ok: true, pending: true });
    const card = await api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: 'goal', args, source_path: sourcePath, source }) })
      .catch(failure => ({ command: 'goal', title: failure.message, ok: false }));
    updateSlash(id, { slash: { ...card, source_path: sourcePath } });
    if (card.unparsed) openBriefWith(card.text || args);   // not read: the Brief's form with the words, for the person to finish
  };
  const startAgentRun = async (args, typed, variants = false) => {   // /proposal, /agent and /variant: a design-agent run on the open model
    const name = parseSlash(typed)?.name || 'proposal';
    const wanted = variants ? parseVariant(args) : { count: 1, task: args.trim() };
    if (wanted.error) { addSlash(typed, { command: name, title: wanted.error, ok: false }); return; }
    if (!fileProject) { addSlash(typed, { command: name, title: 'A design agent works on a model of a User Library project: open one first.', ok: false }); return; }
    const id = addSlash(typed, { command: name, title: 'Starting the design agent…', ok: true, pending: true });
    try {
      const run = await api('/api/harness/runs/start', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, task: wanted.task, model: getSetting('assistant.agentModel') || '', variants: wanted.count }) });
      updateSlash(id, { slash: { command: name, ok: true, open: { label: 'Open Proposals', action: 'agentic:proposals' },
        title: wanted.count > 1 ? `${(run.ids || []).length || wanted.count} variants started` : 'The design agent started',
        lines: [`On ${sourcePath.split('/').pop()}: “${wanted.task}”. It works on a copy of the saved file and comes back as ${wanted.count > 1 ? 'one proposal per variant' : 'a proposal'} on Agents > Proposals; nothing changes until you apply one.`,
          wanted.capped ? `At most ${wanted.count} variants run at once.` : '', 'Agent runs use the GPUs, one at a time.'].filter(Boolean) } });
    } catch (failure) { updateSlash(id, { slash: { command: name, title: failure.message, ok: false } }); }
  };
  // the person's models for a live build: the agent that builds, and the Drawing reader that reads a drawing for it
  const liveModels = () => ({ model: getSetting('assistant.agentModel') || '', reader_model: getSetting('assistant.readerModel') || '' });
  // /live: a design agent builds in this draft and each edit comes straight in (chat/LiveBuildCard.jsx, harness/live_build.py)
  // a change the Chat handed to the design agent (Preferences > Chat > How the Chat builds): the same live build, under that answer, with
  // the conversation's last turns so a follow-up ("yes, do that") makes sense to the agent
  const buildLive = async (turn, build, before) => {
    const { task, attachments = [], pointed = '', only } = build;
    const mark = change => setTurns(current => current.map(item => sameTurn(item, turn) ? { ...item, ...change } : item));
    if (sourcePath && liveBuildOf(sourcePath)) { mark({ liveError: 'A live build is working in this file already: wait for it or press Stop on its card, then ask again.' }); return; }
    const conversation = turnsRef.current.filter(item => !item.slash && item !== turn).slice(-6)
      .map(item => `Person: ${String(item.question || '').slice(0, 500)}\nChat: ${String(item.reply || '').slice(0, 700)}`).join('\n\n');
    try {
      if (build.new_file || !fileProject) {   // this file holds a model, or is in no project: the build starts in the blank draft, whose Chat takes it (chat/liveHandoff.js)
        await buildInBlank(api, { task, attachments, conversation, pointed, called: build.name || '', question: turn.question, pictures: turn.pictures || [] }, { project: fileProject, holds: [sourcePath] });
        return;
      }
      const run = await api('/api/harness/live/start', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, source: before, task, conversation, pointed, only, ...liveModels(), ...(attachments.length ? { attachments } : {}) }) });
      mark({ live: { id: run.id, project: fileProject, before, task, path: sourcePath } });
    } catch (failure) { mark({ liveError: failure.message }); }
  };
  // the agent said that what was asked for is a new part or assembly and this file holds something else (harness/file_kind.py): its file
  // is made and opened, and that file's Chat goes on with the same agent and request
  const goOn = async (turn, live, state) => {
    if (state?.documents?.length) window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: state.documents[0].path } }));
    if (state?.filed && firstTime(`filed:${live.id}`)) fileWhenBuilt(live, state);   // a blank draft is a real file now
    const next = state?.start_new;
    if (!next || live.path !== sourcePath || !firstTime(live.id)) return;
    try {
      const path = await createPartFile(api, next.project || live.project, next.name, next.kind, Boolean(next.new_project));
      leaveHandoff({ path, kind: next.kind, task: onwardTask(live.task, path, next.kind), question: turn.question || live.task, attachments: next.attachments || [], pictures: turn.pictures || [],
        ...(live.agent ? { agent: live.agent, model: turn.slash?.model || state.model, agent_session: state.agent_session || '' } : {}) });
      window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: path, ...(next.new_project ? { created_project: next.project } : {}) } }));
      window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path, created: true, view: 'split' } }));
    } catch (failure) { setError(`The new file could not be made: ${failure.message}`); }
  };
  const builtSteps = state => [...(state.labels || []), ...(state.documents || []).map(row => `wrote the document ${row.title}`)];
  // what the build did goes on the saved turn, so the next message's model reads it (chat/service.py _turn_built)
  const reportBuilt = (turn, state) => {
    const thread = turn.thread_id || threadId;
    if (turn.turn_id == null || !thread || !state) return;
    api('/api/chat/thread', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: thread, turn_id: turn.turn_id,
      built: { run: turn.live?.id || '', status: state.status, steps: builtSteps(state), summary: state.summary || '' } }) })
      .then(saved => { if (saved?.reply) setTurns(current => current.map(item => sameTurn(item, turn) ? { ...item, reply: saved.reply } : item)); }).catch(() => {});
  };
  // a /live typed in the Chat is kept as a turn once it ends, so it is there after a reload (chat/service.py _live_turn); a new chat gets its id here
  const keepLiveTurn = (turn, state) => {
    if (!state || turn.liveKept || !project || !sourcePath) return;
    const thread = threadId || (crypto.randomUUID ? crypto.randomUUID() : `t${Date.now().toString(36)}`);
    setTurns(current => current.map(item => item.slashId === turn.slashId ? { ...item, liveKept: true, agentSession: state.agent_session || '', agentSaid: state.summary || '' } : item));
    api('/api/chat/thread', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: thread,
      live_turn: { question: turn.question || `/live ${turn.slash?.live?.task || ''}`, built: { run: turn.slash?.live?.id || '', status: state.status, steps: builtSteps(state), summary: state.summary || state.message || '',
        ...(state.measured ? { measured: measuredText(state.measured) } : {}), ...(state.drawing_check ? { drawing_check: state.drawing_check } : {}),
        ...(turn.slash?.agent ? { agent: turn.slash.agent, model: turn.slash.model, session: state.agent_session || '' } : {}) } } }) })
      .then(() => { if (!threadId) { setThreadId(thread); sessionStorage.setItem(storageKey, thread); } }).catch(() => {});
  };
  // /goal > Build it live until it passes: the live build under the goal card, whose run stops once that requirement passes
  const liveGoal = async (turn, goal) => {
    if (!fileProject || !sourcePath) throw new Error('A live build works on a model of a User Library project.');
    if (liveBuildOf(sourcePath)) throw new Error('A live build is working in this file already: wait for it or press Stop on its card.');
    const before = sourceRef.current, task = turn.slash.task || turn.question;
    const run = await api('/api/harness/live/start', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, source: before, task, goal, ...(openCode ? { agent: 'opencode', model: openCode, think: getSetting('assistant.agentThinking') } : { model: getSetting('assistant.agentModel') || '' }) }) });   // the model the Chat shows, as for /live
    updateSlash(turn.slashId, { slash: { ...turn.slash, live: { id: run.id, project: fileProject, before, task, path: sourcePath, ...(openCode ? { agent: 'opencode', model: openCode } : {}) } } });
    return true;
  };
  const startLive = async (args, typed, plan = '') => {   // plan: the plan the person read (/live --plan), the agent's guide
    const planned = /^--plan\s+([\s\S]+)$/.exec((args || '').trim());   // /live --plan <task>: the plan first, built live once read (CH-011)
    if (planned) { send(`Plan (live): ${planned[1].trim()}`, undefined, false, [], { plan_only: true }); return; }
    const task = (args || '').trim();
    if (!task) { addSlash(typed, { command: 'live', title: 'Say what to build or change: /live a block 40 × 20 × 10 mm with a 6 mm hole through it', ok: false }); return; }
    if (!fileProject) {   // a file of the Standard Library is open: the build starts in the blank draft
      const pictures = filesRef.current.filter(item => item.kind === 'image').slice(0, MAX_IMAGES).map(item => item.url);
      try {
        await buildInBlank(api, { task, question: typed, pictures, images: pictures, ...(plan ? { conversation: `The plan the person read and asked you to follow:\n${plan}` } : {}), ...(openCode ? { agent: 'opencode', model: openCode } : {}) }, { holds: [sourcePath] });
        setFiles([]); filesRef.current = [];
      } catch (failure) { addSlash(typed, { command: 'live', title: failure.message, ok: false }); }
      return;
    }
    if (liveBuildOf(sourcePath)) { addSlash(typed, { command: 'live', title: 'A live build is working in this file already: wait for it or press Stop on its card.', ok: false }); return; }
    // the model under the box does the build: /live went to the local agent model while the Chat named OpenCode's (2026-12-13)
    if (openCode) { await sendOpenCode(task, filesRef.current.filter(item => item.kind === 'image').slice(0, MAX_IMAGES), pick); return; }
    const before = sourceRef.current;
    const ready = plan ? { marks: [] } : await marking.ready();
    if (ready.problem) { addSlash(typed, { command: 'live', title: ready.problem, ok: false }); return; }
    const looking = plan ? undefined : lookingAt(pick, ready.marks);
    const boxed = filesRef.current, pictures = boxed.filter(item => item.kind === 'image').slice(0, MAX_IMAGES).map(item => item.url);   // /live took no attachments (2026-12-11)
    const others = boxed.filter(item => item.kind !== 'image');
    setFiles([]); filesRef.current = [];
    const id = addSlash(typed, { command: 'live', title: 'Starting the live build…', ok: true, pending: true });
    if (pictures.length) setTurns(current => current.map(item => item.slashId === id ? { ...item, pictures } : item));
    try {
      const run = await api('/api/harness/live/start', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, source: before, task, looking, ...liveModels(), ...(pictures.length ? { images: pictures } : {}), ...(plan ? { conversation: `The plan the person read and asked you to follow:\n${plan}` } : {}) }) });
      if (!plan) { setPick(null); marking.clear(); }   // it went with this build, as it goes with a message
      updateSlash(id, { slash: { command: 'live', ok: true, title: 'Live build', lines: [`“${task}” on ${sourcePath.split('/').pop()}`, pictures.length ? `With ${pictures.length} picture${pictures.length === 1 ? '' : 's'} for the agent to work from.` : '',
        others.length ? `${others.map(item => item.name).join(', ')}: a live build takes pictures only, so ${others.length === 1 ? 'it was' : 'they were'} not sent.` : ''].filter(Boolean), live: { id: run.id, project: fileProject, before, task, path: sourcePath } } });
    } catch (failure) {
      updateSlash(id, { slash: { command: 'live', title: failure.message, ok: false } });
      if (boxed.length && !filesRef.current.length) { filesRef.current = boxed; setFiles(boxed); }   // not started: the attachments go back in the box
    }
  };
  // a message to OpenCode (chat/openCodeChoice.js): a live run in this draft whose work is OpenCode's own; a question gets an answer and no build
  const sendOpenCode = async (message, images, sentPick, skill = '', givenMarks = null) => {   // skill: named by a / command, read first by the agent
    const refuse = title => addSlash(message, { command: 'live', title, ok: false });
    if (!fileProject || !sourcePath) { refuse(`${agentName(openCode)} works on a model of a User Library project: open one first.`); return; }
    if (liveBuildOf(sourcePath)) { refuse('A build is working in this file already: wait for it or press Stop on its card.'); return; }
    const ready = givenMarks ? { marks: givenMarks } : await marking.ready();
    if (ready.problem) { setError(ready.problem); return; }
    const looking = lookingAt(sentPick, ready.marks); setDrawing(false); if (!givenMarks) marking.clear();
    const before = sourceRef.current, pictures = images.map(item => item.url), sentNote = noteRef.current;
    const conversation = turnsRef.current.filter(item => !item.slash || item.slash.live).slice(-6)
      .map(item => `Person: ${String(item.question || '').slice(0, 500)}\nYou: ${String(item.reply || item.agentSaid || '').slice(0, 700)}`).join('\n\n');
    const card = { command: 'live', ok: true, agent: 'opencode', model: openCode }, session = earlierSession(turnsRef.current);
    typeText(''); setFiles(current => current.filter(item => !images.includes(item))); setPick(null); setNote(null); setError(''); followRef.current = true;
    const id = addSlash(message, { ...card, title: `Starting ${agentName(openCode)}…`, pending: true });
    if (pictures.length) setTurns(current => current.map(item => item.slashId === id ? { ...item, pictures } : item));
    try {
      const run = await api('/api/harness/live/start', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, source: before, agent: 'opencode', model: openCode, think: getSetting('assistant.agentThinking'),
        task: (skill ? `Use the skill ${skill}: read it with skill_read before you start.\n\n` : '') + openCodeMessage(message, { note: sentNote?.text }), looking, agent_session: session, conversation, recent: recentTrouble(), reader_model: getSetting('assistant.readerModel') || '',
        ...(pictures.length ? { images: pictures } : {}) }) });
      updateSlash(id, { slash: { ...card, title: agentName(openCode), live: { id: run.id, project: fileProject, before, task: message, path: sourcePath, agent: 'opencode', model: openCode } } });
    } catch (failure) {
      updateSlash(id, { slash: { command: 'live', title: failure.message, ok: false } });
      if (images.length) setFiles(current => [...images, ...current]);   // not sent: the pictures go back in the box
    }
  };
  const [handedOver, setHandedOver] = useState(0);   // a blank draft that was open already is told, its Chat does not start again
  useEffect(() => { const told = () => setHandedOver(count => count + 1); window.addEventListener('mt-chat-handoff', told); return () => window.removeEventListener('mt-chat-handoff', told); }, []);
  useEffect(() => {   // a new part handed over from another file's Chat: built here, in its own new file (buildLive, chat/liveHandoff.js)
    if (!project || !enabled || restoring || !source) return;
    const handed = takeHandoff(sourcePath);
    if (!handed) return;
    const before = sourceRef.current;
    const kind = handed.kind || 'part', asked = handed.question || handed.task, card = handed.agent ? { command: 'live', ok: true, agent: handed.agent, model: handed.model } : { command: 'live', ok: true };
    const id = addSlash(asked, { ...card, title: handed.agent ? `Starting ${agentName(handed.model)}…` : 'Starting the live build…', pending: true });
    if (handed.pictures?.length) setTurns(current => current.map(item => item.slashId === id ? { ...item, pictures: handed.pictures } : item));
    api('/api/harness/live/start', { method: 'POST', body: JSON.stringify({ project: fileProject, source_path: sourcePath, source: before, task: handed.task, conversation: handed.conversation || '', pointed: handed.pointed || '', ...liveModels(),
      ...(handed.agent ? { agent: handed.agent, model: handed.model, think: getSetting('assistant.agentThinking'), agent_session: handed.agent_session, recent: recentTrouble() } : {}),
      ...(handed.images?.length ? { images: handed.images } : {}),
      ...(handed.attachments?.length ? { attachments: handed.attachments } : {}) }) })
      .then(run => updateSlash(id, { slash: { ...card, title: handed.agent ? agentName(handed.model) : 'Live build', lines: [`A new ${kind} in ${sourcePath.split('/').pop()}`],
        live: { id: run.id, project: fileProject, before, task: handed.agent ? asked : handed.task, called: handed.called || '', path: sourcePath, ...(handed.agent ? { agent: handed.agent, model: handed.model } : {}) } } }))
      .catch(failure => updateSlash(id, { slash: { command: 'live', title: failure.message, ok: false } }));
  }, [project, enabled, restoring, sourcePath, Boolean(source), handedOver]);   // eslint-disable-line react-hooks/exhaustive-deps
  const liveStep = (step, runId) => {   // straight into the draft: no rules check per step (the run's guards check it at the end) and no undo entry each
    onInsertDraft?.({ proposed_source: step.source, label: `Live build: ${step.label}`, auto: true, live: true, group: `live-${runId}` });
    sourceRef.current = asClassOf(step.source, sourcePath);
  };
  const liveDone = (live, final) => {   // the whole build is one change for the card's Undo and /undo
    if (final == null || live.path !== sourcePath) return;
    changesRef.current.set(storageKey, pushChange(changesRef.current.get(storageKey), { before: live.before, proposed: asClassOf(final, sourcePath), label: `Live build: ${live.task}`, run: null }));
    redoRef.current.set(storageKey, []);
  };
  const [queuedChecks, setQueuedChecks] = useState(null);
  const runPrompt = async (name, args, typed) => {
    const card = await api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: 'prompt', name, args, source_path: sourcePath, source }) })
      .catch(failure => ({ command: name, title: failure.message, ok: false }));
    if (!card.ok || !card.message) { addSlash(typed, { ...card, command: name }); return; }
    const answered = await send(card.message, undefined, false, [], card.skill ? { skill: card.skill } : {});
    const checks = promptChecks(card);
    if (answered && checks.length) setQueuedChecks({ checks, scope: storageKey });
  };
  useEffect(() => {   // a project command's checks, once its answer is in (and any change it made is in the draft): each as /check
    if (!queuedChecks || pending) return;
    setQueuedChecks(null);
    if (queuedChecks.scope !== storageKey || !sourcePath) return;
    (async () => { for (const check of queuedChecks.checks) {
      const id = addSlash(`/check ${check}`, { command: 'check', title: 'Working…', ok: true, pending: true });
      const card = await api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: 'check', args: check, source_path: sourcePath, source }) })
        .catch(failure => ({ command: 'check', title: failure.message, ok: false }));
      updateSlash(id, { slash: card });
    } })();
  }, [queuedChecks, pending]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // the answer ended: the next queued message goes (CH-009)
    if (pending || !canSend || building || !queued.length) return;
    const [next, ...rest] = queued;
    setQueued(rest);
    send(next.text, undefined, false, next.files);
  }, [pending, canSend, building, queued.length]);   // eslint-disable-line react-hooks/exhaustive-deps
  const submitBox = async () => {   // the box's message, once every attachment still being read is in (filesRef, not this render's files)
    const typed = text;
    if (building && typed.trim() && !parseSlash(typed) && liveBuildOf(sourcePath)?.run) {   // to the working agent (CH-020)
      typeText('');
      try {
        await api('/api/harness/live/tell', { method: 'POST', body: JSON.stringify({ project: fileProject, id: liveBuildOf(sourcePath).run, text: typed.trim(), picks: [] }) });
        addSlash(typed, { command: 'live', title: 'Told the working agent: it reads this before its next step.', ok: true });
      } catch (failure) { typeText(typed); setError(failure.message); }
      return;
    }
    if (pending && typed.trim() && !parseSlash(typed) && !filesRef.current.some(item => item.kind === 'step')) {   // queued until this answer ends (CH-009)
      setQueued(current => [...current, { id: `${Date.now()}-${current.length}`, text: typed, files: filesRef.current }]);
      typeText(''); filesRef.current = []; setFiles([]);
      return;
    }
    if (readingRef.current.size) await waitForFiles();
    const make = parseSlash(typed) || filesRef.current.length ? null : askedToMake(typed);
    if (make) { typeText(''); setMenuOpen(false); setError(''); startMaker(make.kind, make.words, typed, true); return; }
    if (parseSlash(typed)) runSlash(typed); else send(typed, undefined, false, filesRef.current);
  };
  const runSlash = async (typed, more = {}) => {   // more: what a card's button adds (/checkpoint's of_saved, after_save)
    const parsed = parseSlash(typed), command = parsed && commands.find(row => row.name === parsed.name);
    typeText(''); setMenuOpen(false); setError('');
    if (!command) { addSlash(typed, { command: parsed?.name || '', title: `There is no command /${parsed?.name || ''} here. Type /help to see them.`, ok: false }); return; }
    const help = helpOf(command.name, commands);
    if (help?.needsArgs && !parsed.args && !command.server) { addSlash(typed, { command: command.name, title: `Write /${command.name} ${help.hint}, such as ${help.example}.`, ok: false }); return; }
    if (!command.local && !canSend) { setError('The assistant is not ready yet: try the command again in a moment.'); typeText(typed); return; }
    if (!command.server || !answeredByStudio(command.name, parsed.args)) { command.run(parsed.args, typed); return; }
    if (command.name === 'skills') {   // needs no open model; says which skill the last answer used
      const card = await api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: 'skills', source_path: sourcePath }) }).catch(failure => ({ command: 'skills', title: failure.message, ok: false }));
      const used = [...turns].reverse().find(turn => !turn.slash && turn.reply)?.skill;
      if (card.skills) { setSkillRows(card.skills); setPromptRows(card.commands || []); }
      addSlash(typed, { ...card, lines: [...(card.lines || []), used ? `The last answer used the ${used} skill.` : ''].filter(Boolean) });
      return;
    }
    if (!sourcePath && !help?.noFile) { addSlash(typed, { command: command.name, title: 'Open a model first: the command works on the model open in the Studio.', ok: false }); return; }
    const id = addSlash(typed, { command: command.name, title: 'Working…', ok: true, pending: true });
    const base = source;
    try {
      const picks = command.name === 'measure' ? pickTrail.current.map(row => ({ body: row.body, kind: row.kind === 'corner' ? 'vertex' : row.kind, point: row.at_m, owner: row.owner })) : undefined;
      // the memory commands need the project the notes belong to; /model the agent and helper choices kept in this window's settings; /context the thread
      const extra = { project: project || fileProject || '', ...(command.name === 'model' ? { agent_model: getSetting('assistant.agentModel') || '', helper_model: getSetting('assistant.helperModel') || '' } : {}),
        ...(command.name === 'context' ? { turns: contextTurns(turns), thread_id: threadId || undefined } : {}) };   // the thread: its /compact and the size its last turn sent (CH-006)
      if (['checkpoint', 'compact', 'recap'].includes(command.name)) Object.assign(extra, { thread_id: threadId || undefined, ...(command.name === 'recap' ? { cards: recapCards(turns) } : {}), ...more });
      let card = await api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: command.name, args: parsed.args, source_path: sourcePath, source: base, picks, ...extra }) });
      for (let tried = 1; more.after_save && checkpointRetry(card, tried); tried += 1) {   // Save, then checkpoint: the save may still be on its way
        await new Promise(done => setTimeout(done, 400));
        card = await api('/api/chat/slash', { method: 'POST', body: JSON.stringify({ command: command.name, args: parsed.args, source_path: sourcePath, source: base, picks, ...extra }) });
      }
      if (card.ok && (card.remembered || card.forgot)) { setNotesVersion(version => version + 1); if (card.forgot) setForgotten(current => new Set([...current, card.forgot])); }   // the context panel's list follows
      if (card.ok && card.switched) window.dispatchEvent(new Event('mt-chat-model-changed'));   // the chip and Preferences read the new choice
      let applied = '';   // Apply to draft (the choice by the Chat box): a change that passed every check goes in at once, as the Chat's own do
      if (card.proposed_source && card.ok && getSetting('assistant.chatChanges') === 'draft' && !(card.guards || []).length)
        applied = await insertDraft({ proposed_source: card.proposed_source, label: card.label || 'Parameter change' }) ? 'auto' : '';
      updateSlash(id, { slash: card, base, applied });
    } catch (failure) { updateSlash(id, { slash: { command: command.name, title: failure.message, ok: false } }); }
  };
  const slashAction = (turn, action) => {   // a / card's own button: /compact's Undo, /checkpoint's Save first or Checkpoint the saved file
    if (action.save) window.dispatchEvent(new Event('mt-save'));
    return runSlash(action.line || turn.question, action.save ? { after_save: true } : action.of_saved ? { of_saved: true } : {});
  };
  const onKeyDown = event => {
    if (event.key === 'Escape' && pending && live) { event.preventDefault(); stop(); return; }   // Escape stops an answer on its way, as in other chats
    const atKey = !event.nativeEvent.isComposing && mentionKey(event.key, atMenu, mentionIndex, { shift: event.shiftKey });
    if (atKey) {   // the @ menu has the arrows, Enter, Tab and Escape while it is open
      event.preventDefault();
      if (atKey.move) setMentionIndex(index => (index + atKey.move + atMenu.items.length) % atMenu.items.length);
      else if (atKey.hide) setMentionHiddenAt(text);
      else chooseMention(atMenu.items[atKey.choose]);
      return;
    }
    if (showMenu && menuRows.length && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault();
      setMenuIndex(index => (index + (event.key === 'ArrowDown' ? 1 : menuRows.length - 1)) % menuRows.length);
      return;
    }
    if (argMenu && argMenu.items.length && argMenu.partial !== null && event.key === 'Tab') { event.preventDefault(); typeText(completeWith(text, (argMenu.items[menuIndex] || argMenu.items[0]).name)); return; }
    if (event.key === 'ArrowUp' && !text && !showMenu && !event.shiftKey && turns.length) { event.preventDefault(); const last = turns.at(-1); typeText(last.question); setNote(last.note || null); return; }   // the last message again, to change and resend
    if (event.key === 'Escape' && showMenu) { event.preventDefault(); setMenuOpen(false); if (argMenu) setMenuHiddenAt(text); else if (slash !== null) setText(''); return; }
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (argMenu && enterCompletes(argMenu, menuIndex)) typeText(completeWith(text, argMenu.items[menuIndex].name));
      else if (showMenu && slash !== null) runCommand(shown[menuIndex]);
      else submitBox();
    }
  };
  // Ask again and Edit your message keep what went with the question: its pictures, its
  // pick and its note (CU-010)
  const turnAttachments = turn => [...(turn.pictures || []).map((url, i) => ({ kind: 'image', name: `Picture ${i + 1}`, url })),
    ...(turn.picks || []).map(pickFromTurn).filter(Boolean).slice(0, 1).map(found => ({ kind: 'pick', pick: found })), ...(turn.marks?.length ? [{ kind: 'marks', marks: turn.marks }] : [])];
  const retry = (turn, modelOnce = '') => { setNote(turn.note || null); noteRef.current = turn.note || null; return send(turn.question, turn.action || undefined, true, turnAttachments(turn), modelOnce ? { model_once: modelOnce } : {}); };
  const editTurn = turn => {   // an earlier turn: the next send starts a branch from it, the turns after it no longer go to the model (CH-010)
    const later = turnsRef.current.slice(turnsRef.current.indexOf(turn) + 1).some(row => !row.slash);
    branchFrom.current = later && turn.turn_id ? turn.turn_id : null;
    setBranching(Boolean(branchFrom.current));
    typeText(turn.question); setNote(turn.note || null); noteRef.current = turn.note || null;
    const attached = turnAttachments(turn);
    const rows = attached.filter(item => item.kind === 'image');
    if (rows.length) addRowsToBox(rows);
    const found = attached.find(item => item.kind === 'pick');
    if (found) setPick(found.pick);
    window.setTimeout(() => textareaRef.current?.focus(), 30);
  };
  // Continue after Stop: the server saved the stopped turn (marked stopped) in the same conversation, so the model reads it as its own answer;
  // what was written also goes along as continue_from, which the server adds to the message only when the stopped turn is not saved yet (CU-014)
  const continueStopped = () => {
    const last = turns.at(-1);
    const written = String(last?.reply || '').trim();
    if (written) send('Please continue from where you stopped.', undefined, false, [], { continue_from: written.slice(-6000) });
    else send(last?.question || 'Please continue.', last?.action || undefined);
  };
  const notice = !status ? 'Loading the assistant…'
    : !status.graph_available ? 'Install the chat dependencies to enable the assistant.'
    : !enabled ? 'This project is excluded from the assistant’s knowledge.'
    : blocked ? 'Finish and validate the current MT edit before asking.'
    : contextError || (loading && !context ? 'Reading the current model…' : '');
  // after an answer: the server's follow-ups for what it did (none when its card has the next step); older turns fall back to the starters
  const asked = new Set(turns.map(turn => turn.question));
  const cut = summaryCut(turns);   // a long thread: where the older turns became one summary for the model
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
      onUndoInsert: (proposed, label) => undoOwn(proposed, label, null), fresh: Boolean(turn.fresh),
      cardProps: observation => {   // a change card's own state, from the turn (by the observation's place in the turn: CU-023)
        const index = (turn.observations || []).indexOf(observation);
        return { record: cardRecord(turn, index), wait: turn.autoWait?.index === index ? WAIT_TEXT[turn.autoWait.reason] : '',
          onApplyCard: result => applyCard(turn, index, result), onUndoCard: result => undoCard(turn, index, result), undoState: undoState(turn, index) };
      },
      always, onAlways: () => chooseAlways(true), onRewind: rewind,
      canRewind: proposed => rewindTo(changesRef.current.get(storageKey) || [], source, asClassOf(proposed, sourcePath)).action === 'rewind' };   // else a saved change offers its version before
  };

  return <section ref={rootRef} className={`mt-chat mtc ${compact ? 'compact' : ''}`} data-ready={canSend ? 'true' : 'false'} style={visible ? undefined : { display: 'none' }} aria-label="MT project chat"
    onKeyDown={event => {
      // Escape stops an answer only when nothing else took it: a rename field, a search box, pointing in 3D (CU-027)
      if (event.key === 'Escape' && pending && live && !event.defaultPrevented && !pickingRef.current && !['TEXTAREA', 'INPUT', 'SELECT'].includes(event.target?.tagName)) stop();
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
            reveal(card, { behavior: scrollBehavior(), block: 'nearest' });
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
        <button type="button" className="mtc-icon" title={building ? 'A build is working: Stop it first' : 'New chat'} aria-label="New chat" disabled={pending || restoring || building} onClick={() => chooseThread('')}><SquarePen size={16} /></button>
        <button type="button" className={`mtc-icon ${room ? 'on' : ''}`} title={room ? 'Back to the usual layout' : 'More room for the chat: a wider panel, the ribbon folded to its tabs'}
          aria-label={room ? 'Back to the usual layout' : 'More room for the chat'} aria-pressed={room} onClick={() => setChatRoom(!room)}>{room ? <Minimize2 size={15} /> : <Maximize2 size={15} />}</button>
        <button type="button" className={`mtc-icon mtc-pop-toggle ${contextOpen ? 'on' : ''}`} title="Chat context and tools" aria-label="Chat context and tools" aria-expanded={contextOpen}
          onClick={() => { setContextOpen(value => !value); setHistoryOpen(false); setShareOpen(false); }}><Settings2 size={16} /></button>
        {historyOpen && <HistoryPop excluded={Boolean(status && fileProject && !enabled)} project={project} sourcePath={sourcePath} threads={threads} setThreads={setThreads} threadId={threadId} pending={pending}
          onChoose={id => chooseThread(id)} onRemove={removeThread} onError={setError} />}
        {shareOpen && <div className="mtc-pop mtc-share" role="menu" aria-label="Share this conversation">
          <button type="button" role="menuitem" className="mtc-row" onClick={() => shareAs('copy')}><Share2 size={14} /><span>Copy as Markdown</span></button>
          <button type="button" role="menuitem" className="mtc-row" onClick={() => shareAs('md')}><Download size={14} /><span>Save as Markdown (.md)</span></button>
          <button type="button" role="menuitem" className="mtc-row" title="The page holds the answers and the attached pictures" onClick={() => shareAs('html')}><Download size={14} /><span>Save as a page (.html)</span></button>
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
          if (turn.slash) return <div className="chat-turn" key={turnKey(epoch, turn, index)}>
            {/* a /live message's pictures show above it, as a plain message's do (2026-12-11: they went to the agent but showed nowhere) */}
            {turn.pictures?.length > 0 && <div className="mtc-question-files">{turn.pictures.map((url, i) => <button type="button" key={i} className="mtc-thumb" title="Open the picture" aria-label={`Open attached picture ${i + 1}`} onClick={() => setSideView({ picture: url })}><img src={url} alt="" /></button>)}</div>}
            <div className="chat-question"><QuestionText text={turn.question} /></div>
            <article className="chat-answer">{turn.slash.maker ? <><MakerForm kind={turn.slash.maker.kind} project={turn.slash.maker.project} words={turn.slash.maker.words} auto={turn.slash.maker.words ? turn.slash.maker.at : ''} inChat
                onClose={() => updateSlash(turn.slashId, { slash: { command: turn.slash.command, title: `${turn.slash.title} closed`, ok: true, lines: ['If a draft was written, it waits on its page.'], open: { label: MAKERS[turn.slash.maker.kind].open, action: MAKERS[turn.slash.maker.kind].page } } })} />
              {turn.slash.maker.asked && <p className="chat-hint">Not what you meant? <button type="button" className="mtc-link-btn" onClick={() => { const said = turn.slash.maker.asked; updateSlash(turn.slashId, { slash: { command: turn.slash.command, title: 'Sent to the assistant instead', ok: true } }); send(said); }}>Ask the assistant instead</button></p>}</>
              : !(turn.slash.agent && turn.slash.live) && <SlashCard card={turn.slash} applied={turn.applied} stale={!turn.applied && !sameText(turn.base, source)}
              onApply={async () => { if (await insertDraft({ proposed_source: turn.slash.proposed_source, label: turn.slash.label || 'Parameter change' })) updateSlash(turn.slashId, { applied: 'yes' }); }}
              onUndo={() => { if (undoOwn(turn.slash.proposed_source, turn.slash.label || 'Parameter change', null)) updateSlash(turn.slashId, { applied: '' }); }} onRewind={() => rewind(turn.slash.proposed_source, turn.slash.label || 'Parameter change')}
              onCommand={typed => runSlash(typed)} onAction={pending ? undefined : action => slashAction(turn, action)} />}
              {turn.slash.rejoin && !turn.slash.live && <div className="chat-actions">
                <button type="button" className="button primary" disabled={Boolean(liveBuildOf(turn.slash.rejoin.path))} title="Show its card here; its steps go into this draft from now on"
                  onClick={() => updateSlash(turn.slashId, { slash: { ...turn.slash, title: 'A build was still working on this file: followed again', live: turn.slash.rejoin, rejoin: null } })}>Follow</button>
                <button type="button" className="button" title="Stop the build; what it built stays in its run on Proposals"
                  onClick={() => api('/api/harness/runs/cancel', { method: 'POST', body: JSON.stringify({ project: turn.slash.rejoin.project, id: turn.slash.rejoin.id }) })
                    .then(() => updateSlash(turn.slashId, { slash: { ...turn.slash, title: 'The build was stopped', rejoin: null, lines: [] } })).catch(failure => setError(failure.message))}>Stop</button>
                <button type="button" className="mtc-link-btn" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'agentic:proposals' } }))}>Open on Proposals</button>
              </div>}
              {turn.slash.live && <LiveBuildCard live={turn.slash.live} sourcePath={turn.slash.live.path} onStep={liveStep} onDone={(final, state) => { liveDone(turn.slash.live, final); keepLiveTurn(turn, state); goOn(turn, turn.slash.live, state); }}
                onUndo={final => undoOwn(final, `Live build: ${turn.slash.live.task}`, null)} />}
              {turn.slash.command === 'goal' && turn.slash.requirement && <GoalActions card={turn.slash} state={turn.goal} onChange={goal => updateSlash(turn.slashId, { goal })} onLive={id => liveGoal(turn, id)} liveWith={openCode ? openCodeLabel(openCode) : ''} />}</article></div>;
          const props = { ...evidenceProps(turn), answered: answeredLater(turns, index), reply: turn.reply || '' };   // a question card answered by a later model turn shows as answered
          const observations = (turn.observations || []).filter(observation => observation.skill !== 'propose_optimisation' || observation === (turn.observations || []).filter(item => item.skill === 'propose_optimisation').at(-1))   // only the last proposal: earlier tries were the assistant correcting itself
            .filter(observation => observation.skill !== 'inspect_model' ||
              !(turn.observations || []).some(item => ['match_group', 'trace_geometry_completion'].includes(item.skill) && !item.result.error));
          const cards = observations.filter((item, i) => isCard(item.skill) && !(item.skill.startsWith('doc_') && turn.references?.length && !item.result?.apply) &&   // the answer names its lines itself: no card that lists them again
             !(item.skill === 'web_open' && observations.slice(i + 1).some(later => later.skill === 'web_open'
            && later.result?.url === item.result?.url))), details = observations.filter(item => !isCard(item.skill));   // a page opened twice in a turn: its last card only
          const steps = turn.steps || (turn.trace || []).map(item => ({ skill: item.skill, label: item.label, status: item.status === 'error' ? 'error' : 'done' }));
          const last = index === turns.length - 1;
          const foldKey = `${threadId || 'new'}:${index}`, older = (!last || Boolean(live)) && cards.length > 0, folded = older && !unfolded.has(foldKey);
          const sources = sourcesOf(turn);
          const showSource = n => setOpenSource(n ? { index, n } : null);
          const links = answerLinks({ sources, names, onCite: showSource, onName: (text, name) => goToName(text, name, sourcePath) });
          const references = new Map((turn.references || []).map(row => [row.ref, row])), fromDocuments = (turn.observations || []).some(item => item.skill?.startsWith('doc_'));
          links.gap = fromDocuments;   // "No document ..." is set apart in an answer from documents
          links.ref = (ref, key, before) => references.has(ref) ? <ReferenceChip key={key} row={references.get(ref)} before={before} /> : null;
          return <div className={`chat-turn${turn.branched_out ? ' mtc-branched' : ''}`} key={turnKey(epoch, turn, index)}>
            {turn.branched_out && <p className="mtc-dim mtc-small" title="An earlier message was edited and sent again: from here on the model no longer reads these turns">Left behind by an edit: not sent to the model</p>}
            {cut?.index === index && <p className="mtc-cut mtc-dim" role="note">{CUT_TEXT(cut.count)}</p>}
            {turn.note && <div className="mtc-question-files"><span className="mtc-chip"><FileText size={12} aria-hidden="true" />{turn.note.label}</span></div>}
            {turn.pictures?.length > 0 && <div className="mtc-question-files">{turn.pictures.map((url, i) => <button type="button" key={i} className="mtc-thumb" title="Open the picture" aria-label={`Open attached picture ${i + 1}`} onClick={() => setSideView({ picture: url })}><img src={url} alt="" /></button>)}</div>}
            <PickChips turn={turn} />
            <div className="chat-question"><QuestionText text={turn.question} /></div>
            <article className="chat-answer" data-mode={turn.mode || ''}>
              <Working steps={steps} seconds={turn.seconds} metrics={turn.metrics} plan={turn.plan} thoughts={turn.thoughts}>{details.map((observation, i) => <Evidence key={i} observation={observation} {...props} />)}</Working>
              <ChatMarkdown text={turn.reply || (turn.stopped ? '' : 'No answer.')} links={links} />
              {turn.reply && !turn.stopped && <AnswerFoot turn={turn} />}
              {fromDocuments && !turn.stopped && <DocumentActions turn={turn} names={names} sourcePath={sourcePath} onShowCode={onShowDraft} />}
              {earlierPictures(turn) && <p className="mtc-dim mtc-small mtc-earlier-pictures">{earlierPictures(turn)}</p>}
              <AnswerSources sources={sources} open={openSource?.index === index ? openSource.n : null} onOpen={showSource} />
              {turn.live?.id && <LiveBuildCard live={turn.live} sourcePath={turn.live.path} onStep={liveStep} onDone={(final, state) => { liveDone(turn.live, final); reportBuilt(turn, state); goOn(turn, turn.live, state); }}
                onUndo={final => undoOwn(final, `Live build: ${turn.live.task}`, null)} />}
              {turn.liveError && <p className="chat-error" role="alert">{turn.liveError}</p>}
              {older && <button type="button" className="mtc-fold" aria-expanded={!folded} title={folded ? 'Show the cards of this answer' : 'Fold them again'}
                onClick={() => setUnfolded(current => { const next = new Set(current); if (next.has(foldKey)) next.delete(foldKey); else next.add(foldKey); return next; })}>
                <ChevronRight size={13} aria-hidden="true" className="mtc-chev" /><span>{groupFailed(cards).map(item => item.tries ? 'Change did not build' : cardTitle(item.observation)).join(' · ')}</span></button>}
              <div className="mtc-cards" hidden={folded}>{groupFailed(cards).map((item, i) => item.tries ? <FailedTries key={i} tries={item.tries} onInsertDraft={props.onInsertDraft} onUndoInsert={props.onUndoInsert} stale={props.stale} /> : <Evidence key={i} observation={item.observation} {...props} />)}</div>
              {turn.read_picture && !turn.build && last && turn.reply && <button type="button" className="button" disabled={!canSend} title="Build the part from the sizes above and the picture"
                onClick={() => send(`Make this part. These are its sizes, read from a picture and checked by me:\n${turn.reply}`.slice(0, 7900), undefined, false, (turn.pictures || []).map((url, i) => ({ kind: 'image', url, name: `picture-${i + 1}.png` })))}>Build from these sizes</button>}
              {turn.plan_only && turn.reply && !turn.stopped && /^Plan \(live\):/.test(turn.question || '') && <button type="button" className="button primary" disabled={!canSend || building}
                title="Build it live in this draft, with this plan as the agent's guide" onClick={() => { const task = turn.question.replace(/^Plan \(live\):\s*/, ''); startLive(task, `/live ${task}`, turn.reply); }}>Build it live</button>}
              {turn.plan_only && turn.reply && !turn.stopped && !/^Plan \(live\):/.test(turn.question || '') && <button type="button" className="button primary" disabled={!canSend} title="Ask for the task itself, with this plan attached for the Chat to follow"
                onClick={() => { const plan = { label: 'The plan', text: `Follow this plan, which I have read:\n${turn.reply}`.slice(0, 6000) }; setNote(plan); noteRef.current = plan; send(turn.question.replace(/^Plan:\s*/i, '')); }}>Build it</button>}
              {turn.remembered && <p className="mtc-remembered"><Brain size={13} aria-hidden="true" /><span>Saved to memory: {turn.remembered}</span>
                <button type="button" className="mtc-link-btn" onClick={() => { setContextOpen(true); setHistoryOpen(false); }}>Manage</button>
                {forgotten.has(turn.remembered) ? <span className="mtc-dim"> Forgotten</span>
                  : <button type="button" className="mtc-link-btn" title="Take this fact out of the project's memory" onClick={() => forgetFact(turn.remembered)}>Forget</button>}</p>}
              <div className="mtc-tools">
                {turn.reply && <CopyButton text={turn.reply} />}
                {turn.reply && <button type="button" className={`mtc-tool ${sideView?.index === index ? 'on' : ''}`} title="Open beside the chat" aria-label="Open the answer beside the chat" onClick={() => setSideView(current => current?.index === index ? null : { index })}><PanelRightOpen size={14} /></button>}
                <button type="button" className="mtc-tool" title="Edit your message and send it again" aria-label="Edit your message" disabled={pending}
                  onClick={() => editTurn(turn)}><Pencil size={14} /></button>
                <SaveAsCommand question={turn.question} sourcePath={sourcePath} project={fileProject} taken={commands.map(row => row.name)} onSaved={() => setSkillRows(null)} />
                {last && turn.stopped && <button type="button" className="mtc-link-btn" disabled={!canSend} title="Ask for the rest: what was written before Stop goes with the message" onClick={continueStopped}>Continue</button>}
                {last && <button type="button" className="mtc-tool" title="Ask again" aria-label="Ask again" disabled={!canSend} onClick={() => retry(turn)}><RotateCcw size={14} /></button>}
                {last && !openCode && status?.provider === 'ollama' && <RetryWith disabled={!canSend} current={status.model} address={remoteHost ? status.endpoint : LOCAL_URL} onPick={name => retry(turn, name)} />}
                {turn.reply && !turn.stopped && <AnswerFeedback turn={{ ...turn, thread_id: turn.thread_id || threadId }} sourcePath={sourcePath} />}
                <span className="mtc-dim" title={turn.interrupted || undefined}>{turn.interrupted ? 'Interrupted' : turn.stopped ? 'Stopped' : props.stale ? 'Earlier snapshot' : turn.context?.unsaved ? 'Unsaved draft' : turn.mode === 'library_tools' ? 'Library tools' : ''}</span>
                {turn.model && turn.model !== status?.model && <span className="mtc-dim" title="The model that wrote this answer (the chip below shows the model used now)">· {turn.model}</span>}
              </div>
            </article></div>;
        })}
        {live && <div className="chat-turn mtc-live">
          {live.note && <div className="mtc-question-files"><span className="mtc-chip"><FileText size={12} aria-hidden="true" />{live.note.label}</span></div>}
          {live.pictures?.length > 0 && <div className="mtc-question-files">{live.pictures.map((url, i) => <button type="button" key={i} className="mtc-thumb" title="Open the picture" aria-label={`Open attached picture ${i + 1}`} onClick={() => setSideView({ picture: url })}><img src={url} alt="" /></button>)}</div>}
          <PickChips turn={live} />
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
              <strong>Replace and remove</strong>{reusePlan.output_map.map(output => <p key={output.old_symbol}><code>{wordOf(output.old_symbol)}</code> → <code>{output.replacement_reference}</code></p>)}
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
          onClick={() => { followRef.current = true; window.dispatchEvent(new CustomEvent(LATEST)); messagesRef.current?.scrollTo({ top: messagesRef.current.scrollHeight, behavior: scrollBehavior() }); }}><ArrowDown size={15} /></button>}
        {planError && <p className="chat-error" role="alert">{planError}</p>}
        {error && (error.startsWith('GPU_BUSY: ')   // a queued GPU job is running: the person decides (CH-014)
          ? <p className="chat-error" role="alert">{error.slice(10)} <button type="button" className="button" onClick={() => { setError(''); send(text, undefined, false, [], { gpu_ok: true }); }}>Send anyway</button></p>
          : <p className="chat-error" role="alert">{error}</p>)}
        {receipt?.turnId != null && <div className="chat-undo mtc-receipt" role="status"><span>Put in the draft: <strong>{receipt.label}</strong>{receipt.line ? ` · ${receipt.line}` : ''}</span>
          <div className="chat-undo-actions">
            <button type="button" className="button" title="Take this change back (/redo puts it back)" onClick={() => {
              const turn = receipt.turnId != null && turns.find(item => item.turn_id === receipt.turnId), observation = turn?.observations?.[receipt.index];
              if (turn && observation) undoCard(turn, receipt.index, observation.result);
            }}><RotateCcw size={14} />Undo</button>
            {onShowDraft && <button type="button" className="button" title="Show the change in the code beside the 3D view" onClick={() => onShowDraft()}><Code2 size={14} />Show</button>}
            <button type="button" className="mtc-icon" aria-label="Dismiss" title="Dismiss" onClick={() => setReceipt(null)}><X size={13} /></button></div></div>}
        {hint && <p className="chat-hint" role="note">{hint}</p>}
        {draftError && !blocked && <p className="chat-hint mtc-broken-draft" role="note">The draft does not build. The Chat sees the error and can fix it: ask, for example, “fix the draft”.</p>}
        {notice && <p className="mtc-notice" role="status">{notice}
          {status?.graph_available && !enabled && fileProject && <button type="button" className="button mtc-turn-on" disabled={turningOn} onClick={turnOnProject}>
            {turningOn ? 'Turning it on…' : `Turn on the assistant for ${fileProject}`}</button>}</p>}
        {modelsOpen && <ModelMenu status={status} openCode={openCode} disabled={pending || building} onClose={() => setModelsOpen(false)} />}
        {atMenu && atMenu.items.length > 0 && <div className="mtc-pop mtc-menu mtc-mentions" role="listbox" aria-label="Mention">
          <small className="mtc-menu-head">Mention</small>
          <div className="chat-actions">{atMenu.items.map((row, i) => <button key={`${row.kind}:${row.id}`} type="button" role="option" aria-selected={i === mentionIndex}
            className={`mtc-row ${i === mentionIndex ? 'on' : ''}`} onMouseEnter={() => setMentionIndex(i)} onMouseDown={event => event.preventDefault()} onClick={() => chooseMention(row)}>
            <span>@{row.label}</span><kbd>{row.detail}</kbd></button>)}</div></div>}
        {showMenu && <div className="mtc-pop mtc-menu" role="menu" aria-label="Actions and context">
          {argMenu ? <>
            <small className="mtc-menu-head"><code>/{argMenu.command}{argMenu.hint ? ` ${argMenu.hint}` : ''}</code></small>
            <p className="mtc-dim mtc-small mtc-pad">{argMenu.about} For example <code>{SLASH_HELP[argMenu.command]?.example}</code></p>
            {argMenu.items.length > 0 && <div className="chat-actions">{argMenu.items.map((row, i) => <button key={row.name} type="button" role="menuitem"
              className={`mtc-row ${i === menuIndex ? 'on' : ''}`} onMouseEnter={() => setMenuIndex(i)} onClick={() => { typeText(completeWith(text, row.name)); textareaRef.current?.focus(); }}>
              <span>{row.name}</span><kbd>{row.detail}</kbd></button>)}</div>}
          </> : <>
          <div className="chat-actions">{shown.map((command, i) => { const Icon = command.icon; return <React.Fragment key={command.name}>
            {slash !== null && command.group !== shown[i - 1]?.group && <small className="mtc-menu-head" role="presentation">{command.group}</small>}
            <button type="button" role="menuitem"
            className={`mtc-row ${i === menuIndex ? 'on' : ''}`} disabled={(!canSend && !command.local) || (command.name === 'new' && pending)} onMouseEnter={() => setMenuIndex(i)} onClick={() => runCommand(command)}>
            <Icon size={14} aria-hidden="true" /><span>{command.label}</span><kbd title={SLASH_HELP[command.name]?.example ? `For example ${SLASH_HELP[command.name].example}` : undefined}>/{command.name}{SLASH_HELP[command.name]?.hint ? ` ${SLASH_HELP[command.name].hint}` : ''}</kbd></button></React.Fragment>; })}</div>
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
          </>}
        </div>}
        {turns.length > 0 && !live && !pending && !text && !files.length && canSend && followUps.length > 0 && <div className="mtc-suggest" role="group" aria-label="Suggested next questions">{followUps.map(question =>
          <button key={question} type="button" onClick={() => send(question)}>{question}</button>)}</div>}
        {queued.length > 0 && <div className="mtc-queued" role="list" aria-label="Queued messages">{queued.map((row, i) => <span key={row.id} role="listitem" className="mtc-chip" title={row.text}>
          Queued{queued.length > 1 ? ` ${i + 1}` : ''}: {row.text.length > 48 ? `${row.text.slice(0, 48)}…` : row.text}
          <button type="button" className="mtc-link-btn" aria-label="Edit the queued message" onClick={() => { setQueued(current => current.filter(item => item.id !== row.id)); typeText(row.text); }}>Edit</button>
          <button type="button" className="mtc-icon" aria-label="Remove the queued message" onClick={() => setQueued(current => current.filter(item => item.id !== row.id))}><X size={12} /></button></span>)}</div>}
        <form className={`mtc-box ${dragging ? 'mtc-drop' : ''}`} onSubmit={event => { event.preventDefault(); submitBox(); }}
          onDragOver={event => { if ([...event.dataTransfer.types].includes('Files')) { event.preventDefault(); event.stopPropagation(); setDragging(true); } }}
          onDragLeave={() => setDragging(false)}
          onDrop={event => { if (!event.dataTransfer.files.length) return; event.preventDefault(); event.stopPropagation(); setDragging(false); addFiles(event.dataTransfer.files); }}
          onPaste={event => { if (event.clipboardData.files.length) { event.preventDefault(); addFiles(event.clipboardData.files); } }}>
          {reading > 0 && <div className="mtc-files"><span className="mtc-chip mtc-reading" role="status">Reading the attachment…</span></div>}
          {(files.length > 0 || note) && <div className="mtc-files">{note && <span className="mtc-chip mtc-note" title={note.label}><FileText size={12} aria-hidden="true" />{note.label}
            <button type="button" aria-label="Show or hide the measurements" onClick={() => setNoteOpen(value => !value)}><ChevronDown size={11} /></button>
            <button type="button" aria-label="Remove the measurements" onClick={() => setNote(null)}><X size={11} /></button></span>}
          {noteOpen && note && <pre className="mtc-note-text">{note.text}</pre>}{files.map(item => <span className="mtc-chip" key={item.name}>{item.kind === 'image' && <img src={item.url} alt="" />}{item.name}
            <button type="button" aria-label={`Remove ${item.name}`} onClick={() => setFiles(current => current.filter(other => other !== item))}><X size={11} /></button></span>)}</div>}
          <input ref={fileRef} type="file" accept={ACCEPT} multiple hidden onChange={event => { addFiles(event.target.files); event.target.value = ''; }} />
          <MarkChips marks={marking.marks} onChoose={marking.choose} onLock={marking.lock} onRemove={marking.remove} />
          {drawing && active && visible && <MarkOverlay path={sourcePath} onMark={mark => { marking.add(mark); setDrawing(false); textareaRef.current?.focus(); }} onClose={stopDrawing} />}
          <textarea ref={textareaRef} rows={1} aria-label="Chat message" placeholder={branching ? 'Edit and send: the turns after this message stop going to the model' : building && !pending ? 'Tell the working agent… (it reads this before its next step)' : pending ? 'Type the next message: Enter queues it' : openCode ? (turns.length ? `Reply to ${agentName(openCode)}` : `Ask ${agentName(openCode)} about this model, or tell it what to build`) : workspace === 'documents' ? 'Ask about the documents' : turns.length || live ? 'Reply to the assistant' : 'Ask about this model, or type / for actions'}
            value={text} onChange={event => { typeText(event.target.value); setCaret(event.target.selectionStart ?? event.target.value.length); }}
            onSelect={event => setCaret(event.target.selectionStart ?? 0)} maxLength={8000} onKeyDown={onKeyDown} />
          <div className="mtc-bar">
            <button type="button" className={`mtc-plus mtc-pop-toggle ${menuOpen ? 'on' : ''}`} title="Actions and context" aria-label="Actions and context" aria-expanded={menuOpen}
              onClick={() => setMenuOpen(value => !value)}><Plus size={16} /></button>
            <button type="button" className="mtc-plus" title="Add up to 3 pictures, a PDF drawing or a STEP file (or drop or paste them here)" aria-label="Add a file" onClick={() => fileRef.current?.click()}><Paperclip size={15} /></button>
            <button type="button" className={`mtc-plus ${pointing ? 'on' : ''}`} title={pointing ? 'Click a face, edge or corner in 3D (Esc cancels); click here to stop' : 'Point at a face, edge or corner in 3D for this message'}
              aria-label="Point at a face, edge or corner" aria-pressed={pointing} onClick={() => { setDrawing(false); setPointing(value => !value); }}><Crosshair size={15} /></button>
            <button type="button" className={`mtc-plus ${drawing ? 'on' : ''}`} title={drawing ? 'Mark the place in 3D (Esc cancels); click here to stop' : 'Mark a spot in 3D and change only that: click, or draw a circle, line or arrow'}
              aria-label="Mark a place in 3D" aria-pressed={drawing} onClick={() => { setPointing(false); setDrawing(value => !value); }}><PenLine size={15} /></button>
            {pick && <span className="mtc-chip mtc-pick" title={pick.selector ? `${pick.selector}: ${pick.meaning}` : `${pick.kind} at ${pick.point_mm.join(', ')} mm`}>
              {pick.kind[0].toUpperCase() + pick.kind.slice(1)} · {pick.words.length ? `${pick.words.join(', ')} of ${pick.owner}` : pick.owner || `${pick.point_mm.join(', ')} mm`}
              <button type="button" aria-label="Clear the pointed face, edge or corner" onClick={() => { setPick(null); pickTrail.current = []; }}><X size={11} /></button></span>}
            {typedMentions.map(row => <span key={`${row.kind}:${row.id}`} className="mtc-chip mtc-mention" title={`${row.kind} ${row.id}`}>@{row.label}</span>)}
            {selectedSymbol && <span className="mtc-chip" title={selectedSymbol}><Crosshair size={12} aria-hidden="true" />{shortSymbol(selectedSymbol)}
              <button type="button" aria-label="Clear the selected object" onClick={() => onSelectSymbol?.(null)}><X size={11} /></button></span>}
            <button type="button" className={`mtc-plus ${listening ? 'on' : ''}`} title={listening ? 'Listening: click to stop' : 'Speak your message'} aria-label="Voice input" aria-pressed={listening} onClick={dictate}><Mic size={15} /></button>
            <span className="mtc-grow" />
            <button type="button" className={`mtc-chip mtc-model mtc-pop-toggle ${modelsOpen ? 'on' : ''}`} aria-haspopup="menu" aria-expanded={modelsOpen}
              title={openCode ? `${agentName(openCode)} with ${openCodeLabel(openCode)}, working with LOOM's tools · click to switch` : status?.model_configured ? `${status.model}${remoteHost ? ` on ${status.endpoint}` : ' on this PC'}${loaded === true ? ' · loaded' : loaded === false ? ' · not loaded: the next reply loads it first' : ''} · click to switch` : 'No language model is set: library tools only. Click to choose one.'}
              onClick={() => { setMenuOpen(false); setModelsOpen(value => !value); }}>
              <i className="chat-dot" data-on={openCode ? 'model' : status?.model_configured ? (loaded === false ? 'cold' : 'model') : 'tools'} aria-hidden="true" /><span className="mtc-model-name">{openCode ? `${agentName(openCode)} · ${openCodeLabel(openCode)}` : <>{modelLabel}{remoteHost ? ' · remote' : ''}</>}</span><ChevronDown size={12} aria-hidden="true" /></button>
            {fill && <ContextRing fill={fill} onClick={() => runCommand(commands.find(command => command.name === 'context'))} />}
            {pending && live && text.trim() && !parseSlash(text) ? <button type="submit" className="mtc-send" aria-label="Queue the message" title="Queue: it is sent when this answer ends"><ArrowUp size={17} /></button>
              : building && !pending && !text.trim() ? <button type="button" className="mtc-send mtc-stop" aria-label="Stop the build" title="Stop the build"
                onClick={() => window.dispatchEvent(new CustomEvent(LIVE_STOP_EVENT, { detail: { path: sourcePath } }))}><Square size={12} /></button>
              : building && !pending ? <button type="submit" className="mtc-send" aria-label="Tell the working agent" title="Tell the working agent (it reads this before its next step)"><ArrowUp size={17} /></button>
              : pending && live ? <button type="button" className="mtc-send mtc-stop" aria-label="Stop" title="Stop" onClick={stop}><Square size={12} /></button>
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
