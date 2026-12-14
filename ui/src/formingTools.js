// The forming-tools drawer's logic (FormingToolsDrawer.jsx), kept apart so it can be tested without a browser.

export const CATALOGUE_CLASS = 'Geometry.SheetMetal.FormingToolCatalogue';

// The rows that match the filter (every word in the name, kind or sizes), grouped in the catalogue's order.
export function groupTools(tools, filter) {
  const words = String(filter || '').toLowerCase().split(/\s+/).filter(Boolean);
  const groups = [];
  for (const tool of tools || []) {
    const text = `${tool.name} ${tool.category} ${tool.sizes || ''}`.toLowerCase();
    if (!words.every(word => text.includes(word))) continue;
    let group = groups.find(item => item.category === tool.category);
    if (!group) { group = { category: tool.category, tools: [] }; groups.push(group); }
    group.tools.push(tool);
  }
  return groups;
}

// What the feature panel opens with: the tool's name as an MT string literal.
export const toolBindings = name => ({ tool: JSON.stringify(String(name)) });
