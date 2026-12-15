---
name: requirements-from-a-brief
description: Turn a brief, a document or one sentence into measurable requirements - each a quantity with a limit and its unit, must or should, and the evaluator that tests it - so a design can be checked rather than argued about; a need with no number becomes a stated assumption or one question, never a guessed limit. Use when a task gives a design brief, a customer need, a specification or a document to design to, or asks for requirements, goals or acceptance criteria. Not for checking a finished part against a description (check-against-description) or writing one part's design intent (design-intent).
when: [design brief, customer brief, this brief, the brief says, from the brief, measurable requirements, list the requirements, write the requirements, specification, acceptance criteria, set goals, set a goal, list of requirements, write requirements]
says: [should we require, as limits, must and should, requirements from]
tools: [doc.find, doc.lookup, doc.to_brief, project.rules, eval.list, draft.verify, skill.read]
checks: [geometry.mass.mass, part.shape.size_short, cost.material.material_cost]
kinds: [document]
---
# Requirements from a brief

A requirement is only useful if the Studio can measure it: a quantity, a comparison, a limit with its unit, and the evaluator that
returns that quantity. A brief is written in a customer's words; this is the translation, and it is the person who agrees the result.

## The method

1. **Read all of it.** A brief or a sentence: the words given. A document in the project: `doc_find`, `doc_lookup` for the clause;
   `doc.to_brief` puts a document's own requirement table into the Brief as proposed rows that cite it.
2. **One need, one row.** Split "light and stiff" into two. Merge repeats. Keep the person's number and unit as written.
3. **Make each measurable**: quantity, comparison, limit and unit, written as a sentence `/goal` reads, such as "mass at most
   0.5 kg", "thickness at least 4 mm", "length at most 120 mm", "holes = 4", "material cost under 3 USD", "between 40 mm and 60 mm".
   Words for "no more than" (at most), "under", "at least", "more than", "between".
4. **Must or should.** Must: stated as required (must, shall, has to, no more than, needs). Should: preferred (ideally, preferably,
   if possible, nice to have): write "ideally" in its sentence so `/goal` keeps it a should.
5. **The evaluator that tests it** (`eval_list` for the rest):

   | Need | Evaluator.quantity |
   |---|---|
   | mass, weight | geometry.mass.mass (needs a material) |
   | volume; height (z) | geometry.mass.volume; geometry.mass.size_z |
   | thickness, width, length (shortest, middle, longest side) | part.shape.size_short, size_mid, size_long |
   | holes, separate bodies | part.shape.holes, part.shape.bodies |
   | material cost | cost.material.material_cost |
   | strength, deflection | structure.frame.safety_factor, max_deflection (with the load stated) |
   | must not clash; stands up | geometry.interference.interference_count; geometry.stability.upright |
   | a named size of the model | model.parameter.value of that parameter |

6. **No number, no limit.** "Strong enough for the shelf", "looks good", "easy to fit": do not invent a figure. Make it measurable with
   a stated assumption (a 20 kg load, safety factor at least 2) or ask one question (skill working-with-the-designer); otherwise list it
   as a note that has no check yet.
7. **Conflicts and gaps.** Two limits that cannot both hold, a must with no unit, a size with no tolerance where it mates: say so.
8. **Hand them over; never agree them yourself.** Each sentence can go into the Brief with `/goal <sentence>`, which the person accepts
   with a click; `doc.to_brief` for a document; the Brief page for the rest. A run started with that requirement as its Goal stops
   when it passes.

## How to write the list

One line per requirement, the sentence first, then priority and check:

    mass at most 0.5 kg: must, geometry.mass.mass
    material cost under 3 USD, ideally: should, cost.material.material_cost
    note: carries the shelf (no load given: ask, or assume 20 kg with safety factor at least 2)

## Check before you finish

- Every row has a number AND a unit (or is a count), a comparison, must or should, and an evaluator that exists (`eval_list`).
- Nothing the brief did not say was turned into a limit without being marked as an assumption.
- In a project, `/check brief` (a person) or `draft_verify` (a run) measures the rows the person accepted.
