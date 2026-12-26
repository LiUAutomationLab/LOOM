// Downloading a file the server builds (STEP, STL, drawing, bill of materials), with a message at each step.
// The pure helpers are tested alone; `downloadFile` does the fetch and the browser save.

export function filenameFrom(disposition, fallback) {
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition || '');
  if (!match) return fallback;
  try { return decodeURIComponent(match[1]).trim() || fallback; } catch { return match[1].trim() || fallback; }
}

export function sizeLabel(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

// The reason an export failed, in words: the server's own message when it sent one.
export async function failureReason(response) {
  try {
    const text = await response.text();
    try { const parsed = JSON.parse(text); if (parsed?.error) return String(parsed.error); } catch { /* not JSON */ }
    if (text.trim() && text.length < 300) return text.trim();
  } catch { /* no body */ }
  return `the server answered ${response.status}`;
}

// What to tell the user once the file is saved. A warning or skipped parts from the server are added, so a partial export is not silent.
export function savedMessage(name, bytes, headers) {
  const size = sizeLabel(bytes);
  const skipped = Number(headers.get('X-Export-Skipped')) || 0, warning = headers.get('X-Export-Warning');
  return `Saved ${name}${size ? ` (${size})` : ''}.${skipped ? ` ${skipped} part${skipped === 1 ? ' was' : 's were'} skipped.` : ''}${warning ? ` ${warning}` : ''}`;
}

export async function downloadFile(url, fallbackName, { notify, fail, fetcher = fetch, save = saveBlob }) {
  notify(`Preparing ${fallbackName}…`);
  // the first export of a model builds it first (seconds): say so while it runs, with the time so far (audit PRD-048)
  const started = Date.now();
  const ticking = typeof setInterval === 'function' ? setInterval(() => notify(`Building the model for ${fallbackName}… ${Math.round((Date.now() - started) / 1000)} s`), 2000) : null;
  try {
    const response = await Promise.resolve().then(() => fetcher(url)).finally(() => { if (ticking) clearInterval(ticking); });
    if (!response.ok) { fail(`Could not export ${fallbackName}: ${await failureReason(response)}.`); return false; }
    const blob = await response.blob();
    const name = filenameFrom(response.headers.get('Content-Disposition'), fallbackName);
    save(blob, name);
    notify(savedMessage(name, blob.size, response.headers));
    return true;
  } catch (error) {
    fail(`Could not export ${fallbackName}: ${error?.message || 'the server did not answer'}.`);
    return false;
  }
}

function saveBlob(blob, name) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}

// An export is built from the saved file. With unsaved changes on screen the person must hear that the file does not hold them (audit EXC-010).
export function exportNotice(notify, unsaved) {
  return message => notify(unsaved && /^Saved /.test(message) ? `${message} It is the saved file: your unsaved changes are not in it (Ctrl+S, then export again).` : message);
}
