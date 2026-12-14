// The rows a knowledge object is on, for the marks in the Browser tree (docs/architecture/MT_KNOWLEDGE_OBJECTS.md).
// The row is the first word of each `onto`: `drilled`, `b.Mating` and `drilled.solid[top]` mark `drilled` and `b`. A part instance is marked for what it inherits from its class.
// A row is `trouble` when an object written on it has a problem that is more than an unreviewed note (a reference not held, a selector that matches nothing, a refused
// override). Objects on the whole model have no row; the group's count says them.
export function targetsOf(onto) {
  return [...new Set((onto || []).map(path => path.split('[')[0].split('.')[0]).filter(Boolean))];
}

export function knowledgeMarks(data) {
  const marks = new Map();
  if (!data) return marks;
  const trouble = new Set((data.issues || []).filter(issue => issue.object && issue.level !== 'info').map(issue => issue.object));
  const mark = name => { if (!marks.has(name)) marks.set(name, { objects: [], trouble: false }); return marks.get(name); };
  for (const object of data.objects || []) {
    for (const target of targetsOf(object.onto)) {
      const row = mark(target);
      row.objects.push({ id: object.id, kind: object.kind });
      row.trouble = row.trouble || trouble.has(object.id);
    }
  }
  for (const row of data.inherited || []) {
    const entry = mark(row.element);
    for (const object of row.objects) entry.objects.push({ id: object.id, kind: object.kind, inherited: true });
  }
  return marks;
}

// ---- the card a mark opens (KnowledgeCard.jsx) and the Inspector's list: each object on one element, as name = value, what governs it, how far it is trusted, and what is wrong with it.
const TRUST_WORDS = { written: 'written here', unreviewed: 'not reviewed', reviewed: 'reviewed', trusted: 'trusted', rejected: 'rejected' };

// Own objects first (written on this model), then what the element's part carries (grouped by the file it lives in: that file is the one an edit changes).
// -> [{ group: 'own' | 'part', file, part, rows: [{ id, kind, text, value, valueText, unit, isString, governedBy, trust, trustWord, how, author, warnings, review, inherited, file }] }]
export function cardGroups(element, data) {
  if (!data || !element) return [];
  const issues = new Map();
  for (const issue of data.issues || []) if (issue.object && issue.level !== 'info') issues.set(issue.object, [...(issues.get(issue.object) || []), issue.message]);
  const shape = (object, inherited) => {
    const valueText = object.value_text ?? (object.value == null ? '' : `${object.value}${object.unit ? ` ${object.unit}` : ''}`);
    const isString = /^"[\s\S]*"$/.test(valueText);
    const shown = isString ? valueText.slice(1, -1) : valueText;
    return { id: object.id, kind: object.kind, statement: object.statement || '', value: object.value ?? null, valueText, editable: object.kind !== 'noteset',
      text: object.value != null ? `${shown}${isString || !object.unit || valueText.includes(object.unit) ? '' : ` ${object.unit}`}` : (object.statement || object.ref || ''),
      isString, governedBy: object.links?.governedBy || [], trust: object.trust, trustWord: TRUST_WORDS[object.trust] || object.trust || '',
      how: object.source?.how || '', author: object.source?.author || '', recorded: object.source?.recorded || '', review: object.review || '',
      warnings: [...(object.unresolved || []), ...(inherited ? [] : issues.get(object.id) || [])], inherited, file: inherited ? object.defined_in : null };
  };
  const groups = [];
  const own = (data.objects || []).filter(object => targetsOf(object.onto).includes(element)).map(object => shape(object, false));
  if (own.length) groups.push({ group: 'own', file: null, part: '', rows: own });
  const row = (data.inherited || []).find(item => item.element === element);
  const byFile = new Map();
  for (const object of row?.objects || []) { if (!byFile.has(object.defined_in)) byFile.set(object.defined_in, []); byFile.get(object.defined_in).push(shape(object, true)); }
  for (const [file, rows] of byFile) groups.push({ group: 'part', file, part: file.split('/').pop().replace(/\.mt$/, ''), rows });
  return groups;
}

// The value as MT reads it back: a string that was written quoted stays quoted.
export const valueExpression = (typed, row) => (row.isString ? `"${String(typed).replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"` : String(typed).trim());

// The command that edits or reviews one object: its own model through knowledge.*, a part's file through knowledge.edit_in.
export function cardCommand(row, change) {
  const inherited = Boolean(row.inherited && row.file);
  if (change.review) return inherited ? ['knowledge.edit_in', { file: row.file, id: row.id, action: 'review', state: change.review }] : ['knowledge.review', { id: row.id, state: change.review }];
  const changes = change.value !== undefined ? { value: valueExpression(change.value, row) } : { statement: String(change.statement ?? '') };
  return inherited ? ['knowledge.edit_in', { file: row.file, id: row.id, action: 'edit', changes }] : ['knowledge.edit', { id: row.id, ...changes }];
}

export const canReview = row => row.editable && !['reviewed', 'trusted'].includes(row.trust) && row.trust !== 'written';
