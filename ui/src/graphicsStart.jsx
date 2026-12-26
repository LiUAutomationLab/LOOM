import React, { useState } from 'react';
import { MonitorX } from 'lucide-react';
import { graphicsProblem } from './graphicsProblem.js';
import { t } from './i18n/index.js';

/** A 3D view that can be started again: `onRetry` mounts it afresh, with everything it draws. */
export const startsAgain = View => function StartsAgain(props) {
  const [start, setStart] = useState(0);
  return <View key={start} {...props} onRetry={() => setStart(count => count + 1)} />;
};

/** In place of the picture: why there is none, what usually helps, and Try again. The browser's own words are in the tooltip. */
export default function GraphicsProblem({ reason, onRetry }) {
  const { title, text } = graphicsProblem(reason);
  return <div className="three-empty graphics-problem" role="alert" title={reason}><MonitorX size={24} aria-hidden="true" /><strong>{title}</strong><span>{text}</span>
    {onRetry && <button type="button" className="button primary" onClick={onRetry}>{t('Try again')}</button>}</div>;
}
