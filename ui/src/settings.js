// Settings: one schema drives the Preferences window, defaults, search, validation, profiles and export.
// Values live in browser storage (`mt-studio.settings.v1`) as only the ones that differ from their default, so a
// new default reaches everyone who never changed that setting. Pure and framework-free: React reads it through
// useSettings.js and the page applies it through applySettings.js.
//
// scope: 'profile' settings travel with a profile (look, layout, navigation, shortcuts); 'computer' settings
// (graphics, files, assistant) stay on this machine. type: toggle | choice | number | slider | keymap | gestures | theme.
import { CODE_FONTS, DOC_FONTS, UI_FONTS, fontOptions } from './fontChoices.js';
import { PRESETS, validGestures } from './mouseMapping.js';
import { PERSONAS } from './help/personas.js';
import { voiceChoices } from './help/phononVoices.js';
import { LANGUAGES, SOURCE } from './i18n/languages.js';
const KEY = 'mt-studio.settings.v1';
const PROFILES_KEY = 'mt-studio.profiles.v1';

export const PAGES = [
  { id: 'general', label: 'General', group: '' },
  { id: 'appearance', label: 'Appearance', group: 'Look' },
  { id: 'layout', label: 'Layout', group: 'Look' },
  { id: 'graphics', label: 'Graphics', group: 'Look' },
  { id: 'lighting', label: 'Lighting', group: 'Look' },
  { id: 'design', label: 'Design', group: 'Work' },
  { id: 'tools', label: 'Tools', group: 'Work' },
  { id: 'documents', label: 'Documents', group: 'Work' },
  { id: 'navigation', label: 'Navigation', group: 'Input' },
  { id: 'shortcuts', label: 'Shortcuts', group: 'Input' },
  { id: 'assistant', label: 'Assistant', group: 'Extend' },
  { id: 'plugins', label: 'Plugins', group: 'Extend' },
  { id: 'outside', label: 'Outside agents', group: 'Extend' },
];

const choice = (...pairs) => pairs.map(pair => Array.isArray(pair) ? { value: pair[0], label: pair[1] } : { value: pair, label: pair });
let order = 0;
const PAGE_OF = { select: 'design', sketch: 'design', nav: 'navigation', filelayout: 'layout' };   // a few ids live on another page than their prefix
const define = (id, section, label, type, def, extra = {}) => ({ id, page: PAGE_OF[id.split('.')[0]] || id.split('.')[0], section, label, type, default: def, scope: 'profile', apply: 'live', help: '', order: order++, ...extra });

export const RIBBON_TAB_IDS = ['model', 'geometry', 'surface', 'assemble', 'insert', 'inspect', 'manage', 'view', 'sheetmetal', 'weldments', 'plastic', 'make'];
export const RIBBON_TAB_LABELS = { model: 'Solid', geometry: 'Reference', surface: 'Surface', assemble: 'Assemble', insert: 'Insert', inspect: 'Measure', manage: 'Manage', view: 'View', sheetmetal: 'Sheet Metal', weldments: 'Weldments', plastic: 'Plastic', make: 'Make' };

