// Written by `python -m mtstudio.tooling.gen_mt_lexicon` from mtstudio/language/mt_lexicon.py. Do not edit by hand:
// change the Python file and run the tool (tests/test_mt_lexicon.py fails when this file is out of date).
export const LENGTH_UNITS = {"m": 1.0, "mm": 0.001, "cm": 0.01, "in": 0.0254, "ft": 0.3048};
export const ANGLE_UNITS = {"rad": 1.0, "deg": 0.017453292519943295};
export const UNIT_ALIASES = {"meter": "m", "meters": "m", "metre": "m", "metres": "m", "millimeters": "mm", "millimetres": "mm", "centimeters": "cm", "centimetres": "cm", "degrees": "deg", "radians": "rad"};
export const SECTIONS = ["descriptor", "naturalLanguage", "methodSignature", "configuration", "engineering", "algorithm", "contract", "declarations", "constraints", "knowledge", "annotation", "layout", "diagram", "implementation"];
export const NESTED_BLOCKS = ["aliases", "concepts", "arguments", "relations", "constraints", "objectMapping", "diagram"];
export const KEYWORDS = ["MT", "extends", "use", "module", "parameter", "value", "values", "static", "output", "input", "source", "optional", "required", "domain", "default", "cardinality", "let", "check", "for", "each", "in", "append", "to", "if", "then", "else", "not", "and", "or", "map", "operation", "arguments", "version", "usage", "role", "summary", "derived", "expose", "require", "interface", "as", "place", "copy", "chain"];
export const CONSTANTS = ["true", "false", "none"];
export const NAMESPACES = ["inputs", "configuration", "algorithm"];
// every word a number may take as its unit, longest first so a pattern built from it matches `millimetres` before `m`
export const UNIT_WORDS = [...Object.keys(LENGTH_UNITS), ...Object.keys(ANGLE_UNITS), ...Object.keys(UNIT_ALIASES)].sort((a, b) => b.length - a.length);
export const unitOf = word => UNIT_ALIASES[word] || word;
