# MT grammar

This is the grammar of an MT model or class file, as `mtstudio/language/mt_descriptor.py` reads it. It is the contract:
when the parser and this file disagree, one of them has a bug. Words and units come from
`mtstudio/language/mt_lexicon.py`, which the editor shares (`ui/src/mtLexicon.js` is generated from it). Documents,
drawings and sketches add sections of their own: see [MT_DOCUMENT_GRAMMAR.md](MT_DOCUMENT_GRAMMAR.md) and
[MT_SKETCH_LANGUAGE.md](MT_SKETCH_LANGUAGE.md).

Each statement form, with its meaning and an example the parser reads, is also kept as data in
`mtstudio/language/mt_grammar.py` (the table tools and agents read; page: MT_STATEMENTS.md).

Notation: `'x'` is a literal token, `a b` is a sequence, `a | b` is a choice, `[ a ]` is optional, `{ a }` repeats zero or more times.

## Tokens

```ebnf
name       = letter_or_underscore { letter | digit | '_' } ;
number     = ( digits [ '.' { digit } ] | '.' digits ) [ ( 'e' | 'E' ) [ '+' | '-' ] digits ] ;
string     = '"' { any character but '"' or '\' | '\' any character } '"' ;
unit       = 'm' | 'mm' | 'cm' | 'in' | 'ft' | 'deg' | 'rad'
           | 'meter' | 'meters' | 'metre' | 'metres' | 'millimeters' | 'millimetres'
           | 'centimeters' | 'centimetres' | 'degrees' | 'radians' | 'dimensionless' | 'count' ;
comment    = '//' { any character } end_of_line | '/*' { any character } '*/' ;
```

Space and comments separate tokens and are otherwise ignored. MT has no reserved-word lexer: a keyword means something
by where it stands, so a port may be called `value` or `input`. The names a person may not choose are
`mt_names.RESERVED`. A Declaration's `parameters` may use any engineering unit (`kg`, `N`, `MPa`, ...).

## File

```ebnf
file          = { use } 'MT' name [ '<' type_parameters '>' ] [ 'extends' class ] '{' { section } '}' ;
use           = 'use' qualified [ '.' '*' ] ';' ;
qualified     = name { '.' name } ;
section       = descriptor | about | outputs | parameters | engineering | steps
              | contract | declarations | constraints | knowledge | annotation | layout | diagram | implementation ;
```

`use Geometry.Fasteners.*;` lets a module statement name a Standard Library class by its short name.
`extends` is for Declarations and Interfaces (`MT FlightPerformance extends Simulation.Fluids.FlowAnalysis {`); `mt_declarations` checks it.

## Sections

```ebnf
descriptor       = 'descriptor' '{' { name expression ';' } '}' ;          (* version "1.0"; usage Instance; role Document; *)
about            = 'about' '{' { 'summary' string ';' | name string ';' | name '{' { any statement } '}' } '}' ;

outputs          = 'outputs' '{' { signature_line } '}' ;             (* every parameter is an input of the same name *)
signature_line   = ( 'value' | 'static' ) type name [ 'source' reference ] [ 'optional' ] ';'
                 | 'input' type name 'cardinality' '[' digits ',' ( digits | '*' ) ']' ';'
                 | 'output' type name [ 'source' reference ] ';'
                 | 'expose' type name 'source' 'geometry' '.' qualified ';'
                 | 'objectMapping' '{' { name '=' name { '[' digits ']' } ';' } '}' ;

parameters       = 'parameters' '{' { parameter } '}' ;
parameter        = 'parameter' type name [ 'domain' expression ] ( 'default' expression | 'required' | 'optional' ) ';' ;

steps            = 'steps' '{' ( primitive_body | { statement } ) '}' ;
primitive_body   = 'operation' name ';' [ 'arguments' '{' { name '=' expression ';' } '}' ] ;   (* no arguments: every input by its own name *)
```

The parser also reads these forms. Their words are not yet in `mt_lexicon.py` (which the `ebnf` blocks here are checked
against), so they are written out here instead:

```text
natural_language: 'useWhen' string ';'                     a name string line: useWhen says when to pick this class (the class finder reads it)
parameter:        'required' 'unless' name                 required unless solids: this input or solids must be bound
engineering = 'engineering' '{' { ( 'product' | 'component' | 'function' ) name properties
                                | 'relationship' name name properties } '}' ;      relationship Type name { ... }
properties  = '{' { name expression ';' } '}' ;
contract    = 'contract' '{' { 'interface' name name '{' { field } '}' } '}' ;     interface Type name { ... }
field       = 'field' name name ( 'optional' [ 'placeholder' expression ] | 'placeholder' expression ) ';' ;
```

