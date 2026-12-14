// What the empty Chat says: a greeting for the time of day and starters that fit what is open (a document, a selection, an assembly, nothing).
// Pure, so the unit tests can check every case; ChatPanel passes in what it knows.

export function greeting(date = new Date(), name = '') {
  const hour = date.getHours();
  const part = hour >= 5 && hour < 12 ? 'Good morning' : hour >= 12 && hour < 18 ? 'Good afternoon' : 'Good evening';
  return name ? `${part}, ${name}` : part;
}

const countOf = (source, pattern) => (String(source || '').match(pattern) || []).length;

/** At most four questions to start with, the most specific first. */
export function starterQuestions({ workspace, source, sourcePath, selectedSymbol } = {}) {
  if (workspace === 'documents') return ['Which requirements apply to this model?', 'What does the specification say about mass?', 'What is the clearance hole for M5?'];
  if (!sourcePath && !String(source || '').trim()) return ['Make a simple bracket with two M6 holes', 'What can you do for me here?', 'How do I start a new part?'];
  const found = [];
  const name = String(selectedSymbol || '').replace(/^geometry\./, '');
  if (name) found.push(`What does ${name} do?`, `What depends on ${name}?`);
  const parts = countOf(source, /\boutput\s+List<Solid>/g) > 0 || countOf(source, /^\s*module\s+\w+\.library\./gm) > 1;
  found.push(parts ? 'Which parts make up this model?' : 'What does this model build?');
  found.push(countOf(source, /^\s*parameter\s/gm) > 0 ? 'Which parameters control its size?' : 'Which sizes could become parameters?');
  found.push('How heavy is it?');
  if (!name) found.push('Look at it from the front');
  return found.slice(0, 4);
}

/** Smooth scrolling unless the chat should keep still (Preferences > Assistant > Chat > Movement, or the system setting). */
export function scrollBehavior() {
  const root = typeof document === 'undefined' ? null : document.documentElement;
  if (!root || root.classList.contains('pref-chat-calm')) return 'auto';
  if (root.classList.contains('pref-chat-motion')) return 'smooth';
  return globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
}
