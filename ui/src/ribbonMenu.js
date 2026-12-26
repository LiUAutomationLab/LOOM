// The "more" menu of each ribbon panel: every library module that belongs to the panel, with a pin to put it on
// the ribbon or take it off. Pure functions, so the rules are tested without a browser.

import { iconFor } from './moduleIcons.js';

const P = 'Geometry.';
const OPS = name => `${P}Operations.${name}`;

// Which library classes (by class-name prefix) each panel offers. A panel not listed has no menu. Reference > Planes and Insert > Library are gone (Audit X-003, 2026-12-08: their commands
// went into the Plane button, Assemble > Make and Solid > Make).
export const PANEL_SOURCES = {
  'model/Make': [`${P}Solids.`, OPS('FeatureExtrude'), OPS('FeatureRevolve'), OPS('FeatureSweep'), OPS('ExtrudeCut'), OPS('RevolveCut'), OPS('ExtrudeCutThroughAll'), OPS('CutToFace'), OPS('CutUpToNext'), `${P}Boolean.BooleanDifference`, OPS('HoleAtPoints'), OPS('HoleSolid'), `${P}Solids.Rib`, `${P}Solids.RectBeam`, `${P}Solids.HollowTube`, `${P}Solids.ShapedTube`, `${P}SheetMetal.SheetMetalFlange`, `${P}Solids.Sprocket`, `${P}Assembly.`],
  'model/Change': [OPS('FilletEdges'), OPS('Knurl'), OPS('SkinTexture'), OPS('Indent'), OPS('ChamferVertex'), OPS('JunctionBlend'), OPS('FlexSolid'), OPS('ChamferEdges'), OPS('ShellSolid'), OPS('PressPullFaces'), OPS('DraftFaces'), OPS('DraftWall'), OPS('DeleteFaces'), OPS('OffsetSolid'), OPS('ScaleSolid'), OPS('ScaleSolids'), OPS('RepairSolid'), OPS('FilletLaw'), OPS('OffsetFace'), OPS('ReplaceFace'), OPS('ReshapeFace'), OPS('SplitFace'), `${P}Surfaces.OffsetFaceSurface`, OPS('RemoveBody'), `${P}Boolean.`, OPS('TrimByPlane'), OPS('SplitSolid'), OPS('VolumeSplitter'), OPS('ProfileProjector'), OPS('HalfSpaceTrim'), OPS('GlueSolids')],
  'model/Arrange': [OPS('TranslateSolid'), OPS('PatternAtPoints'), OPS('FillPattern'), OPS('RotateSolid'), OPS('MirrorSolid'), OPS('MirrorFeature'), OPS('MirrorFeatures'), OPS('LinearPattern'), OPS('CircularPattern'), OPS('LinearFeaturePattern'), OPS('CircularFeaturePattern'), OPS('PatternOnPath'), OPS('PlaceOnPath'), OPS('PlaceSolid'), `${P}Assembly.MateSolid`, OPS('MoveCopy'), OPS('AlignSolid'), OPS('RectangularPattern')],
  'model/Set up': [OPS('AssignMaterial')],
  'geometry/Make': [`${P}Planes.`, `${P}Points.`, `${P}Curves.Axis`],
  'geometry/Curves': [`${P}Curves.`],
  'geometry/Profiles': [`${P}Profiles.`],
  'surface/Make': [`${P}Surfaces.LoftSurface`, `${P}Surfaces.SmoothLoftSurface`, `${P}Surfaces.SectionLoftSurface`, `${P}Surfaces.FillSurface`, `${P}Surfaces.ExtrudeSurface`, ...['RevolveSurface', 'SweepSurface', 'BoundarySurface', 'NetSurface', 'RuledSurface', 'RuledSurfaceFromEdges', 'BlendSurface'].map(name => `${P}Surfaces.${name}`), `${P}Surfaces.ThickenSurface`, `${P}Surfaces.SectionSolid`, `${P}Curves.SectionCurve`, `${P}Curves.IntersectionCurve`, `${P}Surfaces.MultiSectionSurface`, `${P}Surfaces.PlanarFace`, `${P}Surfaces.BilinearPatch`, `${P}Surfaces.RectangularPatch`, `${P}Surfaces.SaddleSurface`],
  'surface/Change': [...['TrimSurface', 'UntrimSurface', 'ExtendSurface', 'OffsetSurface', 'SewSurfaces', 'StitchSurfaces', 'Unstitch', 'UnstitchSurface', 'MirrorSurface', 'MoveSurface', 'ReverseNormal', 'FairSurface', 'SurfaceFiller', 'MatchSurface', 'SurfaceFillet', 'SurfaceFilletSolids'].map(name => `${P}Surfaces.${name}`), ...['ConvertToNurbs', 'ConvertMesh', 'PointCloudSurface', 'InsertMesh', 'InsertPointCloud', 'ImportSurfaceFile'].map(name => `${P}Surfaces.${name}`), `${P}Curves.FitCurve`, `${P}Curves.FairedCurve`, `${P}Curves.JoinCurves`, OPS('DivideFaces'), OPS('RestrictGeometry')],
  'surface/Reference': [`${P}Surfaces.Sample`, `${P}Surfaces.SurfacePointNormal`, `${P}Surfaces.OffsetTriangles`],
  'assemble/Make': [`${P}Assembly.`],
  'assemble/Change': [`${P}Assembly.MateSolid`, `${P}Assembly.MateSolids`, `${P}Joints.`],
  'assemble/Arrange': [OPS('PlaceSolid'), `${P}Assembly.ExplodeSolid`, `${P}Assembly.ExplodeSolids`],
  'insert/Bring in': [`${P}Solids.Import`, `${P}Surfaces.InsertMesh`, `${P}Surfaces.MeshFromSolid`, `${P}Surfaces.MeshCombine`, `${P}Surfaces.MeshReduce`, `${P}Surfaces.MeshSmooth`, `${P}Surfaces.MeshFill`, `${P}Surfaces.MeshAlign`, `${P}Surfaces.MeshRemesh`, `${P}Surfaces.MeshPlaneCut`, `${P}Surfaces.InsertPointCloud`, `${P}Surfaces.ImportSurfaceFile`],
};

