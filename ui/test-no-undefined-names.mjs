// Every name a source file uses is defined in it, imported, or a browser/JS global. A name left behind by an edit
// ("listed is not defined", "tags is not defined") passes the build and breaks the page only when that code runs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { parse } = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const globals = new Set([
  ...Object.keys(require('@babel/helper-globals/data/builtin-lower.json')), ...Object.keys(require('@babel/helper-globals/data/builtin-upper.json')),
  ...Object.getOwnPropertyNames(globalThis),
  'window', 'document', 'navigator', 'location', 'localStorage', 'sessionStorage', 'fetch', 'console', 'setTimeout', 'clearTimeout', 'setInterval',
  'clearInterval', 'requestAnimationFrame', 'cancelAnimationFrame', 'requestIdleCallback', 'cancelIdleCallback', 'performance', 'getComputedStyle',
  'matchMedia', 'alert', 'confirm', 'prompt', 'open', 'history', 'screen', 'devicePixelRatio', 'innerWidth', 'innerHeight', 'self', 'globalThis',
  'process', 'import', 'undefined', 'arguments', 'React', 'createImageBitmap',
  ...Object.keys(require('@babel/helper-globals/data/browser-upper.json')),
]);
const browserTypes = /^(HTML|SVG|DOM|CSS|Web|Mouse|Keyboard|Pointer|Touch|Wheel|Drag|Focus|Input|Clipboard|Custom|Message|Error|Event|Resize|Intersection|Mutation|Performance|Animation|Image|Audio|Video|Media|File|Blob|Form|Text|Range|Selection|Node|Element|Document|Window|Shadow|Abort|Readable|Writable|Transform|Offscreen|Path2D|ImageData|ImageBitmap|XMLHttp|XMLSerializer|URL|Headers|Request|Response|Worker|Broadcast|Storage|Speech|Notification|Screen|Visual|Resize|Gamepad|Canvas|WebGL|GPU|OffscreenCanvas|Font|IDB|Crypto|SubtleCrypto|TextEncoder|TextDecoder|Intl|DataTransfer|ClipboardItem|ResizeObserver|IntersectionObserver|MutationObserver|structuredClone|queueMicrotask|atob|btoa|caches|indexedDB|crypto|speechSynthesis|SpeechSynthesis|AudioContext|MediaRecorder|MediaStream|DOMParser|NodeFilter|getSelection|scrollTo|scrollBy|postMessage|addEventListener|removeEventListener|dispatchEvent|frames|parent|top|opener|origin|name|status|focus|blur|print|close|stop|find|length)/;

function files(dir) {
  return readdirSync(dir).flatMap(name => { const path = join(dir, name); return statSync(path).isDirectory() ? files(path) : /\.(jsx?|mjs)$/.test(name) ? [path] : []; });
}

test('every name a source file uses is defined, imported or a global', () => {
  const missing = [];
  for (const path of files('src')) {
    let ast;
    try { ast = parse(readFileSync(path, 'utf8'), { sourceType: 'module', plugins: ['jsx'] }); } catch (error) { missing.push(`${path}: does not parse: ${error.message}`); continue; }
    const seen = new Set();
    traverse(ast, {
      ReferencedIdentifier(at) {
        const name = at.node.name;
        if (at.scope.hasBinding(name, true) || globals.has(name) || browserTypes.test(name) || seen.has(name)) return;
        if (at.parentPath.isJSXMemberExpression() || (at.isJSXIdentifier() && /^[a-z]/.test(name))) return;   // <div>, <motion.div>
        seen.add(name);
        missing.push(`${path}:${at.node.loc.start.line} ${name}`);
      },
    });
  }
  assert.deepEqual(missing, []);
});
