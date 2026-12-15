// What the Line list check shows of the server's comparison (studio/line_list.py): rows of [line, what, status, list, model, detail].
export const shownRows = found => (found?.rows || []).map(([line, what, status, list, model, detail]) => ({ line, what: what === 'all' ? '' : what, status, list: String(list ?? ''), model: String(model ?? ''),
  result: status === 'ok' ? 'As in the list' : `${detail.charAt(0).toUpperCase()}${detail.slice(1)}` }));

export function lineListSummary(found) {
  if (!found?.kept) return 'No line list is kept with this model yet.';
  const lines = `${found.lines} ${found.lines === 1 ? 'line' : 'lines'} in ${found.kept}.`;
  if (found.problem) return `${lines} ${found.problem}`;
  const wrong = (found.rows || []).filter(row => row[2] !== 'ok').length;
  return `${lines} ${wrong ? `${wrong} ${wrong === 1 ? 'difference' : 'differences'} with the model.` : 'The model agrees with it.'}`;
}
