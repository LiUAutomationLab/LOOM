// What a feature panel's "take my preview back" (Cancel, closing it, another Kind) may undo. A panel's live preview and its OK share an undo
// group; once OK has gone in, that edit is final and nothing a panel does later may undo it (hand build item 36: a cut confirmed with OK was
// undone when the next dialog opened, so the next preview was built on the model without it). Only the panel's own, unconfirmed preview goes:
//   pending: the edit still being built ({ group, final }) or null; top: the undo step the history is at ({ group, final }) or null.
// The answer is the list of steps to take: 'cancel' (drop the edit being built) and/or 'undo' (step back over the recorded preview).
export function revertSteps({ pending = null, top = null }, group) {
  if (!group) return [];
  const steps = [];
  if (pending) {
    if (pending.group !== group || pending.final) return [];      // another edit, or this panel's OK, is being built: leave it
    steps.push('cancel');
  }
  if (top && top.group === group && !top.final) steps.push('undo');
  return steps;
}
