// Proposals that wait for a person, per library file: the pill beside the file ("2 proposals") and the sum on a closed folder.
// The server sends { files: { "<source path>": { count, newest } } } (GET /api/harness/runs/waiting).

/** "1 proposal", "2 proposals"; '' when none waits. */
export const proposalText = count => (count > 0 ? `${count} proposal${count === 1 ? '' : 's'}` : '');

/** How many wait on files inside a folder (its path without a trailing slash). */
export function waitingIn(files, folder) {
  if (!folder) return 0;
  let sum = 0;
  for (const [path, row] of Object.entries(files || {})) if (path.startsWith(`${folder}/`)) sum += row.count || 0;
  return sum;
}

/** The command that opens Agentic > Proposals on the newest of them. */
export const openAction = row => `agentic:proposals${row?.newest ? `:run=${row.newest}` : ''}`;
