// A page opened while the Studio server is still starting (or restarting) used to stay broken until reloaded: the first reads of the class
// catalogue, the library and the ribbon failed once and were never asked again, so the ribbon was empty and Features said "No modules in
// this file" (hands-on HP-06, 2026-12-08). Reads (GET) are now asked again while the server cannot be reached or answers "not ready"
// (502/503/504), for up to WAIT_MS; writes are never repeated, since one may have arrived before the connection dropped.

export const WAIT_MS = 30000;
const STEPS_MS = [250, 500, 1000, 2000];   // then every 2 s
const NOT_READY = new Set([502, 503, 504]);

export const isRead = request => !request?.method || String(request.method).toUpperCase() === 'GET';

// `fetcher` and `sleep` are passed in so the test can run without a network.
export async function fetchRetrying(path, request = {}, { fetcher = (...args) => fetch(...args), sleep = ms => new Promise(resolve => setTimeout(resolve, ms)), waitMs = WAIT_MS } = {}) {
  if (!isRead(request)) return fetcher(path, request);
  let waited = 0;
  for (let attempt = 0; ; attempt += 1) {
    let response = null, failure = null;
    try { response = await fetcher(path, request); } catch (error) { failure = error; }
    if (response && !NOT_READY.has(response.status)) return response;
    const pause = STEPS_MS[Math.min(attempt, STEPS_MS.length - 1)];
    if (waited + pause > waitMs) { if (failure) throw failure; return response; }
    await sleep(pause);
    waited += pause;
  }
}
