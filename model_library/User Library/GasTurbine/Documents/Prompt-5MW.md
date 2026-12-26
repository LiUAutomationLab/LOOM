# Prompt: a 5 MW gas turbine

A prompt to give an AI model, saved on 16 December 2026. **It has not been run, and the GasTurbine in this folder was not made from it**: that
is a larger machine of about 50 MW, with 14 compressor and 4 turbine stages, built from another brief (see the [specification](Specification.md)).
The starting numbers below have not been checked either; the prompt asks for that first.

## The prompt

Design and build a 5 MW single-shaft industrial gas turbine as a detailed, parametric assembly. Make it an original design; do not copy a real product. Units are mm unless stated.

### Starting point (check it first, and correct it if the numbers do not close)

- Air flow 20 kg/s, pressure ratio 12, turbine inlet 1400 K, 15,000 rpm.
- Compressor: 12 axial stages, mean diameter about 340, blade height about 112 at the inlet and 22 at the exit.
- Turbine: 3 axial stages, mean diameter about 500, blade height about 30 at the inlet and 125 at the exit.

### Work in this order. Finish and check each stage before the next. Do not wait for me between stages.

1. Calculations: heat cycle, flow path, velocity triangles and blade counts for every stage. Save them in a document. All later sizes come from these parameters.
2. Layout: a full-length cross-section with the flow path, shaft, bearings and casings.
3. Rotor: discs held by a central tie bolt, with toothed couplings between the discs, and an output flange at the compressor end.
4. Compressor: twisted airfoil blades with dovetail roots, stator vanes, and adjustable vanes for the inlet and first three stages, with their levers and rings.
5. Combustor: annular, with inner and outer liners, cooling holes, 18 burners, igniters and a fuel manifold.
6. Turbine: twisted blades with fir-tree roots, nozzle vanes, shroud segments, and cooling passages in the first stage.
7. Casings and bearings: casings split at the horizontal joint with flanges and bolts, inlet, exhaust diffuser, two tilting-pad journal bearings, one thrust bearing and shaft seals.
8. Outside: base frame, supports that allow heat growth, oil and fuel pipes, sensors, wiring harness and lifting points.

### Detail rules

- Model one blade of each row accurately, then repeat it around the disc.
- Use real fasteners, fillets, chamfers, seals and running clearances. Leave no floating or placeholder parts.
- Give every part a name, a material suited to its temperature, and a reason for its main size.

### Check after every stage

- No interference, including through one full turn of the rotor. Report the smallest running clearance in each row.
- Blade heights and flow areas match the calculations.
- Hand calculations for disc stress, blade root stress and heat growth, with the safety factors.
- Every part can be assembled, in a stated order.

### Finish with

- Parts list with masses, section view, exploded view, and drawings of the rotor assembly, one compressor blade and one turbine blade.
- An honest list of what is calculated, what is assumed, and what would still need flow, stress, vibration or physical testing.

Never report a check as passed if you did not run it.
