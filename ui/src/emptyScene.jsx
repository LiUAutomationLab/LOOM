// An empty assembly (GAP-042, 2026-12-13): the 3D view shows its grid and origin, with the one thing to do next in the middle.
import React from 'react';
import { Library } from 'lucide-react';
import { runAction } from './actions.js';
import { t } from './i18n/index.js';

export default function EmptyAssembly() {
  return <div className="empty-assembly">
    <button type="button" className="button primary" onClick={() => runAction('app:library-open')}><Library size={15} aria-hidden="true" />{t('Insert the first part')}</button>
  </div>;
}
