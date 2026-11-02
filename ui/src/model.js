import { hydrateWorkspace } from './workspaceTransport.js';

export const GEOMETRY_TYPES = [
  'GeometricAssembly', 'GeometricRegion', 'CrossSection', 'Profile',
  'Surface', 'Curve', 'Line', 'Circle', 'Arc', 'Spline',
  'Plane', 'Axis', 'Point', 'Direction',
];
export const RELATION_TYPES = [
  'DefinedBy', 'BoundedBy', 'OrderedMember', 'SupportedBy',
  'StartPoint', 'EndPoint', 'CenterPoint', 'LiesOn', 'References',
];
export const BINDING_ROLES = [
  'Start', 'End', 'Center', 'Direction', 'Boundary', 'Support',
  'MeasuredObject', 'First', 'Second',
];
export const MEASUREMENT_KINDS = [
  'Distance', 'ProjectedDistance', 'Radius', 'Diameter',
  'Angle', 'Count', 'Ratio', 'Scalar',
];
export const PHYSICAL_RELATIONS = ['AttachedTo', 'ContainedIn', 'AdjacentTo', 'AlignedWith'];
export const PARAMETER_TYPES = ['Length', 'Angle', 'Ratio', 'Integer', 'Boolean', 'Real'];

export const slug = (value) => String(value || 'item')
  .toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'item';

export function uniqueId(base, collections) {
  const used = new Set(collections.flat().map((item) => item.id));
  let candidate = slug(base);
  let index = 2;
  while (used.has(candidate)) candidate = `${slug(base)}_${index++}`;
  return candidate;
}

export async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', 'X-MT-Transport':'shared-workspace-v1', ...(options.headers || {}) },
  });
  const value = hydrateWorkspace(await response.json());
  if (!response.ok) {
    const message = value.problems?.join('\n') || value.error || `Request failed (${response.status})`;
    const error = new Error(message);
    error.problems = value.problems;
    throw error;
  }
  return value;
}
