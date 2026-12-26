MT ThickenSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Turns a surface into a solid of constant thickness: the surface is moved along its normal by the thickness (side normal), against it (reverse), or half the thickness each way (both). Use it for the skin of a formed sheet, a mould wall or a coating. Works on a filled surface, a bilinear patch, an extruded surface or a planar face. By default the surface moves along its normal; give a direction (dx, dy, dz) and it moves straight that way instead, so a skin can be thickened downwards and keep vertical edges. more thickens further surfaces the same way and joins them all into one solid. For a wall that changes, give places (at) and the thickness at each (thicknesses, in the same order): it changes smoothly between them and thickness is not used. operation new (the default) makes a separate body; join fuses the thickened skin with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to create a solid of constant thickness from a surface, moving it along its normal."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Surface surface required;
    parameter Length thickness domain [0.00001 m,10 m] default 1 mm;
    parameter String side domain ["normal", "reverse", "both"] default "normal";
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
    parameter List<Surface> more default [];
    parameter List<Point> at default [];
    parameter List<Length> thicknesses default [];
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  steps {
    operation thickenSurface;
  }
}
