// The one info icon (InfoTip.jsx): where its text goes, and a guard on who uses it and how. Its behaviour in a browser: test-info-tip-browser.mjs.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { placeTip } from './src/infoTipPlace.js';

const read = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const sources = readdirSync(new URL('./src/', import.meta.url), { recursive: true }).map(name => String(name).replaceAll('\\', '/')).filter(name => name.endsWith('.jsx'));
const WIN = { width: 800, height: 600 }, BOX = { width: 300, height: 120 };

test('the text opens under the icon', () => {
  assert.deepEqual(placeTip({ left: 100, top: 100, bottom: 120 }, BOX, WIN), { left: 92, top: 126 });
});

test('above the icon when there is no room below, and never outside the window', () => {
  assert.deepEqual(placeTip({ left: 100, top: 560, bottom: 580 }, BOX, WIN), { left: 92, top: 434 });
  assert.equal(placeTip({ left: 780, top: 100, bottom: 120 }, BOX, WIN).left, 800 - 300 - 8);   // a narrow panel at the right edge
  assert.equal(placeTip({ left: 2, top: 100, bottom: 120 }, BOX, WIN).left, 8);
  assert.deepEqual(placeTip({ left: 2, top: 60, bottom: 80 }, { width: 300, height: 500 }, WIN), { left: 8, top: 86 });
  assert.equal(placeTip({ left: 2, top: 200, bottom: 220 }, { width: 300, height: 500 }, WIN).top, 600 - 500 - 8);   // too tall for both sides
});

test('it is a button a keyboard and a screen reader can use', () => {
  const source = read('InfoTip.jsx');
  assert.match(source, /<button type="button"[^>]*aria-label=[^>]*aria-expanded=\{open\}/);
  assert.match(source, /event\.key !== 'Escape'/);
  assert.match(source, /stopImmediatePropagation/);   // Escape closes the text, not the dialog around it
  assert.doesNotMatch(read('infoTip.css'), /#[0-9a-f]{3,6}\b/i);   // only the app's colours, so it follows light and dark
});

// Every place with an info icon. A new one is fine: add its file here, after checking that what stays on the screen is enough to act on.
const USED_IN = [
  'AnalysisPanel.jsx', 'AssemblyTabs.jsx', 'BrowserTree.jsx', 'CameraView.jsx', 'ChatModelSettings.jsx', 'ChatPanel.jsx',
  'CollectionCallEditor.jsx', 'CouplingDriver.jsx', 'CurrentMtView.jsx', 'DesignPropertiesDialog.jsx', 'EditInContext.jsx',
  'ExportDialog.jsx', 'FeatureValues.jsx', 'FormingToolsDrawer.jsx', 'GeneratedCarry.jsx', 'GestureTable.jsx',
  'ImportFileDialog.jsx', 'ImportStepDialog.jsx', 'InspectDialog.jsx', 'JointTimeline.jsx', 'KnowledgeCard.jsx',
  'KnowledgeExplorer.jsx', 'LayoutManager.jsx', 'LcaView.jsx', 'MTBodyGraph.jsx', 'MaterialsDialog.jsx',
  'ModuleForm.jsx', 'MoreChecks.jsx', 'NodeModeller.jsx', 'OutsideAgentsSettings.jsx', 'ParametersDialog.jsx',
  'PlacementRows.jsx', 'PluginsSettings.jsx', 'PreferencesDialog.jsx', 'QualityCard.jsx', 'RenderPanel.jsx', 'ReviewChecklist.jsx',
  'RoutePickParts.jsx', 'SheetFlatPanel.jsx', 'ShortcutsEditor.jsx', 'StabilityView.jsx', 'StatusBar.jsx',
  'StudiesDialog.jsx', 'SweepFitted.jsx', 'SweepPage.jsx', 'ThreeWireframe.jsx', 'TimelinePanel.jsx', 'VariantGallery.jsx', 'agentic/ActivityFeed.jsx',
  'agentic/AgenticWorkspace.jsx', 'agentic/AgentsPages.jsx', 'agentic/AutomationsPage.jsx', 'agentic/BriefTab.jsx', 'agentic/BuildsShow.jsx',
  'agentic/FeedbackTab.jsx', 'agentic/McpServersCard.jsx', 'agentic/PageHead.jsx', 'agentic/ProjectPage.jsx', 'agentic/ProposalsTab.jsx', 'agentic/MakerForm.jsx',
  'agentic/SpecPanel.jsx', 'agentic/SuggestedFacts.jsx', 'chat/DrawingReview.jsx', 'chat/GoalActions.jsx', 'chat/NameAsk.jsx',
  'chat/ProjectNotes.jsx', 'chat/SaveCommandForm.jsx', 'chat/StepCard.jsx', 'chat/WebPageCard.jsx', 'chat/Working.jsx',
  'documents/DiagramsPage.jsx', 'documents/DocumentsWorkspace.jsx', 'documents/PresentationsPage.jsx', 'drawing/DrawingWorkspace.jsx', 'flight/FlightPlayer.jsx',
  'help/HelpBot.jsx', 'help/ReportForm.jsx', 'learn/GitPage.jsx',
  'motion/ClashCheck.jsx', 'motion/DynamicsPanel.jsx', 'motion/ImpactPanel.jsx', 'motion/JointStress.jsx', 'motion/KinematicsPanel.jsx', 'motion/MotionPlayer.jsx', 'optimize/Charts.jsx', 'optimize/FittedResult.jsx', 'optimize/OptimizeWorkspace.jsx', 'optimize/Sensitivity.jsx',
  'optimize/Surface.jsx', 'p6/ConfigurationInputs.jsx', 'p6/ConfigurationTabs.jsx', 'p6/P6Dialogs.jsx', 'p6/ProductionDialogs.jsx',
  'simulation/FlowPanel.jsx', 'simulation/FrameCheck.jsx', 'simulation/ThermalCheck.jsx', 'simulation/ThermalStress.jsx', 'sketch/DimNoteBox.jsx',
];

test('the files with an info icon are the listed ones', () => {
  assert.deepEqual(sources.filter(name => name !== 'InfoTip.jsx' && /<InfoTip\b/.test(read(name))).sort(), [...USED_IN].sort());
});

test('every icon says what it is about, and none sits inside a button', () => {
  for (const name of USED_IN) {
    const source = read(name);
    for (const [tag] of source.matchAll(/<InfoTip\b[^>]*>/g)) assert.match(tag, /about=/, `${name}: ${tag}`);
    for (const match of source.matchAll(/<InfoTip\b/g)) {
      const before = source.slice(0, match.index), last = before.slice(before.lastIndexOf('<button'));
      const open = before.includes('<button') && !last.includes('</button>') && !/\/>\}?$/.test(last.split('\n')[0]);   // a button that closes itself on its own line holds nothing
      assert.ok(!open, `${name}: an info icon inside a button: ${source.slice(match.index, match.index + 60)}`);
    }
  }
});

test('warnings and errors never hide behind the icon', () => {
  for (const name of USED_IN) assert.doesNotMatch(read(name), /<InfoTip\b[^>]*>(?:(?!<\/InfoTip>)[^])*role="alert"/, name);
});
