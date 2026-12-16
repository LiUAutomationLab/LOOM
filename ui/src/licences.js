// About > Licence: LOOM's own standing, and the licence of everything it is made with or can install. Written down by hand from each
// package's own metadata (2026-12-13); ui/test-licences.mjs fails when a package of requirements.txt or ui/package.json is missing here.
export const OWN = 'Apache License 2.0. You may use, copy, change and pass on LOOM, also in commercial work, if you keep the licence and the notices and say what you changed. '
  + 'It comes without any warranty. Models you make with it are yours. The full text is in the file LICENSE.';

/** [group, note, [[name, licence, what it does, packages that stand for it]]] */
export const PARTS = [
  ['The app runs on', 'Installed with LOOM.', [
    ['Open CASCADE', 'LGPL-2.1 with exception', 'solid modelling kernel', []],
    ['OCP (cadquery-ocp)', 'Apache-2.0', 'the kernel from Python', ['cadquery-ocp']],
    ['VTK', 'BSD-3-Clause', 'comes with OCP', []],
    ['NumPy', 'BSD-3-Clause and others', 'numerical work', ['numpy']],
    ['LangChain, LangGraph', 'MIT', 'the Chat', ['langgraph', 'langchain-openai', 'langchain-ollama', 'langchain-core']],
    ['Pillow', 'MIT-CMU', 'pictures', ['pillow']],
    ['orjson', 'MPL-2.0, and Apache-2.0 or MIT', 'large replies', ['orjson']],
    ['HTTPX', 'BSD-3-Clause', 'web pages', ['httpx']],
    ['psutil', 'BSD-3-Clause', 'running programs', ['psutil']],
  ]],
  ['The interface', 'Part of the built pages.', [
    ['React', 'MIT', 'the interface', ['react', 'react-dom']],
    ['React Flow', 'MIT', 'the node modeller', ['@xyflow/react']],
    ['three.js', 'MIT', 'the 3D view', ['three']],
    ['CodeMirror, Lezer', 'MIT', 'the code editor', ['@codemirror/autocomplete', '@codemirror/commands', '@codemirror/language', '@codemirror/lint', '@codemirror/search', '@codemirror/state', '@codemirror/view', '@lezer/highlight']],
    ['Mermaid', 'MIT', 'diagrams', ['mermaid']],
    ['D3 force', 'ISC', 'graph layout', ['d3-force']],
    ['gifenc', 'MIT', 'animated pictures', ['gifenc']],
    ['Lucide', 'ISC', 'icons', ['lucide-react']],
    ['Tabler Icons', 'MIT', 'library icons', []],
    ['SolidCraft', 'MIT or Apache-2.0', 'ribbon colours', []],
    ['IBM Plex, JetBrains Mono, Source Serif 4', 'SIL OFL 1.1', 'fonts', []],
  ]],
  ['Optional', 'Only there when setup added them.', [
    ['PyMuPDF', 'AGPL-3.0 or commercial', 'PDF drawings. Whoever passes LOOM on together with it must follow the AGPL', ['pymupdf']],
    ['MuJoCo', 'Apache-2.0', 'Simulation > Motion', ['mujoco']],
    ['SciPy, Shapely', 'BSD-3-Clause', 'comparing bodies', ['scipy', 'shapely']],
    ['Manifold', 'Apache-2.0', 'mesh tools', ['manifold3d']],
    ['Kokoro', 'MIT; its voice model Apache-2.0', "the helper's voice. It brings in Phonemizer and eSpeak NG, which are GPL-3.0", ['kokoro-onnx', 'phonemizer', 'espeakng-loader']],
  ]],
];

/** The licence's name alone, for About: the first sentence of OWN, so the two can never disagree. */
export const OWN_NAME = OWN.split('. ')[0];
