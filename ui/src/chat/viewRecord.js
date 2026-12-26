// What the person looks at and points at, as the one small record a message carries: { workspace, tab, hidden, section, marker, camera }. The 3D view answers
// for itself (markSampler.js); the ribbon says its workspace and tab. The server writes it as a few lines after the message (chat/view_note.py).

const ribbon = { workspace: '', tab: '' };
globalThis.window?.addEventListener?.('mt-workspace-change', event => { ribbon.workspace = event.detail?.space || ''; });
globalThis.window?.addEventListener?.('mt-ribbon-tab', event => { ribbon.tab = event.detail?.tab || ''; });
const remembered = () => { try { return localStorage.getItem('mt-workspace') || ''; } catch { return ''; } };

/** Asks the 3D view of `path`: { rect, state, hits }, or null when it is not on screen. */
export function askView(path, detail = {}) {
  let answer = null;
  window.dispatchEvent(new CustomEvent('mt-chat-view', { detail: { path, ...detail, reply: value => { answer = value; } } }));
  return answer;
}
export const tellView = (path, detail) => window.dispatchEvent(new CustomEvent('mt-chat-view', { detail: { path, ...detail } }));

// 'geometry_mt_outputs.legs[0]' is legs[0]
export const bodyName = id => String(id || '').split('.').pop();

export function viewRecord({ state, workspace, tab, marker, nameOf = bodyName } = {}) {
  const row = { workspace: workspace || 'design', tab: tab || '', hidden: [...new Set((state?.hidden || []).map(nameOf).filter(Boolean))], section: state?.section || [],
    marker: marker || '', camera: state?.camera || null };
  return Object.fromEntries(Object.entries(row).filter(([, value]) => (Array.isArray(value) ? value.length : value)));
}
export const viewNow = (path, { marker } = {}) => viewRecord({ state: askView(path)?.state, workspace: ribbon.workspace || remembered(), tab: ribbon.tab, marker });

/** What goes with a message for one mark, from what the server said of it. */
export const markForSend = ({ shape, record, only, body }) => ({ shape, body, only: Boolean(only && record.part), part: record.part, feature: record.feature, face: record.face, about: record.about,
  centre_mm: record.centre_mm, direction: record.direction, across_mm: record.across_mm, length_mm: record.length_mm, way: record.way, ends_mm: record.ends_mm, edges: record.edges });

const SHAPE = { spot: 'Spot', circle: 'Circle', line: 'Line', arrow: 'Arrow' };
export const markLabel = mark => `${SHAPE[mark.shape] || 'Mark'} · ${mark.record?.face || mark.face || mark.record?.part || mark.part || bodyName(mark.body)}`;
export function markTitle(mark) {
  const row = mark.record || mark, size = row.across_mm ? `${row.across_mm} mm across` : row.length_mm ? `${row.length_mm} mm long` : '';
  return [row.about, row.centre_mm && `at ${row.centre_mm.join(', ')} mm`, size, ...(row.edges || []).map(edge => `${edge.name} ${edge.mm} mm away`)].filter(Boolean).join(' · ');
}
