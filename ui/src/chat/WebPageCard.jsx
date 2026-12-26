import React, { useState } from 'react';
import { ExternalLink, Globe, Hammer } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { t } from '../i18n/index.js';

/** What the Chat read on a web page (web_open, mtstudio/harness/web_tools.py), for the person to check before anything is built: the
 *  page, the sizes it states (each can be left out), its pictures. "Build from this page" sends the ticked sizes and the pictures back
 *  to the Chat as a build request; nothing is built until then (the user, 2026-12-11: "bring it in, show me to approve, then build").
 *  A search (web_search) lists its results to open. */
export default function WebPageCard({ skill, result, canSend }) {
  const sizes = result.sizes || [], pictures = result.pictures || [];
  const [kept, setKept] = useState(() => Object.fromEntries(sizes.map((row, i) => [i, true])));
  const [sent, setSent] = useState(false);
  const ask = (text, images = []) => window.dispatchEvent(new CustomEvent('mt-chat-command', { detail: { mode: 'ask', at: Date.now(), text, images } }));
  if (skill === 'web_search') return <div className="chat-methods mtc-web" role="group" aria-label={t('Web search results')}>
    <p className="mtc-web-head"><Globe size={13} aria-hidden="true" /><strong>{t('Searched the web')}</strong><span className="mtc-dim">“{result.query}”</span></p>
    <ol className="mtc-web-results">{(result.results || []).map((row, i) => <li key={i}>
      <a href={row.url} target="_blank" rel="noreferrer noopener">{row.title}</a> <small className="mtc-dim">{hostOf(row.url)}</small>
      <button type="button" className="mtc-link-button" disabled={!canSend} onClick={() => ask(`Open ${row.url} and show me what it gives for building this.`)}>{t('Open in the Chat')}</button>
    </li>)}</ol>
  </div>;
  const chosen = sizes.filter((row, i) => kept[i]);
  const build = () => {
    const lines = chosen.map(row => `- ${row.name}: ${row.value} ${row.unit}`).join('\n');
    ask(`Build this product from the attached pictures of ${result.title || 'the page'} (${result.url}).${lines ? ` The page states these sizes:\n${lines}` : ''}\n`
      + 'Sizes the page does not give: ask me, or say which you assumed.', pictures);
    setSent(true);
  };
  return <div className="chat-methods mtc-web" role="group" aria-label={t('Web page read for a build')}>
    <p className="mtc-web-head"><Globe size={13} aria-hidden="true" /><strong>{result.title || t('Web page')}</strong>
      <a className="mtc-web-open" href={result.url} target="_blank" rel="noreferrer noopener" title={t('Open the page in your browser')}><ExternalLink size={12} aria-hidden="true" />{hostOf(result.url)}</a></p>
    {(result.clicked || []).length > 0 && <p className="chat-hint">{t('Opened:')} {result.clicked.join(', ')}</p>}
    {sizes.length > 0 ? <fieldset className="mtc-web-sizes"><legend>{t('Sizes on the page (untick any that are not this product\'s)')}</legend>
      {sizes.map((row, i) => <label key={i}><input type="checkbox" checked={!!kept[i]} onChange={event => setKept(current => ({ ...current, [i]: event.target.checked }))} />
        <span>{row.name}</span><strong>{row.value} {row.unit}</strong></label>)}
    </fieldset> : <p className="chat-hint">{t('No sizes found on the page.')} <InfoTip about={t('building without sizes')}>{t('The Chat can still build from the pictures. It then says which sizes it assumed.')}</InfoTip></p>}
    {pictures.length > 0 && <div className="mtc-web-pictures">{pictures.map((url, i) => <img key={i} src={url} alt={`Picture ${i + 1} from the page`} />)}</div>}
    {(result.notes || []).length > 0 && <p className="chat-hint">{result.notes.join(' ')}</p>}
    <p className="chat-hint">{t('From the web: check the sizes.')}</p>
    <button type="button" className="button primary" disabled={!canSend || sent || (!pictures.length && !chosen.length)} onClick={build}>
      <Hammer size={13} aria-hidden="true" /> {sent ? t('Sent to the Chat') : t('Build from this page')}</button>
  </div>;
}

const hostOf = url => { try { return new URL(url).host.replace(/^www\./, ''); } catch { return ''; } };
