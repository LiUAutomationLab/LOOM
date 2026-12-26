// The live builds working now, one per file (CH-017): window.mtLiveBuilds = { [path]: { path, run, local } }. A second file may build while
// one builds; the local model is shared, so a second local build waits for the GPU (the server's gpu_gate). Plain, so the editor reads it
// without the card.
export const liveBuildOf = path => (window.mtLiveBuilds || {})[path] || null;
export const liveBuildsElsewhere = path => Object.values(window.mtLiveBuilds || {}).filter(row => row.path !== path);
export function setLiveBuild(path, running, run = '', local = true) {
  const all = { ...(window.mtLiveBuilds || {}) };
  if (running) all[path] = { ...(all[path] || {}), path, run: run || all[path]?.run || '', local: all[path]?.local ?? local };
  else delete all[path];
  window.mtLiveBuilds = all;
}
