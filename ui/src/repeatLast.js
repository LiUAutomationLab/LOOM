// Repeat last feature (Alt+R) opens the command that was last applied again (Audit PF-004, 2026-12-09). One class can be two buttons: Extrude and
// Cut are both Geometry.Solids.Extrude, Cut with operation "cut" filled in. So what is remembered is the class and the button group it was run
// from, and the repeat fills in that button's own values again: a Cut repeats as a Cut, not as an Extrude that adds material.

// What to remember after an insert: the catalog row and the group of the button it was run from (null: opened another way).
export const rememberInsert = (row, group) => (row ? { row, group: group || null } : null);

// The values the button of `group` that runs `cls` fills in ({} when there is none): the button pressed carries them, so the repeat does too.
export function buttonBindings(tabs = [], cls, group) {
  if (!group) return {};
  for (const tab of tabs) for (const panel of tab.panels || []) {
    const button = (panel.commands || []).find(command => command.class === cls && command.group === group);
    if (button) return { ...(button.bindings || {}) };
  }
  return {};
}

// How to open the repeat: { row, group, bindings }, or null when nothing was applied yet.
export function repeatOf(last, tabs = []) {
  if (!last?.row) return null;
  return { row: last.row, group: last.group || null, bindings: buttonBindings(tabs, last.row.class, last.group) };
}
