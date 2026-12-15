// The item number of a step in the Browser (gap audit TR-025): the number its bodies have in the parts list, the cut list and the balloons of a drawing.
// Read from the server when the switch in the panel menu is on, and again after each build.
import { useEffect, useState } from 'react';
import { exportUrl } from './actions.js';

const KEY = 'mt-browser-items';
// a mate or a joint moves a part that is there: its row gets no number, the part's has it
const PLACES = /^Geometry\.(Joints\.|Assembly\.Mate)/;
export const itemText = numbers => numbers.length > 3 ? `${numbers.slice(0, 3).join(', ')} …` : numbers.join(', ');
export function itemTag(items, module) {
  const numbers = PLACES.test(module?.class || '') ? [] : items?.[module?.name] || [];
  return numbers.length ? { text: itemText(numbers), title: `Item ${numbers.join(', ')} in the parts list` } : null;
}
export function useItemNumbers(path, build) {
  const [on, setOn] = useState(() => { try { return localStorage.getItem(KEY) === '1'; } catch { return false; } }), [items, setItems] = useState({});
  useEffect(() => {
    if (!on || !path) { setItems({}); return undefined; }
    let stopped = false;
    const wait = setTimeout(() => fetch(exportUrl(path, 'bomitems')).then(reply => reply.ok ? reply.json() : { items: {} }).then(data => { if (!stopped) setItems(data.items || {}); }, () => { if (!stopped) setItems({}); }), 400);
    return () => { stopped = true; clearTimeout(wait); };
  }, [on, path, build]);
  const toggle = () => setOn(value => { try { localStorage.setItem(KEY, value ? '0' : '1'); } catch { /* not remembered */ } return !value; });
  return { on, toggle, items };
}
