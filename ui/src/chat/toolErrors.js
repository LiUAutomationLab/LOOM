// A tool's error, as the person reads it. The server's messages were written for its own checks ("Skill arguments are outside the
// allowed contract"); saved answers keep them, so they are reworded here, with the tool named.
const PLAIN = [
  [/outside the allowed contract/i, 'the model gave it an input it does not take'],
  [/requested an unavailable skill|not offered for this question/i, 'the model asked for a tool it does not have here'],
  [/per-message skill limit/i, 'not run: this answer had already used all its tool calls'],
  [/does not take \w/i, null],   // already plain (chat/skills.py)
];

export function plainToolError(tool, error) {
  const text = String(error || '').trim();
  const name = String(tool || 'A tool');
  for (const [pattern, words] of PLAIN) {
    if (pattern.test(text)) return words ? `${name}: ${words}.` : text;
  }
  return `${name} failed: ${text}`;
}
