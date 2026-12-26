import React, { useEffect, useId, useState } from 'react';
import { t } from '../i18n/index.js';

// Mermaid is large, so it loads only when a diagram is first drawn. `securityLevel: 'strict'` keeps what a model or a file writes
// from running script or loading links: the drawing is an SVG of boxes and text.
let loading = null;
const darkTheme = () => document.documentElement.dataset.theme === 'dark'
  || (document.documentElement.dataset.theme !== 'light' && window.matchMedia?.('(prefers-color-scheme: dark)').matches);
async function mermaid() {
  loading ||= import('mermaid').then(module => module.default);
  const instance = await loading;
  instance.initialize({ startOnLoad: false, securityLevel: 'strict', theme: darkTheme() ? 'dark' : 'neutral', fontFamily: 'inherit',
    flowchart: { htmlLabels: true, curve: 'basis' }, state: { useMaxWidth: true } });
  return instance;
}

/** Draws Mermaid text (flowchart, stateDiagram-v2, sequence, class, gitGraph…). Shows the parse error instead when it is not valid. */
export default function MermaidView({ text, className = '', onError }) {
  const id = 'mmd' + useId().replace(/[^A-Za-z0-9]/g, '');
  const [svg, setSvg] = useState(''), [error, setError] = useState('');
  useEffect(() => {
    let cancelled = false;
    const source = String(text || '').trim();
    if (!source) { setSvg(''); setError(''); return undefined; }
    const timer = window.setTimeout(async () => {
      try {
        const instance = await mermaid();
        await instance.parse(source);
        const { svg: drawn } = await instance.render(id, source);
        if (!cancelled) { setSvg(drawn); setError(''); onError?.(''); }
      } catch (failure) {
        document.getElementById('d' + id)?.remove();   // mermaid leaves its scratch element behind when a render fails
        let message = String(failure?.message || failure).split('\n').slice(0, 4).join('\n');
        if (/dynamically imported module|Importing a module script failed|error loading dynamically/i.test(message)) {   // the app was rebuilt while this page was open
          loading = null;
          message = 'LOOM was updated while this page was open. Reload the page to draw diagrams.';
        }
        if (!cancelled) { setError(message); onError?.(message); }
      }
    }, 180);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [text, id]);
  return <div className={`mermaid-view ${className}`}>
    {error ? <pre className="mermaid-error" role="alert">{error}</pre> : null}
    {svg ? <div className="mermaid-svg" dangerouslySetInnerHTML={{ __html: svg }} /> : !error && <p className="mermaid-empty">{t('Nothing to draw yet.')}</p>}
  </div>;
}
