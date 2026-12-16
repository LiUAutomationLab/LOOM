# GasTurbine

A single-shaft industrial gas turbine of about 50 MW, written in MT. Every stage of the compressor and the turbine is drawn
in detail: blade roots, platforms, slots, hooks, seals, and cooling holes in the first two turbine stages. The burners, bearings, casings and piping are simpler.

**A study model of our own design**, sized from public figures and our own gas path calculation. It is not certified and cannot be built from.
The [specification](Docs/Specification.md) says which numbers are public, calculated or assumed, and the [breakdown](Docs/Breakdown.md) says how detailed
each section is and what is missing.

![The casing fades away over the compressor, the burners and the combustor](Pictures/02-casing-fades-away.jpg)

**It is a heavy model.** The first opening took 3 minutes and 8.5 GB of memory on our workstation, and 30 seconds after that. A computer with
16 GB should manage that. Changing a parameter took about a minute and up to 31 GB, so have 32 GB or more for that, and make one change at a time: a second change
right after opening the casing froze the page. To only look at it, use the [web page](https://liuautomationlab.github.io/LOOM/#GasTurbine).

Open `GasTurbine.mt`. Set `casing` to `open` to lift the upper half off, and change `rotorAngle` to turn the rotor. It opens with only some
of the blades drawn, to keep the page quick: every eighth with the casing closed, every fourth with it open. Setting `rows` to `all` draws all 4,198 parts and
15 million triangles, which blanks the page.

| | |
|---|---|
| ![](Pictures/01-whole-machine.jpg)<br>The whole machine on its frame | ![](Pictures/03-section.jpg)<br>Cut lengthwise, with the rotor left whole |
| ![](Pictures/04-upper-half-off.jpg)<br>The upper half lifted off | ![](Pictures/05-rotor.jpg)<br>The rotor: 14 compressor and 4 turbine stages |
| ![](Pictures/06-compressor-inlet.jpg)<br>Inlet guide vanes and the first compressor rows | ![](Pictures/07-compressor-stage-1.jpg)<br>Compressor stage 1 and its turning vanes |
| ![](Pictures/08-turbine-blade-roots.jpg)<br>Turbine blades in their fir-tree slots | ![](Pictures/09-inside-a-cooled-blade.jpg)<br>A cooled blade: whole, see-through and cut open |
| ![](Pictures/10-combustor-and-turbine.jpg)<br>Combustor, burners and turbine, cut | ![](Pictures/11-compressor-roots.jpg)<br>Compressor blades and vanes hooked into their grooves, with a bleed slot at each end |
| ![](Pictures/12-turbine-stages.jpg)<br>The four turbine stages, cut | |

The pictures are drawn from the model's own geometry with every blade shown, by a separate program, not in the app.