export const SETTINGS = [
  // General
  define('general.language', 'Language', 'Language', 'choice', SOURCE, { scope: 'computer', options: choice(...LANGUAGES.map(language => [language.id, language.label])), help: 'The language of the ribbon, menus, status bar, Start page and Preferences. It changes at once. A word not yet translated shows in English; the words inside a document follow its own language.' }),   // the list: i18n/languages.js
  define('general.name', 'You', 'Your name', 'text', '', { max: 80, placeholder: 'Your name', help: 'The Chat greets you by it, and versions you save from this window are recorded under it, so the history shows who saved what when several people work on a model. It is what you say it is: not a sign-in.' }),
  define('general.openIn', 'Start and save', 'Open models in', 'choice', 'three', { options: choice(['three', '3D'], ['recipe', 'Nodes'], ['source', 'Code'], ['split', 'Split (code and 3D)']), help: 'The view a model opens in when you pick it in the Library or on the Start page, or create or import one. You can switch view at any time from the bar at the top.' }),
  define('general.previewTabs', 'Start and save', 'Open models from the library as preview tabs', 'toggle', true, { scope: 'computer', help: 'A single click on a model in the library opens it in an italic preview tab that the next click replaces, so browsing does not fill the tab strip. Double-click the model or its tab, or change it, to keep the tab.' }),
  define('general.reopen', 'Start and save', 'Reopen the designs that were open last time', 'toggle', true, { scope: 'computer' }),
  define('general.drafts', 'Start and save', 'Keep a recovery draft of unsaved edits', 'toggle', true, { scope: 'computer', help: 'Autosave of recovery drafts: kept in this browser and on this computer a moment after each edit, so closing a tab, a crash or cleared browser data does not lose work. Your .mt files are never written without Save.' }),
  // Appearance
  define('appearance.theme', 'Theme', 'Theme', 'choice', 'system', { options: choice(['system', 'System (follows the OS)'], ['light', 'Light'], ['dark', 'Dark'], ['warm', 'Warm dark (Claude colours)']) }),
  define('appearance.accent', 'Theme', 'The accent follows the active ribbon tab', 'toggle', true),
  define('appearance.viewport', 'Theme', 'Viewport colours', 'choice', 'follow', { options: choice(['follow', 'Follow theme'], ['light', 'Light'], ['dark', 'Dark']) }),
  define('appearance.customTheme', 'Theme', 'Imported theme', 'theme', ''),
  define('appearance.scale', 'Scale and text', 'Interface scale', 'choice', '100', { options: choice(['75', '75 %'], ['90', '90 %'], ['100', '100 %'], ['110', '110 %'], ['125', '125 %'], ['150', '150 %'], ['200', '200 %']), help: 'Also Ctrl + and Ctrl - in the window.' }),
  define('appearance.font', 'Scale and text', 'Interface font', 'choice', 'plex', { options: choice(...fontOptions(UI_FONTS)), help: 'A font that is not installed on this computer falls back to the next one. IBM Plex Sans ships with the app.' }),
  define('appearance.codeFont', 'Code editor', 'Code font', 'choice', 'jetbrains', { options: choice(...fontOptions(CODE_FONTS)), help: 'Used in the code editor, the MT text and numbers shown in monospace.' }),
  define('appearance.codeTheme', 'Code editor', 'Code theme', 'choice', 'auto', { cards: true, options: choice(['auto', 'Match the app'], ['mt-light', 'MT Light'], ['mt-dark', 'MT Dark'], ['solarized-dark', 'Solarized Dark'], ['high-contrast', 'High contrast']), help: 'The colours of the code editor only. "Match the app" uses MT Light in the light theme and MT Dark in the dark one. Status colours (built, failed, warning) are the same in every theme.' }),
  define('appearance.codeGroups', 'Code editor', 'Group headers over runs of one tool', 'toggle', true, { help: 'A thin header above three or more modules in a row that are the same tool, such as Hole at points x4. Display only; the text is not changed.' }),
  define('appearance.codeSeparators', 'Code editor', 'A thin line between modules', 'toggle', true, { help: 'A faint line above each module that has its own lines of values, so you can jump from module to module by eye. Display only; the text is not changed.' }),
  define('appearance.codeAlign', 'Code editor', 'Format lines up the = signs', 'toggle', true, { help: 'Format (Shift+Alt+F) pads the port names of one module binding lines so the = signs and the values form two neat columns.' }),
  define('appearance.codeSpacing', 'Code editor', 'Format spaces the blocks', 'toggle', true, { help: 'Format (Shift+Alt+F) puts one blank line before each block of a model (descriptor, about, outputs, parameters, steps ...), above the comment that sits over it, so a file reads as separate parts. Nothing inside a block changes.' }),
  define('appearance.codeIndent', 'Code editor', 'Format indents a module\'s bindings', 'toggle', true, { help: 'Format (Shift+Alt+F) writes the name.port = value lines of a module two spaces deeper than its module line. New modules are written the way the file already is, nested in a new file, so existing files only change when you run Format.' }),
  define('appearance.codeDefaults', 'Code editor', 'Show the defaults a module leaves out', 'toggle', true, { help: 'New modules only write the values you would tune. A dim hint at the end of the module line lists what was left at its default, so you can type it in to change it.' }),
  define('appearance.codeTyping', 'Code editor', 'Code an agent writes', 'choice', 'normal', { options: choice(['normal', 'Typed, with a cursor'], ['fast', 'Typed, faster'], ['off', 'Shown at once']), help: 'While an agent builds, its new lines appear as if they were typed, so you can see what is added. It speeds up when the agent is quicker, and a click in the code shows the rest at once.' }),
  define('appearance.codeWrap', 'Code editor', 'Wrap long lines in the code', 'toggle', true, { help: 'A line longer than the code view carries on in the next row, so narrowing the window or the pane never hides the end of a line. Off keeps one row per line and scrolls sideways. Alt+Z in the code view switches it too.' }),
  define('appearance.minimap', 'Code editor', 'Minimap in the code', 'toggle', true, { help: 'A thin strip at the right edge of the code that opens to the whole file when you point at it.' }),
  define('appearance.minimapScale', 'Code editor', 'Minimap size', 'choice', '2', { options: choice(['1', 'Small (1×)'], ['2', 'Medium (2×)'], ['3', 'Large (3×)']), help: 'How big the code is drawn in the open minimap: taller lines and wider text, in a wider strip.' }),
  define('appearance.codeSize', 'Code editor', 'Code text size', 'choice', 'medium', { options: choice(['small', 'Small (12 px on 20 px lines)'], ['medium', 'Medium (13 px on 21 px lines)'], ['large', 'Large (14 px on 23 px lines)']), help: 'The MT editor and every view that shows MT code.' }),
  // Documents: how a document reads on its script paper
  define('documents.font', 'Script', 'Script font', 'choice', 'mono', { options: choice(...fontOptions(DOC_FONTS)), help: 'The font of specifications, standards, manuals, reports and imported files in the Documents workspace. Anchors such as R-2.1 and expressions stay in monospace. A font that is not installed falls back to the next one.' }),
  define('documents.size', 'Script', 'Text size and line pitch', 'choice', 'medium', { options: choice(['small', 'Small (12 px on 20 px lines)'], ['medium', 'Medium (12.5 px on 22 px lines)'], ['large', 'Large (14 px on 24 px lines)']), help: 'The ruled lines follow the text size, so every line sits on a rule.' }),
  define('documents.ruled', 'Script', 'Ruled paper', 'toggle', true, { help: 'Faint horizontal rules and the book margin. Off: plain tinted paper.' }),
  // Layout
  define('layout.workspaceColours', 'Toolbar', 'Colour the ribbon by workspace', 'toggle', true, { help: 'Each workspace (Design, Fabricate, Review and so on) has its own accent colour.' }),
  define('layout.ribbonKindColours', 'Toolbar', 'Colour ribbon icons by kind', 'toggle', true, { help: 'Each button\'s icon takes the colour of what it does (sketch, add, cut, modify, pattern, material), the same colours the Browser uses for features. Off: one accent colour.' }),
  define('layout.toolbarLabels', 'Toolbar', 'Ribbon buttons', 'choice', 'labels', { options: choice(['labels', 'Icons and labels'], ['icons', 'Icons only']) }),
  define('layout.ribbonHidden', 'Toolbar', 'Hide the ribbon', 'toggle', false, { help: 'Hides the whole ribbon, tabs and all, for more room. A thin bar stays at the top: click it, press Ctrl+F1, or use Show the ribbon in the command palette (Ctrl+K) to bring it back.' }),
  define('layout.highlightActive', 'Toolbar', 'Highlight the command you just used', 'toggle', true),
  ...RIBBON_TAB_IDS.map(id => define(`layout.tab.${id}`, 'Toolbar tabs', RIBBON_TAB_LABELS[id], 'toggle', true, { help: id === 'sheetmetal' || id === 'weldments' || id === 'plastic' ? 'These also come forward by themselves when the model has such modules.' : '' })),
  // Groups of the ribbon that few models need (commandMap.js, `optional`): off until asked for, here or in the + menu beside the tabs
  define('layout.tool.flight', 'Optional tools', 'Flight, in Simulation > Dynamics', 'toggle', false, { help: 'Throws the open model as a glider and shows it fly. For planes and other models with wings.' }),
  define('layout.dialogButtons', 'Windows', 'OK and Cancel sit at the', 'choice', 'bottom', { options: choice(['bottom', 'Bottom'], ['top', 'Top']) }),
  // Audit PF-030: new installs get the panel at the left beside the Browser (one dock, as SolidWorks' PropertyManager). `was` keeps
  // everyone who already has saved settings on the side they had: the old default is written into their settings on load.
  define('layout.panelSide', 'Windows', 'Tool panels open', 'choice', 'left', { was: 'right', options: choice(['left', 'At the left, beside the Browser'], ['right', 'At the right, below the view cube']), help: 'Where the panel for a tool (Box, Fillet, Extrude ...) opens in the 3D view. You can also drag it by its title bar.' }),
  define('layout.keyHints', 'Toolbar', 'Show the key letter on ribbon buttons', 'toggle', true),
  define('layout.notices', 'Windows', 'Notices appear at the', 'choice', 'view', { options: choice(['view', 'Bottom of the 3D view'], ['top', 'Top centre, under the ribbon'], ['right', 'Bottom right'], ['centre', 'Bottom centre']) }),
  define('layout.browser', 'Browser', 'Browser panel', 'choice', 'opaque', { options: choice(['opaque', 'Opaque'], ['translucent', 'Translucent']) }),
  define('layout.browserReveal', 'Browser', 'Browser panel is', 'choice', 'shown', { options: choice(['shown', 'Always shown'], ['hover', 'Revealed on hover']) }),
  define('layout.browserColours', 'Browser', 'Browser colours', 'choice', 'combined', { options: choice(['combined', 'Combined'], ['kind', 'By kind'], ['model', 'Model colours'], ['sections', 'Sections only'], ['off', 'Off']), help: 'Colour in the Browser tree. By kind: each feature\'s icon shows what it does (sketch, add, cut, modify, pattern, material) and the origin uses the 3D view\'s axis colours. Model colours: each body shows its material, and a feature that failed or warned is marked. Sections: each group\'s icon has its own colour. Combined is all three.' }),
  define('layout.browserTimes', 'Browser', 'Build time beside each step', 'toggle', false, { help: 'Off: the time shows when the pointer rests on a step.' }),
  define('layout.statusBar', 'Status bar', 'Show the status bar', 'toggle', true),
  define('layout.nav.show', 'View tools', 'Show the view tools', 'toggle', true),
  define('layout.nav.position', 'View tools', 'Position', 'choice', 'centre', { options: choice(['left', 'Left'], ['centre', 'Centre'], ['right', 'Right']) }),
  define('layout.nav.size', 'View tools', 'Size', 'choice', 'regular', { options: choice(['compact', 'Compact'], ['regular', 'Regular']) }),
  define('layout.nav.idle', 'View tools', 'When idle', 'choice', 'always', { options: choice(['always', 'Always visible'], ['fade', 'Fade'], ['hover', 'Hide until hovered']) }),
  define('layout.nav.fit', 'View tools', 'Fit view button', 'toggle', true),
  define('layout.nav.views', 'View tools', 'Views menu', 'toggle', true),
  define('layout.nav.grid', 'View tools', 'Grid button', 'toggle', true),
  define('layout.nav.projection', 'View tools', 'Perspective or orthographic button', 'toggle', true),
  define('layout.nav.shadow', 'View tools', 'Ground shadow button', 'toggle', false),
  // Graphics (this computer)
  define('graphics.preset', 'Quality', 'Preset', 'choice', 'quality', { scope: 'computer', options: choice(['performance', 'Performance'], ['quality', 'Quality'], ['custom', 'Custom']), help: 'A preset sets the choices below together; changing one of them switches to Custom.' }),
  define('graphics.quality', 'Quality', 'Display quality', 'choice', 'normal', { scope: 'computer', options: choice(['coarse', 'Coarse (fastest)'], ['normal', 'Normal (default)'], ['fine', 'Fine (smoother)'], ['ultra', 'Ultra (slowest)']), help: 'Only the display. Designs and exports are not affected.' }),
  define('graphics.antialias', 'Edges and shading', 'Anti-aliasing', 'choice', 'on', { scope: 'computer', apply: 'rebuild', options: choice(['off', 'Off'], ['on', 'On']), help: 'Smooths jagged edges. Rebuilds the view.' }),
  define('graphics.supersampling', 'Edges and shading', 'Supersampling', 'choice', '1', { scope: 'computer', apply: 'rebuild', options: choice(['1', 'Off'], ['1.5', '1.5x'], ['2', '2x']), help: 'Draws the view larger and filters it down: very crisp, and heavier.' }),
  define('graphics.visualStyle', 'Edges and shading', 'Visual style', 'choice', 'shaded-edges', { scope: 'computer', options: choice(['shaded-edges', 'Shaded with edges'], ['shaded', 'Shaded'], ['wireframe', 'Wireframe'], ['hidden-line', 'Hidden line'], ['shaded-hidden', 'Hidden edges'], ['zebra', 'Zebra']) }),
  define('graphics.projection', 'Viewport', 'Projection', 'choice', 'perspective', { scope: 'computer', options: choice(['perspective', 'Perspective'], ['orthographic', 'Orthographic']) }),
  define('graphics.fov', 'Viewport', 'Field of view (perspective)', 'slider', 45, { scope: 'computer', min: 20, max: 120, step: 1, unit: '°' }),
  define('graphics.grid', 'Viewport', 'Grid', 'toggle', true, { scope: 'computer' }),
  define('graphics.featureColours', 'Viewport', 'Colour by feature', 'toggle', false, { scope: 'computer', help: 'In a part, every face drawn in the colour of the step that made it; in an assembly, every part in a colour of its own. With a legend. Also in the Style menu of the 3D view.' }),
  define('graphics.gridStyle', 'Viewport', 'Grid style', 'choice', 'frame', { scope: 'computer', options: choice(['frame', 'Frame: bright outline, calm lines'], ['soft', 'Soft edge: eased edge, corner marks'], ['plate', 'Ground plate: frame with a faint floor'], ['frame-corners', 'Frame with corner marks']), help: 'How the ground grid is drawn. All four are centred on the origin and labelled with how far they reach.' }),
  define('graphics.dimensions', 'Show in the view', 'Sizes on the model', 'choice', 'feature', { scope: 'computer', options: choice(['none', 'None'], ['feature', 'Selected feature'], ['all', 'All'], ['drawing', 'What a drawing needs']) }),      // DM-103, DM-146
  define('graphics.holeNotes', 'Show in the view', 'Hole notes', 'toggle', false, { scope: 'computer', help: 'The size, thread, fit and depth beside each hole.' }),      // DM-145, DM-149
  define('graphics.toleranceNotes', 'Show in the view', 'Datums and tolerances', 'toggle', true, { scope: 'computer' }),
  define('graphics.finishNotes', 'Show in the view', 'Surface finish', 'toggle', true, { scope: 'computer' }),
  define('graphics.welds', 'Show in the view', 'Welds', 'choice', 'full', { scope: 'computer', options: choice(['full', 'Full beads'], ['line', 'Lines along the seams'], ['hidden', 'Hidden']), help: 'Only the view: the weight, the lists and the exports keep the whole weld. Also under View options in the 3D view.' }),
  define('graphics.axes', 'Show in the view', 'Axis lines at the origin', 'toggle', true, { scope: 'computer', help: 'The X, Y and Z lines drawn in the scene. The gizmo in the corner is separate.' }),
  define('graphics.origin', 'Show in the view', 'Origin point (O)', 'toggle', true, { scope: 'computer', help: 'A small dot at the model origin.' }),
  define('graphics.axisX', 'Show in the view', 'X axis line', 'toggle', true, { scope: 'computer', help: 'Needs "Axis lines at the origin" to be on.' }),
  define('graphics.axisY', 'Show in the view', 'Y axis line', 'toggle', true, { scope: 'computer', help: 'Needs "Axis lines at the origin" to be on.' }),
  define('graphics.axisZ', 'Show in the view', 'Z axis line', 'toggle', true, { scope: 'computer', help: 'Needs "Axis lines at the origin" to be on.' }),
  define('graphics.planeXY', 'Show in the view', 'Origin plane XY (top)', 'toggle', false, { scope: 'computer', help: 'A translucent reference plane through the origin: the horizontal plane (model Z is up).' }),
  define('graphics.planeXZ', 'Show in the view', 'Origin plane XZ (front)', 'toggle', false, { scope: 'computer', help: 'A translucent reference plane through the origin, seen from the front.' }),
  define('graphics.planeYZ', 'Show in the view', 'Origin plane YZ (right)', 'toggle', false, { scope: 'computer', help: 'A translucent reference plane through the origin, seen from the side.' }),
  define('graphics.gizmo', 'Show in the view', 'Orientation gizmo', 'toggle', true, { scope: 'computer', help: 'The small X, Y, Z globe at the top right that turns with the view. Click a letter to look along that axis; point at the globe to see the edge and corner views too.' }),
  define('graphics.freedom', 'Show in the view', 'How a part can move', 'toggle', false, { scope: 'computer', help: 'On the part selected in an assembly: an arrow for each way it can still slide, a ring for each axis it can still turn about, a grey dot when it is held. While a mate is added or edited they show on its part anyway.' }),
  define('graphics.ghostOpacity', 'Viewport', 'How see-through a faded body is', 'slider', 0.14, { scope: 'computer', min: 0.05, max: 0.5, step: 0.01, help: 'Bodies faded with Fade others (Alt+G, or the right-click menu) are drawn this solid. Lower is fainter.' }),
  define('graphics.poseGhost', 'Viewport', 'Show the old place of moved parts', 'toggle', false, { scope: 'computer', help: 'While a body is moved or posed (a move, a motion step, a fold), a faint copy stays where it started.' }),
  define('graphics.groundShadow', 'Viewport', 'Ground shadow', 'toggle', false, { scope: 'computer' }),
  define('graphics.ao', 'Viewport', 'Ambient occlusion', 'toggle', false, { scope: 'computer', help: 'Soft contact shadows in crevices and where parts meet, so a model looks more solid. It costs speed on heavy models, so it starts off.' }),
  define('graphics.points', 'Viewport', 'Point markers', 'toggle', true, { scope: 'computer' }),
  define('graphics.fps', 'Viewport', 'Frame rate', 'toggle', false, { scope: 'computer' }),
  // Lighting: a key light you can aim, a sky/ground fill and presets (Review > View > Light changes these)
  define('lighting.preset', 'Light', 'Preset', 'choice', 'studio', { scope: 'computer', options: choice(['studio', 'Studio'], ['daylight', 'Daylight'], ['soft', 'Soft box'], ['dramatic', 'Dramatic'], ['night', 'Night'], ['custom', 'Custom']), help: 'Choosing a preset sets the four sliders below and the tint. Moving a slider makes it Custom.' }),
  define('lighting.tint', 'Light', 'Tint', 'choice', 'neutral', { scope: 'computer', options: choice(['neutral', 'Neutral'], ['warm', 'Warm'], ['cool', 'Cool'], ['night', 'Night blue']) }),
  define('lighting.key', 'Key light and fill', 'Brightness', 'slider', 1.0, { scope: 'computer', min: 0, max: 3, step: 0.05 }),
  define('lighting.azimuth', 'Key light and fill', 'Direction around the model', 'slider', 235, { scope: 'computer', min: 0, max: 360, step: 5, unit: '°' }),
  define('lighting.elevation', 'Key light and fill', 'Height above the horizon', 'slider', 50, { scope: 'computer', min: 5, max: 85, step: 1, unit: '°' }),
  define('lighting.ambient', 'Key light and fill', 'Sky and ground fill', 'slider', 1.1, { scope: 'computer', min: 0, max: 3, step: 0.05, help: 'Light from everywhere, so shadowed sides are not black.' }),
  // Design
  define('design.units', 'Units and precision', 'Display units', 'choice', 'mm', { options: choice('mm', 'cm', 'm', 'in', 'ft'), help: 'How sizes are shown in the status bar, sweep and properties. Expressions in the model keep their own units.' }),
  define('design.lengthDecimals', 'Units and precision', 'Length decimals', 'number', 2, { min: 0, max: 6, step: 1 }),
  // Audit PF-062 (2026-12-08): dual dimensions and fractional inches on dimension labels and the 3D handle (value boxes stay decimal)
  define('design.dualUnits', 'Units and precision', 'Dual dimensions: also show', 'choice', '', { options: choice(['', 'No second unit'], ['mm', 'mm'], ['cm', 'cm'], ['m', 'm'], ['in', 'in'], ['ft', 'ft']), help: 'A second unit in brackets after each length on dimension labels and the 3D handle, such as 25.4 mm [1 in].' }),
  define('design.inchFractions', 'Units and precision', 'Inches as fractions', 'choice', '0', { options: choice(['0', 'No: decimals'], ['2', 'Halves'], ['4', 'Quarters'], ['8', 'Eighths'], ['16', 'Sixteenths'], ['32', '1/32'], ['64', '1/64']), help: 'Inches shown as 1 3/8 in on labels, to the nearest fraction chosen. What you type stays a decimal or an expression.' }),
  define('design.feetInches', 'Units and precision', 'Feet with inches', 'toggle', false, { help: 'When lengths are shown in feet, write them as 5\' 6 1/2" instead of 5.542 ft. Applies to labels.' }),
  define('design.livePreview', 'Feature panels', 'Preview while changing a feature', 'toggle', true, { help: 'Show the result in the 3D view a moment after each change in a feature panel. Turn it off on a heavy model: the model is built once, when you press OK or Apply (audit PF-031).' }),
  define('design.previewFeatureOnly', 'Feature panels', 'While editing a feature, build the model only up to it', 'toggle', true, { help: 'As SolidWorks rolls the tree back while you edit a feature: the preview builds that feature and those before it, not the features after it, so each change shows sooner (ToolBox, editing a hammer placement: 0.9 s instead of 1.5 s). OK builds the whole model (Round 3 PF-031).' }),
  // Hands-on HS-02 (2026-12-08): the default keeps the camera; turning to the whole model after every OK lost the zoom used to pick the next edge
  define('design.afterFeature', 'Sketching', 'When a feature is added', 'choice', 'stay', { options: choice(['stay', 'Stay in the current view'], ['iso', 'Isometric view, fitted to the screen'], ['fit', 'Fit the model in the current view']), help: 'After Extrude, Revolve, Fillet and the other features are inserted, the view stays where it is, so a zoom used to pick edges is kept. Choose Isometric or Fit to see the whole model after each feature instead.' }),
  define('design.afterSketch', 'Sketching', 'When a sketch ends', 'choice', 'iso', { options: choice(['iso', 'Isometric view, fitted to the screen'], ['plane', 'Fit the sketch and its grid, face-on'], ['fit', 'Fit the model in the view'], ['previous', 'Back to the view from before the sketch'], ['stay', 'Stay in the current view']), help: 'The sketch is drawn flat-on. Isometric shows it in the model once it is finished. "Back to the view from before" and "Stay" are the other two choices SolidCraft offers for "When a sketch ends". Cancelling only goes back when the previous view is chosen.' }),
  define('design.ghostOthers', 'Sketching', 'Other bodies while one is selected', 'choice', 'normal', { options: choice(['normal', 'Drawn as they are'], ['faded', 'Faded, so the selected body stands out']), help: 'Faded bodies are still there to look at and snap to. Right-click a body for Hide, Hide others and Fade others at any time.' }),
  define('design.hiddenBar', 'Sketching', 'Remind me when bodies are hidden or faded', 'toggle', true, { help: 'A small bar low in the 3D view says how many bodies are hidden or faded and has a Show all button.' }),
  define('sketch.dragToMove', 'Sketch editing', 'Drag a point or line to move it under the drawing tools', 'toggle', true, { help: 'Press on something already drawn and drag to move it; a plain click still draws. Off: dragging works only under the Select tool.' }),
  define('sketch.autoConstrain', 'Sketch editing', 'Make nearly level or upright lines horizontal or vertical', 'toggle', true, { help: 'A line drawn within a few degrees of level or upright gets a Horizontal or Vertical rule. Select its H or V mark and press Delete to remove one.' }),
  define('sketch.snapAngle', 'Sketch editing', 'Angle snap: a line within 2 degrees of a multiple of this many degrees snaps to it', 'number', 15, { min: 0, max: 90, step: 5, help: 'Drawing a line, the pointer snaps to 0, 15, 30, 45 ... degrees when it is close to one (Alt turns snaps off for a click). 0 turns the angle snap off.' }),
  define('sketch.escapeTwiceFinishes', 'Sketch editing', 'Press Esc twice to finish the sketch', 'toggle', false, { help: 'With nothing to cancel (the Select tool, nothing selected), a second Esc within a moment finishes the sketch, as in SolidCraft. Off: Esc never finishes.' }),
  define('sketch.gridSpacing', 'Sketch editing', 'Grid spacing in mm (0: follows the zoom)', 'number', 0, { min: 0, max: 1000, step: 1, help: 'The sketch grid (Sketch > Grid) and Snap to grid use this step. 0 lets the grid follow the zoom. When the lines would crowd together on screen, every tenth line is shown instead.' }),   // audit SK-086
  define('sketch.enterRepeats', 'Sketch editing', 'Enter repeats the last drawing tool', 'toggle', false, { help: 'Under Select, with nothing being drawn, Enter takes up the drawing tool used last (Line, Circle, Dimension ...), as Enter repeats the last command in SolidWorks. Off: a plain Enter only ends a line chain or a spline.' }),   // audit SK-084
  define('sketch.cursorCoordinates', 'Sketch editing', 'Show the pointer position beside it', 'toggle', false, { help: 'The position in millimetres from the sketch origin follows the pointer, under any other readout. The status line always shows it.' }),
  define('sketch.hideGlyphsFar', 'Sketch editing', 'Hide the relation marks when zoomed far out', 'toggle', true, { help: 'The H, V, equal and other marks beside shapes are hidden while the sketch is small on the screen, so they do not cover it; zoom in and they return.' }),
  // Audit SK-061 (2026-12-08): off by default. SolidWorks asks nothing after a drag, and the bar came up after each drag of an undimensioned
  // line end. Turned on, the length it offers is in the document's units and decimals (lengthValue), not three decimals.
  define('sketch.keepLength', 'Sketch editing', 'Offer to keep a line\'s length after dragging its end', 'toggle', false),
  define('sketch.overrideDimsOnDrag', 'Sketch editing', 'Override dimensions on drag', 'toggle', false, { help: 'Dragging a dimensioned point or line past its value updates the dimension to what the drag made, instead of the dimension holding the shape back (SolidWorks: Override Dims on Drag/Move). Only plain values like 25 mm or w = 25 mm are overridden; an expression or a parameter reference still holds. Ctrl+Z undoes the whole drag.' }),
  // Audit SK-028 (2026-12-08): dimension values are plain text with a halo, sized here, as SolidWorks takes their size from Options
  define('sketch.dimTextSize', 'Sketch editing', 'Size of dimension values', 'choice', 'normal', { options: choice(['small', 'Small (11 px)'], ['normal', 'Normal (12 px)'], ['large', 'Large (14 px)'], ['larger', 'Larger (16 px)']), help: 'The values on a sketch\'s dimensions. A driven (reference) value is grey and in brackets.' }),
  // Audit SK-062 (2026-12-08): Fusion and Onshape take a circle's diameter while it is drawn; SolidWorks its radius
  define('sketch.circleTyped', 'Sketch editing', 'A circle\'s size while drawing', 'choice', 'radius', { options: choice(['radius', 'Radius (R), as SolidWorks'], ['diameter', 'Diameter (Ø), as Fusion and Onshape']), help: 'What the readout beside the pointer shows while a centre circle is drawn, and what a number typed then sets. The circle gets that dimension: a radius, or a diameter.' }),
  define('sketch.pickRadius', 'Sketch editing', 'How close the cursor must be to pick a line', 'choice', 'normal', { options: choice(['tight', 'Tight'], ['normal', 'Normal'], ['generous', 'Generous']), help: 'Generous is easier on a touch screen or a busy sketch; tight avoids grabbing the wrong line.' }),
  // Audit SK-072 / SK-074 (2026-12-08): the sketch's snaps and inference radius live here (with the profile), not in the browser or the sketch's Properties
  define('sketch.inferenceRadius', 'Sketch snaps', 'Inference radius: how near (px) a point must line up to show a guide', 'number', 7, { min: 1, max: 48, step: 1, help: 'The pointer shows a dotted "in line" guide to a point it is within this many pixels of lining up with, horizontally or vertically.' }),
  define('sketch.snap.midpoint', 'Sketch snaps', 'Snap to midpoints', 'toggle', true, { help: 'Also the snap strip in the view bar of the sketch, and right-click > Quick snaps.' }),
  define('sketch.snap.edge', 'Sketch snaps', 'Snap onto lines and their intersections', 'toggle', true),
  define('sketch.snap.quadrant', 'Sketch snaps', 'Snap to quadrant points of circles and ellipses', 'toggle', true),
  define('sketch.snap.direction', 'Sketch snaps', 'Snap perpendicular / tangent to the line a new line starts on', 'toggle', true),
  define('sketch.snap.inference', 'Sketch snaps', 'Alignment guides to other points', 'toggle', true),
  define('sketch.snap.angle', 'Sketch snaps', 'Angle snap', 'toggle', true),
  define('sketch.snap.length', 'Sketch snaps', 'Length snap (Shift)', 'toggle', true),
  define('sketch.snap.body', 'Sketch snaps', 'Snap to body corners and edges', 'toggle', true),
  define('design.angleDecimals', 'Units and precision', 'Angle decimals', 'number', 1, { min: 0, max: 4, step: 1 }),
  define('design.sheetSize', 'Drawing sheets', 'Sheet size', 'choice', 'auto', { options: choice(['auto', 'Automatic (A4 when the part fits at 1:1, otherwise A3)'], ['A4', 'A4'], ['A3', 'A3'], ['A', 'A (8.5 x 11 in)'], ['B', 'B (11 x 17 in)']), help: 'Paper for Drawing sheet exports (ISO 5457 border, zones and an ISO 7200 title block). The scale is the largest ISO 5455 standard scale that fits.' }),
  define('design.sheetOrientation', 'Drawing sheets', 'Orientation', 'choice', 'auto', { options: choice(['auto', 'Usual (A4 portrait, A3 landscape)'], ['portrait', 'Portrait'], ['landscape', 'Landscape']) }),
  define('design.projection', 'Drawing sheets', 'Projection method', 'choice', 'first', { options: choice(['first', 'First angle (ISO, Europe)'], ['third', 'Third angle (ASME, North America)']), help: 'Where the views go: first angle puts the view from above below the front view; third angle puts it above.' }),
  define('design.sheetHidden', 'Drawing sheets', 'Show hidden lines', 'toggle', true),
  define('design.sheetIso', 'Drawing sheets', 'Add an isometric view', 'toggle', true),
  define('design.sheetHoleTable', 'Drawing sheets', 'Tag the holes and list them in a hole table', 'toggle', false),
  define('design.stepArrows', 'Units and precision', 'Step values with the arrow keys and the wheel', 'toggle', false, { help: 'In number fields: arrow keys change a plain number by 1, Shift by 10, Alt by 0.1.' }),
  // Audit SK-023 (2026-12-08): the increment of the sketch's value boxes, as SolidWorks sets its spin box increment in Options
  define('design.stepSize', 'Units and precision', 'Step of the ▲ ▼ buttons in a value box', 'number', 1, { min: 0.001, max: 1000, step: 0.1, help: 'How much one click on ▲ or ▼ beside a dimension or typed value changes it, in the box\'s own unit. The arrow keys and the mouse wheel over the box (while you type in it) step the same: Shift steps ten times as much, Alt a tenth. The step is shown beside the buttons.' }),
  define('select.bodies', 'Selecting', 'Bodies can be selected in the 3D view', 'toggle', true, { help: 'View > Select filter. Off: a click in the 3D view selects nothing (use the Browser).' }),
  define('select.components', 'Selecting', 'Select whole components', 'toggle', false, { help: 'Picking a body selects the visible bodies of its component together.' }),
  define('select.faces', 'Selecting', 'Faces can be picked', 'toggle', true, { help: 'View > Select filter: picks for point fields, right-clicks and face commands.' }),
  define('select.edges', 'Selecting', 'Edges can be picked', 'toggle', true, { help: 'View > Select filter.' }),
  define('select.planes', 'Selecting', 'Planes can be picked', 'toggle', true, { help: 'View > Select filter (audit PF-055): off, a click goes through planes, the origin planes too.' }),
  define('select.axes', 'Selecting', 'Axes and lines can be picked', 'toggle', true, { help: 'View > Select filter: construction lines and axes.' }),
  define('select.sketches', 'Selecting', 'Sketches can be picked', 'toggle', true, { help: 'View > Select filter: sketches, profiles and curves drawn in the 3D view.' }),
  define('select.points', 'Selecting', 'Points can be picked', 'toggle', true, { help: 'View > Select filter: construction points.' }),
  define('select.dimensions', 'Selecting', 'Dimensions can be picked', 'toggle', true, { help: 'View > Select filter (Round 3 PF-055): a click on a sketch dimension shown in the 3D view opens its value to edit. Off: the click goes through to the body behind.' }),
  define('select.vertices', 'Selecting', 'Corners can be picked (points snap to them)', 'toggle', true, { help: 'View > Select filter.' }),
  define('select.shiftAddsOnly', 'Selecting', 'Shift adds only; Ctrl / Cmd toggles', 'toggle', false, { help: 'On: Shift adds, Ctrl/Cmd toggles. Off (default): both toggle.' }),
  // Tools
  define('tools.viewOnInsert', 'Insert and joints', 'Turn the view to isometric when Insert opens', 'toggle', false),
  define('tools.driveStep', 'Insert and joints', 'Angle step of a joint slider', 'number', 1, { min: 0.1, max: 15, step: 0.1, unit: '°' }),
  // Navigation
  define('filelayout.use', "A file's own layout", 'When a file carries its own layout', 'choice', 'ask', { options: choice(['ask', 'Ask'], ['always', 'Always use it'], ['never', 'Never']), help: 'A file can keep a window layout (Saved layouts > Keep with this file), for a tutorial or a hand-over. Ask shows a quiet bar when such a file opens; your own layout never changes without a click. Always uses it at once; Never ignores it.' }),
  define('nav.mapping', 'Mouse', 'Mouse mapping', 'choice', 'default', { options: choice(...PRESETS.map(preset => [preset.id, preset.label])), help: 'The mouse of another CAD program. Change single gestures below.' }),
  define('nav.gestures', 'Mouse', 'Gestures', 'gestures', {}),
  define('nav.gestureMenu', 'Mouse', 'Right-drag opens the S bar (mouse gestures)', 'toggle', true, { help: 'With a mouse mapping whose right button has no camera job (SolidWorks, Blender, NX ...): drag with the right button and let go toward a command of the S bar. A right-click without a drag still opens the menu.' }),
  define('nav.zoomToCursor', 'Mouse', 'Zoom toward the cursor', 'toggle', true),
  define('nav.reverseZoom', 'Mouse', 'Reverse zoom direction', 'toggle', false),
  define('nav.smooth', 'Mouse', 'Smooth wheel zoom and orbit', 'toggle', true),
  define('nav.wheelSpeed', 'Mouse', 'Wheel zoom speed', 'slider', 1, { min: 0.2, max: 3, step: 0.1, unit: '×' }),
  define('nav.orbitPerspective', 'View', 'Perspective while orbiting, orthographic when still', 'toggle', false, { scope: 'computer', help: 'With the Orthographic projection: the view turns perspective while you orbit, which feels natural, and returns to orthographic when you stop, which is best for reading dimensions.' }),
  define('nav.fitSize', 'View', 'Home and Fit size', 'slider', 100, { min: 50, max: 200, step: 5, unit: '%', help: 'How much of the view a fitted model fills; larger leaves more room around it.' }),
  define('nav.middleDouble', 'View', 'Middle double-click', 'choice', 'fit', { options: choice(['fit', 'Fit the model'], ['home', 'Go Home (isometric)'], ['none', 'Nothing']) }),
  define('nav.animate', 'View', 'Animate view changes', 'toggle', true),
  define('nav.animationSpeed', 'View', 'Animation speed', 'slider', 1, { min: 0.5, max: 3, step: 0.1, unit: '×' }),
  // Shortcuts (edited on their own page)
  define('shortcuts.bindings', 'Shortcuts', 'Key bindings', 'keymap', {}),
  define('shortcuts.bar', 'Shortcuts', 'S bar commands', 'keymap', {}),   // { part: [ids], sketch: [ids] } (shortcutBar.js, audit X-007)
  // Assistant
  // Assistant, in three parts (the user, 2026-12-11: it was scattered): Common, Chat (its look, its changes, the Chat model card under it
  // and the models other jobs may use instead), and Bot (the helper in the corner and its voice). Sections show in this order.
  define('assistant.show', 'Common', 'Show AI features', 'toggle', true, { scope: 'computer', help: 'Off hides the Chat panel. LOOM never needs an AI subscription to model.' }),
  define('assistant.recording', 'Common', 'Record errors to improve LOOM', 'toggle', false, { scope: 'computer', help: 'Counts the errors you meet and signs of trouble (the same error twice, an undo right after a command) in this computer\'s feedback folder. Never what you type, your models or your chat. Reports are only shared when you send them.' }),
  define('assistant.chatSize', 'Chat', 'Text size', 'choice', 'medium', { options: choice(['small', 'Small (13 px)'], ['medium', 'Medium (14 px)'], ['large', 'Large (16 px)'], ['larger', 'Larger (18 px)']), help: 'The messages, the answers and the box you type in. The rest of the app keeps its own size (Appearance > Interface scale).' }),
  define('assistant.chatColour', 'Chat', 'Answer colours', 'choice', 'colour', { options: choice(['colour', 'Coloured, easy to follow'], ['plain', 'Plain text']), help: 'Coloured answers: headings and list numbers in orange, the label of each point in bold orange, tool, file and module names in green code, and a line under each answer with the model, the time and its speed. The live build card colours its steps the same way.' }),
  define('assistant.chatFont', 'Chat', 'Answer font', 'choice', 'sans', { options: choice(['sans', 'Sans, as the rest of the app'], ['serif', 'Serif, for reading']), help: 'The font of the answers. Serif reads like a book, as Claude sets its replies; your messages, the cards and the rest of the app stay in sans.' }),
  define('assistant.chatWidth', 'Chat', 'Message width', 'choice', 'normal', { options: choice(['narrow', 'Narrow (640 px)'], ['normal', 'Normal (760 px)'], ['wide', 'Wide (1000 px)'], ['full', 'The whole panel']), help: 'How wide the column of messages and the box you type in may grow when the Chat panel is wide. Short lines are easier to read; wide suits tables and code.' }),
  define('assistant.chatMotion', 'Chat', 'Movement in the chat', 'choice', 'system', { options: choice(['system', 'Follow the system setting'], ['reduce', 'Reduce'], ['full', 'Full']), help: 'Reduce stops the blinking caret while an answer is written, the spinning icons, the sliding side view and smooth scrolling. "Follow the system" reduces it when Windows or macOS is set to show fewer animations.' }),
  define('assistant.chatSound', 'Chat', 'Sound when done', 'choice', 'always', { scope: 'computer', options: choice(['always', 'Always'], ['away', 'Only when I am in another window'], ['off', 'Never']), help: 'A short sound when an answer or a build is done, when an agent asks you something, and a lower one when it stopped on an error. An answer that is there within three seconds makes none.' }),
  define('assistant.chatChanges', 'Chat', 'Changes the Chat proposes', 'choice', 'draft', { options: choice(['draft', 'Write changes that pass every check straight into the code (Undo any time)'], ['ask', 'Ask me before each one']), help: 'What the Chat may do with a change it proposes. Either way a change is built, measured and checked against the project rules first, nothing is saved until you save, and a change like one you rejected before always waits for you. Also chosen beside the Chat box.' }),
  define('assistant.chatBuild', 'Chat', 'How the Chat builds', 'choice', 'agent', { options: choice(['agent', 'Live, by the design agent'], ['edit', 'One proposed change (small models)']), help: 'What the Chat does with a request to change the open model, to make a new part, or to build a drawing. Live: it hands the work to the design agent (the Agent model), which builds it in your unsaved draft step by step with every tool, as /live does; you see each step and can stop it. A new part goes in a new file when the open one already holds a model. One proposed change: the Chat writes one edit itself and proposes it, and plans a new part on a card first; better for a small model. Questions are always answered by the Chat itself.' }),
  define('assistant.chatWeb', 'Chat', 'Web pages', 'choice', 'on', { options: choice(['on', 'The Chat and its agents may search the web and open pages'], ['off', 'Never open web pages']), help: 'A page you link is read for its sizes and pictures and shown to you before anything is built. When a design must fit something real whose size you did not give (a phone, a bottle, a bearing), the agents look it up after your own documents and the standard parts, and say which size came from which page and what they assumed. Pages open in a headless browser on this computer; searches go to DuckDuckGo with the name of the thing only. Off: never, for the Chat and every agent.' }),
  define('assistant.agentModel', 'Chat: other models (empty = the Chat model; also on Agentic > Agents)', 'Agent model', 'text', '', { models: true, scope: 'computer', max: 80, placeholder: 'the Chat model', help: 'The large language model that works on your models through the agentic workspace: it edits a draft with tools, measures it against the Brief and proposes the change for you to apply. Empty means the Chat model, so the Chat and the builds it starts share one loaded model; with no Chat model, MT_AGENT_MODEL in .env, else the largest Ollama model installed that can use tools. Before a run the Studio unloads other models to make room for it, and says so if its model does not load within 90 s. Agentic > Agents > Agents shows every assistant’s model and its scores. Use a big one (a 27B model or more): small models cannot hold a design task together. The helper bot uses a separate small model (Helper model).' }),
  define('assistant.monthlyBudget', 'Chat: other models (empty = the Chat model; also on Agentic > Agents)', 'Monthly budget for online models (0 = none)', 'number', 0, { min: 0, max: 100000, step: 1, scope: 'computer', help: 'Shown on Agentic > Agents beside what the online models cost this month (PG-025). Local models cost nothing here. It is a figure to watch, not a stop: a run is held only by its own token budget.' }),
  define('assistant.agentThinking', 'Chat', 'Thinking of OpenCode and the Claude Agent', 'choice', 'medium', { options: choice(['default', 'As the model is set'], ['low', 'Low'], ['medium', 'Medium'], ['high', 'High']), help: 'How much a model of OpenCode or the Claude Agent thinks before it acts, when it has such a setting. What it thinks is shown on the build card. Some models show no thinking unless one of Low, Medium or High is chosen; High is slower and uses more of a free limit. Also in the Chat\'s model menu.' }),
  define('assistant.readerModel', 'Chat: other models (empty = the Chat model; also on Agentic > Agents)', 'Drawing reader model', 'text', '', { models: true, scope: 'computer', max: 80, placeholder: 'the Agent model if it can see, else the largest that can', help: 'The model that reads a drawing, hand sketch or photo into a part spec before an agent builds it (Agents, Proposals, From a drawing). It must see images. An Ollama cloud model (a name ending in :cloud, such as kimi-k3:cloud) runs on ollama.com through the Ollama on this computer, which must be signed in with cloud models allowed; the drawing is then sent to ollama.com. Empty means the Agent model if it can see images, else the largest installed model that can.' }),
  define('assistant.readerAttempts', 'Chat: other models (empty = the Chat model; also on Agentic > Agents)', 'Readings per drawing', 'choice', '1', { scope: 'computer', options: choice(['1', 'One reading'], ['3', 'Best of three']), help: 'Best of three reads the drawing three times at once and keeps the reading the harness checks best (it builds, the views agree, the volume matches the drawing). A model reads the same drawing differently from run to run, so this is steadier; it costs three times as much with a cloud model and takes about as long as one reading.' }),
  define('assistant.helpBot', 'Bot', 'Show the helper bot in the corner', 'toggle', true, { scope: 'computer', help: 'A bot in the corner that answers questions about LOOM and MT, explains errors and takes bug reports. It can be Oscar, Aref, Mehdi or Hamideh (choose below). It answers with a small model when one is available, and from the tutorials and FAQ alone when not.' }),
  define('assistant.helper', 'Bot', 'Who helps', 'choice', 'oscar', { scope: 'computer', options: choice(['oscar', 'Oscar'], ['aref', 'Aref'], ['mehdi', 'Mehdi'], ['hamideh', 'Hamideh']), help: 'Who the bot in the corner is: Oscar (the default), Aref, Mehdi or Hamideh. They answer the same way; each has a face and a voice of their own. You can also pick one from the panel of the bot, with the change-helper button in its header.' }),
  define('assistant.helperModel', 'Bot', 'Helper model', 'text', '', { scope: 'computer', max: 80, placeholder: 'automatic: the smallest installed model', help: 'The small language model that writes the answers of the helper from the tutorials, the FAQ and the library. Leave it empty and LOOM picks the smallest Ollama model that can use tools and answers at once (for example llama3.2:3b); it looks on the Ollama of the Chat model first, then on this computer. Type a model name such as llama3.2:3b or qwen3-vl:4b-instruct to choose one. A small model is enough here and much quicker than the Chat model. With none available the helper answers from the search alone.' }),
  define('assistant.helperAnswers', 'Bot', 'Helper answers', 'choice', 'assistant', { scope: 'computer', options: choice(['assistant', 'Assistant: app checks + knowledge graph (normal)'], ['app', 'From the app'], ['graph', 'Model + knowledge graph'], ['manual', 'Model with the whole manual'], ['bare', 'Model alone (nothing looked up)']), help: 'How the helper answers. Assistant: the app checks the question first (an error it knows, spelling, a change to your model for the Chat panel, a made-up name, a question too vague), then the helper model reads the app’s pages through the knowledge graph and answers from what it read; it remembers the last few questions, can ask what you mean, and needs a model that uses tools: qwen3.5:4b when it is installed, else the helper model (or the one picked in Model for comparing). From the app: it looks up the buttons, the FAQ and the MT grammar, and the helper model only picks among what it found, so every answer names a real button. Model with the whole manual: the helper model is given everything the app knows about itself (about 90,000 words) and answers from that; it needs a model with a long context (MiMo, Bonsai 2, llama3.2) and the first question takes a while. Model alone: the model answers from what it knows, nothing looked up. Model + knowledge graph: the model starts from a map of the app and moves through its pages (buttons, settings, classes, tutorials, FAQ, MT language) with search and open, and answers from what it read. The other two are for comparing: their answers are not checked and have no Show me.' }),
  define('assistant.compareModel', 'Bot', 'Model for comparing', 'text', '', { scope: 'computer', max: 80, placeholder: 'the helper model', help: 'The model that answers when Helper answers is not "From the app" (Assistant, Model alone, Model with the whole manual, the knowledge graph) (also chosen in the helper panel, which lists the installed models). Switching it there unloads the last one from the GPU. Empty: qwen3.5:4b for Assistant when it is installed, else the helper model.' }),
  define('assistant.stuckHelp', 'Bot', 'The helper offers help when you seem stuck', 'toggle', false, { scope: 'computer', help: 'When the same error comes twice, or you undo a command right after it, the helper raises a hand once (once for each kind of trouble in a session) and offers to explain the error or show how the command is used. Nothing is sent anywhere: it is between you and the helper.' }),
  define('assistant.helpersAsk', 'Bot', 'Helpers may ask each other', 'toggle', true, { scope: 'computer', help: 'When the helper in the corner is not sure of an answer, they say so and ask a colleague (Oscar, Aref, Mehdi or Hamideh) to take a second look, and now and then they hand over a question for company. Never for error explanations or bug reports. The colleague answers once, then the helper you chose is back. Off: the helper you chose always answers alone.' }),
  define('assistant.helpBotRemember', 'Bot', 'The helper stays where I drag them after a reload', 'toggle', false, { scope: 'computer', help: 'Off: a reload puts the helper back at the foot of the divider. On: the place you dragged them to is remembered on this computer.' }),
  define('assistant.voice', 'Bot: voice', 'The helper speaks its answers', 'toggle', false, { scope: 'computer', help: 'The helper reads the prose of its answers aloud (never code or links), for answers and error explanations. Turn it off here, or with the speaker button on its panel. Nothing is spoken until an answer arrives.' }),
  define('assistant.voiceEngine', 'Bot: voice', 'Voice', 'choice', 'phonon', { scope: 'computer', options: choice(['phonon', 'Phonon'], ['browser', 'This computer']), help: 'Phonon is a small speech model that runs on this computer (Windows, macOS and Linux); setup installs it. This computer is the voice built into your browser, which needs no setup. If Phonon cannot speak, the helper uses the browser voice and says why once.' }),
  ...Object.values(PERSONAS).map(person => define(`assistant.voiceOf.${person.id}`, 'Bot: voice', `Voice: ${person.name}`, 'choice', '', { scope: 'computer', hear: person.id, options: voiceChoices(person), help: `The Phonon voice ${person.name} speaks with. A voice is fetched the first time it speaks (well under 1 MB). The speaker button lets you hear it.` })),
  define('assistant.voiceName', 'Bot: voice', 'One voice for all', 'text', '', { scope: 'computer', max: 40, placeholder: 'the helper own voice', help: 'Leave empty and each helper speaks with the voice chosen above. Type the name of a Phonon voice, such as Maeve, to use one voice for every helper instead.' }),
  define('assistant.voiceGreeting', 'Bot: voice', 'Greeting when I open the helper', 'text', '', { scope: 'computer', max: 40, placeholder: 'their own greeting', help: 'What the helper says when you click them with their voice on. Empty means their own: Hi! for Oscar, Hey, good to see you! for Aref, Hello! What can I do? for Mehdi, Hi there! for Hamideh. Phonon speaks English and reads any other language with the wrong pronunciation, so keep to English.' }),
];

