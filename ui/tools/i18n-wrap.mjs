// node tools/i18n-wrap.mjs [--write] FILE... (paths under ui/src): wrap the English a user sees in t(), by the parsed JSX.
// Without --write it only reports. See docs/I18N.md. Leave files another session is editing alone.
// JSX text, words in title/aria-label/placeholder/... attributes, string and simple template
// leaves inside {…} children and those attributes. Prints a JSON report.
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
const UI = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(path.join(UI, 'package.json'));
const { parse } = require('@babel/parser');
const traverse = require('@babel/traverse').default;

const write = process.argv.includes('--write');
const files = process.argv.slice(2).filter(a => a !== '--write');
const SRC = path.join(UI, 'src');
const ATTRS = new Set(['title', 'aria-label', 'placeholder', 'alt', 'label', 'tip', 'hint', 'caption', 'description', 'heading', 'subtitle', 'note', 'help', 'message', 'emptyText', 'emptyLabel', 'about', 'ariaLabel', 'confirmLabel', 'cancelLabel', 'okLabel', 'summary', 'legend']);
const SKIP_PARENT_CALLS = new Set(['t', 'tPrefs', 'translate', 'require', 'import', 'querySelector', 'querySelectorAll', 'getElementById', 'addEventListener', 'classList', 'setAttribute', 'getAttribute', 'fetch', 'postJson', 'getJson', 'console']);

