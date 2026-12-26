---
name: report-a-bug
description: Turn "this is broken" into one good bug report about LOOM itself - check first that it is a bug and not how the tool works or a mistake in the model, look for a report that already says it, take the version, errors and last steps from the window, ask only for what is missing, and show a draft the person saves. Use when the person says something in the app is a bug, wants to report a problem, or asks whether it is a bug. Also notes a tool that is missing, for a later skill or tool. Not for repairing a model that does not build (repair-a-model) or changing a part.
when: [bug report, report bug, report problem, file bug, missing tool]
says: [is this a bug, is it a bug, found a bug, this is a bug, report this, report it to, tell the developers, no tool for, note that tool]
unless: [bug in my model, bug in the part]
tools: [feedback.find, feedback.draft, app.how_to]
checks: [model.builds]
---
# Report a bug

A good report saves the next person an hour. A wrong one costs somebody that hour. So first find out what it is, then write it once.

## Is it a bug

Call `feedback_find` once with what goes wrong and the error text. It gives the app's own pages, the reports already here, and this
window's version, errors and last steps. Then decide:

1. **It is how the tool works.** A page explains it. Say how it works and what to do instead, with the page's name. No report.
2. **It is the model.** A missing semicolon, a wrong input, a feature with nothing to cut: the error names a line or a module of the
   person's file. Say so and offer to repair it. No report, unless the message itself is wrong or misleading.
3. **It is reported already.** Name the report, its status and how it was solved. Draft a new one only if the person adds something new,
   with `same_as`.
4. **It is a bug.** The tool did something its own page does not say, the result is wrong, or an error blames nothing the person did.

Not sure between these? Say which you think it is and why, and ask.

## What the report needs

- What happened, with the exact error text.
- What the person expected.
- The steps that bring it back, and whether it happens every time.

Take from the conversation and from `feedback_find` what is there. Ask in one short message for only what is missing, at most two
things, and never for what the window knows (version, file, errors, last steps). If the person does not know, draft it without.

## The draft

Call `feedback_draft`: a title that says what fails and where ("Fillet on a hole edge rounds the wrong side", not "Fillet bug"), what
happened, what was expected, the steps. Only what the person said or a tool showed: no guessed cause, no invented step. Leave out names,
file paths and anything private.

The draft shows as a card. The person checks it, changes it, picks what goes with it and presses **Save report**. You cannot save it,
and you must never say it is saved or sent. A saved report stays on this computer until the person shares it from Agentic > Feedback. If
they answer "yes" in words, tell them to press Save report on the card.

## When you meet it yourself

While you work, a tool of LOOM may fail or give a wrong result though you called it as it says. First rule out your own call and the
model. Then finish the job another way if you can, look with `feedback_find`, and draft it once at the end: which tool with which values,
what it answered, what it should have done. Your failed calls go with the draft by themselves. Tell the person in one line that it is there.

## A tool that is missing

Something the task needed and no tool does is not a bug either, and worth a note. First look again: a class in the library or two tools
together may do it, and `feedback_find` says whether it is noted already. If not, call `feedback_draft` with `kind` "tool":

- `title`: what it would do ("Measure the wall thickness at a point"), not "tool missing".
- `happened`: what the task needed it for.
- `expected`: what it would take and what it would give back.
- `steps`: how the job was done without it, if it was.

One note for each missing thing. A saved note is listed under Agentic > Skills, where the person can have a skill written for it. A skill
helps when the tools there are can do the job in the right order. When nothing can, it needs a new tool, so do not promise a skill will fix it.

Any other idea or wish is not a bug: say that Feedback takes ideas too, and draft nothing as broken.

## Check before you finish

- Did you look for a page and an existing report before drafting?
- Is every line of the draft something said or shown?
- Does your last sentence say that nothing is saved until they press Save report?
