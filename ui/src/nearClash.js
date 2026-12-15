// After a mate, joint or placement is made or changed: does the part now sit inside another one (gap audit GAP-075, 2026-12-13)? Asked beside the work, so
// nothing waits; a frame member made beside others asks too (audit TR-008); told as one notice with a button to the Interference check. The answer is mtstudio/studio/near_clash.py (analysis kind near-clash).
const ASKS = /^Geometry\.(?:Joints\.(?:Constrain|MateFaces|(?:Rigid|Revolute|Slider|Cylindrical|Ball|Planar|PinSlot|Origin|Screw|Universal)Joint|PathMate)|Assembly\.MateSolid|Weldments\.(?:StructuralMember|CustomStructuralMember|BentTube|TrimExtendMember))$/;
export const asksForClash = cls => ASKS.test(String(cls || ''));

const size = m3 => { const mm3 = m3 * 1e9; return mm3 >= 1000 ? `${(mm3 / 1000).toPrecision(3)} cm³` : `${mm3.toPrecision(2)} mm³`; };
// The notice for an answer, or null when nothing overlaps.
export function clashNotice(answer) {
  const rows = answer?.rows || [];
  if (!rows.length) return null;
  const others = rows.map(row => row.b), named = others.length < 3 ? others.join(' and ') : `${others.slice(0, 2).join(', ')} and ${others.length - 2} more`;
  return { kind: 'warning', key: `near-clash:${answer.module}`, message: `${rows[0].a} runs into ${named} (${size(rows.reduce((sum, row) => sum + row.overlap_m3, 0))}).${answer.say ? ` ${answer.say}` : ''}`,
    actions: [{ id: 'clash.show', label: 'Show' }], source: 'near-clash' };
}

let latest = 0;
export async function tellNearClash({ path, source, module, cls }) {
  if (!path || !module || !asksForClash(cls)) return;
  const mine = ++latest;
  try {
    const response = await fetch('/api/library/analysis', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path, kind: 'near-clash', options: { module }, source }) });
    if (!response.ok || mine !== latest) return;      // a newer mate asked since: its answer is the one that counts
    const notice = clashNotice(await response.json());
    if (notice && mine === latest) window.dispatchEvent(new CustomEvent('mt-notify', { detail: notice }));
  } catch { /* the check is a help: without it the mate stands */ }
}
