import assert from 'node:assert/strict';
import fs from 'node:fs';
import { shortText, skillIcon } from './src/agentic/skillCards.js';
const other = skillIcon({ name: 'our-own' });
assert.ok(other);
const skills = new URL('../skills/', import.meta.url);
for (const name of fs.readdirSync(skills, { withFileTypes: true }).filter(row => row.isDirectory()).map(row => row.name)) {   // every standard skill has its icon and a text that fits two lines
  assert.notEqual(skillIcon({ name }), other, name);
  const short = shortText(/^description: (.*)$/m.exec(fs.readFileSync(new URL(`${name}/SKILL.md`, skills), 'utf8'))[1]);
  assert.ok(short.length >= 20 && short.length <= 77, `${name}: ${short}`);
}
assert.equal(shortText('Check an assembly the way an engineer does: how it is held, overlapping parts and clearances. Use when ...'), 'Check an assembly the way an engineer does');
assert.equal(shortText('Read a part from an engineering drawing (views, third-angle, axes, hidden lines) and build it. Use'), 'Read a part from an engineering drawing');
assert.equal(shortText('Short one. More'), 'Short one');
console.log('skill cards ok');
