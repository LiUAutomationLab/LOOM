// What a section leaves whole (gap audit AS-144): standard fasteners from the start, as drawings show them, and the parts of the file's "Do not
// cut" list (document.doNotCut: { fasteners, parts }, kept by the server command section.uncut).
import { componentsOf } from './explodedViews.js';

const FASTENER = /\/\d*Hardware\/\d*(?:Fastener\w*|Iso(?:Screw|HexBolt|Nut|Washer|Fastener\w*|ThreadedRod)|StandardPart|TurnedFastener\w*)\.mt$/;
export const UNCUT_FROM_START = { fasteners: true, parts: [] };

export const isFastener = chain => (chain || []).some(link => FASTENER.test(link?.source_path || '') && String(link.source_path).startsWith('Standard Library/'));
// The name a body goes by in the list: the component of the file it belongs to (every copy of a pattern has the pattern's name).
export const uncutName = chain => (chain?.length ? componentsOf([{ id: '', chain }])[0].part.split('#')[0] : '');
export function isUncut(chain, list = UNCUT_FROM_START) {
  return Boolean((list.fasteners && isFastener(chain)) || (list.parts.length && list.parts.includes(uncutName(chain))));
}
export const withUncut = (list, names) => ({ ...list, parts: [...new Set([...list.parts, ...names.filter(Boolean)])] });
export const uncutItem = ids => ({ id: 'uncut', label: 'Do not cut in sections', icon: 'SquareSplitHorizontal', run: { type: 'view', detail: { action: 'section:uncut', ids } } });