// A module name as a button label: SheetMetalFlange -> "Sheet Metal Flange".
export const spaced = name => String(name).split('').map((letter, index, all) => (index > 0 && letter >= 'A' && letter <= 'Z' && all[index - 1] >= 'a' && all[index - 1] <= 'z' ? ` ${letter}` : letter)).join('');

// Commands that share a `group` ("Extrude": Extrude, Extrude both ways) are one split button: the ribbon shows the one used last (else the first) and a small arrow
// opens the others. Commands without a group stay as they are. The commands themselves are untouched, so shortcuts, search and pins still see each one.
export function groupCommands(commands, picked = {}) {
  const out = [];
  for (const command of commands) {
    const found = command.group ? out.find(item => item.group === command.group) : null;
    if (found) found.members.push(command); else out.push({ group: command.group || null, members: [command] });
  }
  return out.map(item => ({ ...item, main: item.members.find(member => member.label === picked[item.group]) || item.members[0] }));
}

// A panel shows at most this many buttons; the rest are in the panel's own drop-down (its name), so a tab stays short. The panel's order decides
// which show; a command in use (`keep`) is swapped into the last place shown.
export const RIBBON_COLUMNS = 5;
export function visibleItems(items, { columns = RIBBON_COLUMNS, keep = () => false } = {}) {
  const limit = Math.max(1, columns);
  if (items.length <= limit) return { shown: items, hidden: 0 };
  const shown = items.slice(0, limit);
  const kept = items.slice(limit).find(item => item.members.some(keep));
  if (kept && !shown.some(item => item.members.some(keep))) shown[limit - 1] = kept;
  return { shown, hidden: items.length - limit };
}

