// The parts of the Documents trial that need no screen: where a name found in one dropped file leads among the others, and which page a piece is on.

const same = text => String(text || '').toLowerCase().replace(/[\s_-]+/g, '');

/** Each name with where it leads: a document by its number, a part by the parts list that has it. `to` is null when no dropped file knows it, and `own` marks a part of this list itself. */
export function leads(result, files) {
  const others = files.filter(file => file.result && file.result !== result);
  return (result?.names || []).map(row => {
    const document = others.find(file => same(file.result.id) === same(row.name));
    const list = document ? null : [{ result }, ...others].find(file => (file.result.parts || []).some(part => same(part) === same(row.name)));
    return { ...row, to: document ? { file: document.key, name: document.result.id, as: 'document' } : list ? { file: list.key || null, name: list.result.id, as: 'part', own: !list.key } : null };
  });
}

/** The index of the page that holds a piece, by its id; -1 when no page has it. */
export function pageOf(pages, id) {
  return (pages || []).findIndex(page => page.pieces.some(piece => piece.id === id || (piece.rows || []).some(row => row.some(cell => cell.id === id))));
}

/** The first piece of the original that a statement says: the way back from the MT file to the page. */
export function pieceOf(pages, anchor) {
  for (const page of pages || []) for (const piece of page.pieces) {
    if (piece.unit === anchor) return piece.id;
    for (const row of piece.rows || []) for (const cell of row) if (cell.unit === anchor) return cell.id;
  }
  return '';
}

/** " · when: if the joint has a gasket · about P-118 · limit <= 7 g" after the place of a statement. A rule with no condition says so. */
export function whenLine(unit) {
  const when = unit.when?.length ? unit.when.join('; ') : unit.kind === 'requirement' ? 'not stated' : '';
  return [when && `when: ${when}`, unit.about?.length && `about ${unit.about.join(', ')}`, unit.limit && `limit ${unit.limit}`].filter(Boolean).map(text => ` · ${text}`).join('');
}

/** "Claude Opus 5.5 found 14 statements. Every one is a quote checked against the file. About $0.03." */
export function agentLine(agent) {
  if (!agent.parts) return 'This file has no running text for Claude to read, only tables or headings. Nothing was sent.';
  const price = agent.dollars === null ? '' : agent.dollars < 0.01 ? ' Less than $0.01.' : ` About $${agent.dollars.toFixed(2)}.`;
  return `${agent.label} found ${agent.found} statement${agent.found === 1 ? '' : 's'}${agent.refused ? `, and ${agent.refused} more ${agent.refused === 1 ? 'was' : 'were'} refused` : ''}. Every one is a quote checked against the file.${price}`;
}

/** "Verification record · 3 gaps", or what is happening to the file now. */
export function standing(file) {
  if (file.error) return 'could not be read';
  if (!file.result) return file.reading ? 'reading' : 'waiting';
  const gaps = file.result.gaps.length;
  return `${file.result.sorted.kind || 'Kind not known'} · ${gaps ? `${gaps} gap${gaps === 1 ? '' : 's'}` : 'no gaps'}`;
}
