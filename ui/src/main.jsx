import React from 'react';
import ReactDOM from 'react-dom/client';
import '@xyflow/react/dist/style.css';
import './styles.css';
import './extend.css';
import './theme-warm.css';   // the warm dark theme (theme.js: data-palette="warm")
import App from './App.jsx';
import { installSettings } from './applySettings.js';
import { installLensSlide } from './lensSlide.js';

installSettings();
installLensSlide();   // the view switcher's highlight slides between views

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode><App /></React.StrictMode>,
);
