// What a refused feature drag says. module.move refuses a move ahead of a module the moved one reads, and a move to where the feature already is;
// the second is no error when the drop also changes a folder. Pure (test-browser-move-note.mjs).

const ALREADY = /\bis already (before|after|there)\b/;

export function moveFailure(failure) {
  const message = String(failure?.message ?? failure ?? '').replace(/^Error:\s*/, '').trim();
  return { ignore: ALREADY.test(message), text: message || 'Not moved.' };
}