// Help for settings that were defined without any (their label said it all, which told a person or the help bot nothing). Filled in here so every setting explains itself.
const HELP = {
 "general.reopen": "When on, the designs that were open when you closed the Studio open again at the next start.",
 "appearance.theme": "Light, dark, or follow the computer. The ribbon bar button cycles the same choice.",
 "appearance.accent": "When on, the ribbon and tabs take the accent colour of the workspace or tab you are in.",
 "appearance.viewport": "Whether the 3D view background follows the app theme or stays in its own colours.",
 "appearance.customTheme": "A theme file you imported: its colours replace the built-in ones until you remove it.",
 "layout.toolbarLabels": "Show the ribbon buttons with icons and names, or icons only to fit more on screen.",
 "layout.highlightActive": "Marks the ribbon button you used last, so you can find it again.",
 "layout.dialogButtons": "Whether OK and Cancel sit at the bottom or the top of a tool panel.",
 "layout.keyHints": "Show the key letter on ribbon buttons that have a one-key shortcut.",
 "layout.notices": "Where short messages appear: at the bottom of the 3D view (routine news in the middle, problems at the right), or elsewhere. The bell in the status bar lists them all.",
 "layout.browser": "Draw the Browser panel solid, or see-through so the model shows behind it.",
 "layout.browserReveal": "Keep the Browser always shown, or hide it until the pointer reaches its edge.",
 "layout.statusBar": "Show or hide the bar at the bottom with the file, status, sizes and graphics card.",
 "layout.nav.show": "Show or hide the view tools bar under the 3D view (fit, zoom, views, grid, style).",
 "layout.nav.position": "Put the view tools at the left, centre or right under the 3D view.",
 "layout.nav.size": "Regular or compact buttons for the view tools.",
 "layout.nav.idle": "Whether the view tools always show, fade when you are not using them, or appear on hover.",
 "layout.nav.fit": "Show the Fit view button in the view tools.",
 "layout.nav.views": "Show the Views menu (standard and saved views) in the view tools.",
 "layout.nav.grid": "Show the grid on/off button in the view tools.",
 "layout.nav.projection": "Show the perspective / orthographic switch in the view tools.",
 "layout.nav.shadow": "Show the ground shadow on/off button in the view tools.",
 "graphics.visualStyle": "How the model is drawn: shaded with edges, shaded, wireframe, hidden-edge views, hidden line, or zebra stripes that follow every edit.",
 "graphics.projection": "Perspective (things farther away look smaller) or orthographic (parallel lines stay parallel: the engineering view).",
 "graphics.fov": "How wide the perspective camera sees, in degrees: larger is more wide-angle and more distorted.",
 "graphics.grid": "Show the floor grid in the 3D view.",
 "graphics.groundShadow": "Show a soft shadow under the model on the floor, which helps read height.",
 "graphics.points": "Draw the model's points as small markers; off hides them (and stops them being picked).",
 "graphics.fps": "Show the frame rate in the corner of the 3D view, to check performance.",
 "lighting.tint": "The colour cast of the scene light: neutral, warm or cool.",
 "lighting.key": "Brightness of the key (main) light, 1 is the default.",
 "lighting.azimuth": "The direction the key light comes from around the model, in degrees seen from above: 270 is straight in front (the Front view), 180 the left, 0 the right, 90 behind.",
 "lighting.elevation": "How high the key light is above the horizon, in degrees: 90 is straight above.",
 "design.lengthDecimals": "How many decimals lengths show with, in the Browser, Inspect panel and dimensions.",
 "design.angleDecimals": "How many decimals angles show with.",
 "design.sheetOrientation": "Paper orientation of drawing sheets: portrait, landscape, or chosen to fit the views.",
 "design.sheetHidden": "Draw hidden lines (edges behind faces) as dashed lines in the drawing views.",
 "design.sheetIso": "Add a pictorial isometric view to a new drawing sheet.",
 "design.sheetHoleTable": "Tag each hole with a letter on the drawing and list them in a hole table (diameter, depth, position).",
 "sketch.keepLength": "After you drag the end of a line that has no length dimension, a bar offers to keep the length it now has as a dimension, rounded to the document's decimals. Off: nothing is offered; the Dimension tool adds one when you want it.",
 "tools.viewOnInsert": "When a feature panel opens, turn the view to isometric so the result is easy to see.",
 "tools.driveStep": "How many degrees one step of a joint slider moves when you drive a joint.",
 "nav.gestures": "What each mouse button, wheel and modifier key does in the 3D view: orbit, pan, zoom, select.",
 "nav.zoomToCursor": "Zoom toward the point under the pointer instead of the middle of the view.",
 "nav.reverseZoom": "Swap the wheel direction for zoom in and out.",
 "nav.smooth": "Ease the wheel zoom and orbit into smooth motion instead of stepping.",
 "nav.wheelSpeed": "How much one wheel step zooms: higher is faster.",
 "nav.middleDouble": "What a double-click of the middle button does in the 3D view (fit the model, or other choices).",
 "nav.animate": "Glide the camera when the view changes (standard views, fit, saved views) instead of jumping.",
 "nav.animationSpeed": "How fast those camera glides are: higher is quicker.",
 "shortcuts.bindings": "The keys bound to commands; change them in the Shortcuts editor.",
 "shortcuts.bar": "The commands of the S bar ring, for parts and for sketches; choose them on the Shortcuts page.",
 "nav.gestureMenu": "A right-button drag opens the S bar and the direction picks a command, when the right button has no camera job.",
 "layout.tab.model": "Show or hide the Solid tab of the ribbon.",
 "layout.tab.geometry": "Show or hide the Reference tab of the ribbon.",
 "layout.tab.surface": "Show or hide the Surface tab of the ribbon.",
 "layout.tab.assemble": "Show or hide the Assemble tab of the ribbon.",
 "layout.tab.insert": "Show or hide the Insert tab of the ribbon.",
 "layout.tab.inspect": "Show or hide the Measure tab of the ribbon (Analysis).",
 "layout.tab.manage": "Show or hide the Manage tab of the ribbon.",
 "layout.tab.view": "Show or hide the View tab of the ribbon.",
 "layout.tab.make": "Show or hide the Make tab of the ribbon."
};
for (const row of SETTINGS) if (!row.help && HELP[row.id]) row.help = HELP[row.id];

