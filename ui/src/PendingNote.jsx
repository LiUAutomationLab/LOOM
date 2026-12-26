import React from 'react';
import { Clock } from 'lucide-react';
import { pendingWords } from './pendingWords.js';
import { t } from './i18n/index.js';

export { hasSolids } from './pendingWords.js';

export default function PendingNote({ error, seen, built }) {
  return <span className="status-pending" role="status" title={built ? t('The 3D view keeps the model as it last built. It follows the code again once the code builds.') : t('This model has not built yet.')}>
    <Clock size={12} aria-hidden="true" /> {pendingWords({ error, seen, built })}</span>;
}
