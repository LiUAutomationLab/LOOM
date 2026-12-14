// "More room for the chat": at a laptop size the conversation had 257 px of height under the ribbon, in a 340 px dock. While it is on,
// the dock (LibraryWorkspace) widens and the ribbon (Ribbon.jsx) folds to its tabs; both go back when it is turned off. One switch for
// every open file's chat: there is one dock and one ribbon.
export const CHAT_ROOM_EVENT = 'mt-chat-room';
export const chatRoom = { on: false };

export function setChatRoom(on) {
  chatRoom.on = Boolean(on);
  globalThis.dispatchEvent?.(new CustomEvent(CHAT_ROOM_EVENT, { detail: { on: chatRoom.on } }));
}

/** The dock width while the chat has more room: about 45% of the window, never narrower than it was, within the dock's limits. */
export function roomyWidth(current, windowWidth, max) {
  return Math.min(max, Math.max(current, Math.round(windowWidth * 0.45)));
}
