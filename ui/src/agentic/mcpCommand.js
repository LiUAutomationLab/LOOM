// A server's program line as a person types it, and back (audit AW-029): "C:\Program Files\nodejs\npx.cmd" my-server keeps the quoted path
// whole instead of splitting it at its spaces. A url is a url.
export function splitCommand(text) {
  const parts = [];
  for (const match of String(text || '').matchAll(/"([^"]*)"|'([^']*)'|(\S+)/g)) parts.push(match[1] ?? match[2] ?? match[3]);
  return parts.filter(part => part !== '');
}

export const joinCommand = command => (command || []).map(part => /\s/.test(part) ? `"${part}"` : part).join(' ');

export const isUrl = text => /^https?:\/\//.test(String(text || '').trim());

// What a person typed as the server row the route takes: a url, or a program and its arguments.
const names = text => String(text || '').split(',').map(item => item.trim()).filter(Boolean);

export function serverRow(form) {
  const where = String(form.where || '').trim();
  // the names of its environment variables (a program) or headers (a url); their values are set on the card and kept outside the project (PG-027)
  const secret = names(form.secrets);
  return { label: String(form.label || '').trim() || form.id, allow: names(form.allow),
    ...(isUrl(where) ? { url: where, ...(secret.length ? { headers: secret } : {}) } : { command: splitCommand(where), ...(secret.length ? { env: secret } : {}) }) };
}
