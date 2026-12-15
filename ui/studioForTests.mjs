// The Studio a browser test works in. Without one named the test is skipped: 15 files fell back to the person's own Studio on 3031, so a plain
// `node --test` opened it, and the helper's log there filled with the tests' questions (2026-12-14).
export function studioForTests() {
  const url = process.env.STUDIO_URL;
  if (url) return url;
  console.log('skipped: say which Studio (node run-tests.mjs --browser http://127.0.0.1:PORT/)');
  process.exit(0);
}