// The groups got one set of names on 2026-12-13 (ribbonLayout.js): a pin kept under an old name goes to the group that took its place.
const OLD_PANELS = { 'model/Create': 'model/Make', 'model/Structure': 'model/Make', 'model/Modify': 'model/Change', 'model/Place': 'model/Arrange', 'model/Properties': 'model/Set up', 'geometry/Points': 'geometry/Make', 'geometry/Lines': 'geometry/Curves', 'surface/Create': 'surface/Make', 'surface/Edit': 'surface/Change', 'surface/Convert': 'surface/Change', 'surface/Sample': 'surface/Reference', 'assemble/Structure': 'assemble/Make', 'assemble/Joints': 'assemble/Change', 'assemble/Position': 'assemble/Arrange', 'assemble/Present': 'assemble/Arrange', 'insert/Files': 'insert/Bring in', 'model/Parts': 'model/Make', 'geometry/Construct': 'geometry/Make' };

export const panelKey = (tabId, label) => `${tabId}/${label}`;
export const hasMenu = key => Boolean(PANEL_SOURCES[key]);

// Every catalog entry the panel offers, in name order.
export function menuItems(key, catalog = []) {
  const prefixes = PANEL_SOURCES[key];
  if (!prefixes) return [];
  return catalog.filter(row => prefixes.some(prefix => row.class.startsWith(prefix))).sort((a, b) => a.name.localeCompare(b.name));
}

// Pins are { 'tab/Panel': { add: [class, ...], hide: [class, ...] } }: classes pinned on, and default commands taken off.
const cleanList = value => (Array.isArray(value) ? value.filter(item => typeof item === 'string') : []);
export function cleanPins(raw) {
  const pins = {};
  if (!raw || typeof raw !== 'object') return pins;
  for (const [key, value] of Object.entries(raw)) {
    const add = cleanList(value?.add), hide = cleanList(value?.hide);
    const at = OLD_PANELS[key] || key, there = pins[at] || { add: [], hide: [] };
    if (add.length || hide.length) pins[at] = { add: [...new Set([...there.add, ...add])], hide: [...new Set([...there.hide, ...hide])] };
  }
  return pins;
}

// The ribbon with the pins applied. A pinned class becomes a command of its panel; a hidden default disappears.
// A panel that has a menu stays even when empty, so there is still a way to pin something back.
export function applyPins(tabs, pins, catalog = []) {
  const known = new Map(catalog.map(row => [row.class, row]));
  return tabs.map(tab => ({
    ...tab,
    panels: tab.panels.map(panel => {
      const key = panelKey(tab.id, panel.label), mine = pins[key];
      if (!mine) return panel;
      const kept = panel.commands.filter(command => !command.class || !mine.hide.includes(command.class));
      const present = new Set(kept.map(command => command.class));
      const added = mine.add.filter(cls => known.has(cls) && !present.has(cls)).map(cls => ({ label: spaced(known.get(cls).name), icon: iconFor(cls), class: cls, entry: known.get(cls), pinned: true }));
      return { ...panel, commands: [...kept, ...added] };
    }),
  }));
}

// Is this class on the panel's ribbon right now?
export const isPinned = (panel, cls) => panel.commands.some(command => command.class === cls);

// The pins after the user pins or unpins `cls`. `defaults` are the classes the panel has without any pins.
export function togglePin(pins, key, cls, defaults, pinnedNow) {
  const mine = pins[key] || { add: [], hide: [] };
  const isDefault = defaults.includes(cls);
  let { add, hide } = mine;
  if (pinnedNow) { if (isDefault) hide = [...new Set([...hide, cls])]; else add = add.filter(item => item !== cls); }
  else if (isDefault) hide = hide.filter(item => item !== cls);
  else add = [...new Set([...add, cls])];
  const next = { ...pins };
  if (add.length || hide.length) next[key] = { add, hide }; else delete next[key];
  return next;
}

export const resetPanel = (pins, key) => { const next = { ...pins }; delete next[key]; return next; };

const STORAGE = 'mt-ribbon-pins';
export function readPins(storage) {
  try { return cleanPins(JSON.parse(storage?.getItem(STORAGE) ?? 'null')); } catch { return {}; }
}
export function savePins(storage, pins) {
  try { storage?.setItem(STORAGE, JSON.stringify(pins)); } catch { /* the pins just are not remembered */ }
}
