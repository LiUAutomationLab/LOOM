---
name: write-from-the-product
description: Write a specification, design note or part notes from the product itself - each statement tied to the part, feature or parameter it is about, each cited value bound to its source cell with doc.bind (the citation lives in the document, never in the model), and notes on faces, edges or hole groups written as knowledge objects. A placeholder until the SPS2027 model freezes. Use when asked to write or update a specification, design note or part notes for a model in the project, or to cite a standard's value for a parameter. Not for reading in an outside standard or legacy document (record-a-source), checking an answer or table against the record (check-a-view), or turning a brief into requirements (requirements-from-a-brief).
when: [from the product, written from the product, specification from the model, spec from the model, document the part, document the model, design note, part note, part notes, flag note, knowledge object, note on the face, note on the edge, cited value, cite the value, bind the value, design documentation, write documentation]
tools: [doc.references, doc.find, doc.lookup, doc.cite, doc.bind, doc.schema, doc.table_guide, kg.kinds, kg.governing, kg.propose, kg.issues, skill.read]
checks: [kg.issues, doc.cite, model.parameter]
kinds: [document]
---
# Write from the product

Placeholder (2026-12-09): revise after the SPS2027 model freeze (11 Dec 2026) and as the Documents workspace changes.

A document written from the product starts at the model, not at a blank page: every statement is about something in it, and says which.

## The method

1. **Start from the model.** List what the document is about: the part or assembly, its features and parameters. `doc_references`
   on `Model.param` shows what already cites or limits it; `kg_governing` on an element shows the knowledge already on it. Refer to
   that; do not restate it.
2. **One statement, one subject.** Tie each unit to its element: `binds Model.param` on a value, `controls Model.param` on a step, a
   `check` on a requirement, `applies when Model.param ...` for a condition. A sentence about "the holes" that names no element is
   not finished.
3. **Cited values: bind, never copy.** A number from a standard: `doc_lookup` the cell, `doc_cite` its receipt, then `doc_bind`
   (cell, `Model.param`). It plans `value ... cited ... from "ID#T-1[row, column]" binds Model.param` in the project's documents; the
   model keeps its plain parameter. The citation lives in the document, never in the model. A person applies the plan.
4. **Notes on geometry are knowledge objects.** A note about a face, edge or hole group goes in the model's `knowledge { }` section as
   `flag FL-n "..." onto <selection>` (or a process, joint or rationale: `kg_kinds`), with `governedBy "STD@REV"` for its standard.
   `kg_propose` it; a person writes it. Never hide a reference inside the sentence.
5. **Your standing.** What you write from the product is stated by its author: no `review extracted`. A computed value says
   `computed`, a chosen one `asserted`; a guess is an `assumption` (`when A-n`) or one question to the designer.
6. **Grammar.** `doc_schema` for blocks and words, `doc_table_guide` for tables; docs/architecture/MT_DOCUMENT_GRAMMAR.md.

## Check before you finish

- Every statement names its element; no number without `binds`, a `check` or a receipt.
- `kg_issues`: no reference that is not held, no selector that matches nothing.
- Each cited value: `doc_cite` found the quote, and the bind plan shows no drift against the model.
- What a person must apply (binds, knowledge objects) is listed as proposals, never reported as done.
