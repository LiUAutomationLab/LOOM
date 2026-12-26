// The tutorials the Learn panel offers. Each page is an HTML fragment in learn/content; each checkpoint is the project
// exactly as it should be at the end of that tutorial (learn/checkpoints), loaded into the User Library on request.
// A page shows a whole project file with <!--file:Name.mt-->, so the text a student copies is the file that is tested:
// tests/test_learn_content.py runs every checkpoint through the engine.
import { stepIds } from './learnModel.js';
import overview from './content/overview.html?raw';
import tour from './content/00-tour.html?raw';
import firstProject from './content/01-first-project.html?raw';
import sectionsFromLists from './content/02-sections-from-lists.html?raw';
import skinAndSolid from './content/03-skin-and-solid.html?raw';
import ownClasses from './content/04-own-classes.html?raw';
import manyFrames from './content/05-many-frames.html?raw';
import stringers from './content/06-stringers-structure.html?raw';
import partByHand from './content/07-part-by-hand.html?raw';
import framesBySketch from './content/08-frames-by-sketch.html?raw';
import drillingAPlate from './content/09-drilling-a-plate.html?raw';
import pipeAndCable from './content/10-pipe-and-cable.html?raw';
import weldedPost from './content/11-welded-post.html?raw';
import bentBracket from './content/12-bent-bracket.html?raw';
import mouldedTray from './content/13-moulded-tray.html?raw';
import simulateIt from './content/14-simulate-it.html?raw';
import Plate from './checkpoints/manual/Plate.mt?raw';
import FrameLoft from './checkpoints/frames/FrameLoft.mt?raw';
import DrilledPlate from './checkpoints/drilling/DrilledPlate.mt?raw';
import DrilledPlate1 from './checkpoints/drilling/DrilledPlate1.mt?raw';
import DrilledPlate2 from './checkpoints/drilling/DrilledPlate2.mt?raw';
import MouldedTray from './checkpoints/plastic/MouldedTray.mt?raw';
import MouldedTray1 from './checkpoints/plastic/MouldedTray1.mt?raw';
import SteelBar from './checkpoints/simulation/SteelBar.mt?raw';
import BentBracket from './checkpoints/sheetmetal/BentBracket.mt?raw';
import BentBracket1 from './checkpoints/sheetmetal/BentBracket1.mt?raw';
import WeldedPost from './checkpoints/weldments/WeldedPost.mt?raw';
import WeldedPost1 from './checkpoints/weldments/WeldedPost1.mt?raw';
import PumpAndTank from './checkpoints/piping/PumpAndTank.mt?raw';
import PumpAndTank1 from './checkpoints/piping/PumpAndTank1.mt?raw';
import PumpAndTank2 from './checkpoints/piping/PumpAndTank2.mt?raw';
import checkpoint1 from './checkpoints/01/MyFuselage.mt?raw';
import checkpoint2 from './checkpoints/02/MyFuselage.mt?raw';
import checkpoint3 from './checkpoints/03/MyFuselage.mt?raw';
import MyFuselage from './checkpoints/project/MyFuselage.mt?raw';
import RoundSection from './checkpoints/project/RoundSection.mt?raw';
import SkinAt from './checkpoints/project/SkinAt.mt?raw';
import RingFrame from './checkpoints/project/RingFrame.mt?raw';
import MyFuselageWithFrame from './checkpoints/project/MyFuselageWithFrame.mt?raw';
import MyFuselageWithFrames from './checkpoints/project/MyFuselageWithFrames.mt?raw';
import SkinStringer from './checkpoints/project/SkinStringer.mt?raw';
import MyFuselageStructure from './checkpoints/project/MyFuselageStructure.mt?raw';
import MyFuselageStructureFrames from './checkpoints/project/MyFuselageStructureFrames.mt?raw';   // the first stage of tutorial 6: shown on the page, never loaded as a checkpoint
import TubeFrame from './checkpoints/project/TubeFrame.mt?raw';
import TubeFrameFromItem from './checkpoints/project/TubeFrameFromItem.mt?raw';
import MyFuselageWithFramesMapped from './checkpoints/project/MyFuselageWithFramesMapped.mt?raw';
import MyFuselageWithTwoFrames from './checkpoints/project/t5/MyFuselageWithFrame.mt?raw';   // MyFuselageWithFrame.mt as tutorial 5 leaves it

export const SERIES = {
  eyebrow: 'LOOM · tutorials',
  title: 'Learn LOOM',
  lede: 'The fuselage course starts with a tour of a finished model and builds your own fuselage, from one round section to a full structure of frames and stringers, teaching the views, the files and the MT language. Each workshop makes one part with one set of tools: sketching, drilling, pipes, welding, sheet metal, moulding.',
};

export const OVERVIEW = overview;

const FILES = { SteelBar, Plate, FrameLoft, DrilledPlate, DrilledPlate1, DrilledPlate2, WeldedPost, WeldedPost1, BentBracket, BentBracket1, MouldedTray, MouldedTray1, PumpAndTank, PumpAndTank1, PumpAndTank2, MyFuselage, RoundSection, SkinAt, RingFrame, MyFuselageWithFrame, MyFuselageWithFrames, SkinStringer, MyFuselageStructure, MyFuselageStructureFrames, TubeFrame, TubeFrameFromItem, MyFuselageWithFramesMapped };
const escape = text => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const withFiles = html => html.replace(/<!--file:(\w+)\.mt-->/g, (_, name) => `<pre><code>${escape(FILES[name].trimEnd())}</code></pre>`);

