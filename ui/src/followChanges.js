// While an agent builds, the code view keeps its newest lines in sight (the user, 2026-12-12). Pure, so it can be tested without an editor.

// What an edit changed: the text between `from` and `toOld` became the text between `from` and `toNew`. Null when nothing did.
export function changedRange(before, after) {
  if (before === after) return null;
  const most = Math.min(before.length, after.length);
  let from = 0;
  while (from < most && before[from] === after[from]) from++;
  let end = 0;
  while (end < most - from && before[before.length - 1 - end] === after[after.length - 1 - end]) end++;
  return { from, toOld: before.length - end, toNew: after.length - end };
}

// Where to look after an edit: the last line it wrote (an insert changes the outputs near the top and the steps further down: the step
// is the news), or the place something was taken from.
export function newestAt(after, { from, toNew }) {
  let at = toNew;
  while (at > from && /\s/.test(after[at - 1])) at--;
  return Math.max(from, at === from ? from : at - 1);
}

export const PAUSE_MS = 10_000;   // a person who scrolls the code to read something is left alone this long
