"""Declarations and Interfaces: what they name, and the catalogue's check that those names are real.

A Declaration or Interface is never built (mt_descriptor reads its `engineering` block and checks the grammar). Before
2026-11-21 nothing resolved the classes it names, so a misspelt interface passed unnoticed. `declaration_record` reads
what a file names; `declaration_problems` checks a whole catalogue: every module is a class that exists, every port
names a module of the same file and that module is an Interface, and `extends` names an existing class of the same
role, without a loop (docs/proposals/LIBRARY_ROOTS.md section 2, the modularity rule).
"""
from __future__ import annotations

from pathlib import Path
import re

ROLE = re.compile(r'descriptor\s*\{[^}]*\brole\s+(\w+)\s*;')
HEADER = re.compile(r'\bMT\s+[A-Za-z_]\w*(?:\s*<[^>]+>)?(?:\s+extends\s+([A-Za-z_][\w.]*))?\s*\{')
MODULE = re.compile(r'^\s*module\s+([A-Za-z_][\w.]*)\s+(\w+)\s*;', re.M)
PORT = re.compile(r'^\s*(expose|require)\s+interface\s+(\w+)\.(\w+)\s+as\s+(\w+)\s+cardinality\s*\[\s*(\w+)\s*,\s*(\w+)\s*\]\s*;', re.M)
FIELD = re.compile(r'^\s*field\s+([A-Za-z_][\w.]*(?:<[^>]*>)?)\s+(\w+)\b', re.M)
ROLES = {'Declaration', 'Interface'}


def extends_of(source: str) -> str | None:
    """The class a file's header extends (`MT Name extends Package.Base {`), or None."""
    match = HEADER.search(source)
    return match[1] if match else None


def _engineering(source: str) -> str:
    match = re.search(r'(?m)^\s*engineering\s*\{', source)
    if not match:
        return ''
    depth, start = 0, match.end() - 1
    for index in range(start, len(source)):
        depth += (source[index] == '{') - (source[index] == '}')
        if depth == 0:
            return source[start + 1:index]
    return source[start + 1:]


def declaration_record(source: str) -> dict | None:
    """What a Declaration or Interface names, or None for any other class. `source` is comment-free MT text."""
    role = ROLE.search(source)
    if not role or role[1] not in ROLES:
        return None
    block = _engineering(source)
    contract = re.search(r'(?m)^\s*contract\s*\{(.*?)^\s*\}\s*$', source, re.S | re.M)
    fields = [{'type': kind, 'id': name} for kind, name in FIELD.findall(contract[1] if contract else '')]
    return {'role': role[1], 'extends': extends_of(source), 'fields': fields,
            'modules': [{'class': target, 'member': member} for target, member in MODULE.findall(block)],
            'ports': [{'kind': kind, 'member': member, 'contract': contract, 'port': port, 'min': low, 'max': high}
                      for kind, member, contract, port, low, high in PORT.findall(block)]}


def declaration_problems(source_root: Path, templates: list[dict]) -> list[str]:
    """Problems in the Declarations and Interfaces of a whole catalogue, one line each, prefixed by the file."""
    from mtstudio.language.mt_descriptor import qualified_name
    root = Path(source_root)
    classes = {qualified_name(root, root / t['source_path']): t for t in templates}
    problems = []
    for name, template in classes.items():
        record = template.get('declaration')
        base = (record or {}).get('extends') or template.get('extends')
        where = template['source_path']
        if base:
            parent = classes.get(base)
            if parent is None:
                problems.append(f'{where}: extends {base}, which is not a class')
            elif record is None:
                problems.append(f'{where}: extends is for Declarations and Interfaces for now; a class that is built cannot extend {base}')
            elif (parent.get('declaration') or {}).get('role') != record['role']:
                problems.append(f'{where}: a {record["role"]} can only extend a {record["role"]}, and {base} is not one')
            else:
                seen, step = {name}, base
                while step:
                    if step in seen:
                        problems.append(f'{where}: extends {base}, which leads back to {name}')
                        break
                    seen.add(step)
                    step = (classes.get(step, {}).get('declaration') or {}).get('extends')
        if not record:
            continue
        members = {}
        for module in record['modules']:
            if module['class'] not in classes:
                problems.append(f'{where}: uses {module["class"]}, which is not a class')
            if module['member'] in members:
                problems.append(f'{where}: names {module["member"]} twice')
            members[module['member']] = module['class']
        ports = set()
        for port in record['ports']:
            target = members.get(port['member'])
            if target is None:
                problems.append(f'{where}: port {port["port"]} names {port["member"]}, which is not a module of this class')
            elif target in classes and (classes[target].get('declaration') or {}).get('role') != 'Interface':
                problems.append(f'{where}: port {port["port"]} uses {target}, which is not an Interface')
            if port['contract'] != 'contract':
                problems.append(f'{where}: port {port["port"]} must name {port["member"]}.contract')
            if port['min'].isdigit() and port['max'].isdigit() and int(port['min']) > int(port['max']):
                problems.append(f'{where}: port {port["port"]} has cardinality [{port["min"]}, {port["max"]}]')
            if port['port'] in ports:
                problems.append(f'{where}: names port {port["port"]} twice')
            ports.add(port['port'])
    return problems
