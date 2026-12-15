import assert from 'node:assert/strict';
import { HELPER_BOX, HELPER_SIZE, besideDialog, launcherStyle } from './src/help/helperTuck.js';
const view = { width: 1500 }, preferences = { left: 230, right: 1270, width: 1040, height: 760 };
assert.equal(HELPER_SIZE, Math.round(54 * 0.85));
assert.equal(besideDialog([], view), null);
assert.equal(besideDialog([{ left: 900, right: 1200, width: 300, height: 400 }], view), null);   // a small dialog: he steps off it as before
const place = besideDialog([preferences], view);
assert.equal(place.hidden, false);
assert.ok(view.width - place.right - HELPER_BOX.width >= preferences.right);   // outside the dialog
assert.deepEqual(besideDialog([{ ...preferences, height: 300 }], view), place);   // a shorter section does not move him
assert.equal(besideDialog([{ left: 10, right: 1490, width: 1480, height: 700 }], view).hidden, true);
assert.deepEqual(launcherStyle({ tucked: true }), { visibility: 'hidden', pointerEvents: 'none' });
assert.equal(launcherStyle({ tucked: true, open: true }), null);
console.log('helper tuck ok');
