"""Adds the real MT code of each showcase step to ui/public/showcase/index.json, for the hero to type out.

For every frame (a History step, named by its output) this picks a few lines from the model's own .mt source:
the module that builds it, its first bindings, or the list it is gathered into. Run it after bakeShowcase.js:

    python ui/tools/showcase_code.py [--library path/to/model_library ...]
"""
import argparse
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, '..', 'public', 'showcase', 'index.json')
MAX_LINE = 62

# Steps whose code is one or two named instances rather than a list of appended solids.
INSTANCES = {
    'frame': ['frame'], 'cockpit': ['cockpit'], 'saddle': ['saddle'], 'brakes': ['brakeFront', 'brakeRear'],
    'accessories': ['accFrame'], 'frontWheel': ['frontWheel'], 'chain': ['chainPath', 'chain0'],
}


def statements(source):
    for line in source.splitlines():
        for part in line.split(';'):
            part = part.strip()
            if part and not part.startswith('//'):
                yield part + ';'


def instance_lines(source, name, bindings=2):
    found = {'decl': None, 'binds': []}
    for statement in statements(source):
        if found['decl'] is None and re.fullmatch(rf'module\s+\S+\s+{re.escape(name)};', statement):
            found['decl'] = statement
        elif statement.startswith(name + '.') and len(statement) <= MAX_LINE and len(found['binds']) < bindings:
            found['binds'].append(statement)
    return ([found['decl']] if found['decl'] else []) + found['binds']


def list_lines(source, label):
    head = re.search(rf'let List<Solid> {re.escape(label)} = \[\];', source)
    appended = re.findall(rf'append (\w+)\.solid to {re.escape(label)};', source)
    if not head or not appended:
        return None
    lines = instance_lines(source, appended[0], 2)
    lines.append(head.group(0))
    lines += [f'append {name}.solid to {label};' for name in appended[:2]]
    return lines


def code_for(source, label):
    if label in INSTANCES:
        lines = [line for name in INSTANCES[label] for line in instance_lines(source, name, 2 if len(INSTANCES[label]) == 1 else 1)]
        if lines:
            return lines
    return list_lines(source, label) or [f'// {label}']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--library', action='append', default=[])
    roots = parser.parse_args().library or [os.path.join(HERE, '..', '..', 'model_library'), os.path.join(HERE, '..', '..', '..', 'cadagent', 'model_library')]
    data = json.load(open(INDEX, encoding='utf-8'))
    for model in data['models']:
        path = next((os.path.join(root, model['path']) for root in roots if os.path.exists(os.path.join(root, model['path']))), None)
        if not path:
            print('source not found for', model['path'])
            continue
        source = open(path, encoding='utf-8').read()
        for frame in model['frames']:
            frame['code'] = code_for(source, frame['label'])
        if model.get('film'):   # the film opens with the model's outputs, typed while the pieces drift apart
            outputs = [text for text in (line.strip() for line in source.splitlines()) if text.startswith('output ') and len(text) <= MAX_LINE]
            model['header'] = [f"// {model['title']}"] + outputs[:9]
        print(model['id'], [len(frame['code']) for frame in model['frames']])
    json.dump(data, open(INDEX, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
