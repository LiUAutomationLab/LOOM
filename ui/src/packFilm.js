// The ToolBox film on the Start screen, as pure functions of time (tested without a browser). Three chapters:
//   Pack it           the box appears, then each tool drops into its compartment as its module line is written;
//   From the library  the tools lift a little and each shows the library file it comes from;
//   Open it           the box closes and opens again while openFraction and lidAngle count.
// The baked film (ui/tools/bake_pack_film.py) holds the open box's triangles and, for each pose, one rigid move per part.
import { clamp01 } from './homeHero.js';
import { easeInOutCubic, easeOutExpo } from './homeFilm.js';

export const PACK = {
  boxFrom: 0.3, boxTo: 2.4,
  packFrom: 2.6, packTo: 12.6, drop: 0.95,
  libraryFrom: 13.0, libraryTo: 21.0,
  closeFrom: 21.4, closeTo: 24.2, openFrom: 25.0, openTo: 28.4,
  fadeFrom: 29.8, end: 30.4,
};
export const PACK_SECONDS = PACK.end;
export const CHAPTERS = [
  { name: 'Pack it', from: 0, to: PACK.libraryFrom },
  { name: 'From the library', from: PACK.libraryFrom, to: PACK.closeFrom - 0.2 },
  { name: 'Open it', from: PACK.closeFrom - 0.2, to: PACK.end },
];

export const chapterAt = time => Math.max(0, CHAPTERS.findLastIndex(chapter => time >= chapter.from));

// The box: it rises a little and turns from wireframe to solid.
export function boxState(time) {
  const k = easeInOutCubic((time - PACK.boxFrom) / (PACK.boxTo - PACK.boxFrom));
  return { solid: k, rise: 1 - k, glow: k > 0 && k < 1 ? Math.sin(Math.PI * k) : 0 };
}

export const toolStart = (index, count) => PACK.packFrom + (count > 1 ? index * (PACK.packTo - PACK.packFrom - PACK.drop) / (count - 1) : 0);

// Tool `index` of `count`: how high above its place it still is (1 = the full drop), how solid, and its glow as it lands.
export function toolDrop(time, index, count) {
  const k = easeOutExpo((time - toolStart(index, count)) / PACK.drop);
  const started = time >= toolStart(index, count);
  return { height: 1 - k, solid: started ? Math.min(1, 0.15 + k) : 0, glow: started && k < 1 ? 1 - k : 0, shown: started };
}

export const LABEL_SECONDS = 1.1;
export const labelStart = (index, count) => PACK.libraryFrom + 0.4 + (count > 1 ? index * (PACK.libraryTo - PACK.libraryFrom - 1.6 - LABEL_SECONDS) / (count - 1) : 0);

// In the library chapter every tool lifts, a little more for each, shows its file, and settles back.
export function libraryLift(time, index, count) {
  const span = PACK.libraryTo - PACK.libraryFrom, rise = easeInOutCubic((time - PACK.libraryFrom - index * 0.08) / 0.9);
  const settle = easeInOutCubic((time - (PACK.libraryTo - 1.0)) / 0.9);
  const lift = rise * (1 - settle);
  // one file chip after another, each shown for LABEL_SECONDS, so only two or three are on the screen at once and each can be read
  const at = (time - labelStart(index, count)) / LABEL_SECONDS;
  const label = at > 0 && at < 1 ? Math.min(1, Math.sin(Math.PI * at) * 1.6) : 0;
  return { lift, label };
}

// Where the box is between closed (0) and open (1): it starts open, closes, holds, and opens again.
export function openPose(time) {
  if (time < PACK.closeFrom) return 1;
  if (time < PACK.closeTo) return 1 - easeInOutCubic((time - PACK.closeFrom) / (PACK.closeTo - PACK.closeFrom));
  if (time < PACK.openFrom) return 0;
  return easeInOutCubic((time - PACK.openFrom) / (PACK.openTo - PACK.openFrom));
}

// The two baked poses either side of `s` and how far between them (the poses are sorted from 0 to 1).
export function poseBetween(poses, s) {
  const list = poses || [0, 1], value = clamp01(s);
  let at = 0;
  while (at < list.length - 2 && list[at + 1] < value) at++;
  const span = list[at + 1] - list[at];
  return { from: at, to: at + 1, t: span > 0 ? clamp01((value - list[at]) / span) : 0 };
}

