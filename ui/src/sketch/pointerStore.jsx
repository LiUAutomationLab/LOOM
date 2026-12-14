// P3: what follows the pointer in the sketch editor (where it is, what it snapped to, the guides) lives in this small store, not in the
// editor's state, so a pointer move re-renders only the layers that draw it (PointerLayer), not the editor with its hundreds of paths.
import React, { memo, useLayoutEffect, useSyncExternalStore } from 'react';

// How often the editor and its pointer layers rendered: read by ui/demo/sketch-heavy.jsx (and its test) to check a move renders only the layers.
export const sketchRenders = { editor: 0, pointer: 0 };

export function pointerStore() {
  let value = null;
  const listeners = new Set();
  return {
    get: () => value,
    set(next) { if (next === value) return; value = next; for (const listener of listeners) listener(); },
    subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); },
  };
}

// Draws render(cursor) and re-renders on its own whenever the pointer moves. `render` is made by the editor's last render, so it sees
// the editor's state as it is; the cursor comes from the store.
export function PointerLayer({ store, render }) {
  const cursor = useSyncExternalStore(store.subscribe, store.get, store.get);
  sketchRenders.pointer++;
  return render(cursor);
}

// One edge or point of the drawing. Memoised, and it alone listens for being under the pointer (the hover store holds 'e:name' or
// 'p:name'), so the pointer going onto another line re-renders two of these, not the editor.
export const HoverPath = memo(function HoverPath({ hover, keyName, d, className }) {
  const on = useSyncExternalStore(hover.subscribe, () => hover.get() === keyName);
  return <path d={d} className={on ? `${className} hover` : className} />;
});
export const HoverDot = memo(function HoverDot({ hover, keyName, cx, cy, r, className }) {
  const on = useSyncExternalStore(hover.subscribe, () => hover.get() === keyName);
  return <circle cx={cx} cy={cy} r={r} className={on ? `${className} hover` : className} />;
});

// The editor's data-hover and data-grab (they pick the cursor shape), set on its element whenever the hover or grab store changes, or
// the editor renders. `attributes()` is made by the editor's last render.
export function PointerAttributes({ host, stores, attributes }) {
  for (const store of stores) useSyncExternalStore(store.subscribe, store.get);     // eslint-disable-line react-hooks/rules-of-hooks -- a fixed list
  useLayoutEffect(() => {
    const element = host.current; if (!element) return;
    for (const [name, value] of Object.entries(attributes())) { if (value === undefined) element.removeAttribute(name); else element.setAttribute(name, value); }
  });
  return null;
}
