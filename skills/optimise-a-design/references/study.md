# The optimisation study

A study is plain JSON (`mtstudio/optimization/study.py`), kept per model and run in the Optimise workspace. In the Chat,
`propose_optimisation` builds one from a short request and checks it against the real model. Nothing is saved or run by the tool:
the person saves it with a button.

## What propose_optimisation takes

| Field | What it is |
|---|---|
| `variables` | `[{parameter, low, high}]` or `[{parameter, percent}]`: a parameter name as the model spells it, its range in the parameter's own unit (mm for a Length). With no range, the model's domain is used when it is narrow, and half to one and a half of the default when it is wide. A range outside the domain is cut to it, and a note says so. |
| `objectives` | `[{response, goal}]`, where `goal` is `min`, `max` or `target` (with `value` and an optional `unit`: come as close as possible to it). |
| `constraints` | `[{response, op, value, unit}]`, where `op` is `<=`, `>=` or `=` (with `tolerance`). With `unit` (mm, cm, g, kg, cm3, l, mm2 ...) the value is as written; without it, in the response's SI unit. |
| `method` | `auto` (default: chosen after the DOE), `doe` (a design of experiments only), `nsga2`, `simplex`, `cmaes`, `gradient`, `surface`. |
| `derived` | `[{name, expression}]`: a calculated response from responses and variables, with `+ - * / ** %`, `sqrt`, `min`, `max`, `pi`. |
| `evaluations` | About how many designs in total (default 100, at most 2000). About 20 % go to the DOE (8 to 40 designs); the rest go to the optimiser. With `method` `doe`, all go to the DOE. |

When a name is wrong, the result lists the problems and the valid parameter and response names. Call it again corrected.

## The optimise tools (a design agent or an outside agent)

A design agent or an outside (MCP) agent uses the optimise tools: `optimise_describe` (parameters with their domains, responses,
checks), `optimise_setup` (checks and saves the study), `optimise_check` (builds the start design: seconds a design, whole-run
estimate), `optimise_start`, `optimise_status` (waits), `optimise_results` (the best designs for weights, with the room each limit has
left and range-end notes), `optimise_sensitivity`, `optimise_stop`. Setup, start and stop are proposals the person allows. Report the
result; never apply it.

## Responses (measured on the built solids)

| Response | Meaning |
|---|---|
| `volume_m3` | total solid volume |
| `mass_kg` | mass of the parts with a material (no material: 0) |
| `part_count` | number of solids |
| `size_x_m`, `size_y_m`, `size_z_m` | bounding box sizes |
| `com_x_m`, `com_y_m`, `com_z_m` | centre of mass (needs materials) |
| `surface_area_m2` | total surface area |
| `inertia_xx_kg_m2`, `inertia_yy_kg_m2`, `inertia_zz_kg_m2` | moments of inertia about the origin (needs materials) |
| `interference_count` | pairs of parts that overlap (slower) |
| `out_<port>` | a plain number the model hands out on a top-level output port |
| `chk_<check>__<quantity>` | a number from one of the Studio's checks (structure, flight, motion, strength, cost), run on each design's build; each adds the check's time to every design. `optimise_describe` lists them with their units and seconds |

A check response is slower than geometry: use one only when the goal needs it, and use a derived proxy (a plate's bending stiffness
grows with `width * thickness ** 3`) when a rough answer will do.

## DOE and optimisers

- DOE methods: `latin_hypercube` (the default, 20 designs), `sobol`, `halton`, `random`, `full_factorial`, `central_composite`
  (the last two set their own size and grow fast with the number of variables).
- Algorithms: `auto`, `nsga2` (several objectives, a Pareto front; population of at least 4), `simplex`, `cmaes` and `slsqp` (one
  objective only), `surrogate` (fits a response surface and builds where it expects the most gain), `random_search`, and `none` (a DOE only).
- Variable kinds: a range, `int` (whole numbers), `set` with `values` (only those values), and `choice` with `options` naming the
  model's configurations (target `configuration`).
- The sensitivity chart ranks each variable by the share of the response's spread it explains, with DOE designs only by default:
  the optimiser's designs crowd around the optimum and hide the rest of the range. A share under about 5 % is "no clear effect".
  "Goes up and down" means the effect is not monotonic: read the curve, do not quote a direction.
- Response surface: a fitted prediction. Check a promising point by building it (Check on the real model), which adds it to the run
  as a verify design.

## Worked study: the hanger plate (examples/hanger_plate.mt)

The person wants "the lightest hanger plate that is still stiff enough". The Brief says it is 150 mm long (the frame), at most 65 mm
wide, and at least 5 mm thick, and the hole fits M8 bolts (protected).

    propose_optimisation {
      "name": "Lighter hanger plate",
      "variables": [{"parameter": "thickness", "low": 5, "high": 12}, {"parameter": "width", "low": 40, "high": 70}],
      "objectives": [{"response": "mass_kg", "goal": "min"}, {"response": "stiffness", "goal": "max"}],
      "constraints": [{"response": "size_y_m", "op": "<=", "value": 0.065}],
      "derived": [{"name": "stiffness", "expression": "width * thickness ** 3"}],
      "evaluations": 100}

This gives 20 Latin hypercube designs, then 80 by the optimiser that `auto` picks after them: NSGA-II, because there are two objectives. Length is not a variable, because a must fixes
it. The 5 mm must is the low end of thickness rather than a constraint, because no design should be built below it. The width must
is a constraint, because the range goes past it on purpose: designs above 65 mm show as infeasible, and the front shows what the limit
costs.

How to read it, in words for the person: "Thickness explains most of both mass and stiffness, and width little. On the front, going
from 8 to 6 mm saves about a quarter of the mass and costs about 58 % of the stiffness (both read from the study's measured points). Which do you want?"
Then build the chosen point, check the Brief, and propose `thickness 8 -> 6 mm`.