const page = (id, number, title, summary, time, source) => { const html = withFiles(source); return { id, number, title, summary, time, html, steps: stepIds(html) }; };

// t0-t6 are the fuselage course; the rest are workshops, each tagged with the ribbon tab it teaches (shelves() in learnModel.js).
const WORKSHOPS = { t7: 'Sketch', t8: 'Sketch', t9: 'Drilling', t10: 'Pipes', t11: 'Weldments', t12: 'Sheet metal', t13: 'Plastic', t14: 'Simulation' };
const shelved = item => (WORKSHOPS[item.id] ? { ...item, shelf: 'workshop', topic: WORKSHOPS[item.id] } : { ...item, shelf: 'course' });

export const TUTORIALS = [
  page('t0', 0, 'A tour of LOOM', 'Explore a finished table: views, parameters, the library.', '30–45 min', tour),
  page('t1', 1, 'Your first project', 'A project, an MT file and one round section; saving, errors, the node graph.', '60 min', firstProject),
  page('t2', 2, 'Sections from lists', 'Four sections from three lists in a loop, checked and configurable.', '60 min', sectionsFromLists),
  page('t3', 3, 'Skin and a solid', 'A lofted skin and one solid; what the 3D view shows and why.', '60 min', skinAndSolid),
  page('t4', 4, 'Your own classes: a frame', 'Tidy the fuselage into reusable classes; a hollow ring frame that follows the skin.', '90 min', ownClasses),
  page('t5', 5, 'The practical frame, and many of them', 'The same frame from a library part; frames placed along the fuselage with a collection and with a loop.', '75 min', manyFrames),
  page('t6', 6, 'Stringers and the structure', 'Stringers around the skin, the full structure in two stages, exploring the counts, and changes of your own.', '90 min', stringers),
  page('t7', 7, 'A part by hand', 'Sketch, named dimensions, extrude, fillet by selector and a hole, all from the buttons; then read the code they wrote.', '60 min', partByHand),
  page('t8', 8, 'Frames by sketch', 'Two non-round frames drawn with constraints and named values, then a solid lofted through them.', '45 min', framesBySketch),
  page('t9', 9, 'Drill a plate', 'A bolt circle, spot drilling and a reamed H7 pin hole; then the hole table, the check and the G-code.', '45 min', drillingAPlate),
  page('t10', 10, 'A pipe and a cable', 'Ports on two parts, a tube between them and a cable over the top; then the route check says what is connected and how tightly it bends.', '45 min', pipeAndCable),
  page('t11', 11, 'A welded post', 'A post on a plate, welded all round; then the cut list, the cut plan, the weld table and a check that the welds are in proportion.', '40 min', weldedPost),
  page('t12', 12, 'A bent bracket', 'A sheet-metal plate with one edge bent up and a hole through the flange; then the flat pattern, the bend table, the sheet check and the nest.', '40 min', bentBracket),
  page('t13', 13, 'A moulded tray', 'An ABS tray with an even wall, draft on its sides and a screw boss; then the mould check and the shop check say whether a mould maker would accept it.', '40 min', mouldedTray),
  page('t14', 14, 'Simulate it', 'Throw a paper plane, swing an arm and load a steel bar, and check each answer against a number worked out by hand.', '40 min', simulateIt),
].map(shelved);

const project = 'FuselageTutorial';
const files = (...names) => names.map(name => ({ name: `${name}.mt`, source: FILES[name] }));   // in dependency order: a class before the classes that use it
const T4 = ['RoundSection', 'SkinAt', 'MyFuselage', 'RingFrame', 'MyFuselageWithFrame'];
const twoFrames = { name: 'MyFuselageWithFrame.mt', source: MyFuselageWithTwoFrames };
const t5Files = [...files('RoundSection', 'SkinAt', 'MyFuselage', 'RingFrame', 'TubeFrame'), twoFrames, ...files('TubeFrameFromItem', 'MyFuselageWithFramesMapped', 'MyFuselageWithFrames')];
const t6Files = [...t5Files, ...files('SkinStringer', 'MyFuselageStructure')];
export const CHECKPOINTS = {
  t1: { project, files: [{ name: 'MyFuselage.mt', source: checkpoint1 }] },
  t2: { project, files: [{ name: 'MyFuselage.mt', source: checkpoint2 }] },
  t3: { project, files: [{ name: 'MyFuselage.mt', source: checkpoint3 }] },
  t4: { project, files: files(...T4), open: 'MyFuselageWithFrame.mt' },
  t5: { project, files: t5Files, open: 'MyFuselageWithFrames.mt' },
  t6: { project, files: t6Files, open: 'MyFuselageStructure.mt' },
  t7: { project: 'ManualPart', files: files('Plate'), open: 'Plate.mt' },
  t14: { project: 'SimTutorial', files: files('SteelBar'), open: 'SteelBar.mt' },
  t13: { project: 'MouldTutorial', files: files('MouldedTray'), open: 'MouldedTray.mt' },
  t12: { project: 'SheetTutorial', files: files('BentBracket'), open: 'BentBracket.mt' },
  t11: { project: 'WeldTutorial', files: files('WeldedPost'), open: 'WeldedPost.mt' },
  t10: { project: 'PipingTutorial', files: files('PumpAndTank'), open: 'PumpAndTank.mt' },
  t9: { project: 'DrillingTutorial', files: files('DrilledPlate'), open: 'DrilledPlate.mt' },
  t8: { project: 'FrameTutorial', files: files('FrameLoft'), open: 'FrameLoft.mt' },   // its own project too: sketches and a loft, no fuselage needed   // its own project: the part by hand does not use the fuselage
};
