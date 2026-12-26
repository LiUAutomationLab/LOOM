// Bring an element into view by scrolling only its nearest scrolling box (the chat's message list, the parts strip), never the panels around it.
// element.scrollIntoView() also scrolls every ancestor, overflow: hidden ones included, so a parts strip under the 3D view or a build card in
// the Chat could push the whole Studio window up during a build (2026-12-22). Use reveal() instead of scrollIntoView() in the app.

const SCROLLS = /(auto|scroll|overlay)/;

/** How far to move a view [from, to] so that [start, end] shows: `how` is start, end, center or nearest (nearest: not at all when it already
 *  shows, or when it is larger than the view and covers it). */
export function shift(start, end, from, to, how = 'nearest') {
  if (how === 'start') return start - from;
  if (how === 'end') return end - to;
  if (how === 'center') return (start + end) / 2 - (from + to) / 2;
  if (start >= from && end <= to) return 0;
  if (start < from && end > to) return 0;
  return end - start > to - from ? (start < from ? end - to : start - from) : (start < from ? start - from : end - to);
}

function scroller(element) {
  for (let box = element?.parentElement; box; box = box.parentElement) {
    const style = getComputedStyle(box);
    if ((SCROLLS.test(style.overflowY) && box.scrollHeight > box.clientHeight) || (SCROLLS.test(style.overflowX) && box.scrollWidth > box.clientWidth)) return box;
  }
  return null;
}

export function reveal(element, { block = 'nearest', inline = 'nearest', behavior = 'auto' } = {}) {
  const box = scroller(element);
  if (!box) return;
  const style = getComputedStyle(box), outer = box.getBoundingClientRect(), inner = element.getBoundingClientRect();
  const top = outer.top + box.clientTop, left = outer.left + box.clientLeft;
  const y = SCROLLS.test(style.overflowY) ? shift(inner.top, inner.bottom, top, top + box.clientHeight, block) : 0;
  const x = SCROLLS.test(style.overflowX) ? shift(inner.left, inner.right, left, left + box.clientWidth, inline) : 0;
  if (x || y) box.scrollTo({ top: box.scrollTop + y, left: box.scrollLeft + x, behavior });
}
