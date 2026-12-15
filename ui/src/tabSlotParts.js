// Tab and slot between two part files, used in an assembly: its step can be written into the two files (gap audit TR-048;
// mtstudio/studio/tab_slot_parts.py). The row is shown when both parts are files of the User Library; the server says the rest.
const partOf = (module, port) => /^\s*(\w+)\.\w+/.exec(String(module?.bindings?.[port] ?? ''))?.[1];

export function tabSlotItems(module, modules, partFile) {
  if (module?.class !== 'Geometry.SheetMetal.TabAndSlot' || module.suppressed) return [];
  const files = ['tabPart', 'slotPart'].map(port => partFile(modules.find(row => row.name === partOf(module, port)) || null));
  return files.every(Boolean) ? [{ id: 'tabSlotParts', label: 'Write into the part files' }] : [];
}
