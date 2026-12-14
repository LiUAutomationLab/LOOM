// The words of the About dialog's Research tab: who makes MT Studio and which of the group's research has shaped it.
// Only what the repository itself records is claimed here (the papers are cited in commandMap.js, forming/FormingDialog.jsx and packagingLca.js);
// when a new study shapes a feature, add it to RESEARCH and name the ribbon tab it landed in, so the dialog and the ribbon cannot drift apart.
import { COMMAND_TABS, WORKSPACES, workspaceOf } from './commandMap.js';

export const GROUP = {
  division: 'Product Realisation (PRO)',
  department: 'Management and Engineering (IEI)',
  university: 'Linköping University',
};

export const DEVELOPED_AT = `MT Studio is developed in the Division of ${GROUP.division}, Department of ${GROUP.department}, ${GROUP.university}.`;

export const PRODUCT_REALISATION = [
  'Product realisation is the whole path from an idea to a product that can be made and used: the concept and its geometry, how it is analysed and tuned, how it is produced, and what it costs the environment.',
  'The division teaches and researches that path. MT Studio is where its methods meet students: a design is a text they can read, change and re-run, so the same model can go from a sketch to a simulation, a search for a better design, or a production check without being redrawn.',
];

// `tab` is the ribbon tab (commandMap.js) where the work can be tried; `model` is the example model that goes with it.
export const RESEARCH = [
  {
    id: 'dieless-folding',
    title: 'Dieless sheet folding',
    source: 'Kheirandish, Jonsson and Tarkian, Production Engineering 20:37 (2026)',
    study: 'Folds a flat sheet with two rotating cones and a crease wheel, with no die. A random forest is trained on simulated runs and predicts how the sheet folds from the cone speeds, in milliseconds instead of a full simulation.',
    inApp: 'The DielessFolding model, a playback of the fold, and the sampling, training and accuracy steps of the study. The simulator inside the app is a simple hinge model standing in for the finite-element runs, so the workflow is real but the numbers are not the paper\'s.',
    tab: 'sim_forming',
    model: 'User Library/DielessFolding/DielessFolding.mt',
  },
  {
    id: 'packaging',
    title: 'Packaging-free and reusable packaging',
    source: 'Jimenez Romanillos et al., Linköping (2024 to 2026)',
    study: 'Asks when packaging-free shopping is actually greener. The studies find that how far people travel, how often a container is reused and how much food is wasted can cancel a packaging saving.',
    inApp: 'Tools for any container model: change its sizes, save them as standard sizes, check mass, volume and fit, and read a screening footprint that puts the shopper\'s side of the result on screen next to the design.',
    tab: 'prod_packaging',
    model: null,
  },
];

// Other research in the group. These are cited, not built into the app; `doi` links to the publication.
export const GROUP_RESEARCH = [
  {
    id: 'digital-twin',
    title: 'Digital twins for adaptive robotics',
    people: 'Sanjay Nambiar and Oscar Ikechukwu',
    source: 'Nambiar, Ikechukwu, Chiramel Paul, Jonsson and Tarkian, Production & Manufacturing Research (2026)',
    study: 'A digital twin of a robot cell where several AI agents reason together over spoken or written instructions, camera images and a structured database, so the robot can adapt its task instead of being reprogrammed.',
    doi: '10.1080/21693277.2026.2708530',
  },
  {
    id: 'computer-vision',
    title: 'Computer vision for engineering and production',
    people: 'Javier Villena Toro',
    source: 'Villena Toro, doctoral thesis, Linköping University (2026)',
    study: 'Learning-based methods that let a computer understand what it sees in engineering and production work, such as recognising parts, drawings and scenes so that visual information can feed design and manufacturing workflows.',
    doi: '10.3384/9789181184648',
  },
  {
    id: 'optimisation',
    title: 'Many-objective optimisation from product to production',
    people: 'Anan Ashrabi Ananno and Johan Persson',
    source: 'Ashrabi Ananno, doctoral thesis, Linköping University (2026)',
    study: 'Connects configurable product design with the production system that makes it, searching for designs that balance many objectives at once while respecting the constraints of real factories.',
    doi: '10.3384/9789181187175',
  },
  {
    id: 'agentic-documentation',
    title: 'Agentic extraction of engineering knowledge',
    people: 'Oscar Ikechukwu and Mehdi Tarkian',
    source: 'Ikechukwu, Tarkian, Nambiar, Jonsson and Brax, Applied Artificial Intelligence (2026)',
    study: 'An architecture of AI agents that reads engineering documentation from any domain and turns it into structured, checkable knowledge, the same idea behind the knowledge graph and the assistant in MT Studio.',
    doi: '10.1080/08839514.2026.2712892',
  },
  {
    id: 'lighting',
    title: 'Lighting',
    people: 'Veronica Lopez',
    source: 'Linköping University',
    study: 'Research on lighting and how light is designed and judged, close to the questions the Lighting workspace lets students explore on their own models.',
    doi: null,
  },
];

export const NEXT = 'The buttons marked Planned in the ribbon (stress and flow, reuse cycles, wind and turns for the flight) are where work in progress is expected to land.';

/** "Simulation > Forming": the workspace and tab a research item lives in, read from the ribbon itself. */
export function whereIs(tabId) {
  const tab = COMMAND_TABS.find(item => item.id === tabId), space = WORKSPACES.find(item => item.id === workspaceOf(tabId));
  return tab && space ? `${space.label} > ${tab.label}` : '';
}
