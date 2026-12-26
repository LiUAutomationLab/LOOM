# MT documents: the grammar

A document is an `.mt` file whose descriptor says `role Document`. It is not a model: it has no steps and no geometry, and everything taken from outside sits
inside strings. This page is the syntax. The design (why, the workspace, the tools) is in MT_DOCUMENTS.md.
Every form in one table, each with an example the parser reads: MT_DOCUMENT_STATEMENTS.md (generated from mtstudio/language/document_grammar.py).

## The file

```
MT PaperPlaneSpec {
  descriptor { role Document; id "PP-SPEC-001"; title "Paper plane specification"; revision A; status draft; profile norm; genre specification; origin internal; }
  about { object PaperPlane; level type; summary "What the dart must achieve."; }
  source { native "file.md"; sha256 "..."; mode archive; system "file"; extraction { pipeline "markdown"; version "1"; date "2026-11-13"; review extracted; } }
  languages { written en; show sv; sv { "Paper plane specification" = "Pappersflygplan, specifikation"; } }
  document { ... blocks ... }
}
```

- `descriptor` holds `role Document`, `id`, `title`, `revision`, `status` (draft, in-review, released, superseded, withdrawn, as-received, archived, live), `profile` (norm, proc, narr, form, conv, list, worksheet, calc, draw, model, bundle), `genre`, `origin` (internal, supplier, customer, external), `date`, `supersedes "ID@REV"`. Required: `id`, `title`, `profile`, `status`. `documentType "Documents.Types.<...>"` makes the document an instance of a document class in Standard Library/Documents, whose rules are then checked. Also read: `phase` and `issuer` (shown on the card), and `contentAuthority native` (the text is the stored file's: values in it are never worked out, and agents do not edit it).
- `about` names the object the document is about and its level: `type` (a design) or `individual` (one built unit, with `instanceOf`).
- `requires { "ISO 273"; "ISO 4762@B"; }` lists the documents this one cannot be applied without (its normative references). Standards written under a section titled "Normative references" count too. `doc.closure` shows which are held, missing or in another revision.
- `languages { written en; show sv; sv { "Label" = "Etikett"; } }`: translations of labels. A code with a region is quoted: `written "en-GB";`, `"sv-SE" { ... }`. The sections may come in any order and each once; the order above is the usual one (MT_DOCUMENT_LANGUAGES.md). A document without it is in one language.
- `revisions { A "2026-11-12" "First issue" by "Ann Berg"; B "2026-12-01" "New limits"; }`: the revision history, oldest first. Its last row should be the revision the descriptor says; Publish revision adds a row. `approvals { prepared "Ann Berg" "2026-11-12"; checked "Bo Ek"; approved "Cia Lund" "2026-11-20"; }`: who signed for what (prepared, reviewed, checked, approved), the date optional. Both print at the end of the page and in exports; a released document whose approvals name no approver is warned about.
- `source` is only for documents translated from a raw file: the file, its hash, the mode (`archive` or `link`), the system and address it came from, and how it was extracted.
- Strings are in double quotes. Numbers may carry a unit: `0.3 m`, `6 g`, `5.5 mm`, `3.2 um`, `10 MPa`.

## Blocks

| Block | Written as |
|---|---|
| section, clause, procedure | `section "1 Scope" { ...blocks... }`  (a clause or procedure may have an anchor first: `clause 4.1 "Mass" { }`) |
| paragraph, note, caution, warning | `paragraph "Text.";` |
| list | `list { item "One."; item "Two."; }` |
| step | `step 2 "Fold the nose." controls PaperPlane.noseFold;` |
| requirement, short | `requirement R-2.1 shall "Span limit" : PaperPlane.span <= 0.3 m;` |
| requirement, long | `requirement R-3.1 shall "Light" { check mass <= 6 g by geometry.mass; rationale "..."; verify analysis; derivedFrom "STD-1#4.1"; }` |
| assumption | `assumption A-1 "Paper of 80 g/m2.";` |
| value | `value V-1 cited "Clearance M5" 5.5 mm from "ISO-273#T-1[M5, medium]" binds PaperPlane.holeD;`  (computed, nominal, cited, measured or asserted) |
| table | `table T-1 "Sizes" { columns "Size", "Clearance [mm]"; row "M5", 5.5; }` |
| figure | `figure F-1 "Three view" from drawing(PaperPlane);` or a file beside the document: a picture, or a sketch in MT whose named sizes are the letters of a table (`from "Figures/Screw.mt"`, `mtstudio/documents/figures.py`) |
| message | `message M-1 from "a@x.com" to "b@x.com" date "2026-11-04T10:00:00+01:00" messageId "<1@x>" subject "..." { ...blocks... }` |
| decision | `decision D-1 proposed "We accept up to 32 kg." quotes M-1 limit <= 32 kg;`  (proposed, accepted or rejected; an act may say who and when: `decision D-2 accepted "..." applies when "serial 0400 and later" authority "Change board" signed "2026-10-10" effective "2026-10-15" recorded "2026-10-11";`) |
| identity | `identity I-1 resolved "CL-4 plate" same "CL4-P02" basis "same drawing number" authority "Change board";`  (candidate, resolved or rejected; resolved and rejected say their `basis`: the identity class checks it, an error on read and on save) |
| attachment | `attachment A-1 "drawing.pdf" file "attachments/drawing.pdf" type "application/pdf" bytes 120344 sha256 "...";` |
| equation | `equation E-1 "F = m * a";`  (the id is optional; with one it is numbered on the page and can be cited) |
| quote | `quote "Bolts shall be tightened dry." source "ISO 898-1, 9.2";` |
| footnote | `footnote N-1 "Measured at 20 °C.";`  (printed at the foot of the page; the text cites it as `{#N-1}`) |
| contents | `contents;`  (the table of contents: sections two levels down, then the tables and figures) |
| pagebreak | `pagebreak;`  (on paper, what follows starts on a new page) |
| titlepage | `titlepage "For the review board";`  (a cover page from the descriptor: title, the line given, id, revision, status, date, owner; then a new page) |
| code | `code "python run.py --load 500" language "shell";`  (shown as written in a fixed-width font; the quotes may hold several lines, as in no other string) |

`shall` (or `must`), `should` and `may` (or `can`) are the modalities. A requirement with a `check` is measured by an evaluator; one without is never reported as passed.

## Words after a block

These may follow a block, in any order, before the semicolon. Each block takes only some of them: the table "Words after each block" in MT_DOCUMENT_STATEMENTS.md, printed from the parser's own list, says which.

- `at page 2 line 14` (also `bbox`, `sheet`, `cell`, `message`, `paragraph`): where it came from in the raw file.
- `confidence 0.5`, and `review extracted | reviewed | trusted | rejected`: how sure the extraction is, and whether a person has checked it.
- `by geometry.mass`: the evaluator that measures a check.  `when A-1`: an assumption it holds under.  `verify analysis | test | inspection | review | demonstration`.
- `quotes M-1`: the message a proposal quotes.  `limit <= 7 g`: what a sentence bounds, without saying which model quantity it is.
- `about "P-118"` or `about "P-118", "P-101-2"`: the thing this one statement, table or figure is about, when the sentence says only "the cover screws" or the document is about more than one thing. The name is a part number of a parts list in the project, a document or a place in one, or a model or its parameter. It is a link (`ABOUT`); a name nothing in the project has is reported and does not stop a save. It is not printed on the page, because the document does not say it.
- `derivedFrom "ID#anchor"`, `verifies "ID#anchor"`, `from "ID#anchor"`: references to other documents.
- `binds PaperPlane.span`, `controls PaperPlane.noseFold`: the model parameter a value is for, or a step controls.
- `applies when Plate.span > 0.2 m`: the unit holds only then (also on a section, a table, or one table row). A comparison is judged by the harness against the subject model: `by geometry.mass` measures it; `applies when Plate.material == "steel"` compares a text parameter; `applies when "the joint is wet"` is a sentence a person answers yes or no. A section's conditions govern what is inside it. `doc.applicable` says true, false, or null with what is needed.
- `default` (on a requirement or value): it holds only where nothing more specific is stated. A default never conflicts with an explicit statement; `doc.effective` says which holds: an explicit value follows precedence (agreed Brief requirement, specification, standard, report, mail), bounds combine.

## Tables

`columns` names the columns; a unit in square brackets or parentheses at the end of a heading, `"Torque [Nm]"`, gives the column its unit. A cell that is a bare number takes that
unit, a cell with its own unit keeps it, a cell such as `"3.4 - 4.8"` or `"3,4 to 4,8"` is a range, `"12 ± 0.1"`, `"12 +/- 0.1"` and `"12 +0.4 -0.2"` are a range around a nominal, and `"<= 25 mm"`, `"≤ 25"`, `"max 25"` and `"min. 3"` are bounds. These are written in quotes (DOC-024): only a plain number (`5`, `2.5`) may stand unquoted. A decimal comma is read (`2,5`), but `1,000` could be a thousand or one and stays text, with a warning. Anything else (`M5`, `steel`) is text and acts as a key; a quoted cell is always text, never a member or a variable of a formula.
Each `row` may carry `at`, `confidence` and `review`. Read warns, without stopping a save, when two columns have one name, a value's unit is of another kind than its column's (`2 kg` under `[mm]`), a grid leaves out a member of its first axis, or a footnote mark has no text; a mark given two different texts is an error. A value is looked up by naming the table, the conditions (column headings and values) and the column wanted;
a receipt for it is `ID#T-1[M5, steel, Torque]`: the leading key cells of the row, then the column. Rows that share a key (they differ by an `applies when`) are named by their line: `ID#T-1[line 17, Seal]`.
**The signature.** A table is a function, and says so once, after its title, the way a method states its inputs and outputs: `table T-1 "Torque" (Material = Steel, Aluminium; Size = M5, M6) -> "Torque [Nm]" { ... }`. Each input is an axis with its members, separated by `;`; the output is what a cell holds (several are separated by commas, a unit may end a name). With a signature the body holds only cells, a `view`, and a `read` block when something is not the default; `axis`, `values` and `columns` lines are refused because the signature already declares them. A signature without members, `(Size, Fit) -> "Torque [Nm]"`, is a table of rows whose first columns are the inputs: a question must name them, which is the reading of a table of rows. The card (`doc.table_card`), the lookup, the guide and `doc.table_compact_apply` all read the same declaration, and the compact proposal leads with it.

**Variables and formulas.** An input with no members, next to inputs that have them, is a *variable*: a measurement the value depends on, with a unit written in its name. `table T "Tolerance" (Measure = Tol1, Tol2, Tol3; "Load [%]"; "dT [K]") -> "Tol [mm]" { Tol1 = 0.105 - 0.07 * Load; Tol2 = 0.065 + 0.194 / dT; Tol3 = 0.5 * Tol2; }`. A cell may then be an MT expression: + - * / and parentheses, unary minus, the functions min, max, abs and sqrt, over the variables and over members of the table (a member's name is that member's cell for the same position; write `Axis.Member` when the name belongs to two axes). A number in a formula is in the unit of its column. There is no dimensional analysis, and a number written with another unit (`2 mm`) is converted to the column's. `doc.lookup` takes the variables in `where` (`Load: "50 %"`, converted to the declared unit) and returns the number with a `derivation` (the expression, the inputs, the cells it was computed from); a variable that is missing gives `needs_input` and its name, through every cell the formula depends on. A formula that depends on itself, however far round, is refused when the document is read. This covers an indexed family such as Tol1, Tol2 and Tol3: each member is a cell of its own, and a cell that mentions another is an explicit dependency, not a name found in text. The graph has Formula nodes with USES_VARIABLE and COMPUTED_FROM edges, and the card has `variables` and `formulas` lines.

**Golden lookups.** A table carries a few lookups it must keep answering: `check Steel.M5 expect 3.4;`, or `check Tol2 in "Tol" where dT = 10 expect 0.0844;` (a column other than the first output, and the variables a formula needs). A check names one cell, with no `*`, and a member, column or variable the table does not have is an error when the document is read. `doc.table_check` runs them through the same lookup an agent would use, formulas included; a number is matched to the decimals it is written with, and a range, a bound or a word as printed. Given `against`, it runs the checks written in one revision on another, which is a regression test for a revision of a standard. `doc.table_compact_apply` keeps the checks when it rewrites a table.

**Tables on the knowledge map.** At table level a table is one node of the library map (kind Table, group `Standard Library/Tables` or the project's), labelled with its signature and linked to the models that use it: those that cite one of its cells (`value ... from "ID#T-1[...]" binds Model.parameter`) and the model its document is about. Its cells are not nodes: choosing a table on the map shows its card, and the table itself is read in Documents (`/api/knowledge/tables`, `doc.tables`).

**Importing a table.** `doc.table_import` reads one table from HTML, markdown or CSV into the short form, and is the inverse of the drawing: merged headings (`colspan`, `rowspan`) are read back into axes, a blank label under a label is carried down, a heading over several columns whose lower labels repeat is an output over an axis (its name is not printed, so it is returned as a fact to name), headings that do not repeat keep their whole path as the column name, `(Nm)` becomes `[Nm]`, a superscript, a symbol or a letter the table defines under it becomes `mark` with the text from the table's footnotes, and a dash or a word that means no value becomes an `absent` meaning. The table is unpivoted and `compact.propose` finds the `*` lines, the grid and `rest`. Nothing is believed: what the grid does not say (an axis name, a symbol's meaning, an undefined marker) is a *fact* with source `importer` and status `proposed` or `open`, the table says `review extracted`, and the result is checked: the proposal, parsed and expanded, must equal the grid cell by cell or it comes back unverified with the first difference and is not written. `doc.table_import_apply` writes a verified one as a new draft document (never over an existing file). PDF tables go through a converter to HTML first.

**What changed between revisions.** `doc.table_diff` compares a table with the same table in the newest revision (or one you name) cell by cell, by the members each cell sits at: changed cells, new and removed members, rows and columns, changed footnotes and symbol meanings, with numbers compared as numbers with units. It also lists every value a model cites from the older table (`value ... from "ID@A#T-1[...]"`) that sits on a changed or removed cell, with the parameter it feeds.

**Axes (the short form).** A table that repeats a label, a value or a dash is written as dimensions and values, and expands to the same flat rows every reader uses. A word is bare when it is one plain word (Steel, M5, 12) and quoted otherwise ("Single fault", "Non-isolated"). The short form is about two thirds of the text of the long one, which matters when an agent holds the table in its context.

```
axis Material Steel, Aluminium;     a dimension and its members, in printed order (the name may end in a unit: "Thickness [mm]")
axis Size M5, M6;
values "Torque [Nm]";               what a cell holds (several: values "Min [Nm]", "Max [Nm]")
Steel.* = "3.4 - 4.8";              a cell: one member for each axis in axis order joined by dots; * = every member of that axis (a header over several columns, a value spanning two)
Steel.M5 = 3.4 mark a "Tested cold";  mark = a footnote marker, with its text where it is first used; applies when "<sentence>" and review work as on a row
rest = "-" means none;               every combination no line states, and what the symbol means (none, forbidden, discouraged)
grid { Steel: 3.4, 5.9; Aluminium: 2.0, 3.5; }    two axes, every cell stated: a line for each member of the first axis, a value for each member of the second
```

**How it is drawn.** The table carries its arrangement: `view across Condition, Type down "Body contact";`. The axes `across` become column headings (the first outermost, merged over the ones inside it), the axes `down` become row labels (a label spans the rows of its block), and a value printed once for several columns is one spanning cell. One clause is enough: an axis left out goes to the other side. Without a line the last axis runs across. The cells do not change with the view, so swapping or rearranging never loses anything, and a lookup answers the same. `doc.table_arrange` writes the line (a run allowed to act); a reader can also swap rows and columns for a moment in the Documents workspace without editing the file.
`look grid; look line groups heavy; look shade groups alternate soft; look text heading caps;`: how the lines, shading and text of the table are drawn (MT_TABLE_LOOKS.md; `doc.table_look`, `doc.table_look_apply`). Without a `look` the table is drawn as `grid`.

**The card (what an agent reads).** A table written with axes is already its own smallest knowledge graph: the axes are the headers, a cell path names the members a cell sits at, a `*` line is a group, `mark` a footnote, `means` a legend, `view` a rendering hint, `read` the rules. Expanded as nodes and edges the same table is about twenty times the text, which is the wrong thing to give a small model. `doc.table_card` gives the table back as a few lines of MT: its signature as a function, `T-1 "Touch" (Body contact, Type) -> Max [mA]`; the members of each axis; the view; only what differs from the default reading (`absent`, a key that is not every input, `between interpolate`); each footnote with the cells that carry it; each condition with the cells it holds for; and which source line states which cells (a `*` marks a spread). With `where` and `column` it is the card of one cell: its value, its source line, what governs it. The document shows the table itself, drawn from the source; the graph below is derived on demand for relation queries (`doc.table_graph`) and for the Unit panel of a clicked cell, and is not drawn.

**The table as a graph.** What a table says is also available as nodes and edges, derived from its MT source and never stored (`doc.table_graph`, `mtstudio/documents/table_graph.py`; the Documents workspace draws it with the `◇ graph` button and reads it when a cell is clicked). The vocabulary is a table knowledge graph cut to what this language can say: nodes Document, Table, Header (axis, member, value column, column), Cell, Value, Interval, Constraint, Unit, Footnote, Legend (what a symbol means), Condition (`applies when`), Group (the cells one source line states, for example a `*` line or a grid line), Provenance (the source line), ReviewDecision, Rule (what a question must name), RenderingHint (the view) and Parameter (a model parameter that cites a cell); edges BELONGS_TO_DOCUMENT, BELONGS_TO_TABLE, HEADER_CHILD_OF, HAS_COLUMN_HEADER, HAS_ROW_HEADER, AT_MEMBER (a cell sits at a member of an axis, whichever way the view draws that axis), HAS_VALUE, HAS_INTERVAL, CONSTRAINED_BY, HAS_UNIT, HAS_FOOTNOTE, GOVERNS, APPLIES_TO, CONTAINS, EXTRACTED_FROM, REVIEWED_BY, HAS_RENDERING_HINT and SOURCED_FROM. A type exists only when the source can produce it; the earlier types for tables continued over pages, siblings on a page, formulas, variants and ambiguity are left out until a table needs them. Detail is `structure` (a few dozen nodes for any size), `cells` or `values`; a table over 400 cells is given at `structure`.

The older forms (`cell "Steel", all = 3.4;`, quoted names, `read { mark "a" on "Torque" = "text"; }`) still parse. A member the axis does not have, a cell stated twice (unless each line has `applies when`), a wrong count of members or values, a grid line with the wrong number of values, and mixing `columns`/`row` with axes are errors that name the fix.

**How the table is read.** By default, with nothing written: a question must name every axis; a value between two rows is never worked out; a footnote marker governs the column it is written beside; a symbol means what `means` says. A `read` block is only for what the short form cannot say:

```
read { key "Material";                              a key that is not every axis: the others do not change the answer
       absent "-" = none;                           a meaning written apart from the value
       mark "a" on "Torque" = "footnote text";     a footnote that governs another column
       between interpolate "Size"; }                a value between two rows may be worked out along one axis
```

`doc.lookup` returns the reading as one line (`reading`), the footnotes that govern the answered column as `marks`, and what an absence symbol means as `means`. `doc.table_guide` returns this vocabulary to an agent; `doc.table_compact` proposes the short form of a flat table, checked to expand back to the same rows; `doc.table_compact_apply` writes it (a run allowed to act), only when nothing is lost.

A table whose first column is a text key and whose other columns are numbers can be compiled (`doc.compile_pack`, a person only) into a spec pack the geometry reads; only reviewed rows are compiled.

## References

`ID@REVISION#ANCHOR[row, column]`. The id alone means the latest revision. `#R-2.1` inside a document means a unit of that document. A table cell is `ID#T-1[M5, Clearance medium]`.
A reference is a string, because `#` is not an MT token. A reference that does not resolve is reported, and does not stop a save.

Inside a text, `{#T-1}` is a reference that prints as the page numbers it: `Table 1`, `Figure 2`, `Equation 1`, the clause `4.2` (or a section's number or title), or a footnote's number raised. When tables are named T-n the number is the name's; otherwise they are counted in order, so a renumbering is followed. `{#T-9}` with no T-9 is reported. In a document written in Swedish the words are Swedish (Tabell 1).

A cell needs no such words: `row "R-1, R-2", "QP-07", "P-118";` is written as on paper. A document, a rule of this document, a rule written after a document (`CS-014 R-4.2`) and a part that a parts list of the project has (a document of profile `list` with a column headed `Part no`) are found in it, and become a link from the table that keeps the row and the column. A name that leads nowhere stays text. `CS-014#T-1[M8]` in a cell is exact, and is reported when it does not resolve.

## What a document may not hold

`steps`, `geometry`, `parameters` and any other section a model has. The parser refuses them, and a translation of outside text cannot add one.
