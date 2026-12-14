import React, { useEffect, useRef, useState } from 'react';
import { helperTucked, launcherStyle } from './helperTuck.js';
import { BookOpen, Bug, ChevronDown, ChevronUp, ChevronsDown, ChevronsUp, Download, Lightbulb, MessageSquarePlus, Send, Share2, ThumbsDown, ThumbsUp, Users, Volume2, VolumeX, X } from 'lucide-react';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import { getSetting, subscribe as subscribeSettings, updateSetting } from '../settings.js';
import Mascot from './Mascot.jsx';
import { PERSONAS, PERSONA_IDS, kokoroVoiceFor, personaOf } from './personas.js';
import { byline, handoffLine, planHandoff } from './handoff.js';
import { current as guideStep, onEvent as guideEvent, startGuide, toggle as guideToggle } from './guide.js';
import ChatMarkdown from '../chat/ChatMarkdown.jsx';
import { lastError, onFriction, recentErrors, recentTrail, startRecorder, subscribe } from './recorder.js';
import { captureViewSnapshot } from './snapshot.js';
import { greeting, speak, stopSpeaking } from './voice.js';
import './helpbot.css';

const MOOD_TEXT = { idle: 'Here to help', thinking: 'Looking it up…', talking: 'Answering', happy: 'Glad to help', confused: 'Not sure about that one', alert: 'Spotted an error', reporting: 'Taking notes', sleeping: 'Resting', nodding: 'Glad that helped', annoyed: 'Sorry, I will do better', greet: 'Hi!' };

export function downloadJson(name, value) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 1)], { type: 'application/json' }));
  const link = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.append(link); link.click(); link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}

let appCommit = '';   // which build of MT Studio a report came from
api('/api/about').then(info => { appCommit = [info.branch, info.commit].filter(Boolean).join('@'); }).catch(() => {});

function context() {
  // file: the tab in front (with two open, the first one's, a hidden tab, was reported)
  return { commit: appCommit, workspace: document.querySelector('.ribbon[data-space]')?.dataset.space || '', view: document.querySelector('[aria-pressed="true"].view-tab, .view-tabs [aria-selected="true"]')?.textContent?.trim() || '',
    file: ([...document.querySelectorAll('[data-source-path]')].find(el => el.getClientRects().length > 0) || document.querySelector('[data-source-path]'))?.dataset.sourcePath || '', browser: navigator.userAgent.replace(/\s+\S+\/[\d.]+\s*$/, '').slice(0, 120), screen: `${window.innerWidth}x${window.innerHeight}` };
}

/** A title that needs no typing: the error if there is one, else where you are right now. Always short, never guessed from what you typed. */
function autoTitle(kind, error) {
  const firstLine = (error || lastError() || '').split('\n')[0].trim();
  if (firstLine) return firstLine.slice(0, 120);
  const here = context();
  return (kind === 'idea' ? 'An idea from ' : 'A problem in ') + (here.workspace || 'MT Studio') + (here.view ? ` / ${here.view}` : '');
}

