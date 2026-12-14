import React, { useCallback, useEffect, useState } from 'react';
import { Aperture, Copy, FolderOpen, Images, RefreshCw } from 'lucide-react';
import { api } from '../model.js';
import { RENDER_LOOKS } from '../renderStudio.js';

const projectOf = sourcePath => /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const imageUrl = image => `/api/presentations/image?${new URLSearchParams({ path: image.path, v: String(image.modified) })}`;
const lookName = id => RENDER_LOOKS.find(([key]) => key === (id || 'realistic'))?.[1] || id;
const sizeOf = shot => shot.size === 'custom' ? `${shot.width} × ${shot.height}` : shot.size === 'view' ? 'view size' : String(shot.size || '').replace('x', ' × ');

// Documents > Presentations: the shot lists of the open model's project (made in View > Render > Shots) and their pictures,
// ready for slides. Pictures are rendered in the 3D view, so "Render in 3D" opens the model there with the Render panel.
export default function PresentationsPage({ sourcePath, setNotice, setProblems }) {
  const project = projectOf(sourcePath);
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
  const reveal = list => api('/api/presentations/reveal', { method: 'POST', body: JSON.stringify({ path: list.path }) }).catch(error => setProblems?.([error.message]));
  const copy = async (image, name) => {   // straight onto the clipboard as a picture: paste it into PowerPoint, Keynote or a document
    try {
      const blob = await (await fetch(imageUrl(image))).blob();
      const png = blob.type === 'image/png' ? blob : await new Promise((resolve, reject) => { const picture = new Image(); picture.onload = () => {
        const canvas = document.createElement('canvas'); canvas.width = picture.naturalWidth; canvas.height = picture.naturalHeight;
        canvas.getContext('2d').drawImage(picture, 0, 0); canvas.toBlob(out => (out ? resolve(out) : reject(new Error('the picture cannot be read'))), 'image/png'); };
        picture.onerror = () => reject(new Error('the picture cannot be read')); picture.src = URL.createObjectURL(blob); });
      await navigator.clipboard.write([new window.ClipboardItem({ 'image/png': png })]);
      setNotice?.(`${name} is on the clipboard: paste it on a slide.`);
    } catch {   // some browser windows do not let a page put pictures on the clipboard
      setNotice?.(`This window does not let pages copy pictures. Press Folder and drag ${name} onto the slide instead.`);
    }
  };
  return <div className="pr-page">
    <header className="dc-pagehead"><Images size={15} aria-hidden="true" /><h2>Presentations</h2>
      <p className="dc-muted">{project ? `Shots of the ${project} project` : 'Shots of every project'}: each keeps a look and a camera, made in View &gt; Render &gt; Shots, so its picture can be rendered again after the model changes.</p>
      <button type="button" className="dc-icon" title="Read the shot lists again" onClick={refresh}><RefreshCw size={14} /></button></header>
    {lists === null ? <p className="dc-muted pr-empty">Reading the shot lists…</p>
      : !lists.length ? <div className="pr-empty"><p>No shots yet{project ? ` in ${project}` : ''}.</p>
        <p className="dc-muted">Open a model, choose View &gt; Render, set a look (Realistic, X-ray, Highlight or Flat) and a camera, then Add shot. Render all puts the pictures in the project's Presentations folder, with a transparent background if you choose one.</p>
        {sourcePath && <button type="button" className="button primary" onClick={() => renderIn3d({ model: sourcePath })}><Aperture size={13} />Render the open model</button>}</div>
        : lists.map(list => <section key={list.path} className="pr-list">
          <div className="pr-list-head"><h3>{list.title || list.name}</h3><span className="dc-muted">{list.model}{list.error ? ` · ${list.error}` : ''}</span>
            <span className="pr-spacer" />
            <button type="button" className="button" title="Open the model in the 3D view with the Render panel, to change or render these shots" onClick={() => renderIn3d(list)}><Aperture size={13} />Render in 3D</button>
            <button type="button" className="button" title="Open the folder with the pictures" onClick={() => reveal(list)}><FolderOpen size={13} />Folder</button></div>
          <ul className="pr-grid">{list.shots.map(shot => { const image = list.images?.[shot.id];
            return <li key={shot.id}>
              <div className="pr-picture">{image ? <img src={imageUrl(image)} alt={`${shot.name}: ${lookName(shot.look)} render of ${list.model}`} /> : <span className="dc-muted">Not rendered yet</span>}</div>
              <div className="pr-caption"><b>{shot.name}</b><span className="dc-muted">{lookName(shot.look)}{shot.background === 'transparent' ? ' · transparent' : ''} · {sizeOf(shot)}</span>
                {image && <button type="button" className="dc-icon" title="Copy the picture, to paste on a slide" aria-label={`Copy ${shot.name}`} onClick={() => copy(image, shot.name)}><Copy size={13} /></button>}</div>
            </li>; })}</ul>
        </section>)}
  </div>;
}
