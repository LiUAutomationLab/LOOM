import React from 'react';
import { BaseEdge } from '@xyflow/react';

export default function LibraryCurveEdge({ id, data, markerEnd, selected }) {
  const route = data?.route;
  if (!route) return null;
  const { source, target, sourceParent, targetParent, sourceRadius, targetRadius,
    kind, count, showLabels, dimmed } = route;
  const dx = target.x - source.x, dy = target.y - source.y;
  const length = Math.max(1, Math.hypot(dx, dy));
  const ux = dx / length, uy = dy / length;
  const start = { x: source.x + ux * sourceRadius, y: source.y + uy * sourceRadius };
  const end = { x: target.x - ux * targetRadius, y: target.y - uy * targetRadius };
  // Reference curves pass through the vicinity of their classification parents.
  // Nearby links therefore bundle instead of taking arbitrary alternating bends.
  const pull = (point, anchor, factor) => ({ x: point.x + (anchor.x - point.x) * factor,
    y: point.y + (anchor.y - point.y) * factor });
  const control1 = kind === 'use' && sourceParent
    ? pull(start, sourceParent, 0.68) : pull(start, end, 0.3);
  const control2 = kind === 'use' && targetParent
    ? pull(end, targetParent, 0.68) : pull(end, start, 0.3);
  const path = `M ${start.x},${start.y} C ${control1.x},${control1.y} ${control2.x},${control2.y} ${end.x},${end.y}`;
  const labelX = (start.x + 3 * control1.x + 3 * control2.x + end.x) / 8;
  const labelY = (start.y + 3 * control1.y + 3 * control2.y + end.y) / 8;
  return <BaseEdge id={id} path={path} markerEnd={markerEnd}
    label={kind === 'use' && count > 1 && (showLabels || selected) ? String(count) : undefined}
    labelX={labelX} labelY={labelY} labelShowBg
    labelBgStyle={{ fill: '#f7fafb', stroke: '#d6e3e7' }}
    labelStyle={{ fill: '#496370', fontSize: 10, fontWeight: 700 }}
    style={{ strokeWidth: kind === 'use' ? Math.min(3.4, 1.2 + Math.log1p(count) * 0.42) : 1.4,
      opacity: dimmed ? 0.1 : selected ? 0.95 : kind === 'use' ? 0.38 : 0.55 }} />;
}