A required `contract` field needs a `placeholder`. The `engineering` rule above is for ordinary files; a Declaration's or
Interface's `engineering` block is described below.

A Declaration's `parameters` may also hold `derived type name [ 'domain' expression ] ';'`,
`relations { name = expression; }` and `constraints { expression; }`, and its `engineering` block holds
`module qualified name;` and `( expose | require ) interface name.contract as name cardinality [ m, n ];` lines.
Declarations are checked, never built.

### The `role` line

`descriptor { role ...; }` says what kind of file this is. Nothing in the language needs it: a file without one builds as before.

| role | meaning |
| --- | --- |
| `Part` | one model whose bodies come from one history of features; it outputs one solid (or several bodies that are not joined) |
| `Assembly` | parts related to each other: joints, mates, a grounded part or components; it outputs a list of solids |
| `Document` | no geometry: a `document { ... }` block of sections, paragraphs and tables |
| `Declaration`, `Interface` | library class declarations, checked and never built |

LOOM writes `role Part;` or `role Assembly;` when a model is made from those templates, shows the kind in the Browser, and
reads it as the kind when it is there; without one the kind is read from the modules (joints, mates, ground and components make an assembly).
It is a statement of intent, not a rule the build enforces.

## Knowledge section

`knowledge { }` is a passive section: it declares product knowledge about the model (notes, flags, definitions, warnings, ...) and adds no geometry. Its statements are
written in MT_KNOWLEDGE_OBJECTS.md section 4.4 and read by `mtstudio/knowledge_objects/parser.py`, not by this grammar.

## Statements

```ebnf
statement   = module | binding | let | check | for_each | if | append ;
module      = 'module' class name [ '(' [ name ':' expression { ',' name ':' expression } [ ',' ] ] ')' ] ';' ;   (* a(p: v) is a.p = v; *)
binding     = name '.' name '=' expression ';' ;
let         = 'let' type name '=' expression ';' ;
check       = 'check' expression [ ',' string ] ';' ;                        (* the string is what a failed check says *)
for_each    = 'for' 'each' name 'in' expression '{' { statement } '}' [ ';' ] ;
if          = 'if' expression '{' { statement } '}' [ 'else' ( if | '{' { statement } '}' ) ] [ ';' ] ;
append      = 'append' expression 'to' name ';' ;
class       = qualified [ '<' type { ',' type } '>' ] ;
type        = name [ '<' type { ',' type } '>' ] ;                         (* Length, List<Point>, Method<Solid> *)
```

Modules run in the order their values need, not the order they are written: a binding may come before the module it
reads. `let`, `append`, `check`, `for each` and `if` run in the order they are written, so a `let` may read only the `let`s
above it. A module input that is not bound takes the class's default.

A part of an inserted assembly is read by its own output name (`cart.frame`). `cart.parts` is the list of them all in the order they are
declared, so the number of a part in it changes when a part before it is suppressed or deleted: use it for the whole list.

**Place bindings** (audit AS-014, 2026-12-09). Any module whose class has a `Solid` or `List<Solid>` output also takes four
optional bindings that no class declares: `placeDx`, `placeDy`, `placeDz` (Length) and `placeAngle` (Angle). An absent one is
0. After the module runs, each of its Solid and List<Solid> outputs is moved rigidly as `Geometry.Operations.PlaceSolid`
moves a solid: turned by `placeAngle` about the vertical (world Z) axis through the origin, then shifted by
(`placeDx`, `placeDy`, `placeDz`). Every reader of the module (`cup.solid`) sees the moved solid. The Point,
Plane, Line and Port outputs of the same module are turned and moved with its solids (2026-12-13), so a joint on a point the
part gives is on the part where it stands; curves, surfaces, profiles and numbers are not moved. So an inserted part is one statement with its place on it:

```
module Kitchen.Cup cup;
cup.placeDx = 100 mm; cup.placeDy = 0 mm; cup.placeDz = 5 mm; cup.placeAngle = 90 deg;
```

They are refused, with a message that says so, on a module that makes no solid. The older two-module form (a PlaceSolid
reading `cup.solid`) is still valid and is read as the same component node; files are not rewritten. Built in
`mtstudio/language/mt_place.py`; the Rust port (mtstudio-core-rust) does not read them yet.

## Expressions

