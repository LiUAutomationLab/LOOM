// The ribbon tabs of the enabled plugins (GET /api/plugins `ribbon`, studio_plugins.ribbon), in the shape the Ribbon draws. Each plugin's tab sits at the
// end of its own workspace's tabs, marked with a plug (option 3A of docs/proposals/plugins-ui-proposals.html). A button carries `class` (insert it:
// the class is in the library's catalog once the plugin is on) or `command` (a registered plugin command, run with the inputs it asks for).
// Pure: the catalog and the listing are handed in.

export function pluginTabs(ribbon = [], catalog = []) {
  const known = new Map(catalog.map(row => [row.class, row]));
  return (Array.isArray(ribbon) ? ribbon : []).filter(tab => tab && typeof tab.id === 'string' && Array.isArray(tab.buttons)).map(tab => ({
    id: tab.id, label: tab.label, plugin: tab.plugin_name || tab.plugin, workspace: tab.workspace || 'design',
    panels: [{
      label: tab.panel || 'Plugin', plugin: tab.plugin_name || tab.plugin,
      commands: tab.buttons.map(button => button.command
        ? { label: button.label, icon: button.icon, tip: button.tip || button.description || '', pluginCommand: button.command, inputs: Array.isArray(button.inputs) ? button.inputs : [], description: button.description || '' }
        : { label: button.label, icon: button.icon, tip: button.tip || '', class: button.class, entry: known.get(button.class), planned: !known.has(button.class) }),
    }],
  }));
}

// The tabs of one workspace: the plugin tabs whose workspace it is.
export const pluginTabsFor = (tabs, space) => tabs.filter(tab => tab.workspace === space);

// The values a plugin command runs with: what was typed, else the input's default. Empty ones are left out (the command says what it misses).
export function pluginCommandValues(inputs = [], typed = {}) {
  const values = {};
  for (const input of inputs) {
    const text = String(typed[input.name] ?? input.default ?? '').trim();
    if (text) values[input.name] = text;
  }
  return values;
}
