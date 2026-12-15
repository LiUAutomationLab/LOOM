"""The words of MT that were renamed on 2026-12-14, in one place.

  was                  now          what it holds
  naturalLanguage      about        what the model is, in words
  methodSignature      outputs      what it gives out (its inputs are its parameters: `values configuration;` is not written any more)
  configuration        parameters   its sizes and choices;  configuration.width -> parameters.width
  algorithm            steps        the steps that build it;  source algorithm.base.solid -> source steps.base.solid

A file may use either word: both are read, and `rename(text)` writes the new ones. Inside the app the parsed records, the symbol paths of the index and
the saved layouts keep the old words as their ids (`configuration` there is the id of a section, not text a person reads), so a saved file, a run or a
rule of before the rename still fits. So: `section_id(word)` for a word read from a file, `word(id)` for one shown or written to a file.
"""
from __future__ import annotations

import re

NEW = {'naturalLanguage': 'about', 'methodSignature': 'outputs', 'configuration': 'parameters', 'algorithm': 'steps'}
OLD = {new: old for old, new in NEW.items()}
# A reference starts with these: `source steps.base.solid`, `default parameters.width / 2`. Patterns for a regex over a file's text.
STEPS = r'(?:steps|algorithm)'
PARAMETERS = r'(?:parameters|configuration)'
ABOUT = r'(?:about|naturalLanguage)'
OUTPUTS = r'(?:outputs|methodSignature)'
PREFIXES = {'steps': 'algorithm', 'parameters': 'configuration'}
VALUES = re.compile(r'\bvalues\s+' + PARAMETERS + r'\s*;')
_NEW_SIGNATURE = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/|\boutputs\s*\{', re.S)
_MADE = re.compile(r'\bmodule\s+[\w.<>, ]+?\s+(steps|parameters)\s*[;({]')

# Two inputs that had two names in the library, renamed on the same day: `reverse` beside `flip`, `color` beside `colour`. A file that still says
# `boss.reverse = true;` is read as `flip` (`input_now`), for these classes only: a class of one's own may have an input called `reverse`.
_FLIP = {'reverse': 'flip'}
_COLOUR = {'color': 'colour'}
INPUTS = {
    **{'Geometry.' + name: _FLIP for name in (
        'Planes.PlaneOnFace', 'Solids.Extrude', 'Solids.ExtrudeClosedProfile', 'Solids.ExtrudeToBody', 'Solids.ExtrudeUpToNext', 'Solids.Torus',
        'Operations.CircularLayout', 'Operations.CircularPattern', 'Operations.CutUpToNext', 'Operations.ExtrudeCut', 'Operations.FeatureExtrude',
        'Operations.LinearFeaturePattern', 'Operations.RectangularPattern', 'Assembly.AssemblyCut', 'Surfaces.ExtrudeSurface',
        'SheetMetal.ContourFlange', 'Joints.GearCoupling', 'Joints.RackPinion', 'Hardware.ThreadOnFace', 'Pipes.PipeInline', 'Pipes.PipeValve')},
    **{'Geometry.' + name: _COLOUR for name in ('Decals.FaceCanvas', 'Decals.SurfaceDecal', 'Cables.CableRun', 'Cables.CableTravel', 'Cables.RibbonCable',
                                                'Cables.SplineCable')},
}
_BARE = {name.rsplit('.', 1)[-1]: renamed for name, renamed in INPUTS.items()}      # after `use Geometry.Solids.*;`


def input_now(class_name: str, port: str) -> str:
    """`reverse` of an Extrude -> `flip`: the name an input has now."""
    renamed = INPUTS.get(class_name) or (_BARE.get(class_name) if '.' not in class_name else None)
    return renamed.get(port, port) if renamed else port


def inputs_now(class_name: str, bindings: dict) -> dict:
    return {input_now(class_name, port): value for port, value in bindings.items()}


def section_id(word: str) -> str:
    """`steps` -> `algorithm`: the id of a section, whichever of its words the file has."""
    return OLD.get(word, word)


def word(identifier: str) -> str:
    """`algorithm` -> `steps`, `algorithm.base.sizeX` -> `steps.base.sizeX`: how an id is written in a file and shown to a person."""
    head, dot, rest = str(identifier).partition('.')
    return NEW.get(head, head) + dot + rest


def path_id(path: str) -> str:
    """`steps.base.sizeX` -> `algorithm.base.sizeX`: a path written with the new words, as the records have it."""
    head, dot, rest = str(path).partition('.')
    return PREFIXES.get(head, head) + dot + rest


def section_pattern(identifier: str) -> str:
    """The word or words a section may have in a file, as a regex."""
    new = NEW.get(section_id(identifier))
    return rf'(?:{new}|{section_id(identifier)})' if new else re.escape(identifier)


def own_names(source: str) -> set[str]:
    """`steps` or `parameters` when a module of the text is called that (a file from before the rename): there the word means the module."""
    return set(_MADE.findall(source)) if 'steps' in source or 'parameters' in source else set()


def every_parameter_is_an_input(source: str) -> bool:
    """A file with an `outputs { }` section takes all its parameters as inputs; one with the older `methodSignature { }` says so with `values configuration;`."""
    return bool(VALUES.search(source)) or any(found[0][0] not in '"/' for found in _NEW_SIGNATURE.finditer(source))


_PREFIX = re.compile(r'(?<![\w.])(algorithm|configuration)(?=\s*\.\s*[A-Za-z_])')
_VALUES_LINE = re.compile(r'(?m)^[ \t]*values\s+configuration\s*;[ \t]*(?://[^\n]*)?\r?\n|[ \t]*\bvalues\s+configuration\s*;')


def rename(source: str) -> str:
    """The text of an MT file with the new words and the new input names. Comments and texts in quotes stay as they are. A file that cannot be read in sections, and one with a
    module called `steps` or `parameters`, comes back unchanged."""
    return _rename_inputs(_rename_sections(source))


def _rename_inputs(source: str) -> str:
    """`boss.reverse = true;` -> `boss.flip = true;` for the modules of the classes in INPUTS. A cable with both `color` and `colour` keeps `colour`."""
    if not any(old in source for renamed in (_FLIP, _COLOUR) for old in renamed):
        return source
    from mtstudio.language.mt_source_document import mask
    try:
        clean = mask(source)
    except ValueError:
        return source
    edits = []
    for found in re.finditer(r'\bmodule\s+([A-Za-z_][\w.]*)\s+([A-Za-z_]\w*)', clean):
        renamed = INPUTS.get(found[1]) or (_BARE.get(found[1]) if '.' not in found[1] else None)
        for old, new in (renamed or {}).items():
            given = re.search(rf'(?<![\w.]){found[2]}\.{new}\s*=', clean)
            for use in re.finditer(rf'(?<![\w.]){found[2]}\.({old})\s*=[^;]*;[ \t]*', clean):
                edits.append((*use.span(), '') if given else (*use.span(1), new))
    for start, end, text in sorted(set(edits), reverse=True):
        source = source[:start] + text + source[end:]
    return source


def _rename_sections(source: str) -> str:
    from mtstudio.language.mt_source_document import closing, mask, sections
    if not any(old in source for old in NEW):
        return source
    try:
        clean = mask(source)
        if re.search(r'\brole\s+Document\s*;', clean):      # a drawing is one too: its sections have longer headers (`view front of part { }`): only these two matter
            rows = [{'word': found[1], 'start': found.start(1), 'open': found.end() - 1, 'end': closing(clean, found.end() - 1) + 1}
                    for found in re.finditer(r'(?m)^\s*(about|naturalLanguage)\s*\{', clean)]
            rows = [{**row, 'body': source[row['open'] + 1:row['end'] - 1]} for row in rows]
        else:
            rows = sections(source)
    except ValueError:
        return source
    if own_names(clean):
        return source
    edits = []
    named = next((row for row in rows if row['word'] == 'about'), None)      # a document and a drawing had `about { object X; }` before: the summary goes into it
    said = next((row for row in rows if row['word'] == 'naturalLanguage'), None) if named else None
    if said:
        begin, finish = source.rfind('\n', 0, said['start']) + 1, source.find('\n', said['end']) + 1
        alone = not source[begin:said['start']].strip() and finish and not source[said['end']:finish].strip()
        edits.append((begin, finish, '') if alone else (said['start'], said['end'], ''))
        edits.append((named['open'] + 1, named['open'] + 1, ' ' + said['body'].strip()))
    rows = [row for row in rows if row['word'] in NEW and row is not said]
    for row in rows:
        edits.append((row['start'], row['start'] + len(row['word']), NEW[row['word']]))
    for found in _PREFIX.finditer(clean):
        edits.append((found.start(1), found.end(1), NEW[found[1]]))
    signature = next((row for row in rows if row['word'] == 'methodSignature'), None)
    if signature:
        edits += [(found.start(), found.end(), '') for found in _VALUES_LINE.finditer(clean, signature['open'], signature['end'])]
    for start, end, text in sorted(edits, reverse=True):
        source = source[:start] + text + source[end:]
    return source
