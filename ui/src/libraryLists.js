// The library's class lists (module.catalog for the ribbon, module.symbols for the code editor), shared by every open file: they do not
// depend on the file, so one request each serves all the tabs. A class can be added while the app runs (Create MT class, a new file, an
// import), so `mt-library-changed` asks again, once for all of them (it asked once per open file before).
export const AFTER_NEW_FILE_MS = 4000;

export function createLibraryLists(fetchList, target = typeof window === 'undefined' ? null : window) {
  let lists = null;   // { catalog, symbols }: promises of the latest lists
  const listeners = new Set();
  let hearing = false;   // the change event stays heard once a file has shown the lists, so lists kept with no file open are dropped when they go stale
  const load = () => {
    const ask = command => {
      const request = fetchList(command);
      request.catch(() => { if (lists?.[command === 'module.catalog' ? 'catalog' : 'symbols'] === request) lists = null; });   // a failure is not kept: the next file asks again
      return request;
    };
    lists = { catalog: ask('module.catalog'), symbols: ask('module.symbols') };
    return lists;
  };
  let later = null;
  const reload = () => {
    clearTimeout(later); later = null;
    if (!listeners.size) { lists = null; return; }   // nobody shows them: load when a file opens
    const next = load();
    listeners.forEach(listener => listener(next));
  };
  // A new file from File > New MT file (the event carries `added`) is a starter that nothing uses yet: the lists are asked again a little later,
  // not while the new model opens. Asked at once, the two lists (about 1.2 s each then) competed with its first build.
  const changed = event => {
    if (event?.detail?.added) { clearTimeout(later); later = setTimeout(reload, AFTER_NEW_FILE_MS); return; }
    reload();
  };
  return {
    // `listener(lists)` hears of the lists now and after every library change; returns how to stop.
    subscribe(listener) {
      if (!hearing) { hearing = true; target?.addEventListener('mt-library-changed', changed); }
      listeners.add(listener);
      listener(lists || load());
      return () => { listeners.delete(listener); };
    },
  };
}
