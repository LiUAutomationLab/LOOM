import React from 'react';

const volume = row => row.closed ? `closed, ${Number(row.volume).toFixed(6)} m³` : 'open';

// One edit proposed by a language model (or pasted from an external model), as LOOM checked it.
export default function EditEvidence({ result, stale, onInsertDraft, title }) {
  const name = title || 'Proposed edit';
  if (!result.verified) return <article className="chat-match chat-edit failed" aria-label="Edit that did not pass">
    <strong>{name} · did not pass LOOM&#8217;s check</strong>
    <span>{result.stage === 'contract' ? 'Checked against the class contracts' : result.stage === 'parse' ? 'Reading the answer' : 'Compiling and evaluating the draft'}</span>
    <p className="chat-error">{result.error}</p>
  </article>;
  const check = result.verification;
  return <article className="chat-match chat-edit" aria-label="Verified edit">
    <strong>{name} · verified</strong>
    {result.explanation && <span>{result.explanation}</span>}
    <p>Compiled · evaluated · indexed · {check.added.length} new · {check.changed.length} changed · {check.removed.length} removed · {check.unchanged.length} unchanged results · {check.lines_added} lines added{check.lines_removed ? `, ${check.lines_removed} removed` : ''}</p>
    {check.added.length > 0 && <p className="chat-hint">New: {check.added.map(row => `${row.id} (${volume(row)})`).join(', ')}</p>}
    {check.changed.length > 0 && <p className="chat-hint">Changed: {check.changed.map(row => `${row.id} (${volume(row)})`).join(', ')}</p>}
    {check.removed.length > 0 && <p className="chat-hint">Removed: {check.removed.join(', ')}</p>}
    <details><summary>Exact MT diff</summary><pre>{result.diff}</pre></details>
    <details><summary>Structured edit</summary><pre>{JSON.stringify(result.edit, null, 2)}</pre></details>
    {stale && <p className="chat-hint">The source changed after this check. Ask again to check against the current source.</p>}
    <button className="button primary" disabled={stale} onClick={() => onInsertDraft?.(result)}>Add to MT draft</button>
  </article>;
}
