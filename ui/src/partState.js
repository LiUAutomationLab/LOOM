// The mark a component carries in the Browser (the user chose design D, 2026-12-13): an anchor is fixed, a dot is mated and cannot move, a ring
// holds how many DOF are left ("?" when the mates' kinds do not tell). The words are in the mark's tooltip and for screen readers.
export const PART_STATE_TIPS = {
  fixed: 'Stays where it is: other parts are mated onto it, or it is grounded',
  mated: 'Placed by a mate or joint onto another part',
  placed: 'Put at a position by coordinates, not mated: it does not follow another part when that moves',
  'in context': "Made from another part's geometry (a liquid from a bottle's inside): it follows that part, no mate needed",
  welded: 'Held by a weld to a part that is held: the weld does not move it',
  'in hole': 'A fastener placed by the hole it is in',
  'on layout': "Drawn where the assembly's layout values put it (top-down, skeleton modelling): it follows the layout",
  free: 'Not connected yet: mate it to another part or ground it',
  checking: 'Being worked out',
};
// What the marks mean, behind the icon beside Components (hand-built assembly GAP-084)
export const RING_LEGEND = 'Anchor: fixed. Dot: mated, cannot move. Number in a ring: how many ways it can still move (turn or slide, 6 when free). Question mark: not known. Broken link: not mated yet.';
const ICONS = { fixed: 'Anchor', placed: 'MapPin', welded: 'Flame', 'in context': 'Link', 'in hole': 'Bolt', 'on layout': 'Ruler', free: 'Unlink' };

// { kind: 'icon' | 'dot' | 'ring' | 'wait', icon, text, tone, label } for a component's state and the freedom its mates leave ({ dof, text }).
export function partMark(state, freedom = null) {
  const label = [state === 'checking' ? '' : state, PART_STATE_TIPS[state], state === 'mated' ? freedom?.text : ''].filter(Boolean).join(' · ');
  if (state === 'mated') {
    const dof = freedom?.dof;
    if (dof === 0) return { kind: 'dot', tone: 'mated', label };
    return { kind: 'ring', text: Number.isFinite(dof) ? String(dof) : `≤${freedom?.most ?? 6}`, tone: Number.isFinite(dof) ? 'moves' : 'mated', label };
  }
  if (ICONS[state]) return { kind: 'icon', icon: ICONS[state], tone: state.replace(/ /g, '-'), label };
  return { kind: 'wait', tone: 'checking', label };
}
