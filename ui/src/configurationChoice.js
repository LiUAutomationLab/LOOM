// Where a size changed on the model goes when the file has configurations (dimensioning audit 2026-12-13, DM-083). Pure.
// A size a parameter gives can differ between configurations; every other size is the same in all of them, so it needs no choice.
export function configurationChoice(row, configurations = []) {
  if (!row?.parameter || !configurations.length) return null;
  const own = configurations.filter(item => item.values?.[row.parameter] !== undefined).map(item => item.name);
  return { own, options: [['', 'The model now'], ['all', 'The model and all configurations'], ...configurations.map(item => [`c:${item.name}`, `Only ${item.name}`])],
    note: own.length ? `${own.length === 1 ? `${own[0]} keeps its` : `${own.length} configurations keep their`} own value.` : '' };
}
// What parameter.edit is given for the choice made.
export const choiceParams = where => (where === 'all' ? { configurations: 'all' } : String(where || '').startsWith('c:') ? { configurations: [where.slice(2)], model: false } : {});
