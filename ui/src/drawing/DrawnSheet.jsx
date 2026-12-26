import React, { useCallback, useState } from 'react';
import SheetSize from './SheetSize.jsx';
import SheetTools from './SheetTools.jsx';
import SheetViewer from './SheetViewer.jsx';
import './drawing.css';
import { t } from '../i18n/index.js';

/** The drawing's own sheet in place of a written page: the views, sizes and title block the server draws from the model. */
export default function DrawnSheet({ drawing, chosen, choose }) {
  const { result, tool, setTool, setSizing } = drawing, can = Boolean(drawing.canEdit && result?.sheet);   // a released sheet takes no sizes or symbols
  const [spot, setSpot] = useState(null), [spots, setSpots] = useState([]), used = useCallback(() => setSpot(null), []);
  const lines = result?.lines || {}, picked = chosen && lines[chosen] ? lines[chosen] : drawing.picked;   // a chosen note or limit is lit where it is printed
  const lit = [].concat(picked || []).map(role => `.drawn-sheet [data-role="${String(role).replace(/["\\]/g, '')}"]`).join(', ');
  return <div className="drawn-sheet">{lit && <style>{`${lit} { stroke: #e5484d !important; fill: #e5484d; } .drawn-sheet text:is(${lit}) { stroke: none !important; }`}</style>}
    {can && <SheetTools tool={tool} onTool={setTool} spot={spot} onSpotUsed={used} source={drawing.text} path={drawing.path} onSource={drawing.put} onMarks={setSpots} />}
    <SheetViewer svg={result?.svg} sheet={result?.sheet} busy={drawing.busy || !result} marked={drawing.marked} onSpot={can && tool ? setSpot : null} spots={spots} onSize={can ? setSizing : null}
      onRole={role => { const anchor = Object.keys(lines).find(name => lines[name] === role); if (anchor) choose(anchor); }}
      empty={result?.problems?.length ? `The sheet cannot be drawn: ${result.problems[0]}` : ''}>
      {can && drawing.sizing && <SheetSize asked={drawing.sizing} source={drawing.text} path={drawing.path} onClose={() => setSizing(null)} onChanged={drawing.sized} />}</SheetViewer></div>;
}

/** The Drawing tab when the open document is not a drawing: the model's drawings, or the way to make the first one. */
export function NoDrawing({ rows, subject, open, create }) {
  const mine = rows.filter(row => subject && row.subject_path === subject), name = subject ? subject.split('/').pop().replace(/\.mt$/, '') : '';
  return <div className="dr-none"><b>{mine.length ? t('Drawings of {name}', { name: name }) : name ? t('{name} has no drawing yet', { name: name }) : t('Open a model to draw it')}</b>
    {mine.map(row => <button type="button" key={row.source_path} className="button" onClick={() => open(row.source_path)}>{row.title || row.name} <small>{row.id}</small></button>)}
    {name && <button type="button" className="button" onClick={create}>{t('New drawing of {name}', { name: name })}</button>}
    <p className="dc-muted">{t('Or choose a drawing from the list on the left.')}</p></div>;
}
