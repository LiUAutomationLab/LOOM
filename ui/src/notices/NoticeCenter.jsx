import React, { useEffect, useRef, useState } from 'react';
import { CircleCheck, CircleX, Copy, Info, TriangleAlert, X } from 'lucide-react';
import { KIND_LABELS } from './describeProblem.js';
import { isRoutine } from './noticeStore.js';
import './notices.css';

const ICONS = { success: CircleCheck, info: Info, warning: TriangleAlert, error: CircleX };
const FOLD_ANIMATION_MS = 260;
const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
const clock = time => new Date(time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

/** Runs `done` after `ms`, held while `paused`; restarts when `stamp` changes (a repeat of the same notice). */
function useTimer(ms, paused, stamp, done) {
  const latest = useRef(done); latest.current = done;
  useEffect(() => {
    if (!ms || paused) return undefined;
    const timer = window.setTimeout(() => latest.current(), ms);
    return () => window.clearTimeout(timer);
  }, [ms, paused, stamp]);
}

function Details({ notice }) {
  const [copied, setCopied] = useState(false);
  if (!notice.detail) return null;
  const copy = async () => {
    try { await navigator.clipboard.writeText([notice.title, notice.message, notice.detail].filter(Boolean).join('\n')); setCopied(true); window.setTimeout(() => setCopied(false), 1500); } catch { /* clipboard blocked: nothing to do */ }
  };
  return <details><summary>Details</summary><pre>{notice.detail}</pre>
    <button type="button" className="notice-link" onClick={copy}><Copy size={12} /> {copied ? 'Copied' : 'Copy details'}</button></details>;
}

// Routine news: one line at the bottom of the 3D view. Pointing at it holds it; it goes into the notice list when it fades.
function NoticePill({ notice, onFold, onDismiss }) {
  const [paused, setPaused] = useState(false);
  const Icon = ICONS[notice.kind];
  useTimer(notice.autoMs, paused, notice.stamp, () => onFold(notice.id));
  return <div className={`notice-pill notice-${notice.kind}`} role="status"
    onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
    <span className="notice-icon" aria-hidden="true"><Icon size={14} /></span>
    <span className="notice-pill-text" title={notice.message}>{notice.title ? <strong>{notice.title}: </strong> : null}{notice.message}</span>
    {notice.count > 1 && <em className="notice-count" title={`This happened ${notice.count} times`}>×{notice.count}</em>}
    <button type="button" className="notice-close" aria-label="Dismiss" onClick={() => onDismiss(notice.id)}><X size={13} /></button>
  </div>;
}

// A problem, a warning or a notice with buttons: a card at the bottom right of the 3D view that folds into the status bar's bell
// after a few seconds. Pointing at it or tabbing into it holds it; closing it marks it read.
function NoticeCard({ notice, onDismiss, onFold, onAction }) {
  const [paused, setPaused] = useState(false), [folding, setFolding] = useState(false);
  const Icon = ICONS[notice.kind];
  const fold = () => { if (reducedMotion()) { onFold(notice.id); return; } setFolding(true); window.setTimeout(() => onFold(notice.id), FOLD_ANIMATION_MS); };
  useTimer(notice.autoMs, paused, notice.stamp, fold);
  const heading = notice.title || KIND_LABELS[notice.kind];
  return <li className={`notice notice-${notice.kind}${folding ? ' is-folding' : ''}`} role={notice.kind === 'error' || notice.kind === 'warning' ? 'alert' : 'status'}
    onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)} onFocus={() => setPaused(true)} onBlur={() => setPaused(false)}
    onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); onDismiss(notice.id); } }}>
    <header className="notice-head">
      <span className="notice-icon" aria-hidden="true"><Icon size={15} /></span>
      <strong>{heading}</strong>
      {notice.count > 1 && <em className="notice-count" title={`This happened ${notice.count} times`}>×{notice.count}</em>}
      <button type="button" className="notice-close" aria-label={`Dismiss: ${heading}`} onClick={() => onDismiss(notice.id)}><X size={14} /></button>
    </header>
    <div className="notice-body">
      <p>{notice.message}</p>
      <Details notice={notice} />
      {notice.actions.length > 0 && <div className="notice-actions">{notice.actions.map(action =>
        <button key={action.id} type="button" className="notice-action" onClick={() => { onAction?.(action.id, notice); onDismiss(notice.id); }}>{action.label}</button>)}</div>}
    </div>
    {notice.autoMs > 0 && <i className="notice-timer" key={notice.stamp} style={{ animationDuration: `${notice.autoMs}ms`, animationPlayState: paused ? 'paused' : 'running' }} aria-hidden="true" />}
  </li>;
}

