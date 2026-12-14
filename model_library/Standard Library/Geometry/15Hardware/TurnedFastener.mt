MT TurnedFastener {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A turned fastener (rivet, collar, nut, bush, washer: anything that is a solid of revolution) from its outline: levels are the stations along the axis from its start, radii the outer radius at each (straight between neighbours; two stations at one level make a step), bore the diameter of a hole through its whole length (0: none), or innerLevels and innerRadii the outline of a hollow of its own (from the first level to the last) when the bore steps or widens. It starts at the point at and runs along dx, dy, dz. Threads and drive slots are not drawn; to match a measured part, give the outside of the fastener and a bore that makes the volume right."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point at required;
    parameter Real dx domain [-1,1] default 0;
    parameter Real dy domain [-1,1] default 0;
    parameter Real dz domain [-1,1] default 1;
    parameter List<Length> levels default [0 mm, 1 mm, 6 mm];
    parameter List<Length> radii default [3 mm, 2 mm, 2 mm];
    parameter Length bore domain [0 m,0.05 m] default 0 mm;
    parameter List<Length> innerLevels default [];
    parameter List<Length> innerRadii default [];
  }
  algorithm {
    operation turnedFastener;
  }
}
