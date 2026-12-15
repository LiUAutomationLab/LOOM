"""Write ui/src/mtLexicon.js from mtstudio/language/mt_lexicon.py, so the editor and the parser share MT's words and units.

    python -m mtstudio.tooling.gen_mt_lexicon          write the file
    python -m mtstudio.tooling.gen_mt_lexicon --check  exit 1 when the file is out of date
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from mtstudio.language import mt_lexicon as lexicon

TARGET = Path(__file__).resolve().parents[2] / 'ui' / 'src' / 'mtLexicon.js'


def render() -> str:
    def js(value):
        return json.dumps(value, ensure_ascii=True)
    aliases = {word: unit for word, unit in lexicon.UNIT_ALIASES.items() if unit}
    lines = [
        '// Written by `python -m mtstudio.tooling.gen_mt_lexicon` from mtstudio/language/mt_lexicon.py. Do not edit by hand:',
        '// change the Python file and run the tool (tests/test_mt_lexicon.py fails when this file is out of date).',
        f'export const LENGTH_UNITS = {js(lexicon.LENGTH_UNITS)};',
        f'export const ANGLE_UNITS = {js(lexicon.ANGLE_UNITS)};',
        f'export const UNIT_ALIASES = {js(aliases)};',
        f'export const SECTIONS = {js(list(lexicon.SECTIONS))};',
        f'export const OLD_SECTIONS = {js(lexicon.OLD_SECTIONS)};      // the words before 2026-12-14: still read (mtWords.js)',
        f'export const OLD_INPUTS = {js(lexicon.OLD_INPUTS)};      // inputs renamed then, per class (mtOldWords.js)',
        f'export const NESTED_BLOCKS = {js(list(lexicon.NESTED_BLOCKS))};',
        f'export const KEYWORDS = {js(list(lexicon.KEYWORDS))};',
        f'export const MATE_WORDS = {js(list(lexicon.MATE_WORDS))};      // a mate as one line: the words it starts with',
        f'export const MATE_JOINS = {js(list(lexicon.MATE_JOINS))};',
        f'export const CONSTANTS = {js(list(lexicon.CONSTANTS))};',
        f'export const NAMESPACES = {js(list(lexicon.NAMESPACES))};',
        '// every word a number may take as its unit, longest first so a pattern built from it matches `millimetres` before `m`',
        'export const UNIT_WORDS = [...Object.keys(LENGTH_UNITS), ...Object.keys(ANGLE_UNITS), ...Object.keys(UNIT_ALIASES)].sort((a, b) => b.length - a.length);',
        'export const unitOf = word => UNIT_ALIASES[word] || word;',
        '',
    ]
    return '\n'.join(lines)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = render()
    if '--check' in argv:
        current = TARGET.read_text(encoding='utf-8') if TARGET.exists() else ''
        if current.replace('\r\n', '\n') != text:   # a checkout may turn the file's line ends into CRLF
            print(f'{TARGET} is out of date: run python -m mtstudio.tooling.gen_mt_lexicon')
            return 1
        return 0
    TARGET.write_text(text, encoding='utf-8', newline='\n')
    print('wrote', TARGET)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
