import { mainIndex, openedNotice } from './src/openFromDisk.js';
import assert from 'node:assert/strict';
const r = (path, cls, text = '') => ({ path, class: cls, text });
assert.equal(mainIndex([r('Frame/library/Corner.mt', 'Corner'), r('Frame/Frame.mt', 'Frame')]), 1);          // a dropped project folder
assert.equal(mainIndex([r('Corner.mt', 'Corner'), r('Frame.mt', 'Frame', 'module Frame.library.Corner c;')]), 1);   // picked together
assert.equal(mainIndex([r('Frame/Parts/Made/Corner.mt', 'Corner'), r('Frame/Frame.mt', 'Frame')]), 1);          // the folders of a newer project
assert.equal(mainIndex([r('Corner.mt', 'Corner'), r('Frame.mt', 'Frame', 'module Frame.Parts.Made.Corner c;')]), 1);
assert.equal(mainIndex([r('A.mt', 'A'), r('B.mt', 'B')]), 0);
assert.match(openedNotice({ copied: true, fileName: 'x.mt', classes: 1, source_path: 'User Library/X2/X2.mt', renamed_from: 'X', project: 'X2' }), /1 class .*X was taken.*not the file on disk/);
console.log('ok');
