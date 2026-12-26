import { useEffect, useState } from 'react';

// The Brief's numeric requirements for the open model (inspect.brief_limits), read once per model: { limits, skipped }. Empty outside a project.
const seen = new Map();
export function useBriefLimits(tools) {
  const [found, setFound] = useState(() => seen.get(tools?.path) || { limits: [], skipped: [] });
  useEffect(() => {
    if (!tools?.briefLimits || !tools.path) return undefined;
    let live = true;
    tools.briefLimits().then(answer => { const value = { limits: answer?.limits || [], skipped: answer?.skipped || [] }; seen.set(tools.path, value); if (live) setFound(value); }).catch(() => {});
    return () => { live = false; };
  }, [tools?.path]);   // eslint-disable-line react-hooks/exhaustive-deps
  return found;
}
