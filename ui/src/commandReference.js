// The command reference: every command of the app with its values, for a searchable page. The data is the server's: `commands.list` (the commands the studio runs,
// with their parameters) and `module.catalog` (every insertable feature class with its inputs and defaults).

const valueText = row => `${row.name}${row.required && !row.default ? '*' : ''}: ${row.type || 'value'}${row.default !== undefined && row.default !== null && row.default !== '' ? ` = ${String(row.default).replace(/^"|"$/g, '')}` : ''}`;

// Rows { id, name, kind: 'Feature' | 'Studio', group, summary, values: ['profile*: Profile', 'distance: Length = 1 m'] }.
export function buildReference({ commands = [], catalog = [], keys = {} } = {}) {
  const features = catalog.map(row => ({
    id: row.class, name: row.name || String(row.class).split('.').pop(), kind: 'Feature', group: row.group || '', summary: row.summary || '',
    values: (row.inputs || []).map(valueText), outputs: (row.outputs || []).map(output => `${output.name}: ${output.type}`), key: keys[row.class] || '',
  }));
  const studio = commands.map(row => ({
    id: row.id, name: row.id, kind: 'Studio', group: String(row.id).split('.')[0], summary: row.summary || '',
    values: String(row.params || '').split(';').map(part => part.trim()).filter(Boolean), outputs: [], key: '',
  }));
  return [...features, ...studio];
}

// Rows whose name, group, summary or values contain every word typed; the name matches rank first.
export function filterReference(rows = [], query = '', kind = 'All') {
  const words = String(query).toLowerCase().split(/\s+/).filter(Boolean);
  const scored = [];
  for (const row of rows) {
    if (kind !== 'All' && row.kind !== kind) continue;
    const name = `${row.name} ${row.id}`.toLowerCase(), rest = `${row.group} ${row.summary} ${row.values.join(' ')} ${row.key}`.toLowerCase();
    if (!words.every(word => name.includes(word) || rest.includes(word))) continue;
    scored.push({ row, score: words.reduce((sum, word) => sum + (name.startsWith(word) ? 3 : name.includes(word) ? 2 : 0), 0) });
  }
  return scored.sort((a, b) => b.score - a.score).map(item => item.row);
}
