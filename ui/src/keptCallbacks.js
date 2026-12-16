import { useMemo, useRef } from 'react';
// A function made inside a component keeps every variable of that render alive. Remembered with useCallback, it kept a whole render of the open
// file, shapes included, and that render's own remembered functions kept the render before it: 49 old renders were alive after four changes of a
// road bike (2026-12-16). In a component that holds a model, make what is remembered here or in a function outside the component, from only what it needs.
const caller = box => (...args) => box.current(...args);
// As useCallback, but it holds the newest render only: the name stays while `deps` do, and a call runs the newest function.
export function useKeptCallback(run, deps) {
  const box = useRef(run);
  box.current = run;
  return useMemo(() => caller(box), deps);      // eslint-disable-line react-hooks/exhaustive-deps
}
