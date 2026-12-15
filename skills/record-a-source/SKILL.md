---
name: record-a-source
description: Read a standard, an old specification or another legacy document into the project so every statement keeps its standing - what the source says (stated) apart from what you read into it (interpreted), its basis, what it applies to, and what could not be resolved, kept visible instead of filled in. A placeholder until the SPS2027 model freezes. Use when importing, transcribing or reading in a standard, a supplier document or a legacy specification, or harvesting notes from an old CAD model. Not for writing a document from the project's own model (write-from-the-product) or checking an answer against the record (check-a-view).
when: [read in the standard, read in a standard, read in the document, import the standard, import a standard, legacy document, legacy specification, old specification, transcribe, record the source, stated by the source, said by the source, interpreted, could not be resolved, unresolved, harvest, company standard, pdf standard]
says: [as a source, into the project, in the project sources]
unless: [source code]
tools: [doc.overview, doc.read, doc.table_import, doc.table_check, doc.closure, doc.resolve, doc.cite, doc.schema, kg.propose, kg.issues, skill.read]
checks: [doc.table_check, doc.closure, kg.issues]
---
# Record a source

Placeholder (2026-12-09): revise after the SPS2027 model freeze (11 Dec 2026) and as the Documents workspace changes.

A source is recorded, not rewritten. Keep what it says apart from what you read into it, so no later answer takes a reading for a rule.

## The method

1. **Bring it in as received.** A table: `doc_table_import` (verified, `review extracted`, open facts listed). A document: an MT
   document with `status as-received`, `origin external` (or supplier, customer) and a `source { }` naming the file. Harvested CAD
   notes come in `source imported`.
2. **Stated: the source's own words.** Each requirement, paragraph or row keeps the source's text, where it is (`at page 3 line 12`)
   and `review extracted` until a person checks it. Never improve the wording.
3. **Interpreted: kept apart.** Which column a note governs, what "2D" means, which parts a clause covers: if the source does not say
   it in so many words, it is your reading. MT has no stated/interpreted field yet. Until it has, use this convention and say in your
   reply that it is temporary:
   - `assumption A-n "Read in: <reading> (<why>)" review extracted;` and every unit that rests on it says `when A-n`;
   - or, in a requirement body, `rationale "Read in: <basis>";`.
   A `mark`, `applies when` or `onto` reads as stated: use them only for what the source states.
4. **Applies to.** A condition the source states: `applies when` (a quoted sentence if no parameter can judge it). The link to a
   product is made from the model side (`kg_propose` with `governedBy`), never guessed.
5. **Unresolved stays visible.** MT has no typed unresolved reasons yet. Write `note "Unresolved (<reason>): <what>";` with one of: not
   held, superseded, withdrawn, ambiguous, no target, unreadable. On a model, a `question` knowledge object. Never fill a gap with a
   likely value.
6. **Tables.** A line takes one `mark`; a footnote over a whole column goes in the `read` block. A second note on a marked line: a
   Read-in assumption naming the lines it governs.

## Check before you finish

- Every unit has `at` and `review extracted`; you marked nothing reviewed (that is a person's act).
- Every reading starts "Read in:", every unit resting on it says `when A-n`, and the reply flags the convention as temporary.
- `doc_closure` and `kg_issues`: each missing reference has an "Unresolved" note.
- `doc_table_check` holds on each table written; `doc_cite` finds a sample of quotes in the raw file.
