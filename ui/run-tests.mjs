// Runs the interface tests the way they can pass on one machine.
//
//   node run-tests.mjs                                  the unit tests (no browser), all at once
//   node run-tests.mjs --browser http://127.0.0.1:3031/  the browser tests, one file at a time against that Studio
//   node run-tests.mjs --browser URL test-sketch-*.mjs   only some of them
//
// A plain `node --test` started all ~40 browser files at once against one Studio and timed out, and files waited on ports nobody had started
// (3032, 3033, 3191). The browser files take the Studio from STUDIO_URL or their first argument; this passes both. A file that needs a
// project the Studio's User Library does not have (Repro, DescriptorReview, ...) is skipped and named, instead of failing after 30 s.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';

const args = process.argv.slice(2);
const browserAt = args.indexOf('--browser');
const url = browserAt >= 0 ? (args[browserAt + 1] || process.env.STUDIO_URL || 'http://127.0.0.1:3031/') : null;
const picked = args.filter((arg, index) => (browserAt < 0 || (index !== browserAt && index !== browserAt + 1)) && arg.endsWith('.mjs'))      // without --browser the first file named was left out;
const files = (picked.length ? picked : readdirSync('.').filter(name => /^test-.*\.mjs$/.test(name))).sort();
const usesBrowser = name => /from 'playwright(-core)?'/.test(readFileSync(name, 'utf8'));

// the User Library projects a browser file opens: User Library/X, User Library[\\/]X (a title pattern), "Library holds X/X.mt" (its header)
function projectsNeeded(source) {
  const found = new Set();
  for (const match of source.matchAll(/User Library(?:\[\\\\\/\]|\/|\\\\)([A-Za-z]\w*)/g)) found.add(match[1]);
  for (const match of source.matchAll(/Library holds ([A-Za-z]\w*)\/\w+\.mt/g)) found.add(match[1]);
  return [...found];
}

if (!url) {
  const unit = files.filter(name => !usesBrowser(name));
  const run = spawnSync(process.execPath, ['--test', ...unit], { stdio: 'inherit' });
  process.exit(run.status ?? 1);
}

// files that start their own Studio look for .venv in this checkout; a worktree has none, so point them at the main checkout's
if (!process.env.PYTHON_PATH) {
  const main = spawnSync('git', ['worktree', 'list', '--porcelain'], { encoding: 'utf8' }).stdout?.match(/^worktree (.+)$/m)?.[1];
  const python = ['..', main].filter(Boolean).flatMap(root => [join(root, '.venv/Scripts/python.exe'), join(root, '.venv/bin/python')]).find(existsSync);
  if (python) process.env.PYTHON_PATH = process.env.MT_PYTHON = resolve(python);
}

const library = await fetch(new URL('api/library', url)).then(reply => reply.json()).catch(() => null);
if (!library) { console.error(`No Studio answers at ${url}`); process.exit(1); }
const projects = new Set(library.entries.filter(entry => entry.source_path.startsWith('User Library/')).map(entry => entry.source_path.split('/')[1]));
const results = { pass: [], fail: [], skip: [] };
for (const name of files.filter(usesBrowser)) {
  const source = readFileSync(name, 'utf8');   // a file that calls startStudio brings its own Studio with the retired projects: nothing to check
  const missing = /startStudio\(/.test(source) ? [] : projectsNeeded(source).filter(project => !projects.has(project));
  if (missing.length) { results.skip.push(`${name} (needs ${missing.join(', ')})`); console.log(`skip ${name}: the library has no ${missing.join(', ')}`); continue; }
  const began = Date.now();
  const run = spawnSync(process.execPath, [name, url], { env: { ...process.env, STUDIO_URL: url }, encoding: 'utf8', timeout: 300000 });
  const seconds = ((Date.now() - began) / 1000).toFixed(0);
  if (run.status === 0) { results.pass.push(name); console.log(`ok   ${name} (${seconds} s)`); }
  else { results.fail.push(name); console.log(`FAIL ${name} (${seconds} s)\n${(run.stdout + run.stderr).split('\n').filter(line => /error|expected|actual|not ok/i.test(line)).slice(0, 8).join('\n')}`); }
}
console.log(`\n${results.pass.length} passed, ${results.fail.length} failed, ${results.skip.length} skipped`);
for (const line of results.skip) console.log(`  skipped ${line}`);
process.exit(results.fail.length ? 1 : 0);
