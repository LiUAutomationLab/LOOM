// A layout kept in the model file (FileLayoutBar.jsx): which file and layout an answer belongs to, and what opening such a file does under the
// person's "A file's own layout" setting. Pure, for the tests.
const stable = value => (value && typeof value === 'object' ? `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${stable(value[key])}`).join(',')}}` : JSON.stringify(value));   // the server sorts the keys it keeps
export const fileLayoutKey = (path, layout) => (path && layout?.name ? `${path}|${layout.name}|${stable(layout.snapshot || {})}` : '');

// 'none' (no layout, already answered, or Never), 'apply' (Always) or 'ask' (the quiet bar).
export function fileLayoutStep(choice, key, answered) {
  if (!key || answered.has(key) || choice === 'never') return 'none';
  return choice === 'always' ? 'apply' : 'ask';
}
