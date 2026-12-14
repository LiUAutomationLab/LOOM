import { useEffect, useRef } from 'react';

/** Run a ribbon command once, when its page is ready (its data has loaded). A command that arrives early waits for the page
 *  instead of acting on empty data, and the same command is never run twice. */
export default function useCommand(command, ready, run) {
  const done = useRef(0), latest = useRef(run);
  latest.current = run;
  useEffect(() => {
    if (!command?.name || !ready || done.current === command.at) return;
    done.current = command.at;
    latest.current(command.name);
  }, [command?.at, ready]);   // eslint-disable-line react-hooks/exhaustive-deps
}
