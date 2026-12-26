// Svenska. Three tables, keyed by the English words:
//   sv/ribbon.js    the ribbon (about 1,300 words)
//   sv/tips.js      the ribbon tips (about 1,100 sentences)
//   sv/ui.js        side panels, dialogs and cards (about 3,700 lines)
//   sv/settings.js  the Preferences window, looked up first there (tPrefs)
//   sv/robotics.js  the Robotics workspace, the digital twin and the camera page
//   sv/optimize.js  the Optimise workspace: the study, its results and its charts
//   sv/app.js       everything else: menus, status bar, Start page, dialogs
import ribbon from './sv/ribbon.js';
import tips from './sv/tips.js';
import ui from './sv/ui.js';
import settings from './sv/settings.js';
import app from './sv/app.js';
import robotics from './sv/robotics.js';
import optimize from './sv/optimize.js';

export const prefs = settings;
export default { ...ui, ...tips, ...ribbon, ...robotics, ...optimize, ...app };
