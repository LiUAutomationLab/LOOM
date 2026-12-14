// The open model's MT text, for a bug report that asks to attach it. The active model tab registers itself here.
let provider = () => '';
export const setSourceProvider = next => { provider = typeof next === 'function' ? next : () => ''; };
export const currentSource = () => { try { return String(provider() || ''); } catch { return ''; } };
