// The arithmetic behind the open-model tab strip's scrolling (DocumentTabs.jsx): which sides have more tabs, where the slim scroll thumb sits and
// how far a drag moves the tabs, and how far to scroll so a tab is fully in view. Plain numbers in, plain numbers out, so it is tested without a browser.

export const MIN_THUMB = 28;   // the thumb never gets smaller than this, however many tabs there are, so it can always be grabbed

/** `m` is { scrollLeft, clientWidth, scrollWidth } of the strip. Which sides hide tabs. */
export function overflowSides(m) {
  const room = Math.max(0, m.scrollWidth - m.clientWidth);
  return { overflow: room > 1, left: m.scrollLeft > 1, right: m.scrollLeft < room - 1 };
}

/** The thumb inside a track `trackWidth` px wide: its width and left edge, or null when every tab fits. */
export function thumbGeometry(m, trackWidth) {
  const room = m.scrollWidth - m.clientWidth;
  if (!(room > 1) || !(trackWidth > 0) || !(m.scrollWidth > 0)) return null;
  const width = Math.min(trackWidth, Math.max(MIN_THUMB, trackWidth * (m.clientWidth / m.scrollWidth)));
  const travel = trackWidth - width, share = Math.min(1, Math.max(0, m.scrollLeft / room));
  return { width, left: travel * share, travel };
}

/** The scrollLeft that puts the thumb's left edge at `thumbLeft` px (a drag, or a click on the track). */
export function scrollForThumb(thumbLeft, m, trackWidth) {
  const geometry = thumbGeometry(m, trackWidth);
  if (!geometry || geometry.travel <= 0) return 0;
  const room = m.scrollWidth - m.clientWidth;
  return Math.min(room, Math.max(0, (thumbLeft / geometry.travel) * room));
}

/** The scrollLeft that brings a tab (its left and right edge, in the strip's own coordinates) fully into view with a little air, or the
 *  current one when it already is. */
export function revealOffset({ tabLeft, tabRight, scrollLeft, clientWidth, scrollWidth }, pad = 10) {
  let next = scrollLeft;
  if (tabLeft - pad < scrollLeft) next = tabLeft - pad;
  else if (tabRight + pad > scrollLeft + clientWidth) next = tabRight + pad - clientWidth;
  return Math.min(Math.max(0, scrollWidth - clientWidth), Math.max(0, next));
}

/** One click on an arrow moves the strip by this much: most of a screenful, so the tab at the edge stays in sight as a landmark. */
export const pageStep = clientWidth => Math.max(80, Math.round(clientWidth * 0.7));
