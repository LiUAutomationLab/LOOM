// Share a conversation: as Markdown (copied or saved) or as one HTML page that holds its pictures, to send or keep.
// The answers are already Markdown; the page renders them with the Chat's own renderer so tables and code look as they do in the panel.

import { sourcesOf } from './citations.js';

const citedSources = turn => sourcesOf(turn).filter(source => source.cited).sort((a, b) => a.order - b.order).map(source => `[${source.n}] ${source.label}`);
const when = date => date.toISOString().slice(0, 16).replace('T', ' ');
const toolsOf = turn => [...new Set((turn.steps || turn.trace || []).map(step => step.label).filter(Boolean))];

export function chatMarkdown({ title, model, turns, date = new Date() }) {
  const lines = [`# ${title || 'Conversation'}`, '', `MT Studio chat${model ? ` about ${model}` : ''} · ${when(date)}`, ''];
  turns.forEach((turn, index) => {
    lines.push(`## ${index + 1}. ${turn.question}`, '');
    (turn.pictures || []).forEach((url, i) => lines.push(`![Attached picture ${i + 1}](${url})`, ''));
    if (turn.note?.label) lines.push(`> Attached: ${turn.note.label}`, '');
    lines.push((turn.reply || turn.error || '(no answer)').trim(), '');
    const tools = toolsOf(turn);
    const cited = citedSources(turn);
    if (cited.length) lines.push(`Sources: ${cited.join(' · ')}`, '');
    if (tools.length || turn.seconds) lines.push(`*${[tools.length ? `Used: ${tools.join(', ')}` : '', turn.seconds ? `${turn.seconds} s` : ''].filter(Boolean).join(' · ')}*`, '');
    if (turn.remembered) lines.push(`*Saved to memory: ${turn.remembered}*`, '');
  });
  return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim() + '\n';
}

const escape = text => String(text ?? '').replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));

const plain = text => String(text).split(/\n{2,}/).map(part => `<p>${escape(part).replace(/\n/g, '<br>')}</p>`).join('\n');

/** A self-contained page; `render(markdown, index)` gives an answer's HTML (the panel passes the answers as it drew them), else plain paragraphs. */

export function chatPage({ title, model, turns, date = new Date(), render = () => undefined }) {
  const body = turns.map((turn, index) => `<section>
  <div class="q">${(turn.pictures || []).map((url, i) => `<img src="${escape(url)}" alt="Attached picture ${i + 1}">`).join('')}<p>${escape(turn.question)}</p></div>
  <article>${render(turn.reply || turn.error || '(no answer)', index) ?? plain(turn.reply || turn.error || '(no answer)')}</article>
  ${citedSources(turn).length ? `<footer class="sources">Sources: ${escape(citedSources(turn).join(' · '))}</footer>` : ''}
  ${toolsOf(turn).length || turn.seconds ? `<footer>${escape([toolsOf(turn).length ? `Used: ${toolsOf(turn).join(', ')}` : '', turn.seconds ? `${turn.seconds} s` : ''].filter(Boolean).join(' · '))}</footer>` : ''}
</section><!-- ${index + 1} -->`).join('\n');
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escape(title || 'Conversation')}</title>
<style>
  :root { color-scheme: light dark; --text: #1f2328; --dim: #636c76; --line: #d8dee4; --bubble: #f0f2f4; --bg: #fff; }
  @media (prefers-color-scheme: dark) { :root { --text: #e6e8eb; --dim: #9aa3ad; --line: #353b42; --bubble: #2a2f35; --bg: #1c1f23; } }
  body { margin: 0; background: var(--bg); color: var(--text); font: 15px/1.65 system-ui, -apple-system, "Segoe UI", sans-serif; }
  main { max-width: 760px; margin: 0 auto; padding: 32px 20px 64px; }
  header h1 { margin: 0 0 4px; font-size: 22px; } header p { margin: 0 0 32px; color: var(--dim); font-size: 13px; }
  section { margin-bottom: 32px; }
  .q { width: fit-content; max-width: 80%; margin: 0 0 16px auto; padding: 9px 14px; border-radius: 18px; background: var(--bubble); }
  .q p { margin: 0; } .q img { display: block; max-width: 100%; max-height: 320px; margin-bottom: 8px; border-radius: 10px; }
  article img { max-width: 100%; } table { border-collapse: collapse; } th, td { padding: 4px 10px; border-bottom: 1px solid var(--line); text-align: left; }
  pre { overflow: auto; padding: 10px 12px; border-radius: 8px; background: var(--bubble); } code { font-family: ui-monospace, Consolas, monospace; font-size: 13px; }
  sup { color: var(--dim); font-size: 11px; } footer.sources { color: var(--text); }
  footer { margin-top: 6px; color: var(--dim); font-size: 12px; }
</style></head>
<body><main>
<header><h1>${escape(title || 'Conversation')}</h1><p>MT Studio chat${model ? ` about ${escape(model)}` : ''} · ${when(date)}</p></header>
${body}
</main></body></html>
`;
}

export function fileNameFor(title, extension) {
  const base = String(title || 'conversation').replace(/[\\/:*?"<>|]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 60) || 'conversation';
  return `${base}.${extension}`;
}

export function saveText(text, name, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const link = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
