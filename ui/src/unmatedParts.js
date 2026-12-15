// The parts of an assembly that no mate holds yet (hand-built assembly, 2026-12-13: GAP-041, GAP-052, GAP-053). That is a stage of the work, not a fault:
// one quiet line with a Mate button, and no warning on each part. The server's words (assembly_mates.findings) stay as they are, the agents read them.
const STAGES = new Set(['free', 'placed', 'no base']);
export const isStage = finding => STAGES.has(finding?.kind);
export const MATE_CLASS = 'Geometry.Assembly.MateSolid';

// { text, names, fix } for the line, or null when every part is held. `fix` opens Mate, or Fix in place when that is all that is missing.
export function unmatedNote(findings = []) {
  const names = [...new Set(findings.filter(row => row?.kind === 'free' || row?.kind === 'placed').map(row => row.item))];
  if (names.length) return { text: `${names.length} ${names.length === 1 ? 'part' : 'parts'} not mated yet`, names, fix: { id: 'mate', label: 'Mate', event: 'mt-insert-module', detail: { class: MATE_CLASS } } };
  return findings.some(row => row?.kind === 'no base') ? { text: 'No part is fixed yet', names: [], fix: { id: 'ground', label: 'Fix in place', event: 'mt-module-key', detail: { action: 'ground' } } } : null;
}

// The rest of the check in plain words: what to do, without the names of classes and inputs.
export function findingText(finding) {
  if (finding?.kind === 'typed target') return `${finding.item} is mated to a typed point, so it does not follow the other part. Edit it and click a face on that part.`;
  if (finding?.kind === 'no part') return `${finding.item} does not move any part. Edit it and click a face on the part it should move.`;
  return finding?.detail || '';
}
