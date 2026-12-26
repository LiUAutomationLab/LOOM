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

// Props for a React.memo child that a parent makes afresh each render (SPD-032/033): a function becomes a steady caller of the newest one,
// and an array or plain object equal item by item to the last one keeps the last one. So the child draws again only when something it shows changed.
const shallowSame = (a, b) => {
  if (Object.is(a, b)) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((item, at) => Object.is(item, b[at]));
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Object.getPrototypeOf(a) !== Object.prototype || Object.getPrototypeOf(b) !== Object.prototype) return false;
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every(key => Object.is(a[key], b[key]));
};
export function useSteadyProps(props) {
  const latest = useRef(props), kept = useRef({}), callers = useRef({});
  latest.current = props;
  const steady = {};
  for (const [key, value] of Object.entries(props)) {
    if (typeof value === 'function') steady[key] = callers.current[key] ||= (...args) => latest.current[key]?.(...args);
    else steady[key] = shallowSame(kept.current[key], value) ? kept.current[key] : value;
  }
  kept.current = steady;
  return steady;
}
