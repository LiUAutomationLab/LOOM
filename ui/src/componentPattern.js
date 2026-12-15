// Rigid / flexible (Assemble > Components). Component pattern and Mirror component were questions typed here; they are tools with a panel since
// 2026-12-13 (Geometry.Assembly.ComponentPattern, ComponentMirror).

// A sub-assembly is flexible when one of its inputs reads a parameter lifted for it by component.flexible: `legs.fold = inputs.legs_fold`
// (Audit AS-014, 2026-12-08). The Rigid / flexible command turns it the other way.
export function isFlexible(module) {
  const name = module?.name;
  if (!name) return false;
  return Object.entries(module.bindings || {}).some(([port, text]) => String(text ?? '').trim() === `inputs.${name}_${port}`);
}
