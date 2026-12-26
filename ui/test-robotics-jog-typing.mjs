// The number boxes of Robotics > Jog joints take what is typed: a minus sign first, a decimal, a pasted value, a value past the joint's range.
// Real key presses in a real browser: setting the value from a script never passes through "-" alone, which is where the sign was lost.
// Run: node run-tests.mjs --browser URL test-robotics-jog-typing.mjs (starts its own throwaway Studio; needs ui/dist built)
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { openByName, startStudio } from './test-helpers.mjs';

const studio = await startStudio({ retired: false });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
const wrong = [];
try {
  const context = await browser.newContext({ viewport: { width: 1500, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });
  const page = await context.newPage(), errors = [];
  page.setDefaultTimeout(60000);
  page.on('pageerror', error => errors.push(error.message));
  let sent = null;                                                       // the joint values last asked of the robot
  page.on('request', request => { if (request.url().endsWith('/api/robotics/fk')) sent = request.postDataJSON().values; });
  await page.goto(studio.base);
  await openByName(page, 'User Library/Robotics/UR10e.mt');
  await page.getByTitle(/^Workspace: which toolbar tabs/).click();
  await page.getByRole('menuitemradio', { name: /^Robotics/ }).click();
  await page.locator('.browser-tree, .library-model-workspace').getByText('Robot overview').first().click({ timeout: 90000 });
  await page.getByRole('button', { name: 'Jog joints', exact: true }).last().click();
  const box = page.getByLabel('q2 in deg').and(page.locator('[type=number]')), slider = page.getByLabel('q2 in deg').and(page.locator('[type=range]')), other = page.getByLabel('q3 in deg').and(page.locator('[type=number]'));
  await box.waitFor({ timeout: 60000 });

  const type = text => async () => { await page.keyboard.type(text, { delay: 60 }); };
  const paste = text => async () => { await page.evaluate(value => navigator.clipboard.writeText(value), text); await page.keyboard.press('Control+V'); };
  const all = () => box.click({ clickCount: 3 });
  const emptied = async () => { await all(); await page.keyboard.press('Delete'); };
  const enter = () => page.keyboard.press('Enter'), leave = () => other.focus();
  // the slider follows the robot's answer, which takes longer on a busy computer: wait for it, and let a wrong value show itself
  const arrived = async value => { for (let i = 0; i < 50 && Math.abs(Number(await slider.inputValue()) - value) > 0.5; i += 1) await page.waitForTimeout(100); await page.waitForTimeout(150); };
  async function check(what, select, write, finish, expected) {
    await all(); await page.keyboard.type('15', { delay: 40 }); await leave(); await arrived(15);      // the same start each time
    await select(); await write(); await finish(); await arrived(expected);
    const shown = await box.inputValue(), joint = sent?.q2, at = Number(await slider.inputValue());
    const ok = shown === String(expected) && Math.abs(joint - expected) < 1e-9 && Math.abs(at - expected) <= 0.5;
    console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}: box ${shown}, sent ${joint}, slider ${at}, expected ${expected}`);
    if (!ok) wrong.push(what);
  }
  await check('-60 over the selected value, Enter', all, type('-60'), enter, -60);
  await check('-60 over the selected value, then leaving the box', all, type('-60'), leave, -60);
  await check('-60 in an emptied box, Enter', emptied, type('-60'), enter, -60);
  await check('60, Enter', all, type('60'), enter, 60);
  await check('-60 pasted, Enter', all, paste('-60'), enter, -60);
  await check('-0.5, Enter', all, type('-0.5'), enter, -0.5);
  await check('-0.5, then leaving the box', all, type('-0.5'), leave, -0.5);
  await check('12.05, Enter', all, type('12.05'), enter, 12.05);
  await check('12,5 with a comma, Enter', all, type('12,5'), enter, 12.5);
  await check('1,23 pasted is 1.23, not 123', all, paste('1,23'), leave, 1.23);
  await check('500 is held at the stop, Enter', all, type('500'), enter, 360);
  await check('-500 is held at the stop, then leaving the box', all, type('-500'), leave, -360);
  await check('-500 pasted, Enter', all, paste('-500'), enter, -360);
  await check('a minus sign alone changes nothing', all, type('-'), leave, 15);
  await check('an emptied box changes nothing', emptied, async () => {}, leave, 15);
  await check('the slider moves the box', async () => { await slider.focus(); }, () => page.keyboard.press('ArrowRight'), leave, 15.5);
  assert.deepEqual(errors, []);
  assert.deepEqual(wrong, [], 'typed values that did not arrive');
  console.log('jog typing: ok');
} finally {
  await browser.close();
  await studio.stop();
}
