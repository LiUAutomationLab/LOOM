// Convert to sheet metal shows the thickness it measures, live, in its Thickness row (design tools audit SM-024, round 3, 2026-12-09). The row
// said only "empty: measured from the solid", so the number was seen only after OK, in the cut list. Once a solid is picked the server reads it
// as the convert does (/api/library/sheet-measure, studio_sheet_measure.py) and the row reads "empty: measured 1.5 mm".
import { useEffect, useState } from 'react';
import { api } from './model.js';

const REFERENCE = /^[A-Za-z_]\w*\.[A-Za-z_]\w*$/;

/** The solid whose thickness the panel should measure (feature.output), or null: only Convert to sheet metal with a solid picked. */
export function measuredReference(cls, values) {
  if (String(cls || '').split('.').pop() !== 'ConvertToSheet') return null;
  const reference = String(values?.solid ?? '').trim();
  return REFERENCE.test(reference) ? reference : null;
}

/** { thickness } (metres) or { why } once the server has read the picked solid; null before and for every other panel. */
export function useSheetMeasure(cls, values, currentSource, sourcePath) {
  const reference = measuredReference(cls, values);
  const [measured, setMeasured] = useState(null);
  useEffect(() => {
    setMeasured(null);
    if (!reference || !sourcePath || !currentSource) return undefined;
    let source = '';
    try { source = currentSource() || ''; } catch { return undefined; }
    if (!source) return undefined;
    let gone = false;
    const timer = setTimeout(() => {     // a pick changed quickly again: ask once it has settled
      api('/api/library/sheet-measure', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source, reference }) })
        .then(result => { if (!gone) setMeasured(result && (Number.isFinite(result.thickness) || result.why) ? result : null); })
        .catch(() => {});
    }, 250);
    return () => { gone = true; clearTimeout(timer); };
  }, [reference, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  return measured;
}
