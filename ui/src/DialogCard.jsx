import React, { useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';

// A group of fields in a dialog: a card with a header and hairline-separated rows (the Inspector look). The header can fold the card shut
// (the Workbench idea); a folded card shows `summary`, its values in miniature, so you can see what it holds without opening it.
// `remember` keeps the open or shut state across openings, by name.
const key = name => `mt-card-${name}`;

export default function DialogCard({ title, summary = '', remember, defaultOpen = true, collapsible = true, className = '', children }) {
  const [open, setOpen] = useState(() => {
    if (!collapsible) return true;
    try { const saved = remember && localStorage.getItem(key(remember)); return saved === '0' ? false : saved === '1' ? true : defaultOpen; } catch { return defaultOpen; }
  });
  const toggle = () => setOpen(value => { try { if (remember) localStorage.setItem(key(remember), value ? '0' : '1'); } catch { /* not remembered */ } return !value; });
  return <section className={`dlg-card ${open ? '' : 'dlg-card-shut'} ${className}`}>
    {collapsible
      ? <button type="button" className="dlg-card-head" aria-expanded={open} onClick={toggle}>
        {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<span>{title}</span>{!open && summary && <em>{summary}</em>}</button>
      : <header className="dlg-card-head dlg-card-static"><span>{title}</span></header>}
    {open && <div className="dlg-card-body">{children}</div>}
  </section>;
}

// What a shut card shows: its non-empty values, joined.
export const joinSummary = (...values) => values.map(value => String(value ?? '').trim()).filter(Boolean).join(' · ');
