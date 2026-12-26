// A change card's MT diff in hunks (CH-012): each run of changed lines is one hunk the person can tick, and the text with only the ticked
// hunks is what "Apply selected" puts in the draft (where it is built, as any applied change is). Pure, tested in ui/test-agentic-round5.mjs.
import { diffOps } from '../localHistory.js';

/** [{ type: 'same' | 'add' | 'del' | 'gap', text, hunk }]: changed lines carry the number of their hunk (0, 1, ...). */
export function diffHunks(before, after, context = 2) {
  const ops = diffOps(String(before ?? '').replace(/\r\n/g, '\n'), String(after ?? '').replace(/\r\n/g, '\n'), context);
  let hunk = -1, open = false;
  const rows = ops.map(op => {
    if (op.type === 'add' || op.type === 'del') { if (!open) { hunk += 1; open = true; } return { ...op, hunk }; }
    open = false;
    return op;
  });
  return { rows, count: hunk + 1 };
}

/** The text with the ticked hunks taken and the others left as they were. Hunk numbers match diffHunks with any context. */
export function withHunks(before, after, ticked) {
  const { rows } = diffHunks(before, after, null);   // every line: diffOps with no context limit
  const out = [];
  for (const row of rows) {
    if (row.type === 'same') out.push(row.text);
    else if (row.type === 'del' && !ticked.has(row.hunk)) out.push(row.text);
    else if (row.type === 'add' && ticked.has(row.hunk)) out.push(row.text);
  }
  return out.join('\n');
}
