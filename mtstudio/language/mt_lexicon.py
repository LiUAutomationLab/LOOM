"""MT's words and units, in one place.

The parser, the evaluators, the name rules and the editor all need to know which words MT uses and which units a number may carry.
They used to keep their own copies (eight unit tables, three keyword lists) and the copies drifted: the editor called `null` a
constant where MT reads `none`, and coloured `3 kg` as valid although a model refuses it. Python reads these tables directly;
the editor reads `ui/src/mtLexicon.js`, which `python -m mtstudio.tooling.gen_mt_lexicon` writes from this file
(tests/test_mt_lexicon.py fails when it is out of date).

The grammar itself is in docs/architecture/MT_GRAMMAR.md.
"""
from __future__ import annotations

import math

from mtstudio.language.mt_words import INPUTS, NEW

# A model's numbers: lengths in metres and angles in radians once read.
LENGTH_UNITS = {'m': 1.0, 'mm': 0.001, 'cm': 0.01, 'in': 0.0254, 'ft': 0.3048}
ANGLE_UNITS = {'rad': 1.0, 'deg': math.pi / 180.0}
UNITS = frozenset(LENGTH_UNITS) | frozenset(ANGLE_UNITS)
# Spelled-out unit words a number may also take. `dimensionless` and `count` mark a plain number.
UNIT_ALIASES = {'meter': 'm', 'meters': 'm', 'metre': 'm', 'metres': 'm', 'millimeters': 'mm', 'millimetres': 'mm',
                'centimeters': 'cm', 'centimetres': 'cm', 'degrees': 'deg', 'radians': 'rad', 'dimensionless': '', 'count': ''}
# Documents and Declarations may use any engineering unit (kg, N, MPa, s, ...): mtstudio.harness.units knows them.

# The top-level sections of a model or class file, in the order they are written. Documents, drawings and sketches add their own
# (mtstudio.documents.parser.SECTIONS, DRAWING_SECTIONS).
SECTIONS = ('descriptor', 'about', 'outputs', 'parameters', 'engineering', 'steps', 'contract',
            'declarations', 'constraints', 'knowledge', 'annotation', 'layout', 'diagram', 'implementation')
# Sections whose text is for people and tools, not read by the model parser itself.
# The words these sections had before 2026-12-14: still read, never written (mt_words).
OLD_SECTIONS = {old: new for old, new in NEW.items()}
# The inputs renamed on the same day, per class: {'Geometry.Solids.Extrude': {'reverse': 'flip'}}. Still read, and told in the Problems list (mtOldWords.js).
OLD_INPUTS = INPUTS
PASSIVE_SECTIONS = frozenset({'about', 'outputs', 'knowledge', 'annotation', 'layout', 'diagram', 'implementation'})
# Blocks that open inside a section (`aliases { ... }` inside about, `arguments { ... }` inside steps, ...).
NESTED_BLOCKS = ('aliases', 'concepts', 'arguments', 'relations', 'constraints', 'objectMapping', 'diagram')

# Words that start or shape a statement. MT has no reserved-word lexer: these mean something by where they stand, which is why a
# library port may still be called `value` or `input`. The words a person may not use as a name are mt_names.RESERVED.
KEYWORDS = ('MT', 'extends', 'use', 'module', 'parameter', 'value', 'values', 'static', 'output', 'input', 'source', 'optional', 'required',
            'domain', 'tolerance', 'default', 'cardinality', 'let', 'check', 'for', 'each', 'in', 'append', 'to', 'if', 'then', 'else', 'not',
            'and', 'or', 'map', 'operation', 'arguments', 'version', 'usage', 'role', 'summary', 'derived', 'expose', 'require',
            'interface', 'as', 'place', 'copy', 'chain')
# A mate written as one line (mt_mate_lines): the words it starts with, and the ones between its faces. They are words of the language only there:
# a module may still be called mate or fix.
MATE_WORDS = ('fix', 'hinge', 'slide', 'mate', 'weld')      # weld: mt_weld_lines
MATE_JOINS = ('on', 'in', 'near', 'turn', 'by', 'from', 'to', 'along', 'flipped', 'as', 'at', 'flush', 'with', 'tangent', 'parallel', 'square', 'size', 'process')
CONSTANTS = ('true', 'false', 'none')
# The prefixes a body reference starts with: `inputs.width`, `parameters.width`, `steps.top.solid`.
NAMESPACES = ('inputs', 'parameters', 'steps')
