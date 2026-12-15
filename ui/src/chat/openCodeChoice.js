// OpenCode in the Chat (user, 2026-12-12: option A): picking one of OpenCode's models in the model menu sends the messages to OpenCode instead
// of the Studio assistant (harness/opencode_agent.py). The last pick is what a new conversation starts with; a conversation that is opened
// again keeps the one it was had with.
const KEY = 'mt-studio.chat.opencode';
export const CHOICE_EVENT = 'mt-chat-opencode';

/** The OpenCode model new conversations use, or '' for the Studio assistant. */
export function pickedModel(store = globalThis.localStorage) {
  try { return store?.getItem(KEY) || ''; } catch { return ''; }
}

export function pickModel(model, store = globalThis.localStorage, target = globalThis.window) {
  try { if (model) store?.setItem(KEY, model); else store?.removeItem(KEY); } catch { /* not remembered */ }
  target?.dispatchEvent(new CustomEvent(CHOICE_EVENT, { detail: { model: model || '' } }));
}

// The Claude Agent is reached the same way (harness/claude_acp.py) and is in the same menu; its model ids begin with `claude-agent/`.
const CLAUDE = 'claude-agent/';
export const isClaude = model => String(model || '').startsWith(CLAUDE);
/** Who answers with this model: what the card, the menu and the message box call it. */
export const agentName = model => isClaude(model) ? 'Claude Agent' : 'OpenCode';

/** What a conversation that is paid by use has cost so far, or ''. */
export const costText = usage => usage?.cost > 0 ? `${usage.currency === 'USD' || !usage.currency ? '$' : `${usage.currency} `}${usage.cost < 0.1 ? usage.cost.toFixed(3) : usage.cost.toFixed(2)}` : '';

/** `opencode/muse-ember-1.1-free` -> `muse-ember-1.1-free`. */
export const openCodeLabel = model => String(model || '').split('/').pop().replace(/:latest$/, '');

/** Which OpenCode model a conversation was had with ('' for the Studio assistant), or null when it has no turns to tell by. */
export function conversationModel(turns) {
  const last = (turns || []).filter(turn => !turn.slash || turn.slash.live).at(-1);
  if (!last) return null;
  const built = last.built || {};
  return built.agent === 'opencode' ? built.model || '' : last.slash?.agent === 'opencode' ? last.slash.model || '' : '';
}

/** The OpenCode conversation the last answer named, for the next message to take up. */
export function earlierSession(turns) {
  return [...(turns || [])].reverse().map(turn => turn.agentSession || turn.built?.session).find(Boolean) || '';
}

/** The first `few` rows of a menu group and the one in use: what it shows until all are asked for. */
export const firstRows = (rows, few) => { let count = 0; return (rows || []).filter(row => row.current || (count += 1) <= few); };

/** The menu's OpenCode rows, by where the model runs. Online, OpenCode's own models come before those of other services, which need an account there. */
export function openCodeRows(models, current) {
  const rows = (models || []).map(row => ({ ...row, current: row.id === current })), own = row => row.id.startsWith('opencode/');
  const away = rows.filter(row => row.online);
  return { here: rows.filter(row => !row.online), online: [...away.filter(own), ...away.filter(row => !own(row))] };
}

// Which categories of the model menu are folded to their header.
const FOLDED = 'mt-studio.chat.modelMenuFolded';
export function foldedGroups(store = globalThis.localStorage) {
  try { return new Set(JSON.parse(store?.getItem(FOLDED) || '[]')); } catch { return new Set(); }
}
export function saveFolded(groups, store = globalThis.localStorage) {
  try { store?.setItem(FOLDED, JSON.stringify([...groups])); } catch { /* not remembered */ }
}

/** The message as it goes to OpenCode: the person's words, and what they point at or attached beside them. */
export function openCodeMessage(text, { pick, symbol, note } = {}) {
  return [text, note, pick && `(They point at the ${pick.kind}${pick.owner ? ` of ${pick.owner}` : ''}${pick.selector ? `: ${pick.selector}` : pick.point_mm ? ` at ${pick.point_mm.join(', ')} mm` : ''}.)`,
    symbol && `(They have ${symbol} selected.)`].filter(Boolean).join('\n\n');
}
