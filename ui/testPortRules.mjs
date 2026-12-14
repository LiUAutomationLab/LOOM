// Tests load the real type rules from the Python side, so the browser and the server are checked against one copy.
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { setPortRules } from './src/portRules.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const python = process.env.PYTHON || 'python';
export const PORT_RULES = JSON.parse(execFileSync(python, ['-c', 'import json; from mtstudio.language.mt_graph_connect import port_rules; print(json.dumps(port_rules()))'], { cwd: root, encoding: 'utf8' }));
setPortRules(PORT_RULES);
