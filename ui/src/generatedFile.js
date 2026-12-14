// A model file written by a generator script says so in its descriptor: `descriptor { ...; generatedBy "tools/models/gen_bicycle.py"; }`.
// The code view then shows a banner and Save asks first, since the next run of the script writes the file again
// (docs/implementation-notes/APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, gap 9).
export function generatedByOf(text) {
  const descriptor = /\bdescriptor\s*\{([^}]*)\}/.exec(String(text || '').replace(/\/\/[^\n]*/g, ''));
  return descriptor ? (/\bgeneratedBy\s+"([^"]+)"/.exec(descriptor[1])?.[1] || '') : '';
}

export function generatedNotice(script) {
  return `This file is written by ${script}. Saving here works, but the next run of that script writes the file again: change the script to keep a change.`;
}
