import React, { useCallback, useEffect, useState } from 'react';
import { Aperture, Copy, Download, FolderOpen, Images, Printer, RefreshCw } from 'lucide-react';
import printPage from './printPage.js';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { RENDER_LOOKS } from '../renderStudio.js';

const projectOf = sourcePath => /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const imageUrl = image => `/api/presentations/image?${new URLSearchParams({ path: image.path, v: String(image.modified) })}`;
const lookName = id => RENDER_LOOKS.find(([key]) => key === (id || 'realistic'))?.[1] || id;
const isOld = (list, image) => Boolean(image && list.model_modified && image.modified && image.modified < list.model_modified);   // rendered before the model last changed (DOC-080)
const sizeOf = shot => shot.size === 'custom' ? `${shot.width} × ${shot.height}` : shot.size === 'view' ? 'view size' : String(shot.size || '').replace('x', ' × ');

// Documents > Presentations: the shot lists of the open model's project (made in View > Render > Shots) and their pictures,
// ready for slides. Pictures are rendered in the 3D view, so "Render in 3D" opens the model there with the Render panel.
export default function PresentationsPage({ sourcePath, project: chosen, setNotice, setProblems }) {
  const project = chosen || projectOf(sourcePath);   // the project chosen in the Documents list first, then the open model's (R2-U18)
  const [lists, setLists] = useState(null);
  const refresh = useCallback(() => api(`/api/presentations/list?${new URLSearchParams(project ? { project } : {})}`)
    .then(reply => setLists(reply.presentations || [])).catch(error => { setLists([]); setProblems?.([error.message]); }), [project, setProblems]);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    const onCommand = event => { if (event.detail?.page === 'presentations' && event.detail?.command === 'refresh') refresh(); };
    window.addEventListener('mt-docs', onCommand);
    return () => window.removeEventListener('mt-docs', onCommand);
  }, [refresh]);
  const renderIn3d = list => {
    if (list.model && list.model !== sourcePath) fire('mt-open-model', { path: list.model });
    fire('mt-workspace-change', { space: 'design' });
    window.setTimeout(() => fire('mt-view-command', { action: 'view:studio-render' }), 600);
  };
  // One picture to a page with its name (DOC-080): the browser's print keeps it as a PDF, ready to show or to put on slides
  const slides = list => {
    const sheet = document.createElement('div');
    sheet.className = 'pr-slides';
    sheet.dataset.title = list.title || list.name || 'Slides';   // the PDF is named after the list, not "Document" (R2-U37)
    list.shots.filter(shot => list.images?.[shot.id]).forEach(shot => {
      const page = document.createElement('section'), picture = document.createElement('img'), name = document.createElement('h2');
      picture.src = imageUrl(list.images[shot.id]); picture.alt = shot.name; name.textContent = shot.name;
      page.append(name, picture); sheet.append(page);
    });
    document.body.append(sheet);
    printPage(sheet);
    sheet.remove();
  };
  const reveal = list => api('/api/presentations/reveal', { method: 'POST', body: JSON.stringify({ path: list.path }) }).catch(error => setProblems?.([error.message]));
  const copy = async (image, name) => {   // straight onto the clipboard as a picture: paste it into PowerPoint, Keynote or a document
    let blob;
    try {
      const reply = await fetch(imageUrl(image));
      if (!reply.ok) throw new Error(String(reply.status));
      blob = await reply.blob();
    } catch {   // the picture itself is missing: say so, not that the window cannot copy (R2-U38)
      setProblems?.([`${name} could not be read: render the shot again.`]);
      return;
    }
    let url = '';
    try {
      const png = blob.type === 'image/png' ? blob : await new Promise((resolve, reject) => { const picture = new Image(); picture.onload = () => {
        const canvas = document.createElement('canvas'); canvas.width = picture.naturalWidth; canvas.height = picture.naturalHeight;
        canvas.getContext('2d').drawImage(picture, 0, 0); canvas.toBlob(out => (out ? resolve(out) : reject(new Error('the picture cannot be read'))), 'image/png'); };
        picture.onerror = () => reject(new Error('the picture cannot be read')); url = URL.createObjectURL(blob); picture.src = url; });
      await navigator.clipboard.write([new window.ClipboardItem({ 'image/png': png })]);
      setNotice?.(`${name} is on the clipboard: paste it on a slide.`);
    } catch {   // some browser windows do not let a page put pictures on the clipboard: save the picture instead (audit REV-028)
      const file = `${name}.${/jpe?g/.test(blob.type) ? 'jpg' : 'png'}`;   // the picture's own kind (R2-U38)
      const link = document.createElement('a');
      link.href = imageUrl(image); link.download = file; document.body.appendChild(link); link.click(); link.remove();
      setNotice?.(`This window does not let pages copy pictures, so ${file} was saved instead: drag it onto the slide.`);
    } finally { if (url) URL.revokeObjectURL(url); }
  };
  return <div className="pr-page">
    <header className="dc-pagehead"><Images size={15} aria-hidden="true" /><h2>Presentations</h2>
      <p className="dc-muted">{project || 'Every project'}</p>
      <button type="button" className="dc-icon" title="Read the shot lists again" onClick={refresh}><RefreshCw size={14} /></button></header>
    {lists === null ? <p className="dc-muted pr-empty">Reading the shot lists…</p>
      : !lists.length ? <div className="pr-empty"><p>No shots yet{project ? ` in ${project}` : ''}. Make one in View &gt; Render. <InfoTip about="shots">Open a model, set a look (Realistic, X-ray, Highlight or Flat) and a camera, then press Add shot. Render all puts the pictures in the project's Presentations folder, with a transparent background if you choose one. A shot can be rendered again after the model changes.</InfoTip></p>
        {sourcePath && <button type="button" className="button primary" onClick={() => renderIn3d({ model: sourcePath })}><Aperture size={13} />Render the open model</button>}</div>
        : lists.map(list => <section key={list.path} className="pr-list">
          <div className="pr-list-head"><h3>{list.title || list.name}</h3><span className="dc-muted">{list.model}{list.error ? ` · ${list.error}` : ''}</span>
            <span className="pr-spacer" />
            <button type="button" className="button" title="Open the model in the 3D view with the Render panel, to change or render these shots" onClick={() => renderIn3d(list)}><Aperture size={13} />Render in 3D</button>
            <button type="button" className="button" title="Open the folder with the pictures" onClick={() => reveal(list)}><FolderOpen size={13} />Folder</button>
            <button type="button" className="button" title="Print the pictures one to a page, with their names: as slides, or kept as a PDF" disabled={!list.shots.some(shot => list.images?.[shot.id])} onClick={() => slides(list)}><Printer size={13} />Slides</button></div>
          {list.shots.some(shot => isOld(list, list.images?.[shot.id])) && <p className="pr-old">The model changed after some of these pictures were rendered. Render all again to bring them up to date.</p>}
          <ul className="pr-grid">{list.shots.map(shot => { const image = list.images?.[shot.id];
            return <li key={shot.id}>
              <div className={`pr-picture${isOld(list, image) ? ' old' : ''}`}>{isOld(list, image) && <span className="pr-old-tag" title="Rendered before the model last changed">older than the model</span>}{image ? <img src={imageUrl(image)} alt={`${shot.name}: ${lookName(shot.look)} render of ${list.model}`} /> : <span className="dc-muted">Not rendered yet</span>}</div>
              <div className="pr-caption"><b>{shot.name}</b><span className="dc-muted">{lookName(shot.look)}{shot.background === 'transparent' ? ' · transparent' : ''} · {sizeOf(shot)}</span>
                {image && <button type="button" className="dc-icon" title="Copy the picture, to paste on a slide" aria-label={`Copy ${shot.name}`} onClick={() => copy(image, shot.name)}><Copy size={13} /></button>}
                {image && <a className="dc-icon" href={imageUrl(image)} download={`${shot.name}.${(image.path.split('.').pop() || 'png')}`} title="Download the picture (DOC-082)" aria-label={`Download ${shot.name}`}><Download size={13} /></a>}</div>
            </li>; })}</ul>
        </section>)}
  </div>;
}
