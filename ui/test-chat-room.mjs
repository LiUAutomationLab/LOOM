// "More room for the chat" (src/chat/chatRoom.js): the dock width it asks for, and the one switch every open chat follows.
import assert from 'node:assert/strict';
import test from 'node:test';
import { CHAT_ROOM_EVENT, chatRoom, roomyWidth, setChatRoom } from './src/chat/chatRoom.js';

test('the dock widens to about 45% of the window, within its limit, never narrower', () => {
  assert.equal(roomyWidth(340, 1000, 600), 450);    // a laptop window: 340 px became 450 px
  assert.equal(roomyWidth(340, 1920, 640), 640);    // a wide window: the dock's own limit
  assert.equal(roomyWidth(520, 1000, 600), 520);    // already wider than that: kept
});

test('the switch tells every listener and remembers its state', () => {
  const heard = [], target = new EventTarget(), had = globalThis.dispatchEvent;
  target.addEventListener(CHAT_ROOM_EVENT, event => heard.push(event.detail.on));
  globalThis.dispatchEvent = event => target.dispatchEvent(event);   // node has no window: the page's window, as an event target
  try {
    setChatRoom(true);
    assert.equal(chatRoom.on, true);
    setChatRoom(false);
    assert.equal(chatRoom.on, false);
  } finally {
    globalThis.dispatchEvent = had;
  }
  assert.deepEqual(heard, [true, false]);
});
