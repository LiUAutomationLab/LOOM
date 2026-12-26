import React from 'react';
import { errorLine, messagesLine } from './kernelErrors.js';
import { t } from './i18n/index.js';

// An error from a build in plain words: the cause and what to try, with the kernel's own text under Details (Audit PF-012, 2026-12-08).
// A message that is plain already is shown as it is. `joined`: the text is several messages joined with "; " (the 3D view's strip, Round 3 PF-012).
export default function KernelError({ text, as: Tag = 'div', className, joined = false, ...rest }) {
  const line = joined ? messagesLine(text) : errorLine(text);
  if (!line) return <Tag className={className} title={text} {...rest}>{text}</Tag>;
  return <Tag className={`${className || ''} kernel-error`.trim()} {...rest}>
    <span className="kernel-error-text">{line.text}</span>
    <details className="kernel-error-details"><summary>{t('Details')}</summary><code>{line.raw}</code></details>
  </Tag>;
}