// Text a user would read: words, not ids, classes, paths, code.
function isWords(s) {
  if (!/[A-Za-z]{2,}/.test(s)) return false;
  if (/[{}<>`\\]|=>|\b(px|rem|em|var)\b\(|^\s*[.#/]|https?:|\.(mt|jsx?|json|css|svg|png|step)\b|^[a-z0-9_-]+$|^[A-Z0-9_]+$|^[a-z]+[A-Z]\w*$/.test(s)) return false;
  if (/^\s*[a-z][\w-]*(\s+[a-z][\w-]*)*\s*$/.test(s) && /-|_/.test(s)) return false; // class lists
  if (/\S\/\S|\b\w+\.(ps1|py|md|cmd|sh|org|com|io|txt|yaml|yml|toml|exe)\b|\s--\w|;\s*\w+\s--|^[\w.-]+\.\w+$|\(\)|\w\(|::/.test(s)) return false;
  return true;
}
// React's rule for JSX text: lines trimmed inside, blank lines dropped, joined with a space.
function jsxClean(raw) {
  const lines = raw.split(/\r\n|\n|\r/);
  let out = '';
  lines.forEach((line, i) => {
    let s = line;
    if (i !== 0) s = s.replace(/^[ \t]+/, '');
    if (i !== lines.length - 1) s = s.replace(/[ \t]+$/, '');
    if (s) out += (out ? ' ' : '') + s;
  });
  return out;
}
const q = s => "'" + s.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/\r?\n/g, ' ') + "'";
const decode = s => s.replace(/&nbsp;/g, '\u00a0').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&hellip;/g, '…').replace(/&middot;/g, '·').replace(/&times;/g, '×').replace(/&rarr;/g, '→').replace(/&mdash;/g, '—').replace(/&ndash;/g, '–');

function holeName(node, src, used) {
  let base = node.type === 'Identifier' ? node.name : node.type === 'MemberExpression' && !node.computed ? node.property.name : node.type === 'OptionalMemberExpression' && !node.computed ? node.property.name : 'value';
  base = base.replace(/[^\w]/g, '') || 'value';
  let name = base, n = 2;
  while (used.has(name)) name = base + n++;
  used.add(name);
  return name;
}
const simple = n => ['Identifier', 'MemberExpression', 'OptionalMemberExpression', 'NumericLiteral', 'CallExpression', 'OptionalCallExpression'].includes(n.type);

const report = {};
for (const rel of files) {
  const file = path.join(SRC, rel);
  const src = readFileSync(file, 'utf8');
  let ast;
  try { ast = parse(src, { sourceType: 'module', plugins: ['jsx'] }); } catch (e) { report[rel] = { error: e.message.slice(0, 80) }; continue; }
  // A binding named t (other than our import) would shadow it: leave such files alone.
  let clash = false, hasImport = false;
  traverse(ast, {
    ImportDeclaration(p) { if (/i18n\/index\.js$/.test(p.node.source.value) && p.node.specifiers.some(s => s.local.name === 't')) hasImport = true; },
    Scope(p) { const b = p.scope.getOwnBinding('t'); if (b && b.kind !== 'module') clash = true; },
    VariableDeclarator(p) { if (p.node.id.type === 'Identifier' && p.node.id.name === 't' && !p.scope.parent) clash = true; },
  });
  if (clash) { report[rel] = { skipped: 'binds t' }; continue; }
  const edits = []; const keys = [];
  const inT = p => p.findParent(a => a.isCallExpression() && ((a.node.callee.type === 'Identifier' && SKIP_PARENT_CALLS.has(a.node.callee.name)) || (a.node.callee.type === 'MemberExpression' && !a.node.callee.computed && SKIP_PARENT_CALLS.has(a.node.callee.property.name))));
  const addLeaf = (node) => {   // a string or simple template literal in an expression slot
    if (node.type === 'StringLiteral') {
      if (!isWords(node.value) || node.value !== node.value.trim()) return;
      edits.push([node.start, node.end, `t(${q(node.value)})`]); keys.push(node.value);
    } else if (node.type === 'TemplateLiteral') {
      const used = new Set(); let key = ''; const vars = [];
      for (let i = 0; i < node.quasis.length; i++) {
        key += node.quasis[i].value.cooked;
        if (i < node.expressions.length) { const e = node.expressions[i]; if (!simple(e)) return; const h = holeName(e, src, used); key += `{${h}}`; vars.push(`${h}: ${src.slice(e.start, e.end)}`); }
      }
      if (/[{}]/.test(key.replace(/\{\w+\}/g, '')) || !isWords(key.replace(/\{\w+\}/g, 'X')) || key !== key.trim()) return;
      edits.push([node.start, node.end, vars.length ? `t(${q(key)}, { ${vars.join(', ')} })` : `t(${q(key)})`]); keys.push(key);
    } else if (node.type === 'ConditionalExpression') { addLeaf(node.consequent); addLeaf(node.alternate); }
    else if (node.type === 'LogicalExpression' && node.operator !== '??') { addLeaf(node.right); }
    else if (node.type === 'LogicalExpression') { addLeaf(node.right); }
  };
  traverse(ast, {
    JSXElement(p) {
      // A run of text and simple {values} in one element becomes one sentence with holes.
      const kids = p.node.children;
      const hasText = kids.some(k => k.type === 'JSXText' && isWords(jsxClean(decode(k.value))));
      if (!hasText) return;
      const mixable = kids.every(k => k.type === 'JSXText' || (k.type === 'JSXExpressionContainer' && (k.expression.type === 'JSXEmptyExpression' ? false : simple(k.expression) && k.expression.type !== 'CallExpression')));
      const exprCount = kids.filter(k => k.type === 'JSXExpressionContainer').length;
      if (mixable && exprCount > 0 && exprCount <= 4) {
        const used = new Set(); let raw = ''; const vars = [];
        for (const k of kids) {
          if (k.type === 'JSXText') raw += decode(k.value);
          else { const h = holeName(k.expression, src, used); raw += `\u0000${h}\u0001`; vars.push(`${h}: ${src.slice(k.expression.start, k.expression.end)}`); }
        }
        const key = jsxClean(raw).replace(/\u0000(\w+)\u0001/g, '{$1}');
        if (/[{}]/.test(key.replace(/\{\w+\}/g, '')) || !isWords(key.replace(/\{\w+\}/g, 'X'))) return;
        const first = kids[0], last = kids[kids.length - 1];
        // keep the outer whitespace of the run, so the layout of the source stays
        const lead = first.type === 'JSXText' ? (first.value.match(/^\s*/)[0]) : '';
        const trail = last.type === 'JSXText' ? (last.value.match(/\s*$/)[0]) : '';
        const leadKeep = /\n/.test(lead) ? lead : '', trailKeep = /\n/.test(trail) ? trail : '';
        const keyFull = (lead && !leadKeep ? ' ' : '') + key + (trail && !trailKeep ? ' ' : '');
        edits.push([first.start, last.end, `${leadKeep}{t(${q(keyFull.trim())}, { ${vars.join(', ')} })}${trailKeep}`]); keys.push(keyFull.trim());
        p.node.__done = true;
      }
    },
    JSXText(p) {
      if (p.parent.__done) return;
      const raw = decode(p.node.value); const key = jsxClean(raw).trim();
      if (!isWords(key)) return;
      const v = p.node.value;
      const lead = v.match(/^\s*/)[0], trail = v.match(/\s*$/)[0];
      // a space next to a sibling on the same line stays a literal space
      const leadOut = /\n/.test(lead) ? lead : (lead ? ' ' : ''), trailOut = /\n/.test(trail) ? trail : (trail ? ' ' : '');
      edits.push([p.node.start, p.node.end, `${leadOut}{t(${q(key)})}${trailOut}`]); keys.push(key);
    },
    JSXAttribute(p) {
      const name = p.node.name.type === 'JSXIdentifier' ? p.node.name.name : null;
      if (!ATTRS.has(name) || !p.node.value) return;
      const v = p.node.value;
      if (v.type === 'StringLiteral') {
        const text = decode(v.value);
        if (!isWords(text) || text !== text.trim()) return;
        edits.push([v.start, v.end, `{t(${q(text)})}`]); keys.push(text);
      } else if (v.type === 'JSXExpressionContainer' && !inT(p)) addLeaf(v.expression);
    },
    JSXExpressionContainer(p) {
      if (p.parent.type !== 'JSXElement' && p.parent.type !== 'JSXFragment') return;
      if (p.parent.__done) return;
      const e = p.node.expression;
      if (['StringLiteral', 'TemplateLiteral', 'ConditionalExpression', 'LogicalExpression'].includes(e.type)) addLeaf(e);
    },
  });
  // drop edits nested in an earlier (wider) edit
  edits.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  const kept = []; let end = -1;
  for (const e of edits) { if (e[0] >= end) { kept.push(e); end = e[1]; } }
  report[rel] = { edits: kept.length, keys: [...new Set(keys)] };
  if (write && kept.length) {
    let out = src;
    for (const [s, e, r] of kept.slice().reverse()) out = out.slice(0, s) + r + out.slice(e);
    if (!hasImport) {
      const eol = src.includes('\r\n') ? '\r\n' : '\n';
      const relImp = path.relative(path.dirname(file), path.join(SRC, 'i18n/index.js')).replace(/\\/g, '/');
      const imp = `import { t } from '${relImp.startsWith('.') ? relImp : './' + relImp}';`;
      const lastImport = [...ast.program.body].filter(n => n.type === 'ImportDeclaration').pop();
      if (lastImport) {
        // place after the last import, measured in the new text: imports come before every edit
        const at = lastImport.end;
        out = out.slice(0, at) + eol + imp + out.slice(at);
      } else out = imp + eol + out;
    }
    try { parse(out, { sourceType: 'module', plugins: ['jsx'] }); } catch (e) { report[rel] = { error: 'after: ' + e.message.slice(0, 100) }; continue; }
    writeFileSync(file, out);
  }
}
console.log(JSON.stringify(report));
