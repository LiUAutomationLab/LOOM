// Text put into the open file's draft from elsewhere (a part the Chat built, a proposal) keeps the open file's class name. The Chat builds a
// part as a class of its own (`MT Small_Box {`); put into NewModel.mt as it was, the draft declared another class and every build was
// refused: "Rename classes with a new library path; do not change their identity in place" (2026-12-07).

const HEADER = /^((?:\s*\/\/[^\n]*\n)*\s*MT\s+)([A-Za-z_]\w*)/;

// `source` with its class named after the file at `path` (a class is named after its file); unchanged when either cannot be read.
export function asClassOf(source, path) {
  const name = /([A-Za-z_]\w*)\.mt$/i.exec(path || '')?.[1];
  if (!name || typeof source !== 'string' || !HEADER.test(source)) return source;
  return source.replace(HEADER, (whole, head) => head + name);
}

// The class name the text declares, or '' when it has no header.
export const classOf = source => (typeof source === 'string' && HEADER.exec(source)?.[2]) || '';
