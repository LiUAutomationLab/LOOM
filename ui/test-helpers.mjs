// Shared steps for the browser tests. The Studio opens on the Start page, so tests open a model themselves.
export async function openModel(page, sourcePath = 'User Library/Table/SimpleTable.mt') {
  const search = page.getByLabel('Search library');   // the library's folders start closed (and the panel is shut in a narrow window): search shows the file
  if (!await search.isVisible()) await page.locator('.library-toggle').click();
  await search.fill(sourcePath.split('/').pop().replace(/\.mt$/, ''));
  await page.getByTitle(new RegExp(`${sourcePath.replace(/[.]/g, '\\.').replace(/\//g, '[\\\\/]')}$`)).first().click();
  await page.locator('.library-model-workspace').waitFor();
}

// A throwaway Studio on its own port with a temporary copy of model_library, with the retired models laid over it
// (tests/fixtures/removed_models, as tests/removed_models.py does) and the old/* projects (DescriptorReview, ConceptAircraft, ...) also at the top of User Library,
// where these tests expect it. Returns { base, library, stop }.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

export async function freePort() {
  const server = net.createServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

// Folders of earlier runs that could not be removed then (a crash, a locked file): cleared when the next Studio starts.
function sweepOldStudios(hours = 6) {
  for (const name of (() => { try { return fs.readdirSync(os.tmpdir()); } catch { return []; } })()) {
    if (!name.startsWith('mt-ui-test-')) continue;
    const folder = path.join(os.tmpdir(), name);
    try { if (Date.now() - fs.statSync(folder).mtimeMs > hours * 3600e3) fs.rmSync(folder, { recursive: true, force: true }); } catch { /* in use or gone */ }
  }
}

export async function startStudio({ retired = true } = {}) {
  sweepOldStudios();
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'mt-ui-test-'));
  const library = path.join(temporary, 'model_library');
  fs.cpSync(path.join(repo, 'model_library'), library, { recursive: true });
  const port = await freePort();
  const python = process.env.PYTHON_PATH || path.join(repo, '.venv', 'Scripts', 'python.exe');
  const server = spawn(python, ['-m', 'mtstudio.studio.studio_server', '--port', String(port), '--library-root', library,
    '--static', process.env.UI_DIST || path.join(repo, 'ui', 'dist')], { cwd: repo, windowsHide: true, stdio: 'ignore' });
  const base = `http://127.0.0.1:${port}/`;
  for (let attempt = 0; attempt < 240; attempt += 1) {
    try { if ((await fetch(base + 'api/chat/status')).ok) break; } catch { /* not up yet */ }
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  if (retired) {
    // Laid over after the Studio is up: projects that appear after the knowledge index was first built are enabled for chat
    // (the ones present at the first build are not, unless they are seeds), which is what these tests need.
    await fetch(base + 'api/knowledge/projects');
    fs.cpSync(path.join(repo, 'tests', 'fixtures', 'removed_models'), library, { recursive: true });
    const old = path.join(library, 'User Library', 'old');
    for (const name of fs.readdirSync(old)) if (fs.statSync(path.join(old, name)).isDirectory()) fs.cpSync(path.join(old, name), path.join(library, 'User Library', name), { recursive: true });
    // The fixtures name their modules old.<project>.…; moved up one level the project is addressed without the old. prefix.
    const rewrite = directory => { for (const item of fs.readdirSync(directory, { withFileTypes: true })) { const full = path.join(directory, item.name); if (item.isDirectory()) rewrite(full); else if (item.name.endsWith('.mt')) { const text = fs.readFileSync(full, 'utf8'); const fixed = text.replace(/\bold\.(?=\w+\.)/g, ''); if (fixed !== text) fs.writeFileSync(full, fixed); } } };
    for (const name of fs.readdirSync(old)) if (fs.statSync(path.join(old, name)).isDirectory()) rewrite(path.join(library, 'User Library', name));
      for (let attempt = 0; attempt < 40; attempt += 1) {
      const rows = (await (await fetch(base + 'api/knowledge/projects')).json()).projects || [];
      if (rows.find(row => row.project_id === 'DescriptorReview')?.enabled) break;
      await new Promise(resolve => setTimeout(resolve, 250));
    }
  }
  // stop: the folder can only go once the server has let go of it (Windows keeps it locked until the process has exited), so it is
  // removed on exit, with retries; 463 of these were left in %TEMP% when it was removed straight after kill()
  const stop = () => new Promise(resolve => {
    let done = false;
    const clean = () => { if (done) return; done = true; try { fs.rmSync(temporary, { recursive: true, force: true, maxRetries: 8, retryDelay: 250 }); } catch { /* left for the next start's sweep */ } resolve(); };
    if (server.exitCode !== null || server.signalCode !== null) { clean(); return; }
    server.once('exit', clean);
    server.kill();
    setTimeout(clean, 6000).unref?.();
  });
  return { base, library, stop };
}

// Open a library entry by name. Models without a project.json sit in no library section, so search cannot reach them:
// reopen them the way the app does after a restart (the saved tab list), then wait for the workspace.
export async function openByName(page, name) {
  await page.evaluate(async entryName => {
    const { entries } = await (await fetch('/api/library')).json();
    const hits = entries.filter(entry => entry.name === entryName || entry.source_path === entryName).map(entry => entry.source_path);
    const path = hits.find(item => !/\/old\//.test(item)) || hits[0];
    if (!path) throw new Error('No library entry named ' + entryName);
    localStorage.setItem('mt-studio.tabs.v1', JSON.stringify({ tabs: [path], active: path }));
  }, name);
  await page.reload();
  await page.locator('.library-model-workspace[data-source-path]').waitFor();
}


// The chat panel (ChatPanel.jsx): ready to ask, the streamed reply's saved answer, and the + menu's actions
export const chatIsReady = () => document.querySelector('.mt-chat')?.dataset.ready === 'true';   // for page.waitForFunction
export const isChatReply = response => response.url().endsWith('/api/chat/message/stream');
export async function chatReply(response) {   // the reply streams one JSON event per line and ends with done (the saved answer) or error
  const events = (await response.text()).split('\n').filter(line => line.trim()).map(line => JSON.parse(line));
  const last = events.at(-1);
  if (last?.type !== 'done') throw new Error(`The chat reply did not finish: ${JSON.stringify(last)}`);
  return last.response;
}
export async function chatAction(page, name) {
  await page.getByRole('button', { name: 'Actions and context' }).click();
  const item = page.getByRole('menuitem', { name: new RegExp(`^${name}`) });
  if (!await item.first().isVisible()) await page.getByText('Library tools', { exact: true }).click();   // inspect, find methods, similar groups are folded
  await item.first().click();
}
