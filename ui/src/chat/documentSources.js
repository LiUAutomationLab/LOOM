// The lines of documents an answer cites, [DRW-1120@B#N-4a]: what each chip says, and what the buttons under the answer offer. The server has
// checked that each line exists and that its document was read for this answer (mtstudio/studio/chat/documents.py cite_lines).

const documentOf = ref => String(ref).split('#')[0];

/** "DRW-1120 B, N-4a"; only "N-4a" straight after another line of the same document. */
export function referenceLabel(row, before = '') {
  if (row.anchor && before && documentOf(before) === documentOf(row.ref)) return row.anchor;
  const name = [row.id, row.revision && row.revision !== 'snapshot' && row.revision].filter(Boolean).join(' ');
  return row.anchor ? `${name}, ${row.anchor}` : name;
}

/** A paragraph that says the documents do not answer: it is set apart, so a gap is never read past. */
export const isGap = text => /^\s*(No document|Nothing in the documents)\b/i.test(text || '');
export const hasGap = reply => String(reply || '').split('\n').some(isGap);

/** The parameter of the open model that the cited lines are about (the first one the file declares), or ''. */
export const parameterOf = (references, names) => (references || []).map(row => row.parameter).find(name => name && names?.get(name)?.kind === 'parameter') || '';

/** Show the line in the Documents workspace, which is opened when another one is on screen. */
export function openReference(row) {
  window.mtDocsPending = { path: row.path, anchor: row.anchor || '' };   // a Documents workspace not on screen yet starts on this document and line
  try { localStorage.setItem('mt-docs.path', row.path); localStorage.setItem('mt-docs.page', 'read'); } catch { /* the event below still shows it */ }
  window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'documents' } }));
  window.dispatchEvent(new CustomEvent('mt-docs-show', { detail: { path: row.path, page: 'read', anchor: row.anchor || '' } }));
}
