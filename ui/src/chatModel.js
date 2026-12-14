// Pure helpers for the Chat model preference: where the model runs, which models can be picked, what may be saved.

export const LOCAL_URL = 'http://127.0.0.1:11434';
export const PLACES = [
  { id: 'local', label: 'This PC' },
  { id: 'remote', label: 'Another computer' },
  { id: 'claude', label: 'Claude' },
  { id: 'off', label: 'Off' },
];

const isLocalHost = endpoint => { try { return ['127.0.0.1', 'localhost', '[::1]', '::1'].includes(new URL(endpoint).hostname); } catch { return false; } };

/** Which of the three places the assistant's current setting means. */
export function placeOf(status) {
  if (!status?.provider) return 'off';
  if (status.provider === 'anthropic') return 'claude';
  return !status.endpoint || isLocalHost(status.endpoint) ? 'local' : 'remote';
}

/** Models the assistant can use: it works through function tools, so a model without them, or an embedding model, cannot be chosen. */
export const usable = model => Boolean(model.tools) && Boolean(model.completion) && !model.embedding_only;

export function modelLabel(model) {
  const bits = [model.parameters, model.size_gb ? `${model.size_gb} GB` : ''].filter(Boolean).join(', ');
  return `${model.name}${bits ? ` (${bits})` : ''}${usable(model) ? '' : model.embedding_only ? ' – embeddings only' : model.tools ? ' – not a text model' : ' – no tool calling'}`;
}

export const ORIGIN_NOTE = {
  environment: 'Environment variables named MT_CHAT_… are set on this computer and override this page until they are removed.',
  preferences: 'Chosen here.',
  '.env': 'Set in the .env file. Saving here replaces it.',
  '': 'No model is set.',
};

/** What the "Now:" line says about where the model runs. */
export const placeText = status => status.provider === 'anthropic' ? 'Anthropic (Claude)' : placeOf(status) === 'local' ? 'this PC' : status.endpoint;

export function addressFor(place, remoteAddress) {
  return place === 'local' ? LOCAL_URL : place === 'remote' ? remoteAddress.trim() : '';
}

/** The reason Save is not possible yet, or '' when it is. */
export function saveBlocker(place, address, model, models, claude = {}) {
  if (place === 'off') return '';
  if (place === 'claude') {
    if (claude.available === false) return 'Install the Claude add-on first.';
    if (!model || !(claude.models || []).some(item => item.name === model)) return 'Choose a Claude model.';
    if (!claude.key && !claude.hasKey) return 'Paste your Anthropic API key.';
    return '';
  }
  if (place === 'remote' && !address) return 'Enter the address of the other computer.';
  if (!models.length) return 'Load the models first.';
  if (!model) return 'Choose a model.';
  const picked = models.find(item => item.name === model);
  if (!picked) return 'That model is not on this machine. Load the models again.';
  if (!usable(picked)) return 'This model cannot call tools, which the assistant needs.';
  return '';
}

/** The Chat's model menu: what it can switch to from the chip. The usable models on the machine the Chat uses now (this PC unless
 * Preferences points elsewhere), and the Claude models when the add-on is installed and a key is kept. Each row carries the body
 * POST /api/chat/model saves; `current` ticks the one in use. */
export function menuChoices(status, listing, settings) {
  const includeSource = settings?.saved?.include_source !== false;
  const ollama = (listing?.models || []).filter(usable).map(item => ({
    key: `ollama:${item.name}`, label: item.name, detail: [item.parameters, item.vision ? 'sees pictures' : ''].filter(Boolean).join(' · '),
    body: { provider: 'ollama', model: item.name, base_url: listing.base_url, include_source: includeSource },
    current: status?.provider === 'ollama' && status.model === item.name,
  }));
  const claudeReady = settings?.claude?.available !== false && Boolean(settings?.saved?.has_api_key);
  const claude = claudeReady ? (settings.claude.models || []).map(item => ({
    key: `claude:${item.name}`, label: item.label || item.name, detail: 'Anthropic',
    body: { provider: 'anthropic', model: item.name, include_source: includeSource },
    current: status?.provider === 'anthropic' && status.model === item.name,
  })) : [];
  return { ollama, claude, fixed: status?.origin === 'environment' };
}