export const BY_ID = new Map(SETTINGS.map(row => [row.id, row]));
export const defaultValues = () => Object.fromEntries(SETTINGS.map(row => [row.id, structuredClone(row.default)]));

// Graphics presets: Custom keeps whatever is set.
export const GRAPHICS_PRESETS = {
  performance: { 'graphics.quality': 'coarse', 'graphics.antialias': 'off', 'graphics.supersampling': '1', 'graphics.visualStyle': 'shaded' },
  quality: { 'graphics.quality': 'normal', 'graphics.antialias': 'on', 'graphics.supersampling': '1', 'graphics.visualStyle': 'shaded-edges' },
};

// A value that fits its setting, or `undefined` so the caller falls back to the default.
export function clean(row, value) {
  if (!row) return undefined;
  switch (row.type) {
    case 'toggle': return typeof value === 'boolean' ? value : undefined;
    case 'choice': return row.options.some(option => option.value === value) ? value : undefined;
    case 'number': case 'slider': {
      const number = Number(value);
      return Number.isFinite(number) && number >= row.min && number <= row.max ? number : undefined;
    }
    case 'keymap': return value && typeof value === 'object' && !Array.isArray(value) && Object.entries(value).every(([id, keys]) => typeof id === 'string' && Array.isArray(keys) && keys.every(key => typeof key === 'string' && key.length < 40)) ? value : undefined;
    case 'gestures': return validGestures(value) ? value : undefined;
    case 'theme': return typeof value === 'string' && value.length < 20000 ? value : undefined;
    case 'text': return typeof value === 'string' && value.length <= (row.max || 200) && ![...value].some(letter => letter.charCodeAt(0) < 32) ? value : undefined;
    default: return undefined;
  }
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const guard = (fn, fallback) => { try { return fn(); } catch { return fallback; } };
const defaultStorage = () => { try { return window.localStorage; } catch { return null; } };

export function loadValues(storage = defaultStorage()) {
  const values = defaultValues();
  const stored = guard(() => storage.getItem(KEY), null);
  const saved = guard(() => JSON.parse(stored || '{}'), {});
  for (const [id, value] of Object.entries(saved?.values || {})) {
    const fitted = clean(BY_ID.get(id), value);
    if (fitted !== undefined) values[id] = fitted;
  }
  // A row whose default changed (`was`): settings saved before the change and silent on it had the old default, so they keep it.
  if (stored) for (const row of SETTINGS) if (row.was !== undefined && !(row.id in (saved?.values || {}))) values[row.id] = structuredClone(row.was);
  return values;
}

export function saveValues(values, storage = defaultStorage()) {
  // A row with `was` is always written, so a later load cannot mistake a kept choice for settings from before the default changed.
  const changed = Object.fromEntries(SETTINGS.filter(row => row.was !== undefined || !same(values[row.id], row.default)).map(row => [row.id, values[row.id]]));
  guard(() => storage.setItem(KEY, JSON.stringify({ version: 1, values: changed })));
  return changed;
}

// Settings of one page, back to their defaults.
export function resetPage(values, page) {
  const next = { ...values };
  for (const row of SETTINGS) if (row.page === page) next[row.id] = structuredClone(row.default);
  return next;
}

// Choosing a graphics preset sets its members; touching a member afterwards switches to Custom.
export function withChange(values, id, value) {
  const row = BY_ID.get(id), fitted = clean(row, value);
  if (fitted === undefined) return values;
  const next = { ...values, [id]: fitted };
  if (id === 'graphics.preset' && GRAPHICS_PRESETS[fitted]) Object.assign(next, GRAPHICS_PRESETS[fitted]);
  else if (id in GRAPHICS_PRESETS.quality && next['graphics.preset'] !== 'custom') next['graphics.preset'] = 'custom';
  return next;
}

// Search across labels, sections and help; every word must match.
export function searchSettings(query, rows = SETTINGS) {
  const words = String(query || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return rows.filter(row => row.type !== 'keymap' && row.type !== 'theme' && row.type !== 'gestures').filter(row => {
    const text = `${row.label} ${row.section} ${row.help} ${PAGES.find(page => page.id === row.page)?.label}`.toLowerCase();
    return words.every(word => text.includes(word));
  });
}

// ---- profiles: a named snapshot of the profile-scoped settings
export const profileValues = values => Object.fromEntries(SETTINGS.filter(row => row.scope === 'profile').map(row => [row.id, values[row.id]]));

export function exportProfile(values, name = '') {
  return JSON.stringify({ app: 'mt-studio', kind: 'profile', version: 1, name, values: profileValues(values) }, null, 2);
}

// Parse a profile; unknown ids and invalid values are dropped, so an old or edited file cannot break the app.
export function parseProfile(text) {
  let data;
  try { data = JSON.parse(text); } catch { throw new Error('That is not a valid profile file (not JSON)'); }
  if (data?.app !== 'mt-studio' || data?.kind !== 'profile' || typeof data.values !== 'object' || !data.values) throw new Error('That file is not a LOOM profile');
  const values = {};
  for (const [id, value] of Object.entries(data.values)) {
    const row = BY_ID.get(id), fitted = row?.scope === 'profile' ? clean(row, value) : undefined;
    if (fitted !== undefined) values[id] = fitted;
  }
  return { name: typeof data.name === 'string' ? data.name.slice(0, 40) : '', values };
}

export function readProfiles(storage = defaultStorage()) {
  const rows = guard(() => JSON.parse(storage.getItem(PROFILES_KEY) || '[]'), []);
  return Array.isArray(rows) ? rows.filter(row => typeof row?.name === 'string' && row.values && typeof row.values === 'object') : [];
}

export function saveProfile(name, values, storage = defaultStorage()) {
  const clean_ = String(name || '').trim().slice(0, 40);
  if (!clean_) return readProfiles(storage);
  const rows = [...readProfiles(storage).filter(row => row.name !== clean_), { name: clean_, values: profileValues(values) }].slice(-20);
  guard(() => storage.setItem(PROFILES_KEY, JSON.stringify(rows)));
  return rows;
}

export function deleteProfile(name, storage = defaultStorage()) {
  const rows = readProfiles(storage).filter(row => row.name !== name);
  guard(() => storage.setItem(PROFILES_KEY, JSON.stringify(rows)));
  return rows;
}

export const applyProfile = (values, profile) => ({ ...values, ...Object.fromEntries(Object.entries(profile.values).filter(([id]) => BY_ID.get(id)?.scope === 'profile' && clean(BY_ID.get(id), profile.values[id]) !== undefined)) });

// ---- the store the app shares (a tiny external store for useSyncExternalStore)
let current = null;
const listeners = new Set();
export function getValues() { if (!current) current = loadValues(); return current; }
export function setValues(next, { persist = true } = {}) {
  current = next;
  if (persist) saveValues(next);
  listeners.forEach(listener => listener());
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('mt-settings-change', { detail: { values: next } }));
}
export const subscribe = listener => { listeners.add(listener); return () => listeners.delete(listener); };
export const getSetting = id => getValues()[id];
export const updateSetting = (id, value) => setValues(withChange(getValues(), id, value));
