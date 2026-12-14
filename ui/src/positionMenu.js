// Assemble > Position > Positions: the split button's menu lists the positions saved in the model, each a Revert straight from the ribbon
// (Audit AS-029, 2026-12-08). Capture and Revert both opened the Positions tab; now the caret shows "Revert to Home", "Revert to Open" ...
// and one click sets the joints back (position.revert, one undo step), as SolidWorks' configurations drop-down does.
export const POSITIONS_GROUP = 'Positions';

// The extra menu rows for the positions of position.list: one per saved position, greyed with the reason when it would change nothing
// or names a joint the model no longer has.
export function positionMembers(rows = []) {
  return (rows || []).filter(row => row?.name).map(row => {
    const missing = row.missing?.length ? row.missing : null;
    const same = !missing && !Object.keys(row.changes || {}).length && !Object.keys(row.moves || {}).length;
    return {
      label: `Revert to ${row.name}`, icon: 'Undo2', planned: Boolean(missing || same), savedPosition: row.name,
      action: `run:position.revert:${JSON.stringify({ name: row.name })}`,
      tip: missing ? `Cannot revert: ${missing.join(', ')} no longer in the model` : same ? 'The joints are in this position now'
        : `Sets ${[...Object.entries(row.changes || {}).map(([key, value]) => `${key} → ${value}`), ...Object.keys(row.moves || {})].join(', ')} (one undo step)`,
    };
  });
}

// The menu with the saved positions after the group's own buttons (Capture, Revert...), or the menu as it was for any other group.
export function withPositions(menu, rows) {
  if (!menu || menu.group !== POSITIONS_GROUP) return menu;
  const own = menu.members.filter(member => !member.savedPosition);
  return { ...menu, members: [...own, ...positionMembers(rows)], loaded: true };
}
