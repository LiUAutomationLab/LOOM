// File > Open (Ctrl+O) and dropping .mt files on the window. The browser hands over the text, never a path, so the server
// (studio_open_file.py) opens the library file that already holds the same text, or copies the file into a new User Library
// project and opens the copy. Other .mt files picked or dropped with it are its classes and go with the project's parts.
import { api } from './model.js';
import { supported } from './originalFiles.js';

const isMt = name => /\.mt$/i.test(name || '');
const classOf = text => (/^﻿?\s*MT\s+([A-Za-z_]\w*)/m.exec(text || '') || [])[1] || '';

// The file chooser, with several files allowed (the model and its classes). In Chrome and Edge it is the browser's own file picker, which hands over
// a handle for each file (originalFiles.js: a save can then write the original); elsewhere a plain file input, which gives the text only.
export async function chooseMtFiles() {
  if (supported()) {
    try {
      const handles = await globalThis.showOpenFilePicker({ multiple: true, types: [{ description: 'MT and STEP files', accept: { 'text/plain': ['.mt'], 'model/step': ['.step', '.stp'] } }] });
      return await Promise.all(handles.map(async handle => ({ file: await handle.getFile(), path: handle.name, handle })));
    } catch (failure) { if (failure?.name === 'AbortError') return []; /* anything else: the ordinary chooser below */ }
  }
  return new Promise(resolve => {
    const input = Object.assign(document.createElement('input'), { type: 'file', accept: '.mt,.step,.stp', multiple: true });
    input.style.display = 'none';
    input.addEventListener('change', () => { resolve([...(input.files || [])].map(file => ({ file, path: file.name }))); input.remove(); }, { once: true });
    input.addEventListener('cancel', () => { resolve([]); input.remove(); }, { once: true });
    document.body.append(input); input.click();
  });
}

const fileOf = entry => new Promise((resolve, reject) => entry.file(resolve, reject));
const childrenOf = folder => new Promise((resolve, reject) => {
  const reader = folder.createReader(), all = [];
  const more = () => reader.readEntries(batch => { if (!batch.length) resolve(all); else { all.push(...batch); more(); } }, reject);
  more();
});
async function walk(entry, into, depth = 0) {
  if (entry.isFile) { if (isMt(entry.name)) into.push({ file: await fileOf(entry), path: entry.fullPath.replace(/^\//, '') }); return; }
  if (entry.isDirectory && depth < 4) for (const child of await childrenOf(entry)) await walk(child, into, depth + 1);
}

// What was dropped: .mt files, and the .mt files inside dropped folders (a project folder with its library/). Other files are counted, not read.
export async function filesFromDrop(transfer) {
  const found = [], items = [...(transfer?.items || [])].filter(item => item.kind === 'file');
  let other = 0;
  // an item can only be read during the drop itself, so the entry and the file handle (a dropped file can be linked to its original) are asked for at once
  const pairs = items.map(item => ({ entry: item.webkitGetAsEntry?.(), handle: typeof item.getAsFileSystemHandle === 'function' ? item.getAsFileSystemHandle().catch(() => null) : null })).filter(pair => pair.entry);
  if (pairs.length) for (const { entry, handle } of pairs) {
    if (entry.isFile && !isMt(entry.name)) other += 1;
    else if (entry.isFile) { const given = await handle; found.push({ file: await fileOf(entry), path: entry.fullPath.replace(/^\//, ''), ...(given?.kind === 'file' ? { handle: given } : {}) }); }
    else await walk(entry, found);
  }
  else for (const file of transfer?.files || []) { if (isMt(file.name)) found.push({ file, path: file.name }); else other += 1; }
  return { files: found, other };
}

export const hasFiles = transfer => [...(transfer?.types || [])].includes('Files');

// Which of the files is the model: not one in a folder for parts (library/, Parts/, Assemblies/); the one named like its folder, else one that uses its own
// <Class>.library. or <Class>.Parts. classes, else the first. Pure, tested in test-open-from-disk.mjs.
export function mainIndex(rows) {
  const outside = rows.map((row, at) => ({ ...row, at })).filter(row => !/(^|\/)(library|parts|assemblies|subassemblies)\//i.test(row.path));
  const pool = outside.length ? outside : rows.map((row, at) => ({ ...row, at }));
  const folderName = row => (row.path.split('/').slice(-2, -1)[0] || '');
  return (pool.find(row => row.class && row.class === folderName(row))
    || pool.find(row => row.class && new RegExp(`\\b${row.class}\\.(library|Parts|Assemblies|SubAssemblies)\\.`).test(row.text))
    || pool[0]).at;
}

// Read the files and ask the server to open them. Returns the server's answer plus the model file's name.
export async function openMtFiles(picked) {
  if (!picked.length) return null;
  const rows = await Promise.all(picked.map(async ({ file, path }) => { const text = await file.text(); return { name: file.name, path, text, class: classOf(text) }; }));
  const main = mainIndex(rows);
  const result = await api('/api/library/open-file', { method: 'POST', body: JSON.stringify({ files: rows.map(({ name, text }) => ({ name, text })), main }) });
  return { ...result, fileName: rows[main].name, picked: picked[main] };   // picked: the model file as chosen, with its handle when the browser gave one
}

// The line for the status bar after opening.
export function openedNotice(result, linkedName = '') {
  const writes = linkedName ? ` Saving also writes the original file (${linkedName}).` : ' Saving changes the copy, not the file on disk.';
  if (!result.copied) return `${result.fileName} is already in the library: opened ${result.source_path}.${linkedName ? writes : ''}`;
  const classes = result.classes ? ` with ${result.classes} class${result.classes === 1 ? '' : 'es'}` : '';
  const renamed = result.renamed_from ? ` (${result.renamed_from} was taken, so it is ${result.project})` : '';
  return `Opened a copy of ${result.fileName}${classes} as ${result.source_path}${renamed}.${writes}`;
}
