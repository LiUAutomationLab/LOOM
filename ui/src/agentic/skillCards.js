import { HeartPulse, BookOpen, SearchCheck, Waves, BadgeCheck, Blocks, Bolt, Box, Bug, ClipboardCheck, Cog, Eye, Factory, FileInput, FileSearch, FileText, Handshake, History, Layers, Lightbulb,
  ListChecks, NotebookPen, Package, Palette, PencilRuler, Ruler, RotateCw, Scale, Shapes, SlidersHorizontal, Sparkles, Spline, SquarePen, Target, Wrench, Zap, Drill, Network, GraduationCap, Plug } from 'lucide-react';

// The Skills page: the icon on the header of a skill's card, and what the card says while it is short.
const OF_SKILL = {
  'assembly-checks': ClipboardCheck, 'assembly-drawings': PencilRuler, 'assembly-mating': Blocks, 'assembly-structure': Network, 'build-quality-review': HeartPulse, 'change-and-revision': History,
  'check-a-view': FileSearch, 'check-against-description': ListChecks, 'check-by-looking': Eye, 'choose-a-check': SearchCheck, 'colours-and-materials': Palette, 'curved-product': Waves, 'configurations-and-variants': SlidersHorizontal,
  'design-architecture': Network, 'design-intent': Lightbulb, 'drawing-to-part': Ruler, 'editing-imported-models': FileInput, 'fasteners-and-standard-parts': Bolt, 'machined-part': Drill,
  'manufacturability-review': Factory, mechanisms: Cog, 'model-editing': SquarePen, 'moulded-part': Package, 'optimise-a-design': Target, 'part-modelling': Box,
  'record-a-source': NotebookPen, 'repair-a-model': Wrench, 'report-a-bug': Bug, 'requirements-from-a-brief': BadgeCheck, 'sheet-metal-part': Layers,
  'shape-recipes': Shapes, 'sketch-language': FileText, sketching: Spline, 'solid-fillet-edges': Sparkles, 'tolerances-and-fits': Scale, 'turned-part': RotateCw,
  weldment: Zap, 'working-with-the-designer': Handshake, 'write-from-the-product': FileText, 'write-a-skill': GraduationCap, 'write-a-plugin': Plug,
};
export const skillIcon = skill => OF_SKILL[skill.name] || BookOpen;

/** What a short card says: the first sentence, ended before its detail or at a whole word when it is longer than two lines. */
export function shortText(text, most = 76) {
  const first = String(text || '').split(/\s[-–—]\s|\.\s/)[0].trim().replace(/\.$/, '');
  if (first.length <= most) return first;
  const head = first.slice(0, most + 1), main = [': ', ' (', '; '].map(mark => head.indexOf(mark)).filter(at => at >= 24);   // what comes after these only lists the detail
  if (main.length) return head.slice(0, Math.min(...main));
  return `${head.slice(0, head.lastIndexOf(' ')).replace(/[\s,;:(]+$/, '')}…`;
}
