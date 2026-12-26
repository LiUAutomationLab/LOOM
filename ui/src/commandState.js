// Which ribbon buttons are "on" now, read from the settings (audit LGT-004, 2026-12-19): the light look chosen (`light:preset:<name>`) and
// the toggles (`setting:<id>` of a true/false setting). The ribbon marks them pressed, ticks them in its menus, and a split button whose
// kinds are states (Review > View > Light > Look) shows the one in force instead of the one clicked last. Pure, tested without a browser.

/** True or false for a button that shows a state, null for one that only acts. */
export function commandOn(action, values = {}) {
  const text = String(action || '');
  if (text.startsWith('light:preset:')) return values['lighting.preset'] === text.slice(13);
  if (text.startsWith('setting:')) { const value = values[text.slice(8)]; return typeof value === 'boolean' ? value : null; }
  return null;
}

/** For each split-button group with a member on now: that member's label, so the button shows the state in force. */
export function statePicks(commands = [], values = {}) {
  const picks = {};
  for (const command of commands) if (command?.group && commandOn(command.action, values) === true && !(command.group in picks)) picks[command.group] = command.label;
  return picks;
}
