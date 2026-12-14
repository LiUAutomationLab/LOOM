// The node editor's type rules come from the server (mt_graph_connect.port_rules) with every workspace.
// This module only holds the latest copy; it never decides a rule of its own. Until a workspace has
// arrived nothing is compatible except an exact match, so a wire can never be accepted on a guess.
let rules = null;

export function setPortRules(next) {
  if (next && typeof next === 'object') rules = next;
}

export const portRules = () => rules;

const canonical = type => rules?.aliases?.[type] || type;

export function isValueType(type) {
  if (!type) return false;
  if (type.startsWith('List<')) return true;
  return (rules?.value_types || []).includes(canonical(type));
}

// Same as mt_port_types.compatible: exact, Integer/Ratio widen to Real, a subtype goes where its parent goes.
export function valueTypesMatch(source, target) {
  const from = canonical(source), to = canonical(target);
  if (from === to) return true;
  if ((rules?.widening?.[from] || []).includes(to)) return true;
  return (rules?.subtypes || []).some(([child, parent]) => child === from && parent === to);
}

// A recipe method's geometry slot: which object types it accepts, and what a new empty input is created as.
export const geometryInputAccepts = slotType => rules?.geometry_inputs?.[slotType] || [slotType];
export const geometryInputObjectType = slotType => rules?.geometry_input_object?.[slotType] || slotType;
