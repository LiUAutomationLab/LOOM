// The pictures and text documents that stand beside a project's models (`files` in /api/library): what the Library lists and the file window shows.
// They are kept apart from the models (`entries`) all the way. No React here, so the rules are tested without a browser.

export const fileUrl = path => `/api/library/file?path=${encodeURIComponent(path)}`;
export const folderOf = path => path.split('/').slice(0, -1).join('/');
export const fileTitle = file => file.name.replace(/\.[^.]+$/, '');

/** The files put into the library tree, each in its folder; `needle` keeps only the ones a search asks for. Folders are named as the tree names them. */
export function placeFiles(root, files, needle = '') {
  for (const file of files || []) {
    if (needle && !file.path.slice('User Library/'.length).toLowerCase().includes(needle)) continue;
    let branch = root;
    const parts = file.path.split('/').slice(0, -1);
    parts.forEach((part, index) => {
      const name = index === 0 ? part : part.replace(/^\d+/, '');
      branch.children[name] ||= { children: {}, entries: [] };
      branch = branch.children[name];
      branch.folderPath = parts.slice(0, index + 1).join('/');
    });
    (branch.files ||= []).push(file);
  }
  return root;
}

/** What each folder holds that the Models list leaves out (`elsewhere` in /api/library), its subfolders' too: { folder: number of files }. */
export function countElsewhere(elsewhere = {}) {
  const counts = {};
  for (const [folder, { documents = 0, other = 0 }] of Object.entries(elsewhere)) {
    const parts = folder.split('/');
    for (let index = 1; index <= parts.length; index += 1) { const key = parts.slice(0, index).join('/'); counts[key] = (counts[key] || 0) + documents + other; }
  }
  return counts;
}

/** The pictures of the same folder, in the order the Library lists them: what Next and Previous go through. */
export const picturesBeside = (file, files) => (file.kind !== 'picture' ? [] : files.filter(row => row.kind === 'picture' && folderOf(row.path) === folderOf(file.path)));

/** A link or picture address in a text document, as a library path ("../Pictures/a.jpg" in Docs/x.md); null when it leads out of the library or to the web. */
export function pathBeside(document, target) {
  let text = String(target || '').trim().replace(/^<(.*)>$/, '$1').split('#')[0];
  if (!text || /^[a-z][a-z\d+.-]*:/i.test(text) || text.startsWith('/')) return null;
  try { text = decodeURIComponent(text); } catch { /* as it is written */ }
  const parts = folderOf(document).split('/');
  for (const part of text.split('/')) {
    if (part === '..') { if (parts.length < 2) return null; parts.pop(); } else if (part && part !== '.') parts.push(part);
  }
  return parts[0] === 'User Library' && parts.length > 2 ? parts.join('/') : null;
}

// The reader of text documents (chat/chatMarkdown.js) makes links of web addresses only. A document's own links and pictures are handed to it as
// addresses of a made-up site, and the file window turns those back into buttons and pictures; nothing is ever asked of that site.
const HERE = 'https://library.invalid/';
const address = (kind, path) => `${HERE}${kind}/${encodeURIComponent(path).replace(/[()]/g, mark => `%${mark.charCodeAt(0).toString(16)}`)}`;
export function localLink(href) {
  const match = String(href || '').startsWith(HERE) && /^(picture|file)\/(.+)$/.exec(href.slice(HERE.length));
  return match ? { kind: match[1], path: decodeURIComponent(match[2]) } : null;
}

const LINK = /(!?)\[([^\]\n]*)\]\((<[^>\n]+>|[^\s)]+)(?:\s+"[^"]*")?\)/g;
// A line of running text, not the start of something of its own (a heading, a list, a table, a quote, code)
const RUNNING = line => Boolean(line?.trim()) && !/^\s*(```|#{1,6}\s|[-*•+]\s|\d+[.)]\s|>)/.test(line) && !line.includes('|');

/** A text document ready to read: links and pictures beside it point into the library, a web picture becomes a link (nothing is fetched from the web),
 *  and <br> is a space. A paragraph written over several lines is one again (two spaces at the end of a line still break it). Lines of code are
 *  left as they are. */
export function readable(text, document) {
  let code = false, running = false;   // running: the line before was running text that goes on
  const out = [];
  for (const line of String(text).split(/\r?\n/)) {
    const fence = /^\s*```/.test(line);
    if (fence) code = !code;
    if (fence || code) { out.push(line); running = false; continue; }
    const ready = line.replace(/<br\s*\/?>/gi, ' ').replace(LINK, (whole, picture, label, target) => {
      const path = pathBeside(document, target), shown = picture && /\.(jpe?g|png)$/i.test(path || '');
      if (path) return `[${(label || path.split('/').pop()).slice(0, 190)}](${address(shown ? 'picture' : 'file', path)})`;
      return picture ? `[${label || 'picture'}](${target})` : whole;
    });
    if (running && RUNNING(line)) out[out.length - 1] += ` ${ready.trim()}`; else out.push(ready);
    running = RUNNING(line) && !/ {2}$/.test(line);
  }
  return out.join('\n');
}
