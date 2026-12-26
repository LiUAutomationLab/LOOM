import React, { useEffect, useRef, useState } from 'react';
import { ArrowDown, BookOpen, Brain, CornerDownRight, Eye, Hammer, ListTodo, Loader2, MessageCircleQuestion, ShieldCheck, X } from 'lucide-react';
import ChatMarkdown from './ChatMarkdown.jsx';
import { staysAtEnd } from './buildTimeline.js';
import { scrollBehavior } from './welcome.js';
import { t } from '../i18n/index.js';

/* A working agent's own words, thinking and tool calls in order, on the live build card (LiveBuildCard.jsx). Each sort of call has its own sign
   and colour: reading, looking, building, checking, asking, planning. The list keeps to the newest row until the person scrolls up in it; then
   a Latest button brings them back, and says how many rows came meanwhile. LATEST: the Chat's own jump button asks for the same. */
export const LATEST = 'mt-chat-latest';
export const SIGN = { read: BookOpen, look: Eye, build: Hammer, check: ShieldCheck, ask: MessageCircleQuestion, plan: ListTodo };

function Thought({ text }) {
  const [open, setOpen] = useState(false);
  return <li className="mtc-tl-think"><Brain size={13} aria-hidden="true" />
    <button type="button" className={`mtc-tl-thought ${open ? 'is-open' : ''}`} aria-expanded={open} title={open ? t('Show less') : t('Show the whole thought')} onClick={() => setOpen(value => !value)}><span className="mtc-sr">{t('Thinking:')} </span>{text}</button></li>;
}

function Call({ row }) {
  const Sign = SIGN[row.look] || BookOpen, failed = row.state === 'failed', steered = row.state === 'steered';   // steered: the harness sent the agent another way, nothing went wrong
  return <li className={`mtc-tl-call is-${row.look || 'read'}`} data-state={row.state} title={`${String(row.tool || '').replace('.', '_')}${row.result ? `: ${row.result}` : ''}`}>
    {row.state === 'running' ? <Loader2 size={13} className="mtc-spin" aria-hidden="true" /> : failed ? <X size={13} aria-hidden="true" /> : steered ? <CornerDownRight size={13} aria-hidden="true" /> : <Sign size={13} aria-hidden="true" />}
    <span><b>{row.label}</b>{(row.did || row.target) && <span className="mtc-tl-target"> {row.did || row.target}</span>}{row.count > 1 && <small> × {row.count}</small>}
      {row.seconds >= 2 && <small> · {Math.round(row.seconds)} s</small>}{(failed || steered) && <small className="mtc-tl-why"> {row.result}</small>}</span></li>;
}

/* scroll: a small list that scrolls in itself and follows its newest row (an agent that draws a part beside the lead, PartAgents). Without it,
   the build card's own list: rows only ever come at its end and it grows in the Chat's one scroll, which follows while the reader is at the bottom,
   as OpenCode and the Claude app do. It scrolled in itself before, sized to fill the Chat, and the two scrolls and the sizing made the card jump
   (the user, 2026-12-22). latest: only the newest rows, one line each, so the card keeps its height while they change (chatCards.css). */
export default function BuildTimeline({ rows, scroll = false, latest: brief = false }) {
  const list = useRef(null), atEnd = useRef(true), top = useRef(0);
  const [left, setLeft] = useState(null);   // how many rows there were when the person scrolled up; null while it follows
  const latest = () => { atEnd.current = true; setLeft(null); list.current?.scrollTo({ top: list.current.scrollHeight, behavior: scrollBehavior() }); };
  useEffect(() => { if (!scroll) return undefined; window.addEventListener(LATEST, latest); return () => window.removeEventListener(LATEST, latest); }, [scroll]);
  const toEnd = () => { if (scroll && atEnd.current) list.current?.scrollTo({ top: list.current.scrollHeight, behavior: document.hidden ? 'auto' : scrollBehavior() }); };
  useEffect(toEnd, [rows]);      // and again when a new row has slid open: it was still closed when the list went to its end
  const fresh = left === null ? 0 : Math.max(0, rows.length - left);
  return <div className="mtc-timeline-box"><ol className={`mtc-timeline ${scroll ? 'is-scrolling' : brief ? 'is-latest' : ''}`} ref={list} aria-label={t('What the agent thought and did')} onTransitionEnd={toEnd}
    onScroll={scroll ? event => { const box = event.currentTarget;
      atEnd.current = staysAtEnd({ top: box.scrollTop, height: box.scrollHeight, view: box.clientHeight }, top.current, atEnd.current); top.current = box.scrollTop;
      setLeft(now => (atEnd.current ? null : now ?? rows.length)); } : undefined}>
    {rows.map(row => row.kind === 'tool' ? <Call key={row.i} row={row} /> : row.kind === 'thinking' ? <Thought key={row.i} text={row.text} />
      : <li key={row.i} className="mtc-tl-note"><ChatMarkdown text={row.text} /></li>)}</ol>
    {scroll && left !== null && <button type="button" className="mtc-latest" title={t('Go to the newest line and follow it')} onClick={latest}><ArrowDown size={13} aria-hidden="true" />{t('Latest')}{fresh > 0 && t(', {fresh} new', { fresh: fresh })}</button>}</div>;
}

