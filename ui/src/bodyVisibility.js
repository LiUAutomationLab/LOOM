// Hide, hide others, ghost others and show all: what the right-click menu, the keys and the reminder bar do to the bodies of the open model.
// A body here is an output group from previewOutputGroups: { key, ids: Set of object ids }. Pure, so the rules are tested without a browser.
// Hiding and ghosting are a view of the model only; they never touch the MT source.

// The groups that hold any of these object ids (a picked body, or the bodies of a selection).
export const groupsHolding = (groups, ids) => groups.filter(group => ids.some(id => group.ids.has(id)));

const keysOf = groups => groups.map(group => group.key);

// Hide the target bodies; what was hidden before stays hidden.
export const hideBodies = (hidden, targets) => new Set([...hidden, ...keysOf(targets)]);

// Hide every body except the targets. With no target nothing changes (hiding all of them is the eye at the top of the Browser).
export function hideOthers(hidden, groups, targets) {
  if (!targets.length) return hidden;
  const keep = new Set(keysOf(targets));
  return new Set([...hidden, ...keysOf(groups).filter(key => !keep.has(key))]);
}

// The bodies to draw faded: everything but the targets and what is already hidden.
export function ghostOthers(groups, targets, hidden = new Set()) {
  if (!targets.length) return new Set();
  const keep = new Set(keysOf(targets));
  return new Set(keysOf(groups).filter(key => !keep.has(key) && !hidden.has(key)));
}

// With the "fade the others while one is selected" setting on: the manual ghosts plus every body but the selected ones.
export function effectiveGhost(manual, groups, selectedIds, hidden, fadeWhileSelected) {
  if (!fadeWhileSelected || !selectedIds.length) return manual;
  const targets = groupsHolding(groups, selectedIds);
  if (!targets.length) return manual;
  return new Set([...manual, ...ghostOthers(groups, targets, hidden)]);
}

// What the reminder bar says, or '' when nothing is hidden or faded.
export function reminderText(hiddenCount, ghostCount) {
  const parts = [];
  if (hiddenCount) parts.push(`${hiddenCount} ${hiddenCount === 1 ? 'body' : 'bodies'} hidden`);
  if (ghostCount) parts.push(`${ghostCount} faded`);
  return parts.join(' · ');
}

// How see-through a faded body is.
export const GHOST_OPACITY = 0.14;
