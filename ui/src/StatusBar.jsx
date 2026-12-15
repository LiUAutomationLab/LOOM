import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { describeFreshness, loadedBundle, runUpdate, useFreshness } from './freshness.js';
import { formatSize, formatVolume } from './format.js';
import { useSettings } from './useSettings.js';
import { useDisplayUnits } from './documentSettings.js';
import { Bell, CircleX, TriangleAlert } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import BuildTimes from './BuildTimes.jsx';
import './ideas.css';

// A quiet chip when the server's code, or the interface build, is newer than what this window runs; a click says which files and how to update.
// It never restarts anything: a restart loads whatever is on disk, other people's unfinished edits included, so that stays a choice.
function FreshnessChip() {
  const reply = useFreshness(), loaded = useMemo(() => loadedBundle(), []);
  const note = describeFreshness(reply, loaded);
  const [open, setOpen] = useState(false), [dismissed, setDismissed] = useState(''), [copied, setCopied] = useState(''), [updating, setUpdating] = useState(''), [busy, setBusy] = useState(false), [report, setReport] = useState(''), [place, setPlace] = useState({ right: 14, bottom: 30 });
  const root = useRef(null), chip = useRef(null), pop = useRef(null), command = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const away = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !root.current?.contains(event.target) && !pop.current?.contains(event.target)) setOpen(false); };
    window.addEventListener('keydown', away); window.addEventListener('pointerdown', away);
    return () => { window.removeEventListener('keydown', away); window.removeEventListener('pointerdown', away); };
  }, [open]);
  if (!note || dismissed === note.signature) return null;   // (every hook is above this line: a hook below it makes React count a different number of hooks when the chip appears, and the whole page goes blank)
  const update = async (force = false) => {
    setReport(''); setBusy(false);
    setUpdating('Updating: pulling, rebuilding and restarting. This page reloads when the Studio is back.');
    const result = await runUpdate({ force });
    if (result.status === 'restarted') { window.location.reload(); return; }
    if (result.log) setReport(result.log);
    if (result.status === 'working') { setBusy(true); setUpdating(`${result.message} It would stop with the Studio, so nothing was updated.`); return; }
    setUpdating(result.status === 'refused' ? result.message
      : result.status === 'unchanged' ? 'The Studio did not restart: the update stopped before that. What it said is below (the whole report is output/update-studio.log).'
      : 'The Studio went down and has not come back yet. Check output/update-studio.log, or start it again by hand.');
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(note.command); setCopied('Copied. Paste it into a terminal.'); }
    catch { const range = document.createRange(); range.selectNodeContents(command.current); const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range); setCopied('Could not copy: the command is selected, press Ctrl+C.'); }
  };
  return <span className="status-fresh" ref={root}>
    <button type="button" className="status-fresh-chip" ref={chip} aria-haspopup="dialog" aria-expanded={open} title={note.server ? 'The server is behind the code on disk: click to update and restart it' : 'The interface was rebuilt: click to reload this page'}
      onClick={() => { if (!note.server) { window.location.reload(); return; }   // only the interface changed: the click is the reload
        const box = chip.current?.getBoundingClientRect(); if (box) setPlace({ right: Math.max(8, Math.round(window.innerWidth - box.right)), bottom: Math.round(window.innerHeight - box.top + 8) }); setOpen(value => !value); setCopied(''); }}>
      <i aria-hidden="true" />{note.label}</button>
    {open && createPortal(<div className="status-fresh-pop" role="dialog" aria-label={note.label} ref={pop} style={place}>
      <p>{note.detail}</p>
      {note.server && note.command && <div className="status-fresh-actions"><button type="button" className="primary" disabled={updating.startsWith('Updating')} onClick={() => update()}>Update and restart</button>{busy && <button type="button" onClick={() => update(true)}>Update anyway</button>}</div>}
      {updating && <p className="status-fresh-copied" role="status">{updating}</p>}
      {report && <pre className="status-fresh-report" aria-label="What the update said">{report}</pre>}
      {note.command && <><p className="status-fresh-how">Or run this in a terminal: <InfoTip about="the command">It does the pull, the rebuild and the restart. Add <b>-Check</b> to only see what is out of date.</InfoTip></p><code ref={command}>{note.command}</code>
        <div className="status-fresh-actions"><button type="button" onClick={copy}>Copy update command</button></div></>}
      {note.server && !note.command && <p className="status-fresh-how">Stop the Studio and start it again to load the new code.</p>}
      {note.ui && <div className="status-fresh-actions"><button type="button" onClick={() => window.location.reload()}>Reload this page</button></div>}
      {copied && <p className="status-fresh-copied" role="status">{copied}</p>}
      <div className="status-fresh-actions"><button type="button" className="quiet" onClick={() => { setDismissed(note.signature); setOpen(false); }}>Hide until it changes</button></div></div>, document.body)}
  </span>;
}

