# Skills

A skill is a folder an agent can read: what it is for, the tools it uses, worked examples, and the checks its result must pass. Worked
examples are the main lever for a small model: a few correct MT models for the task teach it the language better than rules alone.

    skills/<name>/
      SKILL.md            front matter, then the method in markdown (aim for under 9,000 characters)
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

## SKILL.md

```
---
name: part-modelling
description: Build a solid part from sketches on planes: closed outlines extruded, cut and joined.
when: [sketch, extrude, extrude cut, union, hole, build a part]
tools: [mt.grammar, mt.describe_class, sketch.solve, draft.insert, draft.measure]
checks: [model.builds, geometry.mass.volume]
uses: [other-skill]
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
- `uses` (optional): skills this one builds on. A matching skill also counts the words of the skills it uses, so the more specific one
  ranks first, and the ones it uses follow it. List them most needed first: the opening adds them in that order while they fit.

Lists are written `[a, b, c]` on one line. Unknown or missing fields are an error naming the file and the field.

## Examples

Each `examples/*.mt` is a whole MT model (an `MT Name { ... }` file) that builds, starting with a line declaring the volume it must
measure:

    // expected volume: 71214.6 mm3

`tests/test_harness_skills.py` builds every example of every Standard skill in a copy of the Standard Library and compares its volume
(`geometry.mass`) with the declared one, within 0.1 %. An example that fails is reported by skill and file. Keep examples apart from
benchmark answers (`mtstudio/harness/practice_tasks.json`).

An assembly example also declares the box round all its parts, because the volume cannot tell a part mated to the wrong place from the
right one: `// expected box: x0 y0 z0 x1 y1 z1 mm`. `tests/test_skill_examples_build.py` builds every example of the skills it lists,
checks the volume within 0.02 %, the box within 0.1 mm, and no build warnings; add a new skill to its `SKILLS` list.

## Evals (2026-12-07)

`evals/evals.json` holds task prompts for the skill, each with what the result must pass:

    {"skill": "turned-part", "tasks": [{"id": "stepped-shaft", "prompt": "A turned stepped shaft ...",
      "expect": {"builds": true, "bodies": 1, "volume_mm3": [15393.8, 0.5], "tree_issues": 0}, "why": "pi*10^2*40 + ..."}]}

`expect` keys: `builds`, `bodies`, `volume_mm3` [value, percent], `tree_issues` (model.tree_style), `mate_issues` (assembly.mates),
`fastener_failures` (fasteners.fit). Work the volume by hand in `why`. `tools/skill_evals.py --model qwen3.8:27b` builds every task
twice with the design agent, with the skills and without, and prints passes per arm: a skill earns its place when the "with" column
beats the "without" one. `--grade file.mt --skill name` grades one file with no model. It runs a local model for 20-30 minutes:
check the GPUs are free first. `tests/test_skill_evals_grade.py` proves the grader passes the skills' own examples.

## The families (2026-12-07)

- Parts: `part-modelling` (the method), `sketch-language` (syntax), `design-intent`, and one skill per process: `machined-part`,
  `turned-part`, `sheet-metal-part`, `weldment`, `moulded-part`; `drawing-to-part`, `solid-fillet-edges`, `check-by-looking`.
- Assemblies: `assembly-structure` (base part, parts at their own origins, components, repeats, in context), `assembly-mating` (frames
  the parts give, the joint that leaves the real motion; checked by `assembly.mates`), `mechanisms` (moving joints with stops),
  `fasteners-and-standard-parts`, `assembly-checks`, `assembly-drawings`. Each joint class's knowledge states what motion it leaves and
  how its frames are given (`leaves`, `frames`); `mt.describe_class` shows them.

## Scopes

Narrowest first: personal, project, course, Standard. Built today:

- **Project**: `model_library/User Library/<project>/harness/skills/<name>/`, versioned with the project. A project skill overrides the
  Standard skill of the same name.
- **Standard**: `skills/<name>/` here, shipped with MT Studio.

A skill moves outward (project to Standard) only after its examples pass their evals. Personal and course scopes slot in the same way.

## How agents use them

- `skill.list` and `skill.read` are read tools (`mtstudio/harness/skills.py`): the skills for this project, and one skill's body and
  examples.
- The design agent names the skills that match its task in its opening message and includes the best match's body and first example
  (up to `SKILL_CAP` characters in `design_agent.py`), then sections of the skills it uses while they fit, and names its references.
  For a large model it lists the catalog instead (levels above).
- `mt.grammar` searches the Standard skills' sections and examples beside the language guides.

The sketch language is growing (tangent, fillet, rectangle, slot, polygon, ellipse, diameter dimensions, units on coordinates,
construction geometry): new statements go in `part-modelling/SKILL.md` under "Sketch entities and statements", with an example.
