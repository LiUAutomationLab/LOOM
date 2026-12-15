// The spools of the pipe lines in the open model (TR-114): the server writes the number on every piece (mesh.spool, studio/spool_marks.py).
const byNumber = (a, b) => a.localeCompare(b, undefined, { numeric: true });

// [{ spool, pieces: [{ id, name }] }], in the order of their numbers
export function spoolsOf(wireframe) {
  const found = new Map();
  for (const mesh of wireframe?.meshes || []) {
    if (!mesh.spool) continue;
    if (!found.has(mesh.spool)) found.set(mesh.spool, []);
    found.get(mesh.spool).push({ id: mesh.id, name: mesh.spool_piece || mesh.label || 'Piece' });
  }
  return [...found].sort((a, b) => byNumber(a[0], b[0])).map(([spool, pieces]) => ({ spool, pieces }));
}

// While the tree is searched: the spools whose number has the words, and of the others the pieces that have them
export function filterSpools(spools, query, matches) {
  if (!query) return spools;
  return spools.map(row => (matches(row.spool, query) ? row : { ...row, pieces: row.pieces.filter(piece => matches(`${row.spool} ${piece.name}`, query)) })).filter(row => row.pieces.length);
}