// The line under the window: what the 3D view is showing (bodies, volume, size in your display units), the
// renderer, and the frame rate when it is switched on. Fed by the 3D view's `mt-scene-stats` events.
export default function StatusBar({ name = '', path = '', dirty = false, onCopyPath, statusRef, noticesUnread = 0, noticesTotal = 0 }) {
  const settings = useSettings(), { units, decimals } = useDisplayUnits();
  const [stats, setStats] = useState(null), [fps, setFps] = useState(null), [prompt, setPrompt] = useState(''), [problems, setProblems] = useState({ errors: 0, warnings: 0 });
  useEffect(() => {   // the open model's error and warning count (LibraryWorkspace, from mtProblems.js)
    const on = event => setProblems({ errors: event.detail?.errors || 0, warnings: event.detail?.warnings || 0 });
    window.addEventListener('mt-problems-count', on);
    return () => window.removeEventListener('mt-problems-count', on);
  }, []);
  useEffect(() => {   // what the open 3D command wants next ("Extrude: Select a face or a plane"), sent by the feature panel
    const onPrompt = event => setPrompt(event.detail?.text || '');
    window.addEventListener('mt-status-prompt', onPrompt);
    return () => window.removeEventListener('mt-status-prompt', onPrompt);
  }, []);
  useEffect(() => {
    const onStats = event => setStats(event.detail);
    const onFps = event => setFps(event.detail.fps);
    window.addEventListener('mt-scene-stats', onStats);
    window.addEventListener('mt-scene-fps', onFps);
    return () => { window.removeEventListener('mt-scene-stats', onStats); window.removeEventListener('mt-scene-fps', onFps); };
  }, []);
  useEffect(() => { if (!settings['graphics.fps']) setFps(null); }, [settings]);
  // Audit SK-079 (2026-12-08): while a sketch is open the bar counts the sketch (shapes, points, dimensions, what is free), not the 3D view's bodies
  const [sketchStats, setSketchStats] = useState(null);
  useEffect(() => {
    const on = event => setSketchStats(event.detail || null);
    window.addEventListener('mt-sketch-stats', on);
    return () => window.removeEventListener('mt-sketch-stats', on);
  }, []);
  return <footer className="status-bar" role="status" aria-label="Status">
    <span className="status-name">{name || 'No model open'}</span>
    {path && <button type="button" className="status-path" title="Copy the file path" onClick={onCopyPath}>{path}</button>}
    {path && <span className={`status-state ${dirty ? 'modified' : ''}`}>{dirty ? 'Modified' : 'Saved'}</span>}
    {path && <button type="button" className="status-problems" title="Problems (Ctrl+Shift+M): open the list" aria-label={`${problems.errors + problems.warnings} problems: ${problems.errors} to fix, ${problems.warnings} to check. Open the Problems list`} onClick={() => window.dispatchEvent(new Event('mt-open-problems'))}><CircleX size={12} /><span className="errs">{problems.errors}</span><TriangleAlert size={12} /><span className="warns">{problems.warnings}</span></button>}
    <span className="status-extra" ref={statusRef} />
    {prompt && <span className="status-prompt" role="status" aria-label="Next step" title="What the open command wants next">{prompt}</span>}
    {sketchStats && <span className="status-sketch" title="The open sketch">Sketch: {sketchStats.text}</span>}
    {stats && name && !sketchStats && <>
      <span title="Solids in the preview">{stats.bodies} {stats.bodies === 1 ? 'body' : 'bodies'}</span>
      {stats.volume > 0 && <span title="Total volume of the solids">{formatVolume(stats.volume, units, decimals)}</span>}
      {stats.size && <span title="Overall size, x × y × z">{formatSize(stats.size, units, decimals)}</span>}</>}
    {path && <BuildTimes />}
    <span className="status-spacer" />
    <FreshnessChip />
    <button type="button" className={`status-notices${noticesUnread ? ' has-unread' : ''}`} key={noticesUnread ? `u${noticesUnread}` : 'none'}
      title={noticesUnread ? `${noticesUnread} problem${noticesUnread === 1 ? '' : 's'} you have not looked at: open the notice list` : noticesTotal ? 'Notices from this session' : 'Notices: nothing yet'}
      aria-label={noticesUnread ? `Notices, ${noticesUnread} unread problems` : 'Notices'} onClick={() => window.dispatchEvent(new Event('mt-notices-toggle'))}>
      <Bell size={12} />{noticesUnread > 0 && <span className="status-notices-count">{noticesUnread}</span>}</button>
    {fps !== null && <span>{fps} fps</span>}
    {stats?.renderer && <span className="status-renderer" title="Graphics processor in use">{stats.renderer.replace(/^ANGLE \((.*)\)$/, '$1')}</span>}
  </footer>;
}
