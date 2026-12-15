// Where a long thread was cut for the model (server: mtstudio/studio/chat/context.py). The newest turn that was sent shortened says how
// many earlier turns went into the summary and how many were kept word for word; the quiet line sits above the first kept turn.
// Slash-command turns stay in the panel only (the server never saw them), so they are not counted.
export const CUT_TEXT = count => `Earlier turns are summarised for the model (${count} turn${count === 1 ? '' : 's'})`;

export function summaryCut(turns) {
  const list = turns || [];
  for (let i = list.length - 1; i >= 0; i -= 1) {
    const cut = list[i]?.shortened;
    if (!cut || !(cut.summarised > 0)) continue;
    let kept = 0;
    for (let j = i - 1; j >= 0; j -= 1) {
      if (list[j].slash) continue;
      kept += 1;
      if (kept === cut.kept) return { index: j, count: cut.summarised };
    }
    return null;   // the kept turns are not all on screen
  }
  return null;
}
