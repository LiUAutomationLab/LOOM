---
name: check-a-view
description: Check that an answer, table, summary or report says no more than the project's record supports, by four questions - what standing each statement has, whether it applies here, whether it governs, whether it is current - and say so when the record is silent instead of filling in. A placeholder until the SPS2027 model freezes. Use when answering what a document, standard or knowledge object says about a part, before handing over a summary or table drawn from documents, or when asked whether a rule still applies or governs. Not for writing the document (write-from-the-product), reading a source in (record-a-source) or checking a part's geometry (check-against-description).
when: [check the answer, check the summary, check the table, check the report, says more than, more than the record, record supports, overstate, overstates, which rule governs, what governs, does it govern, still current, still apply, still applies, record is silent, supported by the record, project record, sources say, summary claims, table claims, report claims]
says: [supported by, back up, no more than the sources]
tools: [doc.cite, doc.lookup, doc.table_check, doc.applicable, doc.effective, doc.compare, doc.resolve, doc.closure, kg.chain, kg.governing, kg.issues, skill.read]
checks: [doc.table_check, kg.chain, kg.issues]
---
# Check a view against the record

Placeholder (2026-12-09): revise after the SPS2027 model freeze (11 Dec 2026) and as the Documents workspace changes.

A view is wrong if it says more than the record, even when each source was read right. Ask four questions of every statement in it.

| Question | Ask the record | The view says too much when it |
|---|---|---|
| Standing | `doc_cite` (trust), the block (shall or should, proposed or accepted, cited or asserted), "Read in:" assumptions | states as fact what is unreviewed, proposed or Read in |
| Applies | `doc_applicable`, `applies when`, conditions in `kg_governing` | drops a condition, or widens a scope |
| Governs | `kg_governing` (overrides), `doc_effective` (defaults, precedence), `doc_compare` | picks one of two conflicting statements silently |
| Current | `doc_resolve` (newer revision), `doc_closure`, `kg_issues`, `doc_table_check` with `against` | cites a superseded or withdrawn issue as current |

## The method

1. Split the view into statements. Each needs a receipt: `doc_cite`, a `doc_lookup` receipt or a `kg_chain` hop.
2. A table value: `doc_lookup` with the conditions. `ambiguous` means ask for the missing condition; `no_match` means the table does
   not print it: never interpolate. `doc_table_check` the table you relied on.
3. "What rule applies to this part": `kg_chain` from the element. When `answerable` is false, say what is missing and give no value.
4. Carry each limit into the view next to its statement: the condition, the revision, "unreviewed", "proposed", "read in".

## When the record is silent

Say "the record does not say", name what would settle it (a document not held, a condition a person answers, a review), and stop.
General knowledge, if you add it at all, is labelled as such and kept apart from what the record says.

## Check before you finish

- Every statement has a receipt, and its standing, applies, governs and current limits travel with it.
- Nothing unreviewed, interpreted or proposed is stated as fact; every silent point is said to be silent.
- `doc_table_check` holds on each table cited; `kg_issues` shows nothing the view rests on as not held or superseded.
