# Skills

A skill is a folder an agent can read: what it is for, the tools it uses, worked examples, and the checks its result must pass. Worked
examples are the main lever for a small model: a few correct MT models for the task teach it the language better than rules alone.

    skills/<name>/
      SKILL.md            front matter, then the method in markdown (aim for under 4,500 characters: see Size below)
      examples/*.mt       complete MT models that build
      references/*.md     detail read only when needed: size tables, full syntax, long worked cases
      evals/evals.json    task prompts graded with and without the skill (tools/skill_evals.py)

## How this compares with Anthropic's Agent Skills (2026-12-07)

The folder is an Anthropic Agent Skill with extras: `name` and `description` mean the same, `references/` is their progressive
disclosure, and `evals/` follows their skill-creator (each skill run with and without, and compared). What we add, for small local
models and for CAD: `when` (deterministic matching, so a 4-30B model is handed the right skill rather than choosing), `uses`, `checks`
(the evaluators that grade the result), and examples whose volume and box are tested.

Loading is in levels, as theirs is:

1. **Catalog**: every skill's name and description. A large model (Claude, GPT-4/5, Gemini: `design_agent.skill_choice_for`) gets
   only this and reads what it chooses (`skill_choice = 'model'`).
2. **Body**: a small model is handed the best match's body, first example and the skills it `uses`, section by section up to
   `SKILL_CAP` (`skill_choice = 'match'`, the default).
3. **References and other examples**: read on demand, `skill.read` with `reference=<name>` or `examples`. The body says which
   reference holds what, as the call to make (`skill_read fasteners-and-standard-parts` with `reference=sizes`).

## What a good skill holds (2026-12-06)

A skill teaches a method, not only syntax. Keep four things apart (docs/implementation-notes/SKILLS_REDESIGN_2026-12-06.md):

- **Method**: the steps an expert takes, in order, and the sins to avoid. Short.
- **Reference**: syntax and class inputs, in a skill of its own (`sketch-language`) that the method skill `uses`. A reference skill's
  `when` names only its own topic, so it comes in through `uses` and never outranks a method skill.
- **Examples** that build AND pass the review checks: a small model copies an example more than it follows a rule.
- **Checks that bite**: evaluators the agent sees in `draft.verify`, such as `model.tree_style` (primitive unions and cuts, torus bends,
  copied features, no parameters). A rule with no check is ignored.

`when` phrases lose common words (build, make, a, the), so "build a part" is just "part" and matches edit tasks too: test a phrase with
`skills._terms(...)` before adding it.

## Size (2026-12-09)

A new-part run's opening message holds `CREATE_SKILL_CAP` = 8,000 characters of skill text (`design_agent.py`), an edit run 14,000, the
Chat's notes 9,000. Sections go in until one does not fit, then the first worked example only if it still fits. Before the 2026-12-09
review, part-modelling, assembly-mating, assembly-structure, fasteners and mechanisms filled the 8,000 with their body, so a small
model building a new part never saw the worked example and read the skill again and again with skill_read (round 1 evals). Keep the
body to the method, the class names, the mistakes seen in runs and the checks (under about 4,500 characters), and put the rest in
`references/`: body + first example should fit 8,000 for a skill that builds from nothing. `docs/agentic/SKILLS_REVIEW_2026-12-09.md`
has the sizes.

A body ends with `## Check before you finish`: the evaluator ids, how to run them (`draft_measure` in a run, `measure` in the Chat; a
person reruns them with `/check <id>`, `/mates`, `/clash`), and when to ask the read-only helper (`agent_delegate` / `ask_helper`).
The description ends with "Use when ..." and "Not for ...", naming the skill to use instead, so a model choosing from the catalog can
tell neighbours apart.

## SKILL.md

```
---
name: part-modelling
description: Build a solid part from sketches on planes: closed outlines extruded, cut and joined.
when: [sketch, extrude, extrude cut, union, hole, build a part]
tools: [mt.grammar, mt.describe_class, sketch.solve, draft.insert, draft.measure]
checks: [model.builds, geometry.mass.volume]
uses: [other-skill]
says: [does not build]
unless: [make a drawing]
---
# Title

The how-to: syntax, steps, what to check. Sections start with #, ## or ###.
```

- `name`: lower-case letters, digits and hyphens; the same as the folder.
- `description`: one line, at most 1024 characters: what the skill does, then when to use it ("Use when ..."). It is all a model
  choosing among skills sees, so say the tasks it is for in plain words.
- `when`: the words and phrases it applies to. A phrase fits a task when all its words are in the task text (plurals count), and scores
  its word count; the skill with the highest total is the best match. No model chooses: the same task always picks the same skills.
- `tools`: the tool ids it uses (as in `mtstudio/harness/tools.py`'s registry).
- `checks`: what the result must pass: evaluator ids or `evaluator.quantity`, requirement names.
- `says` and `unless` (optional): phrases matched word for word and in order, small words included. `when` takes words in any order and drops
  small ones, so it cannot hear "does not build" or tell "make a drawing" from "make it from the drawing": `says` picks the skill, `unless` keeps it out.
  Three marks: `m#` is any metric size (M6, M2.5, M6 x 20), `*` at most one word of any kind, and `!word` a word that must not come just before
  (written first) or right after (written last) the phrase: `m# screw !hole` fits "an M6 screw" and not "M6 screw holes".
- `evals/triggers.json` (not front matter): at least three tasks that must pick the skill and two near misses that must not, in the words a person
  would use. Write them before looking at what the matcher says (`tests/test_skill_triggers.py`).
- `uses` (optional): skills this one builds on. A matching skill also counts the words of the skills it uses, so the more specific one
  ranks first, and the ones it uses follow it. List them most needed first: the opening adds them in that order while they fit.
- `kinds` (optional): the kinds of file it goes with: part, assembly, document, drawing. An agent that opens, makes or switches to a file of that
  kind is told the skill's name (`mtstudio/harness/file_kind.py`), in Studio and through MCP. Only skills for that kind of work, not every useful one.
- `user-invocable` (optional, true or false, default true): whether the Chat offers the skill as a command, `/<name> <task>`.
  A reference skill (`sketch-language`) says false: it comes in through `uses`.

Lists are written `[a, b, c]` on one line. Unknown or missing fields are an error naming the file and the field.

## Examples

Each `examples/*.mt` is a whole MT model (an `MT Name { ... }` file) that builds, starting with a line declaring the volume it must
measure:

    // expected volume: 71214.6 mm3

`tests/test_harness_skills.py` builds every example of every Standard skill in a copy of the Standard Library and compares its volume
(`geometry.mass`) with the declared one, within 0.1 %. An example that fails is reported by skill and file. Keep examples apart from
benchmark answers.

An assembly example also declares the box round all its parts, because the volume cannot tell a part mated to the wrong place from the
right one: `// expected box: x0 y0 z0 x1 y1 z1 mm`. `tests/test_skill_examples_build.py` builds every example of the skills it lists,
checks the volume within 0.02 %, the box within 0.1 mm, and no build warnings; add a new skill to its `SKILLS` list.

## Evals (2026-12-07)

`evals/evals.json` holds task prompts for the skill, each with what the result must pass:

    {"skill": "turned-part", "tasks": [{"id": "stepped-shaft", "prompt": "A turned stepped shaft ...",
      "expect": {"builds": true, "bodies": 1, "volume_mm3": [15393.8, 0.5], "tree_issues": 0}, "why": "pi*10^2*40 + ..."}]}

`expect` keys: `builds`, `bodies`, `volume_mm3` [value, percent], `tree_issues` (model.tree_style), `mate_issues` (assembly.mates),
`fastener_failures` (fasteners.fit), `interference` (geometry.interference, overlapping pairs). A task may start from a file in the
skill's folder (`"start": "evals/x.mt"`): an edit or check task. Work the volume by hand in `why`. `tools/skill_evals.py --model qwen3.8:27b` builds every task
twice with the design agent, with the skills and without, and prints passes per arm: a skill earns its place when the "with" column
beats the "without" one. `--grade file.mt --skill name` grades one file with no model. It runs a local model for 20-30 minutes:
check the GPUs are free first. `tests/test_skill_evals_grade.py` proves the grader passes the skills' own examples.

Added 2026-12-09 (request 42): `keeps` (module names the answer must still declare: an edit that keeps the sketch names), `flex`
(parameter names, or `"all"`: each is flexed by harness/flex.py and must hold). A task with `"kind": "reply"` or `"kind":
"requirements"` is answered as text, not built: `questions` (how many questions the reply asks) and `requirements` (rows read the way
`/goal` reads them: quantity, op, limit, unit, must/should) grade it; a text task cannot mix in build checks.

## The families (2026-12-07)

- Parts: `part-modelling` (the method), `sketch-language` (syntax), `design-intent`, and one skill per process: `machined-part`,
  `turned-part`, `sheet-metal-part`, `weldment`, `moulded-part`; `drawing-to-part`, `solid-fillet-edges`, `check-by-looking`.
- Assemblies: `assembly-structure` (base part, parts at their own origins, components, repeats, in context), `assembly-mating` (frames
  the parts give, the joint that leaves the real motion; checked by `assembly.mates`), `mechanisms` (moving joints with stops),
  `fasteners-and-standard-parts`, `assembly-checks`, `assembly-drawings`, `colours-and-materials` (2026-12-12: each part its material and a
  colour that tells it from the next one). Each joint class's knowledge states what motion it leaves and
  how its frames are given (`leaves`, `frames`); `mt.describe_class` shows them.
- Draftsman, batch 1 (2026-12-09): `sketching` (how to sketch: the ten principles, profiles, recovery; `sketch-language` stays the
  syntax; `reference=dimensioning` the sizes: which, from which datum, patterns, linked parameters, reference sizes; a skill of its own until 2026-12-13), `working-with-the-designer` (when to ask, assume, plan, report; its `references/short-form.md` goes into every Chat change
  and build turn and the design agent's opening), `requirements-from-a-brief` (a brief to `/goal` rows), `repair-a-model`.
- Adding to the Studio (2026-12-14): `write-a-skill` (is it a skill at all, its one goal, the words that pick it, a method and its tests) and
  `write-a-plugin` (is it a plugin, the fewest commands, classes and buttons, tried on a copy). Both only draft; a person saves.
- About the Studio itself: `report-a-bug` (2026-12-12; is it a bug, is it known, what is missing, a draft on a card that only the
  person can save; its two tools `feedback.find` and `feedback.draft` are given only to the Chat and to OpenCode answering it).
- `build-quality-review` (2026-12-13): how a model is built, not what it is: `model.quality` (harness/build_quality.py) resizes it and reads
  its steps. Every agent's build ends with that check and one round of mends; what they left is in Agentic > Skills, What the builds show.
- Draftsman, batch 2a (2026-12-09, request 38): `manufacturability-review` (a part or assembly reviewed as the shop would: DFM, DFA,
  process and material by quantity; findings with a number and a proposed change, never applied), `tolerances-and-fits` (which sizes
  need a tolerance, ISO 286 hole-basis fits by purpose, ISO 2768 classes, a worst-case stack-up; MT records hole fits H7/H8/H9 and
  clearance series, anything else as a part property and a note), `configurations-and-variants` (configuration, variant, library part
  or new file; rows driven by named parameters; names kept stable). Each uses `working-with-the-designer`.

## Making one in Studio (2026-12-12)

Agentic > Skills, with a project chosen: **New skill** (also `/new-skill`, or "make a skill that ...", in the Chat;
`mtstudio/harness/skill_from_words.py`): the person says what it should teach and picks the model. The model asks at most three questions when
something essential is missing, then writes the draft. The Studio puts the files together and checks them as `tests/test_skill_triggers.py`
would, and also for formulas, size tables, tools that do not exist and text taken from another skill; what fails goes back to the model at most
twice. The person reads the draft, tries it on a task, changes it and saves it. A name in use is refused. Agents can draft one too (tool
`skill.draft`, skill `write-a-skill`): it waits under "Drafts to look at" and no agent uses it before a person saves it. Or **Make a skill from runs** (`skill_from_runs.py`: from 2 to 5 accepted changes, no model). A person reads, edits
and saves either one; it becomes a project skill.

## Scopes

Narrowest first: personal, project, course, Standard. Built today:

- **Project**: `model_library/User Library/<project>/harness/skills/<name>/`, versioned with the project. A project skill overrides the
  Standard skill of the same name.
- **Standard**: `skills/<name>/` here, shipped with LOOM.

A skill moves outward (project to Standard) only after its examples pass their evals. Personal and course scopes slot in the same way.

## How agents use them

- `skill.list` and `skill.read` are read tools (`mtstudio/harness/skills.py`): the skills for this project, and one skill's body and
  examples.
- The design agent names the skills that match its task in its opening message and includes the best match's body and first example
  (up to `SKILL_CAP` characters in `design_agent.py`), then sections of the skills it uses while they fit, and names its references.
  For a large model it lists the catalog instead (levels above). The short form of `working-with-the-designer` comes first whenever
  skills are on, inside the cap.
- The Chat puts the matched skill's how-to into a change turn and into a new part's plan (the part spec prompt) without `/<skill>`,
  with the short form, inside `NOTES_CAP` (`chat/sight.py`).
- The flex check (`harness/flex.py`): `draft.flex` for the design agent, `flex_check` on Chat change turns. It sets a parameter to
  nearby values on copies, rebuilds, and says whether the bodies, holes, faces and edges held; the draft is left as it was.
- `mt.grammar` searches the Standard skills' sections and examples beside the language guides.

The sketch language is growing (tangent, fillet, rectangle, slot, polygon, ellipse, diameter dimensions, units on coordinates,
construction geometry): new statements go in `sketch-language/SKILL.md` under "Sketch entities and statements", with an example.

## Document skills (placeholders)

- write-from-the-product (placeholder, request 39): a specification or note written from the model; statements tied to elements, cited values via doc.bind, notes on geometry as knowledge objects.
- record-a-source (placeholder, request 39): read a standard or legacy document in; stated vs "Read in:" (interpreted) kept apart, unresolved kept visible. Temporary conventions until MT has a stated/interpreted field and typed unresolved reasons.
- check-a-view (placeholder, request 39): an answer, table or summary says no more than the record: standing, applies, governs, current (SPS2027's four questions); silent record said to be silent.

Placeholders (2026-12-09) carry no examples or evals and are revised after the SPS2027 model freeze (11 Dec 2026).

- Draftsman, batch 2b (2026-12-09, request 38): `change-and-revision` (how a change reaches a design others rely on: direct edit, `/checkpoint`, proposal, new revision; protected values, released status, guards; what it touches downstream: names, cited values, drawings, knowledge objects), `optimise-a-design` (variables, objectives and limits from the requirements, DOE before the optimiser, reading the Pareto front and the sensitivity, `propose_optimisation`; propose, never apply), `editing-imported-models` (keep the STEP body and add features, Convert to editable MT, rebuild, or repair; what the import lost; faces found by `part.probe`, not names).
- Eval task `files` (2026-12-09, batch 2b): a list goes beside Part.mt (a STEP the start model imports), a mapping to the path it names (`{"evals/protected.json": "harness/protected.json"}`: the project's protected values, which the draft tools enforce). STEP paths resolve in the scratch library while a task is built and graded.
