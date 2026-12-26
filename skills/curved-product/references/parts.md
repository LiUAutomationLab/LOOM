# From one form to its parts

## The order

1. Decide where the product opens while you draw the form: the parting line wants to run along the widest outline, seen the way the mould
   opens, so that both halves come free.
2. Keep the form in a file of its own when several parts share it. Each part takes the whole form and cuts away what is not its own.
3. Split first, wall second when the split leaves a flat open side: the rim then lies on the cut.
4. Wall on the uncut form first when the opening is small (a bottle, a nozzle).
5. Then openings and buttons: cut the same outline from the cover and from the button, and leave the gap on the button. `part_from_form`
   does both in one call: the form, the outline on a plane inside it, the wall, the gap and the body to cut the opening from.
6. Lip and groove on the rims, then ribs and screw posts, then small rounds on the edges a hand touches.

## Before the wall

Ask for `surface.radius`. The wall goes inward, so the tightest outside bend must be rounder than the wall is thick. Try the wall early, on
the bare form: a form that cannot take it has to change, and that is cheap only now.

## When the wall fails

- The message names a place and a radius: make the form rounder there, or the wall thinner.
- It names two faces that meet at a few degrees: they were meant to be one. Mend the sections so that the skin runs on, or put a clear edge
  there.
- Nothing named: cut the form where it will be cut anyway and wall the halves.
- Still no: make the skin as a surface, thicken that.

## Will it leave the mould

The parting line itself is a curve you can ask for: the line where the skin leans by nothing to the pull (`mt_find_class` "parting line").
`surface.draft` with `pull` along the opening. Skin without draft near the parting line is common on round forms: move the parting line, or
let the form lean there, or give the half a drafted wall
under the line where its lean runs out (`mt_find_class` "draft a curved wall") before the wall is made. Undercut skin needs a slide or another parting line; do not hide it, tell the person.
Once the halves have walls, ribs and bosses, `plastic.mould` gives the walls against the part's plastic rule, where it may sink, the ribs
against the wall and the parts that need a side action.

## A late change of shape

- "5 mm fuller here": push the finished body at that place (Flex, mode push), with a reach about as long as the bulge should be. Everything
  made after it follows: the cut, the wall, the texture.
- A straight handle that should curve: make it straight, then lay it along a curve (Flex, mode along).
- Grip texture comes last but one, before the wall: dots or ribs laid over the skin stay even on a curved form.
- For a large change, change the sections instead: a push is for the last few millimetres.

## A shell in two halves

For a product in two shells, part the whole closed form before it is hollowed: Case halves makes both walls, the lip, its groove and the gap
along the seam from one cut, so they fit where the seam is curved. Take the seam from the form: Draft curve at 0 finds the line where a mould can
open, Parting surface (across) makes the sheet. A lip added to two halves afterwards only follows a flat rim.

## Gaps

One gap all round a button or a cover, the same everywhere, reads as quality. Measure it at four places. Ask the person for the figure if
they gave none, and say what you took.
