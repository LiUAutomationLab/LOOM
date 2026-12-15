---
name: change-and-revision
description: Decide how a change reaches a design that others rely on - a direct edit in the draft, a /checkpoint first, a proposal a person reviews, or a new revision of something released - and say what it touches downstream - the files, mates and drawings that read the names it changes, values cited from documents (doc.bind), knowledge objects written on it. Respects protected values, released status, the project's guards and the Brief's musts; keeps the module, output and parameter names other files use. Use when a change touches a released, protected, cited or shared model, when the person asks for a checkpoint, a version, a revision or what a change affects, or before renaming or removing what others read. Not for how to make the edit itself (model-editing) or for a model that does not build (repair-a-model).
when: [checkpoint, revision, new revision, new version, released, released drawing, protected, protected value, proposal for review, send for review, downstream, what it affects, what does it affect, who uses, where used, other files use, files that use, used by other, rename the module, cited value, cited values, effectivity, released part, sent to the shop]
says: [already sent, is released, is in production, in production]
tools: [draft.state, draft.measure, draft.verify, draft.proposal, project.rules, evidence.read, doc.references, doc.table_diff, kg.governing, skill.read]
checks: [model.builds, geometry.mass.volume]
uses: [model-editing, working-with-the-designer]
---
# Change and revision

A model others rely on is a promise: assemblies mate on its frames, drawings dimension its features, documents cite its values, and
someone signed what was released. The edit itself is model-editing. This skill decides how the change reaches the design, and who
must hear about it.

## Pick the route: the lightest one that is safe

1. **Direct edit in the draft**: the model is not released, no protected or cited value moves, and few files read it. The draft is
   the review: say what changed, and `/undo` takes it back.
2. **Checkpoint first** (`/checkpoint <why>`): before a risky or many-step change to a saved model, a restructure, a rename or a
   removal. A checkpoint saves the saved file, so save the draft first or its changes are not in it.
3. **Proposal for review** (`/proposal <task>`; `/variant` for two or three ways; in a run, `draft_proposal`): when the change is
   large or uncertain, when alternatives are worth comparing, or when someone other than the asker must approve. Nothing reaches
   the file until a person applies it.
4. **New revision**: a released drawing or document is never edited. A person makes revision B (draft, supersedes A) and releases
   it. Prepare the change and say it needs a revision; never set or clear `released` yourself.

The status lifecycle, versions and branches are in `skill_read change-and-revision` with `reference=lifecycle`.

## Respect what a person decided

- **Protected values**: read `project.rules` before you plan. The draft refuses a step that touches one and names the rule. Reach
  the goal with the other values, or say the task needs a person to lift the protection. Never route round it: no new parameter
  that overrides it, no scale, no cut that undoes it.
- **Guards**: a `fail` stops the change. A `warn` travels with it, so repeat it in your answer.
- **Musts in the Brief**: a change that would break one is not made. Say which must, and by how much.
- **Rejected before**: a lesson from a turned-down proposal is not proposed again.

## Say what it touches downstream

Name each of these, or say you found none:
- **Names**: module, output, parameter and frame names are read by assemblies, mates, drawings and studies. Keep them. Rename only
  when asked, with `module.rename`, and list the files that read the old name. Never delete and re-create.
- **Cited values**: a parameter whose value comes from a document table (`evidence.read`; `doc.references <Model>.<parameter>`)
  stays as cited. Changing it breaks the citation, so say so. When the source table changed, `doc.table_diff` lists what it
  affects, and a new citation is planned with `doc.bind`.
- **Drawings**: a drawing of the part now shows an old size. A draft drawing is updated; a released one needs a revision.
- **Knowledge objects** on the changed elements (`kg.governing`): a note, rationale or process call-out that may no longer hold.
- **Where it is used**: a part changes in every assembly that uses it. Run `/mates` and `/clash` there, and say what moved.

## Mistakes seen

- Editing a released drawing in place because it was quicker.
- Renaming a sketch for tidiness: every reader breaks (repair-a-model).
- Meeting "25 % lighter" by changing a protected hole size, or a must, without a word.
- Reporting "done" with nothing on what else the change touches.

## Check before you finish

- You said which route you took: direct edit, checkpoint, proposal or revision.
- `project.rules` was read, no protected value moved, and nothing was released by you.
- `model.builds` and `geometry.mass` before and after (`draft_measure` in a run, `measure` in the Chat). Every must still passes
  (`draft_verify`; a person runs `/check brief`).
- Every name others read is still declared (`/diff`: nothing removed or renamed unless asked).
- The downstream list is in your answer: files, cited values, drawings, knowledge objects, or "none found".
