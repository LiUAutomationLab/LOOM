import { useEffect, useState } from 'react';
import { currentSource } from './help/sourceProvider.js';
import { measureContext } from './inPlace.js';

// Audit PF-056 (2026-12-08): the selection bar's distance between two selected bodies came from their bounding boxes (a lower bound). This asks
// the kernel's exact measure (the Measure analysis, BRepExtrema) for the two bodies, a moment after the selection settles, on the model text on
// screen; until it answers (or when it cannot) the box figure stays, marked as such by selectionMeasure.describeSelection.
export default function useExactGap(path, ids = []) {
  const [exact, setExact] = useState(null);
  const key = ids.length === 2 ? ids.join('|') : '';
  useEffect(() => {
    if (!key || !/\.mt$/i.test(String(path || ''))) { setExact(null); return undefined; }
    let gone = false;
    const timer = window.setTimeout(async () => {
      try {
        const options = { picks: ids.map(id => ({ body: id, kind: 'body' })), ...measureContext(path) }, source = currentSource();
        const response = await fetch('/api/library/analysis', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path, kind: 'measure', options, ...(source ? { source } : {}) }) });
        const data = response.ok ? await response.json() : null;
        const distance = data?.report?.between?.distance_m;
        if (!gone) setExact(Number.isFinite(distance) ? { key, distance } : null);
      } catch { if (!gone) setExact(null); }
    }, 250);
    return () => { gone = true; window.clearTimeout(timer); };
  }, [path, key]);   // eslint-disable-line react-hooks/exhaustive-deps
  return exact && exact.key === key ? exact : null;
}
