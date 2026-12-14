import React, { Suspense, lazy } from 'react';

// A part of the app that is opened on demand: fetched when it is first drawn, not with the first page, so the main script is smaller and parses sooner.
// It shows nothing while it loads (the first time only). `defer(() => import('./Thing.jsx'))` is used like the component itself.
export default function defer(loader) {
  const Part = lazy(loader);
  return props => <Suspense fallback={null}><Part {...props} /></Suspense>;
}
