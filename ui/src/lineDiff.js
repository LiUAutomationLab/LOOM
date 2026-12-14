// Which lines of `text` differ from the saved `base`, for the change bars in the editor gutter.
// Returns 0-based line numbers of the new text:
//   added     lines with no counterpart in the saved text
//   modified  lines that replace saved lines
//   removed   a line after which saved lines were deleted (-1: before the first line)
// The common start and end are skipped, then the middle is matched by longest common subsequence.
// A huge middle is reported as one modified block rather than spending time on it.
const MAX_CELLS = 4_000_000;

export function lineChanges(base, text) {
  const result = { added: new Set(), modified: new Set(), removed: new Set() };
  if (base === text) return result;
  const a = base.split('\n'), b = text.split('\n');
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let endA = a.length, endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) { endA--; endB--; }
  const midA = a.slice(start, endA), midB = b.slice(start, endB);
  const hunk = (aFrom, aTo, bFrom, bTo) => {
    const removedCount = aTo - aFrom, addedCount = bTo - bFrom, both = Math.min(removedCount, addedCount);
    for (let i = 0; i < both; i++) result.modified.add(start + bFrom + i);
    for (let i = both; i < addedCount; i++) result.added.add(start + bFrom + i);
    if (removedCount > addedCount) result.removed.add(start + bTo - 1);
  };
  if (midA.length * midB.length > MAX_CELLS) { hunk(0, midA.length, 0, midB.length); return result; }
  // longest common subsequence table, filled from the end so the walk below runs forward
  const width = midB.length + 1, table = new Uint32Array((midA.length + 1) * width);
  for (let i = midA.length - 1; i >= 0; i--) for (let j = midB.length - 1; j >= 0; j--) {
    table[i * width + j] = midA[i] === midB[j] ? table[(i + 1) * width + j + 1] + 1 : Math.max(table[(i + 1) * width + j], table[i * width + j + 1]);
  }
  let i = 0, j = 0, gapA = 0, gapB = 0;
  while (i < midA.length && j < midB.length) {
    if (midA[i] === midB[j]) { if (i > gapA || j > gapB) hunk(gapA, i, gapB, j); i++; j++; gapA = i; gapB = j; }
    else if (table[(i + 1) * width + j] >= table[i * width + j + 1]) i++;
    else j++;
  }
  if (midA.length > gapA || midB.length > gapB) hunk(gapA, midA.length, gapB, midB.length);
  return result;
}
