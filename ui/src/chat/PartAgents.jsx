import React, { useState } from 'react';
import { Check, ChevronRight, TriangleAlert } from 'lucide-react';
import BuildTimeline from './BuildTimeline.jsx';
import { timelineOf } from './buildTimeline.js';
import { t } from '../i18n/index.js';

/* The agents that each draw one part of a product at the same time (harness/product_team.py), on the live build card: one line for each, with what it does now and
   for how long. A click opens that agent's own steps; the list under these lines stays the lead's, so three agents' steps are never mixed. The ones at work come first. */
const clock = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

/** [{part, working, saved, doing, time}]: those at work by number, then the finished ones. */
export function agentRows(beside, working, parts) {
  const now = new Map(working.map(row => [row.part, row])), state = new Map(parts.map(row => [row.name, row.state]));
  const rows = [...beside.keys()].map(part => ({ part, working: now.get(part) || null, saved: ['built', 'done'].includes(state.get(part)) }));
  for (const row of working) if (!beside.has(row.part)) rows.push({ part: row.part, working: row, saved: false });
  return rows.sort((a, b) => (a.working?.seat || 99) - (b.working?.seat || 99));
}

export default function PartAgents({ beside, working, parts }) {
  const [open, setOpen] = useState(''), rows = agentRows(beside, working, parts), busy = rows.filter(row => row.working).length;
  return <section className="chat-agents" aria-label={t('The agents that draw the parts')}>
    <p className="chat-plan-group">{busy ? `${busy} agent${busy === 1 ? '' : 's'} drawing parts now` : t('Parts drawn by agents of their own')}</p>
    <ul>{rows.map(({ part, working: now, saved }) => <li key={part}>
      <button type="button" className="chat-plan-row" aria-expanded={open === part} title={open === part ? t('Hide its steps') : t('Show the steps of {part}', { part: part })} onClick={() => setOpen(open === part ? '' : part)}>
        <span className="chat-plan-icon">{now ? <span className="chat-live-dot" aria-hidden="true" /> : saved ? <Check size={13} className="chat-live-ok" aria-hidden="true" /> : <TriangleAlert size={13} className="chat-live-warn" aria-hidden="true" />}</span>
        <b>{part}</b><span className="chat-plan-size">{now ? t('Agent {seat}: {doing}, {value}', { seat: now.seat, doing: now.doing, value: clock(now.seconds) }) : saved ? 'saved' : t('given back to the lead')}</span>
        <ChevronRight size={12} className={open === part ? 'is-open' : ''} aria-hidden="true" /></button>
      {open === part && <BuildTimeline rows={timelineOf(beside.get(part) || [])} scroll />}</li>)}</ul>
  </section>;
}
