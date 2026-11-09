const secretKey = /(?:^|_)(?:api[_-]?key|password|secret|token|authorization)$|^native_brep$/i;
const clean = value => value.replace(/\b((?:api[_-]?key|password|secret|token)\s*[:=]\s*)\S+/gi, '$1[redacted]')
  .replace(/\bBearer\s+\S+/gi, 'Bearer [redacted]');

export function boundedEvidence(value, depth = 0) {
  if (typeof value === 'string') return clean(value).slice(0, 2000);
  if (value == null || typeof value !== 'object') return value;
  if (depth >= 7) return '[nested evidence omitted]';
  if (Array.isArray(value)) {
    const items = value.slice(0, 16).map(item => boundedEvidence(item, depth + 1));
    return value.length > 16 ? {items, total_items: value.length, truncated: true} : items;
  }
  return Object.fromEntries(Object.entries(value).slice(0, 48).map(([key, item]) =>
    [key, secretKey.test(key) ? '[omitted]' : boundedEvidence(item, depth + 1)]));
}

export function activityExport(turn) {
  return boundedEvidence({format: 'loom-agent-activity-v1', question: turn.question,
    context: turn.context, agent_activity: turn.agent_activity || null,
    trace: turn.trace || [], observations: turn.observations || [], read_only: turn.read_only});
}

export function savedWorkflowEvent(receipt, applied) {
  const savedAt = Date.parse(receipt?.saved_at);
  if (!receipt || !applied || receipt.source_path !== applied.source_path ||
      !Number.isFinite(savedAt) || !Number.isFinite(applied.requested_at) || savedAt < applied.requested_at) return null;
  return {stage: 'file_saved', status: 'complete', at: receipt.saved_at,
    content_hash: receipt.content_hash, exact_reviewed_draft: receipt.draft_source === applied.source};
}
