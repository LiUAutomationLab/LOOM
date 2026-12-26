import React, { useState } from 'react';
import { describeLoad } from './loadProgress.js';
import BuildProgress from '../BuildProgress.jsx';
import { readThumbnail } from '../workspaceMemory.js';
import { thumbName } from '../StartScreen.jsx';
import './modelLoading.css';
import { t } from '../i18n/index.js';

// An isometric box that draws its own edges: shown when there is no picture of the model yet. A faint copy sits underneath,
// so the box is still there when the browser is too busy (parsing a large model) to advance the stroke animation.
const EDGES = ['M60 18 L102 42 L60 66 L18 42 Z', 'M18 42 L18 90 L60 114 L60 66', 'M102 42 L102 90 L60 114', 'M18 90 L60 66 L102 90 M60 18 L60 66'];

function DrawnBox() {
  return <svg className="ml-box" viewBox="0 0 120 132" aria-hidden="true">
    {EDGES.map((d, index) => <path key={'base' + index} d={d} className={`base${index === 3 ? ' hidden-edge' : ''}`} />)}
    {EDGES.map((d, index) => <path key={d} d={d} pathLength="1" className={`draw${index === 3 ? ' hidden-edge' : ''}`} style={{ '--i': index }} />)}
  </svg>;
}

export default function ModelLoading({ path = '', progress, error = '', leaving = false, compact = false }) {
  // The picture of the model: the one shipped with the app, else the one this browser saved last time, else the drawn box.
  const [picture, setPicture] = useState(path ? 'shipped' : 'none'), [shown, setShown] = useState(false);   // the box stays until a picture has actually loaded
  const src = picture === 'shipped' ? `thumbs/${thumbName(path)}.jpg` : picture === 'cached' ? readThumbnail(path) : null;
  const view = describeLoad(progress);
  const name = path.split('/').pop().replace(/\.mt$/, '');
  return <div className={`model-loading${compact ? ' compact' : ''}${leaving ? ' leaving' : ''}${error ? ' failed' : ''}`} role={error ? 'alert' : 'status'} aria-live="polite" aria-busy={!error}>
    <div className="ml-stage">
      {src && <img className="ml-snapshot" src={src} alt="" hidden={!shown} onLoad={() => setShown(true)} onError={() => setPicture(picture === 'shipped' && readThumbnail(path) ? 'cached' : 'none')} />}
      {!shown && <DrawnBox />}
    </div>
    <div className="ml-card">
      {name && <strong className="ml-name">{name}</strong>}
      {error ? <p className="ml-error">{error}</p> : <>
        {!leaving && path && <BuildProgress path={path} />}
        <div className={`ml-bar${view.fraction === null ? ' sweeping' : ''}`} role="progressbar" aria-label={t('Loading progress')}
          aria-valuemin={0} aria-valuemax={100} aria-valuenow={view.fraction === null ? undefined : Math.round(view.fraction * 100)}>
          <i style={view.fraction === null ? undefined : { transform: `scaleX(${view.fraction})` }} />
        </div>
        <div className="ml-line"><span>{view.label}{view.detail && <b> {view.detail}</b>}</span>{view.seconds && <small>{view.seconds}</small>}</div>
      </>}
    </div>
  </div>;
}
