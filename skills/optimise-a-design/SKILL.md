---
name: optimise-a-design
description: Set up, read and hand back an optimisation the way an engineer would - variables, objectives and limits taken from the requirements (the Brief, /goal) with ranges the model builds across, a design of experiments first to find which variables matter, then the optimiser on those; read the Pareto front and the sensitivity, check the chosen design on the real model, and propose it, never apply it. Use when the person asks to optimise, to find the lightest, cheapest or best design, to trade one quantity against another, or to run or read a DOE, a Pareto front or a sensitivity chart. Not for one change to a value (model-editing) or for writing the requirements themselves (requirements-from-a-brief).
when: [optimise, optimize, optimisation, optimization, optimiser, optimizer, doe, design of experiments, pareto, pareto front, sensitivity, trade off, best design, lightest design, cheapest design, minimise, minimize, maximise, maximize, design variables, objective, objectives, lightest, lowest mass]
says: [matter most, as low as possible, as light as possible, least mass, least weight, least material, still passes]
tools: [draft.state, draft.try_parameter, draft.flex, draft.measure, draft.verify, project.rules, skill.read, optimise.describe, optimise.setup, optimise.check, optimise.start, optimise.status, optimise.results, optimise.sensitivity, optimise.stop]
checks: [model.builds, geometry.mass.mass]
uses: [requirements-from-a-brief, working-with-the-designer]
---
# Optimising a design

An optimiser answers exactly the question it is asked. Most bad studies ask the wrong one: variables the model cannot build across,
an objective nobody wanted, a limit left out so the "best" design breaks a requirement.

## The method

1. **Take the question from the requirements.** The objective is what the person wants less or more of: mass, size, cost. The
   limits are every must the variables can move: the Brief's rows, or `/goal` for a limit stated in words (requirements-from-a-brief).
   A should can be a second objective. If no objective is stated and the Brief has none, ask ONE question: what should it be best at?
2. **Choose few, real variables.** Use 2-5 parameters that drive the shape (`draft_state`). A size typed into a step is made a
   parameter first (model-editing). Never vary a protected value (`project.rules`), a cited value, or a size a must fixes. Each
   range comes from the design (about half to one and a half of today), inside the parameter's domain. Flex the model at both ends
   of each range (`draft_flex` with `values` the two ends): a model that breaks at a range end fills the study with failed designs.
3. **Spell names exactly.** Parameter names as the tool results spell them, ranges in the parameter's unit. Responses by name:
   `mass_kg`, `volume_m3`, `size_x_m`, or a check's number (`chk_structure_frame__...`, as `optimise_describe` lists them). Give a
   limit its unit (`65` with `mm`), or write it in SI (0.065). A quantity that is not a response becomes a derived one
   (`width * thickness ** 3`). Mass needs a material on the part, or it is 0.
4. **Run the DOE first.** Run a design of experiments (Latin hypercube, 20 or more designs) before any optimiser. Its sensitivity
   chart shows which variables matter. A variable with no clear effect is fixed and dropped. A response that goes up and down needs
   more designs, not a straight line through them.
5. **Then optimise** the variables that matter. Automatic picks for you; otherwise NSGA-II for two or more objectives, simplex or
   CMA-ES for one, the response surface when a design is slow. Set a budget the person can wait for (`optimise_check` says how long
   a design takes): each design is a full build.
6. **Read the result.** The Pareto front holds the designs that no other design beats on every objective. The person chooses where
   on it; you state the trade ("each 10 g saved costs 4 % of stiffness"). Only feasible designs count. A best design at the edge of
   a range means the range was too narrow: say so and propose a wider one.
7. **Check and propose.** Build the chosen design on the real model, not the surface's prediction. Run `model.builds` and the Brief,
   then propose the values old -> new, what improved, and what it cost. Never apply it: "Apply to model" is the person's click, and it
   gives an unsaved draft.

## Where it runs

In the Chat, `propose_optimisation` sets up the study (with `method`: auto, doe, nsga2, simplex, cmaes, gradient, surface). It checks
every name and range; when one is wrong it returns the valid names, so call it again corrected. The person saves the study and runs
it in the Optimise workspace.

A design agent or an outside (MCP) agent calls `optimise_describe`, `optimise_setup`, `optimise_check`, `optimise_start`,
`optimise_status`, then `optimise_results` and `optimise_sensitivity`. Report the result; never apply it.

The study format, every response, what each optimise tool does, and a worked study are in `skill_read optimise-a-design` with `reference=study`.

## Mistakes seen

- Minimising mass with no limit: the "best" design is the thinnest one that still builds.
- Saying a study was saved or run, or applying the winner.

## Check before you finish

- Every objective and limit traces to a requirement or to the person's words, and a missing objective got one question.
- The variables are parameters, not protected, each range inside its domain, and the model held at both range ends (`draft_flex`).
- `propose_optimisation` returned ok with no problems, or the study's names match `draft_state` exactly.
- `optimise_check` ran before a long run, and the run's size fits the time the person has.
- The chosen design was built: `model.builds` and `geometry.mass` (`draft_measure` in a run, `measure` in the Chat), and the
  Brief (`draft_verify`; a person runs `/check brief`).
- Your answer proposes the values and the trade, and applies nothing.
