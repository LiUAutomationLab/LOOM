import { createContext, useContext } from 'react';

// Places in the window other parts of the app draw into: the top bar's file actions (undo, redo, save) and the
// status bar's model counts. The app owns the places; the open model's workspace fills them while it is the one on
// screen, so a model kept open in a hidden tab never shows its buttons or counts.
export const SlotsContext = createContext({ actions: null, status: null });
export const useSlots = () => useContext(SlotsContext);

// Is this model's workspace the one on screen? Views deep inside it read this to decide whether to fill a slot.
export const ActiveContext = createContext(true);
export const useActive = () => useContext(ActiveContext);
