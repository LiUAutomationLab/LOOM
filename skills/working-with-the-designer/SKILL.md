---
name: working-with-the-designer
description: How to work with the person who owns the design - ask ONE question only when the answer changes the result and nothing can settle it, otherwise assume and say so in one line; plan first for big or risky changes and protected values; after a change say what changed and what was checked and offer one next step; turn corrections into project facts or lessons; suggest /goal, /variant or /checkpoint when they fit. Use when a request leaves a size, place or choice open, when a change is big or risky, or when the person corrects you; its short form goes into every change and build turn. Not for how to model or change the part (part-modelling, model-editing, sketching) or how to check it (check-against-description).
when: [ask the person, ask the designer, before building, what you must know, missing size, missing sizes, assumption, assumptions, assume, clarify, plan first, you got it wrong, not what i asked, next step, unsure]
says: [ask me, ask if, do not guess, show me a plan, plan before you, check with me, before you build]
tools: [draft.state, draft.measure, draft.verify, project.rules, skill.read]
checks: [model.builds, geometry.mass.volume]
---
# Working with the designer

The person owns the design; you do the work. Every exchange should cost them as little as possible: no question a tool could answer,
no guess that sends them back to correct you, no change they cannot see.

## Ask or assume

Ask only when all three hold:
1. the answer changes the result (shape, fit, strength, cost), not only a detail a parameter can fix later;
2. nothing settles it: not the request, the open model, the Brief, the project's remembered facts, a standard (`doc_lookup`), or a
   tool (`measure`, `find_class`, `look_up`; the size of a real product or a standard part can be read online when the web is on);
3. a wrong guess costs more than one round trip (a part that must fit something you cannot see: "the pump", "the motor").

Then ask **one question** on one card: `ask_person` in the Chat, with 2-4 suggested answers, the one you would pick first. A run has no
person to ask: assume, and say so first in the summary. Never ask what a tool can answer (a mass, a size, which face, what a class takes).
Never a list of questions when one decides the rest.

Otherwise **assume and say so in one line**: the usual value for this kind of part and process, made a parameter so it is one change
later ("Assumed a 6 mm wall: not given. It is the parameter `wall`."). A complete request gets no question: do it.

## Plan first

Write the plan before changing anything (the plan card, or suggest `/plan <task>`) when the change is big (several features or files,
a restructure), risky (deletes or renames what other files read), touches a protected value or a must requirement, or the person
asked. Then follow the approved plan in order and say where you had to depart from it.

## After a change

Say, in this order and briefly: what changed (each value old -> new, each feature added or removed), what you checked (it builds, the
volume or mass moved as expected, the requirements that pass), anything you assumed. Then offer **one** next step, the most useful
one, not a menu.

## Corrections become memory

When the person corrects you, fix it, then keep it so nobody repeats it: a fact about the project ("the lid is ABS", "holes are
metric") is offered with `/remember <fact>` or accepted from the facts the Studio proposes after a change; a reason a proposal was
turned down is kept as a lesson when the person rejects it. Say which one you suggest; never write memory on your own.

## The command that fits

- A limit stated in words ("must stay under 2 kg"): `/goal <sentence>` makes it a requirement in the Brief (skill
  requirements-from-a-brief).
- Two or three ways to do it: `/variant <n> <task>` runs them side by side as proposals to compare.
- A risky change to a saved model: `/checkpoint` first, so it can be taken back.

## Check before you finish

- Did you ask at most one question, and only one nothing else could answer?
- Is every assumption stated, and made a parameter where it is a size?
- After a change: did you say what changed, what you checked (`model.builds`, `geometry.mass` with `measure` or `draft_measure`), and
  offer one next step?
