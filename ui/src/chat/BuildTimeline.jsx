import React, { useEffect, useRef, useState } from 'react';
import { BookOpen, Brain, Eye, Hammer, ListTodo, Loader2, MessageCircleQuestion, ShieldCheck, X } from 'lucide-react';
import ChatMarkdown from './ChatMarkdown.jsx';

/* A working agent's own words, thinking and tool calls in order, on the live build card (LiveBuildCard.jsx). Each sort of call has its own sign
   and colour: reading, looking, building, checking, asking, planning. The list keeps to the newest row until the person scrolls up in it. */
export const SIGN = { read: BookOpen, look: Eye, build: Hammer, check: ShieldCheck, ask: MessageCircleQuestion, plan: ListTodo };

function Thought({ text }) {
  const [open, setOpen] = useState(false);
  return <li className="mtc-tl-think"><Brain size={13} aria-hidden="true" />
    <button type="button" className={`mtc-tl-thought ${open ? 'is-open' : ''}`} aria-expanded={open} title={open ? 'Show less' : 'Show the whole thought'} onClick={() => setOpen(value => !value)}><span className="mtc-sr">Thinking: </span>{text}</button></li>;
}

function Call({ row }) {
  const Sign = SIGN[row.look] || BookOpen, failed = row.state === 'failed';
  return <li className={`mtc-tl-call is-${row.look || 'read'}`} data-state={row.state} title={`${String(row.tool || '').replace('.', '_')}${row.result ? `: ${row.result}` : ''}`}>
    {row.state === 'running' ? <Loader2 size={13} className="mtc-spin" aria-hidden="true" /> : failed ? <X size={13} aria-hidden="true" /> : <Sign size={13} aria-hidden="true" />}
    <span><b>{row.label}</b>{(row.did || row.target) && <span className="mtc-tl-target"> {row.did || row.target}</span>}{row.count > 1 && <small> × {row.count}</small>}
      {row.seconds >= 2 && <small> · {Math.round(row.seconds)} s</small>}{failed && <small className="mtc-tl-why"> {row.result}</small>}</span></li>;
}

export default function BuildTimeline({ rows }) {
  const list = useRef(null), atEnd = useRef(true);
  useEffect(() => { if (list.current && atEnd.current) list.current.scrollTop = list.current.scrollHeight; }, [rows]);
  return <ol className="mtc-timeline" ref={list} aria-label="What the agent thought and did" onScroll={event => { const box = event.currentTarget; atEnd.current = box.scrollHeight - box.scrollTop - box.clientHeight < 30; }}>
    {rows.map(row => row.kind === 'tool' ? <Call key={row.i} row={row} /> : row.kind === 'thinking' ? <Thought key={row.i} text={row.text} />
      : <li key={row.i} className="mtc-tl-note"><ChatMarkdown text={row.text} /></li>)}</ol>;
}
