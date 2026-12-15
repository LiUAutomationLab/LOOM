// DWG drawings (SK-121): the Studio turns them into DXF with LibreDWG, when the person has it; its reply says what to do when not.

// By its name, or by how every DWG starts: AC and four digits (a DXF is text that starts with 0 and SECTION)
export const isDwg = (name, bytes = []) => /\.dwg$/i.test(String(name || '')) || /^AC\d{4}$/.test(String.fromCharCode(...bytes));

/** The DXF text of a DWG file. */
export async function readDwg(file, send = fetch) {
  const reply = await send('/api/library/dwg', { method: 'POST', headers: { 'X-MT-Transport': 'shared-workspace-v1' }, body: file });
  const found = await reply.json().catch(() => ({}));
  if (!reply.ok || !found.text) throw new Error(found.error || 'The DWG file could not be read.');
  return found.text;
}
