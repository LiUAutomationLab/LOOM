// Lines, page units and register rows are chosen with a click; these props let the keyboard choose them too (DOC-074): a tab stop, a role, and
// Enter or Space on the element itself. A key pressed on something inside it (a link button in a cell) is left to that thing.
export const CHOOSE_KEYS = new Set(['Enter', ' ', 'Spacebar']);

export function pressable(action, role = 'button') {
  return {
    tabIndex: 0,
    role,
    onKeyDown: event => {
      if (event.target !== event.currentTarget || !CHOOSE_KEYS.has(event.key)) return;
      event.preventDefault();
      action(event);
    },
  };
}
