import React from 'react';
import ReactDOM from 'react-dom/client';
import '@xyflow/react/dist/style.css';
import './styles.css';
import './extend.css';
import './theme-warm.css';   // the warm dark theme (theme.js: data-palette="warm")
import App from './App.jsx';
import { installSettings } from './applySettings.js';
import { installWebAccess } from './webAccess.js';
import { startDraftMirror } from './unfinishedWork.js';
import { installLensSlide } from './lensSlide.js';
import { installDialogEscape } from './dialogEscape.js';
import { installStaleBuild } from './staleBuild.js';

installSettings();
installWebAccess();
startDraftMirror();   // unsaved drafts are kept on disk too
installLensSlide();   // the view switcher's highlight slides between views
installStaleBuild();   // a late part of an older build that is gone: reload, not a raw error
installDialogEscape();   // Esc closes the topmost small window, wherever the keyboard is

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode><App /></React.StrictMode>,
);
