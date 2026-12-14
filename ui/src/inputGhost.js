// Which of a panel's inputs are drawn faded while it is open (2026-11-24): a surface (Thicken's), and curves and profiles (a loft's sections,
// a sweep's path), which are not drawn at all unless they are model outputs. Solids are left out: they are drawn already, or the feature's
// own preview takes their place. Each value is a reference (`r1.profile`) or a list of them (`[r1.profile, r2.profile]`).
const SHOWN = new Set(['Surface', 'Curve', 'ClosedProfile', 'OpenProfile', 'Profile', 'Line', 'Path', 'Polyline', 'Spline']);
const REFERENCE = /^[A-Za-z_]\w*\.[A-Za-z_]\w*$/;
const LIMIT = 24;

const elementType = type => /^List<(.+)>$/.exec(String(type || ''))?.[1] || String(type || '');

export function ghostInputs(rows = [], values = {}) {
  const items = [];
  for (const row of rows) {
    const type = elementType(row.type);
    if (!SHOWN.has(type)) continue;
    const text = String(values[row.name] ?? '').trim();
    const parts = /^\[.*\]$/s.test(text) ? text.slice(1, -1).split(',') : [text];
    for (const part of parts.map(item => item.trim())) {
      if (REFERENCE.test(part) && !items.some(item => item.reference === part)) items.push({ reference: part, type });
    }
  }
  return items.slice(0, LIMIT);
}

// A key that changes only when the inputs do, for the effect that asks the server
export const ghostKey = items => items.map(item => `${item.type}:${item.reference}`).join('|');