/** The session's notice list, opened from the bell in the status bar (or the palette's "Show notices"). */
function NoticeList({ log, fresh, onClose, onAction, onForget }) {
  const panel = useRef(null);
  useEffect(() => {
    const outside = event => { if (panel.current && !panel.current.contains(event.target) && !event.target.closest?.('.status-notices')) onClose(); };
    const key = event => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('pointerdown', outside, true); window.addEventListener('keydown', key);
    panel.current?.focus();
    return () => { window.removeEventListener('pointerdown', outside, true); window.removeEventListener('keydown', key); };
  }, [onClose]);
  return <section className="notice-list" role="dialog" aria-label="Notices" tabIndex={-1} ref={panel}>
    <header className="notice-list-head">
      <strong>Notices</strong><span className="notice-list-sub">this session</span>
      {log.length > 0 && <button type="button" className="notice-link" onClick={() => onForget()}>Clear</button>}
      <button type="button" className="notice-close" aria-label="Close the notice list" onClick={onClose}><X size={14} /></button>
    </header>
    {log.length === 0 ? <p className="notice-list-empty">Nothing yet. Messages from this session are kept here, newest first.</p>
      : <ul>{log.map(item => {
        const Icon = ICONS[item.kind];
        return <li key={item.id} className={`notice-row notice-${item.kind}${fresh.has(item.id) ? ' is-fresh' : ''}`}>
          <span className="notice-icon" aria-hidden="true"><Icon size={14} /></span>
          <div className="notice-row-body">
            <p>{item.title && <strong>{item.title}. </strong>}{item.message}{item.count > 1 && <em className="notice-count"> ×{item.count}</em>}</p>
            <Details notice={item} />
            {item.actions.length > 0 && <div className="notice-actions">{item.actions.map(action =>
              <button key={action.id} type="button" className="notice-action" onClick={() => onAction?.(action.id, item)}>{action.label}</button>)}</div>}
          </div>
          <time className="notice-time" dateTime={new Date(item.time).toISOString()}>{clock(item.time)}</time>
        </li>;
      })}</ul>}
  </section>;
}

let lastRibbonEdge = 120;   // the ribbon's lower edge when last seen (px from the top); 120 until one has been measured

// Where "in the 3D view" is today: the visible viewport's box, and the line above whatever sits along its bottom (the view
// toolbar, the history strip, the helper) so the pill and cards never cover them. No 3D view (Start page, Code tab): the window.
function placeInView(root) {
  const views = [...window.document.querySelectorAll('.three-viewport')].map(node => node.getBoundingClientRect()).filter(box => box.width > 200 && box.height > 160);
  const view = views.sort((a, b) => b.width * b.height - a.width * a.height)[0];
  if (!view) { for (const name of ['--nv-bottom', '--nv-centre', '--nv-right', '--nv-width', '--nv-cards-lift', '--nv-pill-max']) root.style.removeProperty(name); return; }
  const blockers = [...window.document.querySelectorAll('.three-bottom-toolbar, .history-strip, .hb')].map(node => node.getBoundingClientRect())
    .filter(box => box.height > 0 && box.top < view.bottom && box.bottom > view.bottom - 180 && box.right > view.left && box.left < view.right);
  const line = Math.min(view.bottom, ...blockers.map(box => box.top));
  root.style.setProperty('--nv-bottom', `${Math.round(window.innerHeight - line + 10)}px`);
  root.style.setProperty('--nv-centre', `${Math.round((view.left + view.right) / 2)}px`);
  root.style.setProperty('--nv-right', `${Math.round(window.innerWidth - view.right + 14)}px`);
  root.style.setProperty('--nv-width', `${Math.round(view.width)}px`);
  // the centred line and a card side by side when the view is wide (the line stops short of the cards); in a narrower view
  // the line may use the width and the cards sit one line higher, above it
  const wide = view.width >= 1200;
  root.style.setProperty('--nv-cards-lift', wide ? '0px' : '42px');
  root.style.setProperty('--nv-pill-max', `${Math.round(wide ? Math.min(620, view.width - 2 * 384) : view.width - 40)}px`);
}

