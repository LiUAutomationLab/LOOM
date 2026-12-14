// Manage > Materials: what the Physical material and Appearance dialogs insert (P13). A material with an optional own card (density, colour,
// opacity on AssignMaterial), or an appearance on one face (FaceAppearance) or the whole part (BodyAppearance, the material stays).
const mm = value => `${Math.round(value * 1e9) / 1e6} mm`;

export function paintBindings({ material, point, solid, choice, colour, opacity, density, custom, fromMaterial, maps = {} }) {
  const see = Number(opacity), through = Number.isFinite(see) && see > 0 && see < 1 ? { opacity: String(see) } : {};
  if (material) {
    const card = custom ? { ...(Number(density) > 0 ? { density: String(Number(density)) } : {}), colour: JSON.stringify(colour), ...through } : {};
    return { class: 'Geometry.Operations.AssignMaterial', bindings: { solid, material: JSON.stringify(choice || 'Steel'), ...card } };
  }
  const paint = JSON.stringify(fromMaterial ? choice || 'Steel' : colour);
  for (const [key, path] of Object.entries(maps)) if (path.trim()) through[key] = JSON.stringify(path.trim());
  if (point) return { class: 'Geometry.Operations.FaceAppearance', bindings: { solid, at: `[Pick(${point.map(mm).join(', ')})]`, colour: paint, ...through } };
  return { class: 'Geometry.Operations.BodyAppearance', bindings: { solid, colour: paint, ...through } };
}