// The parameters the code shows for a pose: interpolated the same way as the poses themselves.
export function poseParameters(film, s) {
  const { from, to, t } = poseBetween(film.poses.s, s), a = film.poses.parameters[from], b = film.poses.parameters[to];
  return { openFraction: a.openFraction + (b.openFraction - a.openFraction) * t, lidAngle: a.lidAngle + (b.lidAngle - a.lidAngle) * t };
}

const typedPart = (lines, typed) => {
  let budget = Math.floor(clamp01(typed) * lines.reduce((sum, text) => sum + text.length + 1, 0));
  return lines.map(text => { const shown = text.slice(0, Math.max(0, budget)); const typing = budget > 0 && budget < text.length; budget -= text.length + 1; return { text: shown, typing, hot: true }; })
    .filter(line => line.text.length);
};

// The code column and the caption at `time`: the lines being written are lit, the ones before them dimmer.
export function packCode(film, time) {
  const tools = film.tools || [], count = tools.length, chapter = chapterAt(time);
  if (chapter === 0) {
    if (time < PACK.packFrom) {
      const box = film.box || { code: [] };
      return { chapter, caption: 'The box', section: '', lines: typedPart(['// the box: base, trays, lids, link arms and feet', ...box.code], (time - PACK.boxFrom) / 1.6) };
    }
    let index = tools.length - 1;
    while (index > 0 && time < toolStart(index, count)) index--;
    const tool = tools[index], previous = tools[index - 1];
    const typed = (time - toolStart(index, count) + 0.15) / Math.max(0.5, (PACK.packTo - PACK.packFrom) / count * 0.85);
    const head = !previous || previous.section !== tool.section ? [`// ---- ${tool.section}`] : [];
    const before = previous && previous.section === tool.section ? previous.code.slice(0, 2).map(text => ({ text, hot: false })) : [];
    return { chapter, caption: tool.comment || tool.name, section: tool.section, file: tool.file, lines: [...before, ...typedPart([...head, ...tool.code], typed)] };
  }
  if (chapter === 1) {
    const shown = Math.min(count, Math.floor((time - PACK.libraryFrom) / ((PACK.libraryTo - PACK.libraryFrom - 1.2) / Math.max(1, count))) + 1);
    const lines = tools.slice(0, Math.max(1, shown)).map((tool, index) => ({ text: tool.code.find(text => text.startsWith('module ')) || `module ${tool.cls} ${tool.name};`, hot: index === shown - 1 }));
    return { chapter, caption: `${count} tools, each its own file in the library`, section: '', lines };
  }
  const s = openPose(time), values = poseParameters(film, s);
  const moving = time >= PACK.closeFrom && time < PACK.openTo;
  return { chapter, caption: time < PACK.openFrom ? 'Close it: two numbers' : 'Open it again', section: '', open: values, lines: [
    { text: `openFraction = ${values.openFraction.toFixed(2)};`, hot: moving },
    { text: `lidAngle = ${Math.round(values.lidAngle)} deg;`, hot: moving },
    { text: '// the trays and tools follow: nothing else changes', hot: false },
  ] };
}

export const packFade = time => (time > PACK.fadeFrom ? 1 - clamp01((time - PACK.fadeFrom) / (PACK.end - PACK.fadeFrom)) : 1);

// The camera circles slowly and comes a little closer while the tools go in.
export function packCamera(time) {
  const near = easeInOutCubic((time - PACK.packFrom) / 2) * (1 - easeInOutCubic((time - PACK.closeFrom) / 2));   // close in for the tools and their files, back out to see the box open
  return { azimuth: -0.9 + 1.2 * easeInOutCubic(time / PACK.end), elevation: 0.62 + 0.1 * Math.sin(time * 0.25), distance: 3.1 - 0.55 * near };
}

// Which time a picked chapter loops over, or the whole film.
export const loopRange = chapter => (Number.isInteger(chapter) && CHAPTERS[chapter] ? [CHAPTERS[chapter].from, CHAPTERS[chapter].to] : [0, PACK.end]);
