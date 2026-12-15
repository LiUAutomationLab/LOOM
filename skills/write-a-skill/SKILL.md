---
name: write-a-skill
description: Write a good skill for LOOM's agents from what a person says - decide whether a skill is the right thing, ask the one or two things only they know, write the method with an example and a check, and hand over a draft the person saves. Use when someone asks for a new skill, wants agents to learn how their team does a job, or wants a habit kept. Not for a ribbon button, command or part class (write-a-plugin), a single fact to remember, or a tool that is missing (report-a-bug).
when: [new skill, write skill, skill agents, teach agents]
says: [a skill for, a skill that, a skill to, make a skill, create a skill, write a skill, into a skill, as a skill]
unless: [missing tool, which skill, list the skills]
tools: [skill.list, skill.read, skill.draft, mt.find_class]
checks: [model.builds]
uses: [working-with-the-designer]
---
# Write a skill

A skill teaches a method: what an expert decides, in which order, and the mistakes they no longer make. Agents read the inputs of a class
themselves, so a skill that repeats them helps nobody.

## Is it a skill

Say which of these it is before you write anything:

- **A method with choices in it** (how we design a cast housing, how we review a weldment): a skill.
- **One tool** ("fillet", "extrude"): no skill, unless it has traps that cost people time. Ask what job the person does with it.
- **One fact or rule** ("the lid is ABS"): project memory, `/remember`. A rule about size or mass: the Brief.
- **A formula, a size table, a family of parts**: an MT class with parameters. Nobody sees a formula inside a skill.
- **Something no tool can do**: a note of the missing tool (report-a-bug). A skill cannot add a tool.
- **There already**: call `skill_list`. If one fits, say so and offer to build on it with `uses`.

## Ask little

Ask only what changes the method and only the person knows, at most two or three things in one message: how their team does it, what must
never happen, what a good result looks like. If they said enough, ask nothing. What you decide yourself goes in `assumed`.

## Write it in this order

1. `pick` and `skip` first: tasks as a person would type them that need this skill, and near misses that need another one.
2. `when`: phrases of one to three words from those tasks. Every word of a phrase must be in the task, and common words (make, part, a) are
   dropped. A loose word such as "hole" takes tasks from other skills.
3. `description`: what it does. "Use when ...". "Not for ..." with the skill to use instead.
4. `body`: one line on what good looks like, then short numbered steps. Each step says what to decide and why. Then the mistakes to avoid,
   then `## Check before you finish`, with something to measure or look at.
5. A short worked case inside the body when a habit matters: agents copy an example and skim a rule.
6. `evals`: two or three tasks that come out wrong without the skill.

Keep every number the person gave. Never invent a limit or a standard: write "ask" or "measure" there. Name only tools and classes you have
seen. In MT code write `about`, `outputs`, `parameters`, `steps`. `skill_read write-a-skill` with `reference=example` shows a whole one.

## Hand it over

Call `skill_draft` once with all of it. It answers with what is wrong: a task that does not pick the skill, a near miss that does, a skill
that does the same. Fix those and call it again. Then tell the person in two lines what it teaches and what you assumed, and that it waits
under Agentic > Skills, where they read it, try it and press **Save skill**. You cannot save it, so never say that it is saved or in use.

## Check before you finish

- Would someone new on the team do the job differently after reading it? If not, it is too general.
- Is there a formula, a size table or a list of inputs left in it? Take it out.
- Does every number come from the person?
