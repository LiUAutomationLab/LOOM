import { useCallback, useEffect, useRef, useState } from 'react';
import { t } from '../i18n/index.js';
import { call, job, stopJob } from './roboticsApi.js';

// One page's tool runs: busy, the stage of a slow one, the error and the last answer. A newer run replaces an older one, and a page that has
// gone does not get an answer that comes late.
export function useRun(ctx) {
  const [busy, setBusy] = useState(false), [stage, setStage] = useState(''), [error, setError] = useState(''), [result, setResult] = useState(null);
  const alive = useRef(0), slowRef = useRef(false);      // slowRef: a job of this page is running now
  const base = ctx.base;
  const run = useCallback(async (tool, body = {}, { slow = false, keep = true } = {}) => {
    const mine = ++alive.current;
    slowRef.current = slow;
    setBusy(true); setError(''); setStage('');
    try {
      const payload = { ...base, ...body };
      const out = slow ? await job(tool, payload, text => { if (alive.current === mine) setStage(text); }, () => alive.current === mine) : await call(tool, payload);
      if (alive.current !== mine) return null;
      if (keep) setResult(out);
      return out;
    } catch (failure) {
      if (alive.current === mine && failure.message !== 'replaced') setError(failure.message === 'Stopped' ? t('Stopped.') : failure.message);
      return null;
    } finally { if (alive.current === mine) { slowRef.current = false; setBusy(false); setStage(''); } }
  }, [base]);
  const stop = useCallback(() => { if (slowRef.current) stopJob(); }, []);
  useEffect(() => () => { alive.current += 1; if (slowRef.current) stopJob(); }, []);
  return { busy, stage, error, result, run, stop, setResult, setError };
}
