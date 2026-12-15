// Tools with one choice that decides which rows matter: Component pattern's kind (a row, round an axis, at points, along a curve, in holes). The rows of the other
// kinds are not shown, so the panel asks only for what the chosen kind reads (gap audit 2026-12-13).
const ROWS = {
  ComponentPattern: { choice: 'kind', first: 'row', kinds: {
    row: ['count', 'dx', 'dy', 'dz'], round: ['count', 'angle', 'axisAt', 'axisSolid', 'axis', 'centre'],
    points: ['points', 'from'], holes: ['holeAt', 'holeSolid'], curve: ['count', 'path', 'spacing', 'turnWithCurve', 'flip'] } },
};
export function rowOfOtherKind(cls, port, values = {}) {
  const table = ROWS[String(cls || '').split('.').pop()];
  if (!table) return false;
  const chosen = String(values[table.choice] ?? '').trim().replace(/^"|"$/g, '') || table.first;
  return !(table.kinds[chosen] || []).includes(port) && Object.values(table.kinds).some(ports => ports.includes(port));
}
