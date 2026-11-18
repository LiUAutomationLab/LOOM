import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright-core';

// Uses deterministic model-list/message fixtures; library and context APIs are real.
const base = process.env.STUDIO_URL || 'http://127.0.0.1:3031/';
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || (process.platform === 'win32'
    ? 'C:/Program Files/Google/Chrome/Application/chrome.exe'
    : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),
  headless: true,
});

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(45_000);
  const errors = [], messages = [];
  page.on('pageerror', error => errors.push(error.message));
  let models = [{ name: 'cadagent-qwen3:8b', tools: true }, { name: 'qwen3:8b', tools: null }, { name: 'embedding:latest', tools: false }];
  let offline = false;
  const cloud = { id: 'gemini', label: 'Google Gemini', key_configured: false, session_key: false,
    key_variable: 'GEMINI_API_KEY', models: [] };
  await page.route('**/api/chat/model-settings', route => {
    if (route.request().method() === 'POST') {
      const payload = route.request().postDataJSON();
      assert.equal(payload.provider, cloud.id);
      if (payload.action === 'test_connection') {
        assert.equal(payload.model, 'fixture/model');
        assert.equal('api_key' in payload, false);
        return route.fulfill({ json: { message: 'Gemini accepted the test request.' } });
      }
      if (payload.action === 'add_model') {
        assert.equal(payload.api_key, 'fixture-key');
        cloud.key_configured = cloud.session_key = true;
        cloud.models = [payload.model];
      }
      if (payload.action === 'remove_model') cloud.models = [];
    }
    return route.fulfill({ json: { providers: [cloud] } });
  });
  await page.route('**/api/chat/models', route => route.fulfill({
    status: offline ? 400 : 200, contentType: 'application/json',
    body: JSON.stringify(offline ? { error: 'Could not read Ollama models. Start Ollama and refresh models.' }
      : { available: true, models: [...models, ...cloud.models.map(name => ({
        id: `cloud:gemini:${name}`, name, provider_label: 'Google Gemini', key_configured: cloud.key_configured,
      }))], default_model: 'cadagent-qwen3:8b' }),
  }));
  await page.route('**/api/chat/message', async route => {
    const payload = route.request().postDataJSON();
    messages.push(payload);
    await route.fulfill({ contentType: 'application/json', body: JSON.stringify({
      thread_id: payload.thread_id || 'model-switch-test', reply: 'Fixture model response.',
      mode: payload.model ? 'model' : 'library_tools', model: payload.model, context: { project: payload.project, source_path: payload.source_path },
      observations: [], trace: [], agent_activity: { model_invocations: payload.model ? 1 : 0, supervisor_steps: [] },
    }) });
  });
  const openChat = async () => {
    await page.goto(base);
    await page.getByRole('textbox', { name: 'Search library' }).fill('WingRib');
    await page.locator('.library-entry').filter({ hasText: 'WingRib' }).first().click();
    await page.getByRole('tab', { name: 'Chat', exact: true }).click();
    await page.getByRole('combobox', { name: 'Assistant model', exact: true }).waitFor();
    await page.waitForFunction(() => !document.querySelector('select[aria-label="Assistant model"]')?.disabled);
    await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);
  };
  const sendChat = async () => {
    await page.getByRole('textbox', { name: 'Chat message', exact: true }).fill('Explain this model.');
    const response = page.waitForResponse(value => value.url().endsWith('/api/chat/message'));
    await page.getByRole('button', { name: 'Send message', exact: true }).click();
    await response;
  };
  await openChat();
  const picker = page.getByRole('combobox', { name: 'Assistant model', exact: true });
  assert.equal(await picker.inputValue(), 'cadagent-qwen3:8b');
  assert.equal(await picker.locator('option[value="embedding:latest"]').evaluate(option => option.disabled), true);
  await picker.selectOption('qwen3:8b');
  await sendChat();
  await page.locator('.chat-answer').waitFor();
  assert.equal(messages[0].model, 'qwen3:8b');
  assert.match(await page.locator('.chat-answer').first().innerText(), /Supervisor · qwen3:8b/);
  await picker.selectOption('cadagent-qwen3:8b');
  await sendChat();
  await page.waitForFunction(() => document.querySelectorAll('.chat-answer').length === 2);
  assert.equal(messages[1].model, 'cadagent-qwen3:8b');
  assert.equal(messages[1].thread_id, 'model-switch-test');
  assert.match(await page.locator('.chat-answer').first().innerText(), /Supervisor · qwen3:8b/);
  await picker.selectOption('qwen3:8b');
  await page.getByTitle('New conversation', { exact: true }).click();
  assert.equal(await picker.inputValue(), 'qwen3:8b');
  await openChat();
  assert.equal(await picker.inputValue(), 'qwen3:8b', 'Selection was not remembered on reload');

  const refresh = page.getByRole('button', { name: 'Refresh models', exact: true });
  models = models.filter(model => model.name !== 'qwen3:8b');
  await refresh.click();
  await page.getByText('The selected model is no longer available. Choose another model.', { exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Inspect model', exact: true }).isDisabled(), false);
  await picker.selectOption('cadagent-qwen3:8b');
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);
  offline = true;
  await refresh.click();
  await page.getByText('Could not read Ollama models. Start Ollama and refresh models.', { exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Inspect model', exact: true }).isDisabled(), false);
  await page.getByRole('button', { name: 'Inspect model', exact: true }).click();
  await page.waitForFunction(() => document.querySelectorAll('.chat-answer').length === 1);
  assert.equal(messages.at(-1).model, '', 'Inspection must use local tools even when the selected model is offline');
  assert.equal(messages.at(-1).action, 'inspect');
  offline = false;
  models = [];
  await refresh.click();
  await page.getByText('Install a chat model in Ollama, then refresh.', { exact: true }).waitFor();
  models = [{ name: 'cadagent-qwen3:8b', tools: true }, { name: 'qwen3:8b', tools: true }];
  await refresh.click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);

  for (const width of [1440, 1000, 640]) {
    await page.setViewportSize({ width, height: 900 });
    // The dock follows its host through ResizeObserver and animation frames.
    await page.waitForFunction(() => {
      const bounds = document.querySelector('select[aria-label="Assistant model"]')?.getBoundingClientRect();
      return bounds && bounds.width > 100 && bounds.x >= 0 && bounds.right <= innerWidth + 1;
    });
    const bounds = await picker.boundingBox();
    assert.ok(bounds && bounds.width > 100 && bounds.x >= 0 && bounds.x + bounds.width <= width + 1,
      `Model selector does not fit at ${width}px: ${JSON.stringify(bounds)}`);
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole('button', { name: 'Model settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Model settings' });
  await settings.getByLabel('Provider').selectOption('gemini');
  await settings.getByLabel('API key', { exact: true }).fill('fixture-key');
  await settings.getByLabel('Model ID').fill('fixture/model');
  await settings.getByRole('button', { name: 'Add model' }).click();
  await settings.getByText(/API key configured/).waitFor();
  assert.equal(await settings.getByLabel('API key', { exact: true }).inputValue(), '');
  await settings.getByRole('button', { name: 'Test connection', exact: true }).click();
  await settings.getByText('Gemini accepted the test request.').waitFor();
  await settings.getByRole('button', { name: 'Close model settings' }).click();
  await picker.selectOption('cloud:gemini:fixture/model');
  await sendChat();
  await page.locator('.chat-answer').last().waitFor();
  assert.equal(messages.at(-1).model, 'cloud:gemini:fixture/model');
  assert.equal('api_key' in messages.at(-1), false);
  await page.getByRole('button', { name: 'Model settings', exact: true }).click();
  await settings.getByRole('button', { name: 'Remove fixture/model' }).click();
  await settings.getByRole('button', { name: 'Close model settings' }).click();
  await page.getByText('The selected model is no longer available. Choose another model.', { exact: true }).waitFor();

  // A new or incomplete MT must explain the blocker even in the detached chat.
  let contextFailure = true;
  await page.route('**/api/chat/context', route => contextFailure
    ? route.fulfill({ status: 400, json: { error: 'Fixture MT validation failed: unfinished statement.' } })
    : route.continue());
  await page.getByRole('tab', { name: 'Inspector', exact: true }).click();
  await page.getByRole('tab', { name: 'Chat', exact: true }).click();
  await page.locator('.chat-composer [role="status"]').filter({ hasText: 'Fixture MT validation failed' }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Inspect model', exact: true }).isDisabled(), true);
  const popupPromise = page.waitForEvent('popup');
  await page.getByRole('button', { name: 'Pop out Chat panel', exact: true }).click();
  const popup = await popupPromise;
  await popup.bringToFront();
  await popup.locator('.chat-composer [role="status"]').filter({ hasText: 'Fixture MT validation failed' }).waitFor();
  assert.equal(await popup.getByRole('button', { name: 'Inspect model', exact: true }).isDisabled(), true);
  await popup.close();
  contextFailure = false;
  await page.getByRole('tab', { name: 'Inspector', exact: true }).click();
  await page.getByRole('tab', { name: 'Chat', exact: true }).click();
  await page.waitForFunction(() => !document.querySelector('.chat-actions button')?.disabled);
  assert.equal(await page.locator('.chat-composer').getByText('Fixture MT validation failed: unfinished statement.', { exact: true }).count(), 0);
  await mkdir('../output/chat', { recursive: true });
  await page.screenshot({ path: '../output/chat/ollama-model-picker.png' });
  assert.deepEqual(errors, []);
  console.log('Assistant: model switching, cloud settings, local inspection without an LLM, detached validation errors and recovery passed.');
} finally {
  await browser.close();
}
