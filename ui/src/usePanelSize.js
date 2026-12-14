import { useCallback, useEffect, useState } from 'react';
import { LAYOUT_EVENT } from './layouts.js';
import { clampSize, readSize, saveSize } from './panelSize.js';

// A panel width that is remembered between sessions. `set(value, true)` stores it (the end of a drag or a key press);
// `set(value, false)` only moves the panel while the pointer is still down, so dragging does not write storage on every move.
export default function usePanelSize(key, { initial, min, max }) {
  const [size, setSize] = useState(() => readSize(globalThis.localStorage, key, initial, min, max));
  useEffect(() => {   // a layout was applied: the width it saved
    const again = () => setSize(readSize(globalThis.localStorage, key, initial, min, max));
    window.addEventListener(LAYOUT_EVENT, again);
    return () => window.removeEventListener(LAYOUT_EVENT, again);
  }, [key, initial, min, max]);
  const set = useCallback((value, persist = true) => {
    const next = clampSize(value, min, max);
    setSize(next);
    if (persist) saveSize(globalThis.localStorage, key, next);
  }, [key, min, max]);
  const reset = useCallback(() => set(initial), [set, initial]);
  return { size, set, reset, min, max };
}
