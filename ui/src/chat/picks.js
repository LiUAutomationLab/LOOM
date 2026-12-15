// What the person pointed at in 3D with the Chat's crosshair, as a chip on the message it went with (request 43).
// A pick comes from the panel ({kind, owner, solid, words, point_mm, meaning}) or back from the server with a stored turn
// ({kind, feature, solid, named_by, point_mm}): both read the same, so the chip is the same live and after a reload from history.

const KINDS = new Set(['face', 'edge', 'corner']);

// The chip of one pick: { kind, label, title }, or null for something that is not a pick.
export function pickChip(pick) {
  if (!pick || typeof pick !== 'object' || !KINDS.has(pick.kind)) return null;
  const owner = String(pick.owner ?? pick.feature ?? '');
  const solid = String(pick.solid || (owner ? `${owner}.solid` : ''));
  const words = (Array.isArray(pick.words) ? pick.words : Array.isArray(pick.named_by) ? pick.named_by : []).filter(word => typeof word === 'string' && word);
  const point = Array.isArray(pick.point_mm) && pick.point_mm.length === 3 ? `${pick.point_mm.join(', ')} mm` : '';
  const where = words.length && solid ? `${solid}[${words.join(',')}]` : owner || point || 'in 3D';
  const kind = pick.kind[0].toUpperCase() + pick.kind.slice(1);
  const title = [`The ${pick.kind} pointed at in 3D`, pick.meaning, point && `at ${point}`].filter(Boolean).join(' · ');
  return { kind: pick.kind, label: `${kind} · ${where}`, title };
}

// A pick of a sent turn as the panel holds one, to send again (Ask again) or put back in the box (Edit your message): a stored pick
// ({feature, named_by}) reads as a live one ({owner, words, selector}). null for something that is not a pick.
export function pickFromTurn(pick) {
  if (!pick || typeof pick !== 'object' || !KINDS.has(pick.kind)) return null;
  if (Array.isArray(pick.words)) return pick;
  const owner = String(pick.feature || ''), solid = String(pick.solid || (owner ? `${owner}.solid` : ''));
  const words = (Array.isArray(pick.named_by) ? pick.named_by : []).filter(word => typeof word === 'string' && word);
  return { kind: pick.kind, owner, solid, words, selector: words.length && solid ? `${solid}[${words.join(',')}]` : '', meaning: '',
    point_mm: Array.isArray(pick.point_mm) ? pick.point_mm : [], direction: pick.direction || null, body: '', at_m: null };
}

// The chips of a turn's picks (turn.picks: the ones sent with the question).
export function turnPickChips(turn) {
  return (Array.isArray(turn?.picks) ? turn.picks : []).map(pickChip).filter(Boolean);
}