/** Notices on screen (one routine line and up to two cards) and the notice list. */
export default function NoticeCenter({ notices, log = [], onDismiss, onFold, onAction, onSeen, onForget }) {
  const [listOpen, setListOpen] = useState(false), [fresh, setFresh] = useState(new Set());
  const logRef = useRef(log); logRef.current = log;
  const openRef = useRef(false); openRef.current = listOpen;
  useEffect(() => {   // the bell (StatusBar) and the palette open and close the list; opening it reads the unread ones
    const toggle = event => {
      const next = event.detail?.open ?? !openRef.current;
      if (next && !openRef.current) { setFresh(new Set(logRef.current.filter(item => !item.seen).map(item => item.id))); onSeen?.(); }
      openRef.current = next; setListOpen(next);
    };
    window.addEventListener('mt-notices-toggle', toggle);
    return () => window.removeEventListener('mt-notices-toggle', toggle);
  }, [onSeen]);
  useEffect(() => {   // learn where the ribbon ends while the app is idle, so the first notice after opening a model is placed right at once
    const learn = () => { const box = [...window.document.querySelectorAll('.ribbon')].map(ribbon => ribbon.getBoundingClientRect()).find(b => b.height > 0); if (box) lastRibbonEdge = Math.round(box.bottom); };
    learn();
    const every = window.setInterval(learn, 2000);
    return () => window.clearInterval(every);
  }, []);
  useEffect(() => {   // follow the layout while notices show: a new model's workspace can take seconds to mount its ribbon and 3D view
    if (!notices.length) return undefined;
    const root = window.document.documentElement;
    const place = () => {
      const bottoms = [...window.document.querySelectorAll('.ribbon')].map(ribbon => ribbon.getBoundingClientRect()).filter(box => box.height > 0).map(box => box.bottom);
      if (bottoms.length) lastRibbonEdge = Math.round(Math.max(...bottoms));
      root.style.setProperty('--notice-top', `${lastRibbonEdge}px`);
      placeInView(root);
    };
    place();
    const every = window.setInterval(place, 250);
    window.addEventListener('resize', place);
    return () => { window.clearInterval(every); window.removeEventListener('resize', place); };
  }, [notices.length]);
  const pill = notices.filter(isRoutine).at(-1), cards = notices.filter(item => !isRoutine(item));
  const close = React.useCallback(() => setListOpen(false), []);
  return <>
    {notices.length > 0 && <section className="notice-stack" aria-label="Notifications">
      {cards.length > 0 && <ul className="notice-cards">{cards.map(notice => <NoticeCard key={notice.id} notice={notice} onDismiss={onDismiss} onFold={onFold} onAction={onAction} />)}</ul>}
      {pill && <div className="notice-pill-holder"><NoticePill key={pill.id} notice={pill} onFold={onFold} onDismiss={onDismiss} /></div>}
    </section>}
    {listOpen && <NoticeList log={log} fresh={fresh} onClose={close} onAction={onAction} onForget={onForget} />}
  </>;
}