```ebnf
expression  = disjunction ;
disjunction = conjunction { 'or' conjunction } ;
conjunction = negation { 'and' negation } ;
negation    = 'not' negation | comparison ;                                (* not a == b  is  not (a == b) *)
comparison  = sum { ( '==' | '!=' | '<' | '<=' | '>' | '>=' ) sum } ;
sum         = product { ( '+' | '-' ) product } ;
product     = unary { ( '*' | '/' | '%' ) unary } ;
unary       = ( '+' | '-' ) unary | postfix ;
postfix     = primary { '.' name | '[' expression ']' } ;
primary     = number [ unit ] | string | 'true' | 'false' | 'none'
            | reference [ '(' [ expression { ',' expression } ] ')' ]
            | '[' [ expression ( 'for' name 'in' expression | { ',' expression } ) ] ']' [ unit ]   (* [30, 1, 2] mm *)
            | '{' [ name ':' expression { ',' name ':' expression } ] '}'
            | 'if' expression 'then' expression 'else' expression
            | '(' expression ')' ;
reference   = name { '.' name } ;                                           (* inputs.width, blank.solid, midX *)
```

## Units and types

A number with a length unit is a `Length` (stored in metres), with an angle unit an `Angle` (radians); a bare number is
`Integer` or `Real`. `+`, `-` and comparisons need the same dimension on both sides (`w + 5` is refused, `w + 5 mm` is
not). `*` and `/` by a plain number keep the dimension; lengths multiply into an `Area` and a `Volume` and divide back
(`span * chord` is an Area, `sqrt(area)` a Length, a Volume over an Area a Length); `/` of like dimensions is a plain number. A value bound to an input must have
the input's type: a `Real` does not become a `Length`. A `List<Length>` of three values binds to a `Point` input (`corner: [0, 0, 0] mm`). The functions are listed in `mtstudio/language/mt_math.py`.
Two numbers that agree to one part in 1e9 are equal for `==`, `!=`, `<`, `<=`, `>`, `>=` and for a domain's limits (`300 mm == 100 mm + 200 mm`).
The two limits of a domain may be in different units of one kind: `domain [1 mm, 1 m]`.
`floor`, `ceil`, `round` and `trunc` take a plain number and give an `Integer` (`range(floor(inputs.w / (20 mm)))`); a length is
rounded to a step you say: `ceil(x / 1 mm) * 1 mm`. A parameter's default may be an expression of numbers and the parameters above it
(`default parameters.w / 2`). The
cases both the server and the editor are checked against are in `tests/fixtures/mt_arithmetic_cases.json`.

## Compatibility forms

Four sections were renamed on 2026-12-14. Both words are read; LOOM writes the new one (`mtstudio/language/mt_words.py` holds the table, and
`python tools/rename_mt_words.py <files>` rewrites files).

| Before | Now |
| --- | --- |
| `naturalLanguage { summary "..."; }` | `about { summary "..."; }` (a document's summary and object stand in the one `about`) |
| `methodSignature { values configuration; output Solid solid source algorithm.base.solid; }` | `outputs { output Solid solid source steps.base.solid; }` |
| `configuration { parameter Length width default 60 mm; }`, `configuration.width` | `parameters { parameter Length width default 60 mm; }`, `parameters.width` |
| `algorithm { ... }`, `algorithm.base.solid` | `steps { ... }`, `steps.base.solid` |
| `boss.reverse = true;` (the 21 classes whose input turns a feature the other way, such as Extrude and the patterns) | `boss.flip = true;` |
| `run.color = "blue";` (cables and decals) | `run.colour = "blue";` |

Inside the app the older words remain the ids of these sections (symbol paths such as `algorithm.base`, keys such as `body:algorithm.base`).

A file with the older words opens and builds as it is; `python tools/rename_mt_words.py <files or folders>` rewrites it.

No library file uses the older forms, and new files must not. When a file in one of them is read, `mtstudio/language/mt_upgrade.py`
rewrites it into the current form, so it opens and saving it writes the current form: `collections`, `primitive`, and
`components` with `expressions` become `steps`; `compute` and local `components`/`expressions` groups are unwrapped;
`module Class name { port = value; };` becomes `module Class name; name.port = value;`; split `geometryObjects`/`geometryMethods`
blocks become one `geometry` block. The parser itself reads only the sections above, plus the older object-form `geometry` block,
which the recipe rewrite of older models still writes. Inside that `geometry` block `map Class name over list as item { ... };`
is still read; in `steps` it is refused ("Use a declared MT module or an explicit for each loop"). In `steps` the parser
refuses `module Class name { port = value; };` too: it opens only because `mt_upgrade.py` rewrites it first.
