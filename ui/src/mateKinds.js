// The mate types of a Mate set (geometry_mateset.py) and its kinds list read from the MT text (Audit AS-024, 2026-12-08).
export const MATE_KINDS = ['coincident', 'distance', 'angle', 'parallel', 'perpendicular', 'tangent', 'concentric', 'insert', 'point on axis', 'flush'];

export function readKinds(expression) {
  try {
    const list = JSON.parse(String(expression || '').trim() || '[]');
    return Array.isArray(list) && list.every(item => typeof item === 'string') ? list : null;
  } catch {
    return null;
  }
}

