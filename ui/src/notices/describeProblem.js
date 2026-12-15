// Turns the raw text of a problem or a notice into something a person can act on: a kind, a short title, a plain message,
// optional details and optional actions. Unknown text is still shown, never hidden, just without the extras.

export const KINDS = ['success', 'info', 'warning', 'error'];
/** The title of a problem no rule knows: the list shows it, the line on screen leaves it out and gives the message its room. */
export const PLAIN_TITLE = 'That did not work';

const RULES = [
  {
    test: /^A run is already in progress(?: on (.+?) \((\d+) of (\d+) designs\))?\./i,
    build: m => ({
      kind: 'warning', title: 'An optimisation is already running',
      message: m[1] ? `It is working on ${m[1]}: ${m[2]} of ${m[3]} designs done. Cancel it to start another, or wait for it to finish.` : 'Cancel it to start another, or wait for it to finish.',
      actions: [{ id: 'optimise.cancel', label: 'Cancel the run' }, { id: 'optimise.show', label: 'Show the run' }],
    }),
  },
  { test: /unknown endpoint/i, build: () => ({ kind: 'error', title: 'Studio is out of date', message: 'The server running Studio is older than this page. Stop it and start Studio again, then reload.' }) },
  { test: /blocked the pop-out window/i, build: () => ({ kind: 'warning', title: 'Pop-up blocked', message: 'Allow pop-ups for this local app in your browser, then try again.' }) },
  { test: /failed to fetch|networkerror|load failed/i, build: () => ({ kind: 'error', title: 'Cannot reach Studio', message: 'The Studio server is not answering. Check that it is still running, then try again.' }) },
  {
    test: /model connection failed/i,
    build: () => ({ kind: 'error', title: 'The chat model did not answer', message: 'Check that Ollama is running and that the model and address are right.', actions: [{ id: 'prefs.assistant', label: 'Chat settings' }] }),
  },
  { test: /(library|saved source|source) changed while the assistant was working/i, build: () => ({ kind: 'warning', title: 'The model changed while the assistant was working', message: 'Ask again so the answer matches the current model.' }) },
  { test: /could not copy/i, build: (m, text) => ({ kind: 'warning', title: 'Copy failed', message: text.replace(/\.$/, '') + '. Select the text and copy it yourself.' }) },
  { test: /already connected|not type-compatible|cannot produce/i, build: (m, text) => ({ kind: 'warning', title: 'That connection is not possible', message: text }) },
];

/** A problem (something failed). */
export function describeProblem(input) {
  const text = String(input ?? '').trim();
  if (!text) return { kind: 'error', title: PLAIN_TITLE, message: 'No reason was given.' };
  for (const rule of RULES) {
    const match = rule.test.exec(text);
    if (match) { const built = rule.build(match, text); return { ...built, detail: text === built.message ? undefined : text }; }
  }
  const [first, ...rest] = text.split('\n');
  const short = first.length > 160 ? `${first.slice(0, 157).trimEnd()}…` : first;
  return { kind: 'error', title: PLAIN_TITLE, message: short, detail: rest.length || first.length > 160 ? text : undefined };
}

/** A plain notice (something happened). The caller can say the kind; otherwise a completed action reads as success and anything
 *  else as information. A sentence that says something is missing or must be done first ("No saved views yet", "Open a model
 *  first") is a note even when it has a done-word in it. */
export function describeNotice(input, kind) {
  const text = String(input ?? '').trim();
  if (KINDS.includes(kind)) return { kind, title: '', message: text };
  const done = /\b(saved|applied|finished|created|copied|added|restored|undone|updated|exported|imported|deleted|removed|renamed|started|stopping|cancelled)\b/i.test(text);
  const notYet = /^(no|nothing|only|open|select|choose|pick)\b|\b(not|no longer|yet|first|cannot)\b/i.test(text);
  return { kind: done && !notYet ? 'success' : 'info', title: '', message: text };
}
