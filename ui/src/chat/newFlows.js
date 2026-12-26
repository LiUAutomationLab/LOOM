// /part, /assembly and /document (request item 29): the Chat opens the app's own flows for something new, with the words filled in.
// Nothing is made here: /part and /assembly open File > New MT file on its Part or Assembly tile (App.jsx listens for mt-new-file),
// /document opens the Documents workspace's New document window (DocumentsWorkspace.jsx Library), where any type is chosen. The person confirms there.
// Pure apart from the events it fires, so it is tested without a browser (ui/test-chat-new-commands.mjs).

const STOP = new Set(['a', 'an', 'the']);

// A file name from a description: "a light bracket for a 20 mm tube" is LightBracketFor20MmTube. Letters and digits only, starting
// with a letter, at most `max` characters; '' when the words give none.
export function camelName(description = '', max = 40) {
  const words = String(description).normalize('NFKD').replace(/[\u0300-\u036f]/g, '').split(/[^A-Za-z0-9]+/).filter(word => word && !STOP.has(word.toLowerCase()));
  while (words.length && /^\d/.test(words[0])) words.shift();
  let name = '';
  for (const word of words) {
    const next = name + word[0].toUpperCase() + word.slice(1);
    if (next.length > max) break;
    name = next;
  }
  return name;
}

// A starter's source with the description as its one-line summary (the about summary the dialog's code holds).
export function withSummary(source = '', summary = '') {
  const text = String(summary).trim().replace(/\s+/g, ' ');
  if (!text) return source;
  const sentence = text[0].toUpperCase() + text.slice(1) + (/[.!?]$/.test(text) ? '' : '.');
  const quoted = sentence.replace(/[\\"]/g, mark => `\\${mark}`);
  return source.replace(/((?:about|naturalLanguage)\s*\{\s*summary\s*)"(?:[^"\\]|\\.)*"/, (_, head) => `${head}"${quoted}"`);
}

const fireEvent = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

// /part and /assembly: the New MT file dialog on that tile, the name box holding a name made from the words and the summary holding them.
export function openNewFile(kind, description = '', fire = fireEvent) {
  const words = String(description).trim(), name = camelName(words), label = kind === 'assembly' ? 'assembly' : 'part';
  fire('mt-new-file', { starter: label, name, summary: words });
  return { command: label, ok: true, title: `The New MT file dialog is open on ${label === 'part' ? 'Part' : 'Assembly'}`,
    lines: [words ? `Its name is ${name || 'the one suggested'}${name ? '.mt' : ''} and its summary “${words}”. Change either, then Create MT file.` : 'Choose a name, then Create MT file.',
      'Nothing is made until you press Create MT file.'] };
}

// What /document left for the Documents workspace, read once by its Library page when it shows (the workspace may not be open yet).
let pendingDocument = null;
export function takeNewDocument(now = Date.now()) {
  const pending = pendingDocument; pendingDocument = null;
  return pending && now - pending.at < 60000 ? pending : null;
}

// /document: the Documents workspace's New document window for the open model's project, its name made from the words.
export function openNewDocument(description = '', { sourcePath = '', project = '' } = {}, fire = fireEvent) {
  if (!sourcePath) return { command: 'document', ok: false, title: 'Open a model first: a new document belongs to the open model\'s project.', lines: ['Open a model, then type /document and what the document is about.'] };
  if (!project) return { command: 'document', ok: false, title: 'Only a model in a User Library project has documents.', lines: ['Open a model of a project, then type /document again.'] };
  const words = String(description).trim(), name = camelName(words);
  pendingDocument = { name, description: words, at: Date.now() };
  try { window.localStorage.setItem('mt-docs.page', 'library'); } catch { /* the event below still shows it */ }
  fire('mt-workspace-change', { space: 'documents' });
  fire('mt-docs', { page: 'library', command: 'new', at: Date.now() });
  return { command: 'document', ok: true, title: 'New document is open in Documents', open: { label: 'Open Documents', action: 'docs:library' },
    lines: [words ? `Its name is ${name || 'yours to choose'}, for “${words}”. Change it, choose the type, then Create.` : 'Type its name, choose the type, then Create.',
      `It goes in User Library/${project}/Documents. Nothing is written until you press Create.`] };
}
