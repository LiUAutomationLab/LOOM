// Preferences > Chat > Web pages, kept on the Studio too: agent runs start from many places (the Chat, Proposals, an automation) and must all
// obey it (harness/web_tools.py). The Studio's copy wins when this window opens, so every window shows the same; a change here is sent at once.
import { api } from './model.js';
import { getSetting, subscribe, updateSetting } from './settings.js';

const ID = 'assistant.chatWeb';

export async function installWebAccess(call = api) {
  let known = getSetting(ID);
  const send = use => call('/api/harness/web', { method: 'POST', body: JSON.stringify({ use }) }).catch(() => {});
  subscribe(() => { const use = getSetting(ID); if (use !== known) { known = use; send(use); } });
  try {
    const state = await call('/api/harness/web');
    if (state.set && state.use !== known) { known = state.use; updateSetting(ID, state.use); }
    else if (!state.set && known === 'off') await send('off');
  } catch { /* an older Studio */ }
}