function ReportForm({ kind: initialKind, error, onDone, onCancel, getSource }) {
  const [kind, setKind] = useState(initialKind), [title, setTitle] = useState(''), [description, setDescription] = useState('');
  const [expected, setExpected] = useState(''), [withTrail, setWithTrail] = useState(true), [withSource, setWithSource] = useState(true);
  const [shot, setShot] = useState(''), [withShot, setWithShot] = useState(true), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const trail = recentTrail(), errors = recentErrors();
  useEffect(() => { if (kind === 'bug') captureViewSnapshot().then(setShot); }, []);   // taken once, right away: whatever the 3D view showed when you clicked Report
  const save = async event => {
    event.preventDefault();
    setBusy(true);
    try {
      const source = withSource ? getSource() : '';
      const report = await api('/api/feedback/create', { method: 'POST', body: JSON.stringify({ kind, title: title.trim() || autoTitle(kind, error), description, expected,
        errors: kind === 'bug' ? errors.slice(0, 5) : [], trail: withTrail ? trail : [], context: context(), include_source: Boolean(source), source,
        screenshot: withShot ? shot : '' }) });
      onDone(report);
      window.dispatchEvent(new CustomEvent('mt-feedback-changed'));
    } catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  };
  return <form className="hb-form" onSubmit={save}>
    <div className="hb-kinds" role="radiogroup" aria-label="Kind of report">
      {[['bug', Bug, 'Problem'], ['idea', Lightbulb, 'Idea']].map(([value, Icon, label]) => <button key={value} type="button" role="radio" aria-checked={kind === value} className={kind === value ? 'on' : ''} onClick={() => setKind(value)}><Icon size={14} /> {label}</button>)}
    </div>
    <label>Title (optional — left blank, it's named for you)<input value={title} onChange={event => setTitle(event.target.value)} placeholder={autoTitle(kind, error)} /></label>
    {problem && <p className="hb-problem" role="alert">{problem}</p>}
    <label>{kind === 'bug' ? 'What happened (optional)' : 'What would help, and why'}<textarea rows={2} value={description} onChange={event => setDescription(event.target.value)} placeholder={kind === 'bug' ? "Only if you can say more than what's attached below" : ''} /></label>
    {kind === 'bug' && <label>What you expected (optional)<textarea rows={1} value={expected} onChange={event => setExpected(event.target.value)} /></label>}
    {kind === 'bug' && trail.length > 0 && <details className="hb-attach"><summary><input type="checkbox" checked={withTrail} onChange={event => setWithTrail(event.target.checked)} onClick={event => event.stopPropagation()} aria-label="Include the recent steps" /> Include the last {trail.length} steps{errors.length ? ` and ${Math.min(errors.length, 5)} error${errors.length === 1 ? '' : 's'}` : ''}</summary>
      <ol>{trail.slice(-12).map((row, index) => <li key={index}><code>{row.t}</code> {row.kind}: {row.what}</li>)}</ol></details>}
    {kind === 'bug' && <label className="hb-check"><input type="checkbox" checked={withSource} onChange={event => setWithSource(event.target.checked)} /> Attach the open model's MT text</label>}
    {kind === 'bug' && shot && <label className="hb-check hb-shot-check"><input type="checkbox" checked={withShot} onChange={event => setWithShot(event.target.checked)} /> Include a picture of the 3D view, as it looked just now <img className="hb-shot-preview" src={shot} alt="" /></label>}
    <p className="hb-fine">Saved on this computer, with names and paths removed. Nothing you did not check above is attached. Shared only if set up in Agentic, Feedback.</p>
    <div className="hb-row"><button type="button" className="button" onClick={onCancel}>Cancel</button><button type="submit" className="button primary" disabled={busy}><Send size={14} /> Save report</button></div>
  </form>;
}

/** The right-hand dock (the Inspect panel), if there is one on screen: its left edge is the divider Oscar sits at the foot of. */
const findDock = () => [...document.querySelectorAll('aside, .inspector, .three-parameters, .dock-chat-surface')].map(el => el.getBoundingClientRect())
  .filter(r => r.width > 120 && r.height > 120 && r.left > window.innerWidth * 0.45).sort((a, b) => a.left - b.left)[0];

/** At its own place the helper steps up out of the way of a dialog's buttons it would cover (it sat on the insert dialog's OK at the foot
 * of the Inspect divider, so OK could not be clicked). A place the user dragged it to is left as it is. */
const HELPER_BOX = { width: 60, height: 72 };
// A docked dialog (the plane picker, a feature's dialog) stands against the Inspect divider, where the helper sits: the helper steps above
// the whole dialog (beside it when there is no room above), not only off its buttons (it covered the plane picker's 'Start with editable face outline', sketch pass 6).
// Full-window dialogs are left alone: there is no outside to step to.
const onViewControls = place => {     // the view cube and its home button, the view bar: the helper is not put over them
  const left = window.innerWidth - place.right - HELPER_BOX.width, top = window.innerHeight - place.bottom - HELPER_BOX.height;
  return [...document.querySelectorAll('.three-gizmo, .three-toolbar, .view-bar')].map(el => el.getBoundingClientRect())
    .some(r => r.width > 0 && r.left < left + HELPER_BOX.width && r.right > left && r.top < top + HELPER_BOX.height && r.bottom > top);
};
// Never the helper's own window (it is a role="dialog" too): with it counted, the open window "covered" the helper, who stepped up above it, the window
// followed him up, he was clear and dropped back, and so on twice a second: the helper jumped up and down whenever he was clicked open.
const NOT_MINE = ':not(.hb-panel):not(.hb-panel *)';
const clearOfPanels = place => {
  const panels = [...document.querySelectorAll(`.module-form, [role="dialog"]${NOT_MINE}, .feature-slot, .sk-prompt`)]     // .sk-prompt: a sketch value or options box (its Cancel, pass 7)
    .map(el => el.getBoundingClientRect()).filter(r => r.width > 0 && r.height > 0 && r.width < window.innerWidth * 0.5);
  let next = { ...place };
  for (let round = 0; round < 4; round += 1) {
    const left = window.innerWidth - next.right - HELPER_BOX.width, top = window.innerHeight - next.bottom - HELPER_BOX.height;
    const hit = panels.find(r => r.left < left + HELPER_BOX.width && r.right > left && r.top < top + HELPER_BOX.height && r.bottom > top);
    if (!hit) return next;
    const above = { ...next, bottom: Math.round(window.innerHeight - hit.top + 6) };     // above it, at the divider
    const beside = { ...next, right: Math.round(window.innerWidth - hit.left + 6), bottom: Math.round(window.innerHeight - hit.top - HELPER_BOX.height) };   // beside its top
    if (hit.top - HELPER_BOX.height - 6 > 120 && !onViewControls(above)) next = above;
    else if (hit.left - HELPER_BOX.width - 6 > 0) next = beside;
    else return place;
  }
  return next;
};
const clearOfButtons = place => {
  const buttons = [...document.querySelectorAll('.module-form button, .module-form input, .module-form select, [role="dialog"] button, [role="dialog"] input, .modal button, .modal input, .feature-slot button, .feature-slot input, .sk-bar button, .sk-prompt button, .sk-prompt input')]
    .filter(el => !el.closest('.hb-panel'))   // (the helper's own buttons are not a dialog's)
    .map(el => el.getBoundingClientRect()).filter(r => r.width > 0 && r.height > 0);
  let next = { ...place };
  for (let round = 0; round < 6; round += 1) {
    const left = window.innerWidth - next.right - HELPER_BOX.width, top = window.innerHeight - next.bottom - HELPER_BOX.height;
    const hit = buttons.find(r => r.left < left + HELPER_BOX.width && r.right > left && r.top < top + HELPER_BOX.height && r.bottom > top);
    if (!hit) return next;
    next = { ...next, bottom: Math.round(window.innerHeight - hit.top + 6) };     // just above the button it covered
  }
  return next;
};

/** The helper in the corner: quick answers about MT Studio and MT, explanations of errors, and bug reports and ideas. */
// How the helper answers (Preferences > Assistant > Helper answers), and with which model when it is a model alone or with the manual: for comparing designs.
// Switching the model unloads the last one from the GPU (help_manual.switch), unless the Chat or the normal helper uses it.
function AnswerModes() {
  const [mode, setMode] = useState(() => getSetting('assistant.helperAnswers') || 'assistant');
  const key = mode === 'app' ? 'assistant.helperModel' : 'assistant.compareModel';
  const [model, setModel] = useState(() => getSetting(mode === 'app' ? 'assistant.helperModel' : 'assistant.compareModel') || '');
  const [models, setModels] = useState(null), [note, setNote] = useState('');
  useEffect(() => subscribeSettings(() => { const now = getSetting('assistant.helperAnswers') || 'assistant'; setMode(now); setModel(getSetting(now === 'app' ? 'assistant.helperModel' : 'assistant.compareModel') || ''); }), []);
  useEffect(() => { setModel(getSetting(key) || ''); }, [key]);
  useEffect(() => {
    if (models) return;
    api('/api/help/models').then(found => { setModels(found.models || []); if (found.error) setNote(found.error); }).catch(failure => setNote(failure.message));
  }, [mode, models]);
  const pickModel = async next => {
    const previous = model;
    updateSetting(key, next); setModel(next); setNote('');
    try {
      const done = await api('/api/help/model', { method: 'POST', body: JSON.stringify({ model: next, previous }) });
      setNote(done.unloaded ? `Unloaded ${done.unloaded}.` : done.kept ? `${done.kept} stays loaded (the Chat or the helper uses it).` : '');
      setModels(null);   // (read again: what is loaded now)
    } catch (failure) { setNote(failure.message); }
  };
  return <div className="hb-modes" role="group" aria-label="Quick settings">
    <label>Answers</label>
    <select value={mode} aria-label="How the helper answers" onChange={event => { updateSetting('assistant.helperAnswers', event.target.value); setMode(event.target.value); }}>
      <option value="app">From the app</option><option value="assistant">Assistant (app checks + graph)</option><option value="graph">Model + knowledge graph</option><option value="manual">Model + whole manual</option><option value="bare">Model alone</option></select>
    <label>Model</label>
    <select value={model} aria-label="Model to answer with" onChange={event => pickModel(event.target.value)}>
      <option value="">{mode === 'app' ? 'automatic (the smallest)' : mode === 'assistant' ? 'qwen3.5:4b (default)' : `helper model${getSetting('assistant.helperModel') ? ` (${getSetting('assistant.helperModel')})` : ''}`}</option>
      {model && !(models || []).some(row => row.name === model) && <option value={model}>{model}</option>}
      {(models || []).map(row => <option key={row.name} value={row.name}>{row.name} · {row.gb} GB{row.loaded ? ' · loaded' : ''}</option>)}</select>
    {note && <small className="hb-fine">{note}</small>}
    <small className="hb-fine">{mode === 'app' ? 'The app looks the answer up; the model only picks among what it found.' : mode === 'assistant' ? 'The app checks the question first (errors, spelling, changes for Chat, made-up names), then the model reads the app’s pages and answers from them; it can ask what you mean or send you to Chat.' : mode === 'graph' ? 'The model finds its way through the app’s pages (buttons, classes, tutorials, FAQ) and answers from what it read. Needs a model that uses tools.' : 'Not checked against the app: for comparing. Switching the model unloads the last one.'}</small>
  </div>;
}

const MODE_NAMES = { app: 'From the app', assistant: 'Assistant', graph: 'Knowledge graph', manual: 'Model + manual', bare: 'Model alone' };

// What the helper runs on (like the Chat panel's model chip): the answer mode and the model; a click opens the quick settings.
function RunsOn({ open, onToggle }) {
  const [, setTick] = useState(0), [auto, setAuto] = useState('');
  useEffect(() => subscribeSettings(() => setTick(n => n + 1)), []);
  useEffect(() => { api('/api/help/models').then(found => setAuto(found.helper || '')).catch(() => {}); }, []);
  const mode = getSetting('assistant.helperAnswers') || 'assistant';
  const model = (mode === 'app' ? getSetting('assistant.helperModel') : getSetting('assistant.compareModel') || (mode === 'assistant' ? 'qwen3.5:4b' : getSetting('assistant.helperModel'))) || auto || 'automatic model';
  return <button type="button" className={`hb-runs ${open ? 'on' : ''}`} aria-expanded={open} title={`${MODE_NAMES[mode] || mode}, with ${model}. Click to change it.`} onClick={onToggle}>
    <span>{mode === 'app' ? model : `${model} · ${(MODE_NAMES[mode] || mode).toLowerCase()}`}</span>{open ? <ChevronUp size={11} /> : <ChevronDown size={11} />}</button>;
}

export default function HelpBot({ getSource }) {
  const [open, setOpen] = useState(false), [mood, setMood] = useState('idle'), [picking, setPicking] = useState(false), [, setSettingsTick] = useState(0);
  useEffect(() => subscribeSettings(() => setSettingsTick(n => n + 1)), []);   // a change in Settings (who helps, the voice) shows at once
  const [guest, setGuest] = useState('');   // a colleague the helper asked, for the length of one answer
  const sinceHandoff = useRef(Infinity), lastGuest = useRef(''), guestTimer = useRef(0);
  const latestAsk = useRef(0), openRef = useRef(open);   // the reworded answer is read aloud only if the panel is still open and no newer question was asked
  openRef.current = open;
  const home = personaOf(getSetting('assistant.helper')), who = guest ? personaOf(guest) : home, NAME = who.name;   // Oscar unless someone else was chosen, or was asked for a moment
  // Oscar can be dragged anywhere so he never covers your work; a reload puts him back at his default place.
  const saved = useRef(null);   // a dragged place is only restored when the setting 'Oscar stays where I drag him' is on
  if (saved.current === null) {
    saved.current = false;
    try {
      if (getSetting('assistant.helpBotRemember')) { const value = JSON.parse(window.localStorage.getItem('mt-help.pos')); if (value && Number.isFinite(value.right) && Number.isFinite(value.bottom)) saved.current = value; }
      else window.localStorage.removeItem('mt-help.pos');
    } catch { saved.current = false; }
  }
  const [pos, setPos] = useState(() => saved.current || { right: 18, bottom: 30 });
  const anchored = useRef(!saved.current);   // until Oscar is dragged he sits where the design view meets the Inspect dock
  const posRef = useRef(pos), drag = useRef(null), suppressClick = useRef(false);
  const clampPos = place => ({ right: Math.min(Math.max(place.right, 8), Math.max(8, window.innerWidth - 64)), bottom: Math.min(Math.max(place.bottom, 8), Math.max(8, window.innerHeight - 90)) });
  const moveTo = place => { posRef.current = place; setPos(place); };
  useEffect(() => { const fit = () => moveTo(clampPos(posRef.current)); window.addEventListener('resize', fit); fit(); return () => window.removeEventListener('resize', fit); }, []);
  const dragStart = event => { if (event.button !== 0) return; drag.current = { x: event.clientX, y: event.clientY, right: posRef.current.right, bottom: posRef.current.bottom, moved: false }; event.currentTarget.setPointerCapture?.(event.pointerId); };
  const dragMove = event => {
    const start = drag.current; if (!start) return;
    const dx = event.clientX - start.x, dy = event.clientY - start.y;
    if (!start.moved && Math.hypot(dx, dy) < 5) return;
    start.moved = true; anchored.current = false; moveTo(clampPos({ right: start.right - dx, bottom: start.bottom - dy }));
  };
  const dragEnd = () => {
    const start = drag.current; drag.current = null;
    if (!start?.moved) return;
    suppressClick.current = true; window.setTimeout(() => { suppressClick.current = false; }, 0);
    if (getSetting('assistant.helpBotRemember')) { try { window.localStorage.setItem('mt-help.pos', JSON.stringify(posRef.current)); } catch { /* not remembered */ } }
  };
  const follow = () => {   // keep the helper at the foot of the divider, on the workspace side of it (not straddling the line), wherever it is dragged to
    if (!anchored.current || drag.current?.moved) return;
    const dock = findDock(), place = dock ? { right: Math.round(window.innerWidth - dock.left + 2), bottom: Math.round(window.innerHeight - dock.bottom - 2) } : { right: 18, bottom: 30 };
    const next = clampPos(clearOfButtons(clearOfPanels(place))), now = posRef.current;
    if (next.right !== now.right || next.bottom !== now.bottom) moveTo(next);
  };
  useEffect(() => {
    follow();
    const timer = window.setInterval(() => { if (!document.hidden) follow(); }, 500);     // was every 150 ms: each look measures the page, so it forced a layout seven times a second; a drag and a resize still follow at once (below)
    const onMove = event => { if (event.buttons) window.requestAnimationFrame(follow); };   // while a divider is being dragged
    window.addEventListener('resize', follow); window.addEventListener('pointermove', onMove);
    return () => { window.clearInterval(timer); window.removeEventListener('resize', follow); window.removeEventListener('pointermove', onMove); };
  }, []);
  const [inert, setInert] = useState(false), [tucked, setTucked] = useState(false);
  useEffect(() => {
    const picking = { on: false };
    const look = () => { setInert(picking.on || Boolean(document.querySelector('.sketch-editor, .picking-face'))); setTucked(helperTucked(document)); };   // SK-089: out of the way of a sketch or a feature panel
    const onPick = event => { picking.on = event.detail?.active === true; look(); };
    window.addEventListener('mt-pick-points', onPick);
    const timer = window.setInterval(() => { if (!document.hidden) look(); }, 400);
    return () => { window.removeEventListener('mt-pick-points', onPick); window.clearInterval(timer); };
  }, []);
  const resetPos = () => { anchored.current = true; try { window.localStorage.removeItem('mt-help.pos'); } catch { /* nothing to forget */ } follow(); };
  const launcherRef = useRef(null), [panelStyle, setPanelStyle] = useState({});
  const [quick, setQuick] = useState(false), [tall, setTall] = useState(false);   // the quick settings (AnswerModes); a taller panel for a long thread
  useEffect(() => {   // the window opens toward the room there is, and never over the Inspect dock on the right
    if (!open) return undefined;
    const place = () => {   // the window sits above Oscar, centred on him, and grows upward; his head just overlaps its base
      const box = launcherRef.current?.getBoundingClientRect();
      if (!box) return;
      const dock = findDock(), edge = dock && dock.left - 4 > 260 ? dock.left - 4 : window.innerWidth - 4;   // left of the Inspect (or Learn) dock: it covered half the tutorial its own button had opened
      const width = Math.min(264, edge - 8), overlap = 8, centre = box.left + box.width / 2;
      const ceiling = Math.max(0, (document.querySelector('.ribbon')?.getBoundingClientRect().bottom || 0) + 6);   // taller stops just under the ribbon
      const style = { width, left: Math.min(Math.max(4, centre - width / 2), edge - width) };
      if (box.top + box.height / 2 > window.innerHeight / 2) { style.bottom = Math.max(0, window.innerHeight - (box.top + overlap)); style.maxHeight = Math.max(160, Math.min(tall ? 1400 : 430, box.top + overlap - 8 - (tall ? ceiling : 0))); }
      else { style.top = box.bottom - overlap; style.maxHeight = Math.max(160, Math.min(tall ? 1400 : 430, window.innerHeight - style.top - 8)); }
      if (tall) style.height = style.maxHeight;   // taller: the whole room there is, so a long thread reads without much scrolling   // Oscar near the top: it opens downward
      setPanelStyle(old => JSON.stringify(old) === JSON.stringify(style) ? old : style);
    };
    place();
    window.addEventListener('resize', place);
    const timer = window.setInterval(place, 600);   // the dock can be resized or hidden while the window is open
    return () => { window.removeEventListener('resize', place); window.clearInterval(timer); };
  }, [open, pos, tall]);
  const [items, setItems] = useState([]), [question, setQuestion] = useState(''), [form, setForm] = useState(null), [, setTick] = useState(0);
  const itemsRef = useRef(items); itemsRef.current = items;   // the rows as they are now, for event handlers set up once
  const listRef = useRef(null), moodTimer = useRef(0);
  const [space, setSpace] = useState(() => document.querySelector('.ribbon[data-space]')?.dataset.space || 'agentic');   // Oscar wears the workspace colour
  useEffect(() => {
    const on = event => { if (event.detail?.space) setSpace(event.detail.space); };
    const sync = window.setInterval(() => { const now = document.querySelector('.ribbon[data-space]')?.dataset.space; if (now) setSpace(current => current === now ? current : now); }, 1500);
    window.addEventListener('mt-workspace-change', on);
    return () => { window.removeEventListener('mt-workspace-change', on); window.clearInterval(sync); };
  }, []);
  const reacting = useRef(0);   // a reaction (nod, frown, hello) plays to its end: nothing else changes his face meanwhile
  const settle = (next, after = 'idle', ms = 3200) => { if (Date.now() < reacting.current) return; setMood(next); window.clearTimeout(moodTimer.current); if (after) moodTimer.current = window.setTimeout(() => setMood(after), ms); };
  const react = (next, ms) => { stopSpeaking(); reacting.current = 0; settle(next, 'idle', ms); reacting.current = Date.now() + ms; };
  useEffect(() => { startRecorder(events => api('/api/feedback/signals', { method: 'POST', body: JSON.stringify({ events }) })); return subscribe(() => setTick(n => n + 1)); }, []);
  useEffect(() => {   // an error notice's Explain button, the ribbon, or a new error
    const on = event => {
      const detail = event.detail || {};
      setOpen(true);
      if (detail.command === 'report' || detail.command === 'idea') { setForm({ kind: detail.command === 'idea' ? 'idea' : 'bug' }); setMood('reporting'); return; }
      if (detail.error) ask({ error: detail.error });
      else if (detail.question) ask({ text: String(detail.question).slice(0, 600) });   // handed over by the Chat panel: a question about the app, not about the model
    };
    window.addEventListener('mt-help', on);
    return () => window.removeEventListener('mt-help', on);
  });
  useEffect(() => {   // shown again by a help command while hidden (actions.js): take that command now that the listener is up
    const pending = window.__mtHelpPending; if (!pending) return;
    delete window.__mtHelpPending; window.dispatchEvent(new CustomEvent('mt-help', { detail: pending }));
  }, []);
  useEffect(() => subscribe(() => { if (!open && lastError()) settle('alert', 'idle', 2600); }), [open]);
  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' }); }, [items, form]);
  const [voiceNote, setVoiceNote] = useState('');
  const notedVoice = useRef(new Set());
  useEffect(() => { if (!open) stopSpeaking(); }, [open]);   // closing the panel stops the voice
  useEffect(() => stopSpeaking, []);
  const voiceOptions = as => ({ engine: getSetting('assistant.voiceEngine'), url: getSetting('assistant.voiceUrl'), model: getSetting('assistant.voiceModel'), voice: getSetting('assistant.voiceName'), kokoroVoice: kokoroVoiceFor(as, getSetting('assistant.voiceKokoro')), persona: as });
  const speakLine = (text, as) => new Promise(resolve => {   // a helper says a line and we wait until it is finished (a short pause with the voice off)
    if (!getSetting('assistant.voice')) { window.setTimeout(resolve, 1500); return; }
    const limit = window.setTimeout(resolve, 9000);
    speak(text, voiceOptions(as), { onStart: () => setMood('talking'), onEnd: () => { window.clearTimeout(limit); resolve(); } }).catch(() => { window.clearTimeout(limit); resolve(); });
  });
  const sayIt = async (result, as = who) => {   // the helper reads the prose of an answer aloud when his voice is on (Settings, or the speaker button)
    if (!getSetting('assistant.voice') || !result) return;
    const text = result.kind === 'answer' ? result.answer : result.kind === 'error' ? `${result.title}. ${result.answer}` : result.title || result.answer;
    try {
      const done = await speak(text, voiceOptions(as),
        { onStart: () => setMood('talking'), onEnd: () => settle(result.mood || 'happy', 'idle', 1200) });
      if (!done.fallback || (voiceOptions(as).engine || 'auto') === 'auto') setVoiceNote('');   // Automatic quietly takes the computer's voice when no better one is set up; only a voice the person chose, and could not get, is explained
      else {   // say why once per reason, not after every answer
        const note = `A better voice is not set up: ${done.fallback} Using this computer's voice.`;
        if (!notedVoice.current.has(note)) { notedVoice.current.add(note); setVoiceNote(note); }
      }
    } catch (failure) { setVoiceNote(`I could not speak: ${failure.message}`); settle('confused'); }
  };
  const toggleVoice = () => {
    const next = !getSetting('assistant.voice');
    updateSetting('assistant.voice', next); setTick(n => n + 1);
    if (next) notedVoice.current.clear();   // turning it on shows the reason again, once
    if (next) sayIt({ kind: 'answer', answer: `Hi, I am ${NAME}. I will read my answers aloud.`, mood: 'happy' }); else { stopSpeaking(); setVoiceNote(''); settle('idle'); }
  };
  const choose = id => {   // another colleague takes the corner; with the voice on, they say hello in their own voice
    setPicking(false);
    if (id === home.id) return;
    window.clearTimeout(guestTimer.current); setGuest('');
    stopSpeaking(); notedVoice.current.clear(); setVoiceNote('');
    updateSetting('assistant.helper', id);
    if (getSetting('assistant.voice')) window.setTimeout(() => sayIt({ kind: 'answer', answer: `Hi, I am ${PERSONAS[id].name}.`, mood: 'happy' }, PERSONAS[id]), 0);
  };
  useEffect(() => { if (!open) { window.clearTimeout(guestTimer.current); setGuest(''); } }, [open]);   // closing the panel sends a guest home
  const handOff = async (entry, first, plan, text) => {   // the helper says they are asking a colleague; the colleague steps in, takes a look (or just presents the answer) and answers
    const guestPersona = PERSONAS[plan.guest], line = handoffLine(home.name, guestPersona.name, plan.why);
    sinceHandoff.current = 0; lastGuest.current = plan.guest;
    setItems(list => list.map(row => row.id === entry.id ? { ...row, handoff: { from: home.id, to: plan.guest, line, stage: 'asking' } } : row));
    setMood('talking');
    await speakLine(line, home);
    setGuest(plan.guest); setMood('thinking');
    setItems(list => list.map(row => row.id === entry.id ? { ...row, handoff: { ...row.handoff, stage: 'looking' } } : row));
    let result = first;
    if (plan.second) {
      try { result = await api('/api/help/answer', { method: 'POST', body: JSON.stringify({ question: first.question || text, error: '', use_model: true, second_opinion: true, first_title: first.title || '', history: recent(), helper_model: getSetting('assistant.helperModel') || '' }) }); }
      catch { result = first; }
    }
    const unsure = plan.second && (result.kind === 'gap' || result.confidence === 'low') && !result.route;   // still no good answer: the feature records get a last look, after this one is on screen
    setItems(list => list.map(row => row.id === entry.id ? { ...row, pending: false, rewording: unsure, checking: unsure, result, by: plan.guest, askedBy: home.id, handoff: { ...row.handoff, stage: 'done' }, shownAt: Date.now() } : row));
    logTurn({ ...entry, result }, 'shown'); lastShown.current = { row: { ...entry, result }, at: Date.now() };
    setMood('talking'); if (!getSetting('assistant.voice')) window.setTimeout(() => settle(result.mood || 'happy'), Math.min(2600, 600 + (result.answer || '').length * 12));
    sayIt(result, guestPersona);
    window.clearTimeout(guestTimer.current); guestTimer.current = window.setTimeout(() => setGuest(''), 12000);
    if (!unsure) return;
    // The records (every button, setting and class) know what no written passage says, but a larger model reads them in 20 to 45 s: the colleague's answer is
    // shown first, and the records' cited answer replaces it only if it is an answer
    api('/api/help/answer', { method: 'POST', body: JSON.stringify({ question: first.question || text, error: '', use_model: true, records: true, helper_model: getSetting('assistant.helperModel') || '' }) })
      .then(better => { if (better.kind === 'answer' && openRef.current && latestAsk.current === entry.id) sayIt(better, guestPersona); return better; })   // the answer on screen is the one read aloud (not for a question since replaced by a newer one)
      .then(better => setItems(list => list.map(row => row.id !== entry.id ? row : { ...row, rewording: false, checking: false, result: better.kind === 'answer' ? better : row.result })))
      .catch(() => setItems(list => list.map(row => row.id === entry.id ? { ...row, rewording: false, checking: false } : row)));
  };
  // The helper's learning log (studio_help_log.py): what happened to each answer, on this computer. The question goes along only with recording on.
  const logTurn = (row, event, result = row?.result) => {
    if (!row || !result) return;
    const sources = (result.sources || []).map(source => source?.ref || '').filter(Boolean).slice(0, 4);
    api('/api/help/outcome', { method: 'POST', body: JSON.stringify({ event, id: String(row.id), kind: result.kind || '', confidence: result.confidence || '', title: result.title || '',
      sources, by_agent: Boolean(result.by_agent), question: getSetting('assistant.recording') ? (row.question || '') : '' }) }).catch(() => {});
  };
  const lastShown = useRef(null);   // {row, at}: a new question within half a minute says the last answer was not it
  // The helper's memory: the last few questions it answered and what about, so a follow-up ("and how do I make it bigger?") means something
  const recent = () => items.filter(row => row.result && row.result.kind === 'answer' && row.question).slice(-3).map(row => ({ question: row.question, title: row.result.title || '', answer: String(row.result.answer || '').slice(0, 1200) }));
  const ask = async ({ text, error }) => {
    if (lastShown.current && text && Date.now() - lastShown.current.at < 30000 && lastShown.current.row.result?.kind === 'answer') logTurn(lastShown.current.row, 'rephrased');
    lastShown.current = null;
    stopSpeaking(); window.clearTimeout(guestTimer.current); setGuest('');
    const entry = { id: Date.now(), question: text || '', error: error || '', pending: true };
    latestAsk.current = entry.id;
    reacting.current = 0; window.clearTimeout(moodTimer.current);   // a new question ends any reaction
    setItems(list => [...list.slice(-19), entry]); setMood('thinking'); setForm(null);
    const mode = getSetting('assistant.helperAnswers') || 'assistant';
    if (mode === 'assistant' && (text || error)) {   // the app's checks, then the model walks the knowledge graph (help_assistant.py): it gets the talk so far and where you are
      try {
        const result = await api('/api/help/answer', { method: 'POST', body: JSON.stringify({ question: text || '', error: error || '', mode, last_error: error ? '' : (lastError() || ''), history: recent(), context: context(), name: NAME, helper_model: getSetting('assistant.compareModel') || '' }) });
        setItems(list => list.map(row => row.id === entry.id ? { ...row, pending: false, result, shownAt: Date.now() } : row));
        logTurn({ ...entry, result }, 'shown'); lastShown.current = { row: { ...entry, result }, at: Date.now() };
        setMood('talking'); if (!getSetting('assistant.voice')) window.setTimeout(() => settle(result.mood || 'happy'), Math.min(2600, 600 + (result.answer || '').length * 12));
        sayIt(result);
      } catch (failure) {
        setItems(list => list.map(row => row.id === entry.id ? { ...row, pending: false, result: { mood: 'confused', kind: 'failed', answer: failure.message } } : row)); settle('confused');
      }
      return;
    }
    if (mode !== 'app' && text && !error) {   // Preferences > Assistant > Helper answers: the model alone or with the whole manual, nothing looked up (for comparing)
      try {
        const result = await api('/api/help/answer', { method: 'POST', body: JSON.stringify({ question: text, mode, history: recent(), helper_model: getSetting('assistant.compareModel') || getSetting('assistant.helperModel') || '' }) });
        setItems(list => list.map(row => row.id === entry.id ? { ...row, pending: false, result, shownAt: Date.now() } : row));
        settle(result.mood || 'happy'); sayIt(result);
      } catch (failure) {
        setItems(list => list.map(row => row.id === entry.id ? { ...row, pending: false, result: { mood: 'confused', kind: 'failed', answer: failure.message } } : row)); settle('confused');
      }
      return;
    }
    try {
      const result = await api('/api/help/answer', { method: 'POST', body: JSON.stringify({ question: text || '', error: error || '', use_model: false, last_error: error ? '' : (lastError() || ''), helper_model: getSetting('assistant.helperModel') || '' }) });   // at once, from the sources
      const plan = planHandoff({ result, enabled: Boolean(getSetting('assistant.helpersAsk')), error: Boolean(error), current: home.id, personas: PERSONA_IDS, sinceLast: sinceHandoff.current, lastGuest: lastGuest.current });
      sinceHandoff.current += 1;
      if (plan.handoff) { await handOff(entry, result, plan, text || ''); return; }
      setItems(list => list.map(row => row.id === entry.id ? { ...row, pending: false, result, rewording: Boolean(result.can_reword), shownAt: Date.now() } : row));
      logTurn({ ...entry, result }, 'shown'); lastShown.current = { row: { ...entry, result }, at: Date.now() };
      setMood('talking'); if (!getSetting('assistant.voice')) window.setTimeout(() => settle(result.mood || 'happy'), Math.min(2600, 600 + (result.answer || '').length * 12));
      sayIt(result);   // with the voice on, he keeps talking until the audio ends
      if (result.can_reword) {   // a chat model is configured: let it put the answer in its own words when it is ready
        api('/api/help/answer', { method: 'POST', body: JSON.stringify({ question: result.question || text || '', error: error || '', use_model: true, history: recent(), helper_model: getSetting('assistant.helperModel') || '' }) })
          .then(better => { if ((better.worded_by_model || better.by_agent) && better.answer && better.answer !== result.answer && openRef.current && latestAsk.current === entry.id) sayIt({ ...result, kind: better.kind || result.kind, title: better.title || result.title, answer: better.answer }); return better; })   // the reworded answer is the one on screen, so it is the one read aloud
          .then(better => setItems(list => list.map(row => row.id === entry.id ? { ...row, rewording: false, result: (better.worded_by_model || better.by_agent) ? { ...result, kind: better.kind || result.kind, title: better.title || result.title, answer: better.answer, read: better.read || result.read, sources: better.sources || result.sources, tutorial: better.tutorial || (better.read ? null : result.tutorial), worded_by_model: true,
            confidence: better.confidence || result.confidence, by_agent: Boolean(better.by_agent), mood: better.mood || result.mood, hedged: Boolean(better.hedged), options: better.options || result.options, spelling: better.spelling || result.spelling } : result } : row)))   // the reworded reply carries its own confidence: the quick one's "not sure" no longer applies
          .catch(() => setItems(list => list.map(row => row.id === entry.id ? { ...row, rewording: false } : row)));
      }
    } catch (failure) {
      setItems(list => list.map(row => row.id === entry.id ? { ...row, pending: false, result: { mood: 'confused', kind: 'failed', answer: failure.message } } : row));
      settle('confused');
    }
  };
  // Light a ribbon button (Ribbon.jsx). With no model open there is no ribbon, so the row says so instead of the button doing nothing.
  const spotlight = (show, row) => {
    if (!document.querySelector('button[data-label]')) { setItems(list => list.map(item => item.id === row.id ? { ...item, noRibbon: true } : item)); return false; }
    window.dispatchEvent(new CustomEvent('mt-spotlight', { detail: show }));
    setItems(list => list.map(item => item.id === row.id && item.noRibbon ? { ...item, noRibbon: false } : item));
    return true;
  };
  const runOption = (option, row) => {   // a button under a reply: send the question to the Chat panel, explain the last error, report, open a tutorial, or ask a clearer question
    if (option.action === 'chat') {   // the Chat panel opens and asks it (it waits until the Chat is ready; a project the assistant is turned off for says so there)
      window.dispatchEvent(new CustomEvent('mt-chat-command', { detail: { mode: 'ask', text: row.question || row.error, at: Date.now() } }));
      setItems(list => list.map(item => item.id === row.id ? { ...item, sentToChat: true } : item)); settle('happy'); return;
    }
    if (option.action === 'show' && option.show) {   // the ribbon goes to the button's tab and lights it (Ribbon.jsx)
      if (spotlight(option.show, row)) { settle('happy'); logTurn(row, 'show'); } return;
    }
    if (option.action === 'guide' && option.guide) {   // "Do it with me": the button's steps as a checklist the page ticks off (guide.js); the button is shown at once
      setItems(list => list.map(item => item.id === row.id ? { ...item, guiding: startGuide(option.guide) } : item));
      const first = option.guide.steps[0];
      if (first?.show) spotlight(first.show, row);
      settle('happy'); return;
    }
    if (option.action === 'explain-error') { const error = lastError(); if (error) ask({ error }); return; }
    if (option.action === 'report') { setForm({ kind: 'bug' }); setMood('reporting'); return; }
    if (option.action === 'tutorial' && option.tutorial) { window.dispatchEvent(new CustomEvent('mt-learn', { detail: { page: option.tutorial.id, step: option.tutorial.step || '' } })); return; }
    if (option.ask) ask({ text: option.ask });
  };
  useEffect(() => {   // a button pressed in the ribbon, or a feature added, ticks off the steps of an open "Do it with me" list
    const on = event => {
      const label = String(event.detail?.label || '').toLowerCase(), now = Date.now();
      const ranNow = item => {   // the person pressed the button the answer named, within two minutes: the best sign it helped
        const named = (item.result?.options || []).find(option => option.action === 'show')?.show?.label;
        return event.type === 'mt-ribbon-run' && named && !item.ran && String(named).toLowerCase() === label && now - (item.shownAt || 0) < 120000;
      };
      for (const item of itemsRef.current) {   // logged here, once, not inside the state update (which React may run twice)
        if (ranNow(item)) logTurn(item, 'ran');
        if (item.guiding && !item.guiding.finished && guideEvent(item.guiding, event.type, event.detail || {}).finished) logTurn(item, 'guide_done');
      }
      setItems(list => list.map(item => {
        let next = ranNow(item) ? { ...item, ran: true } : item;
        if (item.guiding && !item.guiding.finished) next = { ...next, guiding: guideEvent(item.guiding, event.type, event.detail || {}) };
        return next;
      }));
    };
    window.addEventListener('mt-ribbon-run', on); window.addEventListener('mt-feature-added', on);
    return () => { window.removeEventListener('mt-ribbon-run', on); window.removeEventListener('mt-feature-added', on); };
  }, []);
  const offered = useRef(new Set());   // "you seem stuck": once for each kind of trouble in a session
  useEffect(() => onFriction(trouble => {
    if (!getSetting('assistant.stuckHelp') || offered.current.has(trouble.kind)) return;
    offered.current.add(trouble.kind);
    const command = String(trouble.what || '').replace(/^[a-z]+:/, '').replace(/[._-]+/g, ' ').trim();
    const result = trouble.kind === 'error'
      ? { mood: 'alert', kind: 'clarify', title: 'You seem stuck', answer: `The same error came twice: "${String(trouble.error).slice(0, 160)}". Shall I explain it?`, options: [{ label: 'Explain the error', action: 'explain-error' }] }
      : { mood: 'alert', kind: 'clarify', title: 'You seem stuck', answer: `You undid ${command || 'a command'} right after it ran. Want to see how it is used?`, options: command ? [{ label: `How do I use ${command}?`, ask: `how do I use ${command}` }] : [] };
    setItems(list => [...list.slice(-19), { id: Date.now(), question: '', error: '', pending: false, result, offer: true }]);
    settle('alert', 'idle', 6000);
  }), []);
  const saveGap = async row => {
    if (row.result?.kind === 'answer') logTurn(row, 'didnt_help');
    try {   // what was shown goes with the question, so whoever improves the helper sees what went wrong, not only what was asked
      const shown = row.result && row.result.kind !== 'gap' ? `${row.result.title ? `${row.result.title}: ` : ''}${row.result.answer || ''}`.slice(0, 1500) : '';
      const about = row.result ? [row.result.read && `Source: ${row.result.read}`, row.result.confidence && `Confidence: ${row.result.confidence}`, row.by && `Answered by ${PERSONAS[row.by]?.name || row.by}`, row.result.worded_by_model && 'Worded by the helper model'].filter(Boolean).join('. ') : '';
      const report = await api('/api/feedback/create', { method: 'POST', body: JSON.stringify({ kind: 'gap', title: row.question || row.error, question: row.question || row.error, actual: shown, description: [row.question || row.error, about].filter(Boolean).join('\n\n'), errors: row.error ? [row.error] : [], context: context() }) });
      setItems(list => list.map(item => item.id === row.id ? { ...item, saved: report.id } : item)); settle('reporting', 'happy', 1600);
      window.dispatchEvent(new CustomEvent('mt-feedback-changed'));
    } catch (failure) { setItems(list => list.map(item => item.id === row.id ? { ...item, saveProblem: failure.message } : item)); }
  };
  const recording = Boolean(getSetting('assistant.recording')), voiceOn = Boolean(getSetting('assistant.voice'));
  const error = lastError();
  return <>
    {open && <section className="hb-panel" role="dialog" data-space={space} style={panelStyle} aria-label={`${NAME}, quick help`}>
      <header className="hb-head"><b className="hb-name" role="button" tabIndex={0} title={`Say hi to ${NAME}`} onClick={() => react('greet', 1800)} onKeyDown={event => { if (event.key === 'Enter') react('greet', 1800); }}>{NAME}</b><small>{MOOD_TEXT[mood]}</small>
        <button type="button" className={`hb-voice hb-change ${picking ? 'on' : ''}`} aria-pressed={picking} aria-label="Change who helps" title="Change who helps: Oscar, Aref, Mehdi or Hamideh" onClick={() => setPicking(value => !value)}><Users size={14} /></button>
        <button type="button" className={`hb-voice ${voiceOn ? 'on' : ''}`} aria-pressed={voiceOn} aria-label={voiceOn ? `Turn off ${NAME}'s voice` : `Let ${NAME} read the answers aloud`}
          title={voiceOn ? `${NAME} reads the answers aloud. Click to turn the voice off (choose the voice in Settings).` : `Let ${NAME} read the answers aloud`} onClick={toggleVoice}>{voiceOn ? <Volume2 size={14} /> : <VolumeX size={14} />}</button>
        <button type="button" className={`hb-voice ${tall ? 'on' : ''}`} aria-pressed={tall} aria-label={tall ? 'Make the panel shorter' : 'Make the panel taller'} title={tall ? 'Shorter' : 'Taller: more of a long answer at once'} onClick={() => setTall(value => !value)}>{tall ? <ChevronsDown size={14} /> : <ChevronsUp size={14} />}</button>
        <button type="button" className="hb-close" aria-label="Close help" onClick={() => setOpen(false)}><X size={14} /></button></header>
      <div className="hb-sub"><RunsOn open={quick} onToggle={() => setQuick(value => !value)} /></div>
      {quick && <AnswerModes />}
      {picking && <div className="hb-people" role="radiogroup" aria-label="Who helps">
        {PERSONA_IDS.map(id => <button key={id} type="button" role="radio" aria-checked={id === who.id} className={id === who.id ? 'on' : ''} title={PERSONAS[id].blurb} onClick={() => choose(id)}>
          <Mascot persona={id} mood="idle" size={38} follow={false} animate={false} /><span>{PERSONAS[id].name}</span></button>)}
      </div>}
      <div className="hb-list" ref={listRef}>
        {!items.length && !form && <p className="hb-hello">Ask me about MT Studio or .mt. For your model, use the Chat panel.</p>}
        {items.map(row => <article key={row.id} className="hb-item">
          {(row.question || row.error) && <p className="hb-q">{row.error && !row.question ? <><span className="hb-tag">Error</span>{row.error.split('\n')[0]}</> : row.question}</p>}
          {row.result?.spelling && <p className="hb-fine hb-spelling">Read {Object.entries(row.result.spelling).map(([typed, read]) => `“${typed}” as “${read}”`).join(', ')}</p>}
          {row.handoff && <p className="hb-handoff"><b>{PERSONAS[row.handoff.from].name}</b> {row.handoff.line}</p>}
          {row.pending ? <p className="hb-a hb-wait">{row.handoff?.stage === 'looking' ? `${PERSONAS[row.handoff.to].name} is looking…` : row.handoff ? '…' : 'Looking it up…'}</p> : <div className={`hb-a ${row.result.kind}`}>
            {row.by && <small className="hb-by">{byline(PERSONAS[row.by].name, PERSONAS[row.askedBy].name)}</small>}
            {row.result.title && <b>{row.result.title}</b>}<ChatMarkdown text={row.result.answer} />
            {row.result.read && <small><BookOpen size={11} /> {row.result.read}{row.result.worded_by_model ? ' · AI-worded' : ''}{row.rewording ? (row.checking ? ' · checking the feature records…' : row.result.kind === 'gap' ? ' · asking the assistant…' : ' · polishing…') : ''}</small>}
            {!row.result.read && row.rewording && row.result.kind === 'gap' && <small>{row.checking ? 'Checking the feature records…' : 'Asking the assistant…'}</small>}
            <div className="hb-actions">
              {row.result.tutorial && <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-learn', { detail: { page: row.result.tutorial.id, step: row.result.tutorial.step || '' } }))} title={`Open tutorial ${row.result.tutorial.number}${row.result.tutorial.step ? ' at the step' : ''} in the Learn panel`}><BookOpen size={13} /> Open tutorial {row.result.tutorial.number}{row.result.tutorial.title ? `: ${row.result.tutorial.title}` : ''}</button>}
              {(row.result.options || []).map((option, index) => <button key={`${index}:${option.label}`} type="button" className="hb-option" disabled={option.action === 'explain-error' && !lastError()}
                title={option.action === 'explain-error' && !lastError() ? 'There is no error to explain' : undefined} onClick={() => runOption(option, row)}>{option.action === 'chat' && <MessageSquarePlus size={13} />} {option.label}</button>)}
              {row.result.kind === 'clarify' || row.result.kind === 'route' ? null : row.result.kind === 'gap' || row.result.kind === 'failed'
                ? (row.saved ? <span className="hb-ok">Saved as a question for the developers</span> : <button type="button" onClick={() => saveGap(row)}><MessageSquarePlus size={13} /> Save as a question</button>)
                : <><button type="button" className={row.verdict === 'helped' ? 'on' : ''} aria-pressed={row.verdict === 'helped'} onClick={() => { if (row.verdict === 'helped') return; setItems(list => list.map(item => item.id === row.id ? { ...item, verdict: 'helped' } : item)); react('nodding', 2600); logTurn(row, 'helped'); }}><ThumbsUp size={13} /> Helped</button><button type="button" className={row.verdict === 'missed' ? 'on miss' : ''} aria-pressed={row.verdict === 'missed'} onClick={() => { if (row.verdict === 'missed') return; setItems(list => list.map(item => item.id === row.id ? { ...item, verdict: 'missed' } : item)); react('annoyed', 2400); saveGap(row); }}><ThumbsDown size={13} /> {row.saved ? 'Saved' : 'Didn\'t help'}</button></>}
              {row.error && <button type="button" onClick={() => setForm({ kind: 'bug', error: row.error })}><Bug size={13} /> Report it</button>}
            </div>
            {row.sentToChat && <p className="hb-fine">Sent to the Chat panel.</p>}
            {row.noRibbon && <p className="hb-fine">Open a model first (or press New MT file): its ribbon has the button. Then press Show me again.</p>}
            {row.guiding && <div className="hb-guide" role="group" aria-label={row.guiding.title}>
              <b>{row.guiding.finished ? 'Done. ' : ''}{row.guiding.title}</b>
              <ol>{row.guiding.steps.map((step, index) => <li key={index} className={row.guiding.done[index] ? 'done' : index === guideStep(row.guiding) ? 'now' : ''}>
                <label><input type="checkbox" checked={row.guiding.done[index]} onChange={() => setItems(list => list.map(item => item.id === row.id ? { ...item, guiding: guideToggle(item.guiding, index) } : item))} />
                  <span>{step.text}</span></label>
                {step.show && !row.guiding.done[index] && <button type="button" className="hb-link" onClick={() => spotlight(step.show, row)}>show</button>}</li>)}</ol>
            </div>}
            {row.saveProblem && <p className="hb-problem">{row.saveProblem}</p>}
          </div>}
        </article>)}
        {voiceNote && <p className="hb-fine hb-voice-note" role="status">{voiceNote} <button type="button" className="hb-link" onClick={() => setVoiceNote('')}>Dismiss</button></p>}
        {form && (form.done ? <div className="hb-item hb-done"><p><b>Saved.</b> {form.done.share_problem ? `Not shared: ${form.done.share_problem}` : form.done.shared?.length ? 'And shared to the destination set up in Agentic, Feedback.' : 'It is on this computer. Share it from Agentic, Feedback, or download it.'}</p>
          <div className="hb-row"><button type="button" className="button" onClick={async () => downloadJson(`mt-feedback-${form.done.id}.json`, await api(`/api/feedback/bundle?ids=${form.done.id}`))}><Download size={14} /> Download</button>
            <button type="button" className="button" onClick={() => { setOpen(false); setForm(null); runAction('feedback'); }}><Share2 size={14} /> Open Feedback</button>
            <button type="button" className="button" onClick={() => { setForm(null); setMood('idle'); }}>Ask something else</button></div></div>
          : <ReportForm kind={form.kind} error={form.error} getSource={getSource} onCancel={() => { setForm(null); setMood('idle'); }} onDone={report => { setForm({ done: report }); settle('happy'); }} />)}
      </div>
      {!form && <div className="hb-dock">
        <form className="hb-ask" onSubmit={event => { event.preventDefault(); if (question.trim()) { ask({ text: question.trim() }); setQuestion(''); } }}>
          <input value={question} onChange={event => setQuestion(event.target.value)} placeholder="Ask about MT Studio…" aria-label={`Ask ${NAME}`} />
          <button type="submit" className="hb-send" aria-label="Ask" title="Ask (Enter)" disabled={!question.trim()}><Send size={12} /></button></form>
        <div className="hb-chips">
          {error && <button type="button" onClick={() => ask({ error })}>Explain error</button>}
          <button type="button" title="Report a problem" onClick={() => { setForm({ kind: 'bug' }); setMood('reporting'); }}><Bug size={12} /> Report</button>
          <button type="button" title="Suggest an idea" onClick={() => { setForm({ kind: 'idea' }); setMood('reporting'); }}><Lightbulb size={12} /> Idea</button>
          <label className="hb-rec" title="Record errors to improve MT Studio (counts only, never what you type)"><input type="checkbox" checked={recording} onChange={event => { updateSetting('assistant.recording', event.target.checked); setTick(n => n + 1); }} /> Record errors</label>
        </div>
      </div>}
    </section>}
    <div className={`hb ${open ? 'hb-open' : ''}`} data-space={space} style={{ right: pos.right, bottom: pos.bottom, ...launcherStyle({ tucked, inert, open }) }} aria-hidden={tucked && !open ? true : undefined}>      {/* while a face or point is being picked in the 3D view, or a sketch is open, he does not take the clicks that land on him */}
    <button ref={launcherRef} type="button" className="hb-launcher" aria-expanded={open} aria-label={open ? `Hide ${NAME}` : `Ask ${NAME} for help`} title={`${NAME}: quick help and bug reports. Drag to move; double-click to put back.`}
      onPointerDown={dragStart} onPointerMove={dragMove} onPointerUp={dragEnd} onPointerCancel={dragEnd} onDoubleClick={resetPos}
      onClick={() => { if (suppressClick.current) return; setOpen(value => !value); if (!open && mood === 'alert') setMood('idle'); if (!open) sayIt({ kind: 'answer', answer: greeting(getSetting('assistant.voiceGreeting'), who.greeting), mood: 'happy' }); }}>
      <Mascot persona={who.id} mood={open ? (mood === 'idle' ? 'happy' : mood) : mood} size={54} />
    </button>
    </div>
  </>;
}
