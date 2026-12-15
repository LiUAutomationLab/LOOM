import React, { useState } from 'react';
import { Eye } from 'lucide-react';

const SEVERITY = { error: 'To fix', warning: 'Look at', info: 'Note' };

// Layout: what the checker measured on the sheet (always), and what the local vision model says about it (on request).
export function AgentPanel({ proposals, trip, onApply, canApply }) {      // what the agents proposed, and whether the sheet round-trips
  if (!proposals && !trip) return null;
  return <section className="agent-panel" aria-label="Agents">
    {proposals && !proposals.available && <p className="layout-critique unavailable">{proposals.reason}</p>}
    {proposals && proposals.available && <div>
      <h4>Agent proposals</h4>
      {proposals.proposals.length === 0 && <p className="drawing-hint">The agents found nothing to change.</p>}
      {proposals.proposals.map((proposal, index) => <div key={index} className={`layout-edit ${proposal.better ? 'better' : 'worse'}`}>
        <span><strong>{proposal.agent}:</strong> {proposal.label}{proposal.reason ? ` (${proposal.reason})` : ''}
          <small> redraw {proposal.after.passed ? 'passes' : 'fails'}, layout {proposal.before.score} to {proposal.after.score}</small></span>
        {proposal.better ? (canApply ? <button type="button" className="button" onClick={() => onApply(proposal)}>Apply</button> : <small>Open it in Documents to apply</small>)
          : <small>not offered: it does not improve the sheet</small>}
      </div>)}
      {proposals.changed && canApply && <button type="button" className="button" onClick={() => onApply({ label: 'All offered proposals', source: proposals.source })}>Apply all offered</button>}
    </div>}
    {trip && !trip.available && <p className="layout-critique unavailable">{trip.reason}</p>}
    {trip && trip.available && <div>
      <h4>Round trip <span className={`layout-badge ${trip.passed ? 'ok' : 'bad'}`}>{trip.passed ? 'rebuilt from the sheet' : 'does not rebuild'}</span></h4>
      {trip.subject && trip.rebuilt && <p className="drawing-hint">Model {trip.subject.box_mm.join(' x ')} mm, {trip.subject.volume_mm3} mm3. From the sheet {trip.rebuilt.box_mm.join(' x ')} mm, {trip.rebuilt.volume_mm3} mm3.</p>}
      {trip.differences.length > 0 && <ul>{trip.differences.map((text, index) => <li key={index}>{text}</li>)}</ul>}
    </div>}
  </section>;
}

export function LayoutPanel({ layout, critique, asking, onAsk, onPick, picked, onApply, canApply }) {
  const [open, setOpen] = useState(false);
  if (!layout) return null;
  const findings = layout.findings || [];
  return <section className={`layout-panel ${layout.clean ? 'clean' : 'unclean'}`} aria-label="Layout">
    <header>
      <button type="button" className="layout-toggle" onClick={() => setOpen(value => !value)} aria-expanded={open}>
        <span className={`layout-badge ${layout.clean ? 'ok' : 'bad'}`}>{layout.clean ? 'Layout OK' : 'Layout'}</span> {layout.summary}</button>
      <button type="button" className="button layout-ask" disabled={asking} onClick={onAsk}
        title="A local vision model (Ollama) looks at a picture of the sheet and advises on spacing. Each fix it suggests is tried and measured before it is offered.">
        <Eye size={14} />{asking ? 'Looking…' : 'Ask the vision model'}</button>
    </header>
    {open && <div className="layout-body">
      {findings.length === 0 && <p className="drawing-hint">Nothing overlaps and the spacing is even.</p>}
      <ul>{findings.map((finding, index) => <li key={`${finding.code}${index}`} className={`${finding.severity} ${picked && [].concat(picked).some(role => finding.roles.includes(role)) ? 'picked' : ''}`}
        onClick={() => onPick(finding.roles)}><span className={`redraw-badge ${finding.severity === 'error' ? 'missing' : 'small'}`}>{SEVERITY[finding.severity]}</span> {finding.message}</li>)}</ul>
      {layout.total > findings.length && <p className="drawing-hint">… and {layout.total - findings.length} more.</p>}
    </div>}
    {critique && !critique.available && <p className="layout-critique unavailable">{critique.reason}</p>}
    {critique && critique.available && <div className="layout-critique">
      <p><strong>{critique.critique.model}:</strong> {critique.critique.summary || 'No summary.'} <span className={`layout-badge ${critique.critique.overall === 'good' ? 'ok' : 'bad'}`}>{critique.critique.overall}</span></p>
      {critique.critique.issues.length > 0 && <ul>{critique.critique.issues.map((issue, index) => <li key={index}><strong>{issue.where}:</strong> {issue.problem}</li>)}</ul>}
      {critique.edits.map(edit => <div key={edit.fix} className={`layout-edit ${edit.better ? 'better' : 'worse'}`}>
        <span>{edit.label}: layout score {edit.before} → {edit.after ?? '?'} {edit.better ? '(better)' : '(not better, not offered)'}{edit.redraw_passes === false ? ' · the redraw test would fail' : ''}</span>
        {edit.better && (canApply ? <button type="button" className="button" onClick={() => onApply(edit)}>Apply</button>
          : <small>Change it in Documents &gt; Drawing</small>)}</div>)}
      {critique.edits.length === 0 && <p className="drawing-hint">The model suggested no change the sheet could use.</p>}
    </div>}
  </section>;
}
