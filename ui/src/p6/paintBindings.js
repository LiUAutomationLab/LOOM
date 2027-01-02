// Manage > Materials: what the Physical material and Appearance dialogs insert (P13). A material with an optional own card (density, colour,
// opacity on AssignMaterial), or an appearance on one face (FaceAppearance) or the whole part (BodyAppearance, the material stays).
const mm = value => `${Math.round(value * 1e9) / 1e6} mm`;

// What the Part list offers: the features that make one solid (a plane, a point or a sketch is not a part: P1 stood here, 2026-12-13). A class nobody
// describes stays in: leaving out a real part is worse.
export function paintableModules(modules = [], catalog = []) {
  const outputs = new Map((catalog || []).map(row => [row.class, row.outputs]));
  return (modules || []).filter(row => {
    if (row.suppressed || !row.class) return false;
    const made = row.outputs || outputs.get(row.class);
    return !made || made.some(output => output.type === 'Solid');
  });
}

export function paintBindings({ material, point, solid, choice, colour, opacity, density, custom, fromMaterial, maps = {}, finish = '', keepColour = false }) {
  const see = Number(opacity), through = Number.isFinite(see) && see > 0 && see < 1 ? { opacity: String(see) } : {};
  if (material) {
    const card = custom ? { ...(Number(density) > 0 ? { density: String(Number(density)) } : {}), colour: JSON.stringify(colour), ...through } : {};
    return { class: 'Geometry.Operations.AssignMaterial', bindings: { solid, material: JSON.stringify(choice || 'Steel'), ...card } };
  }
  const paint = JSON.stringify(fromMaterial ? choice || 'Steel' : colour);
  for (const [key, path] of Object.entries(maps)) if (path.trim()) through[key] = JSON.stringify(path.trim());
  if (point) return { class: 'Geometry.Operations.FaceAppearance', bindings: { solid, at: `[Pick(${point.map(mm).join(', ')})]`, colour: finish && keepColour ? '""' : paint, ...through, ...(finish ? { finish: JSON.stringify(finish) } : {}) } };
  return { class: 'Geometry.Operations.BodyAppearance', bindings: { solid, colour: paint, ...through } };
}

