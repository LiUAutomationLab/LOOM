MT ExplodeSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Exploded view of one part: moves it away from the explosion centre by factor times its distance from it. The distance is measured from centre to the middle of the part's bounding box. direction radial moves it straight away from the centre; x, y or z moves it along that axis only (the other parts of the line are kept), which makes a layered or in-line explosion. Factor 0 leaves the part where it is and 1 doubles its distance, so factor is the one number to drive to open and close an assembly. The part keeps its material, properties and sheet-metal data. direction vector moves the part its own way (dx, dy, dz) by its own distance instead of by factor. step puts the part in an ordered explosion (1 moves first, then 2, ...) and progress says how far it has run: a part of step n is not moved at progress n - 1 or less, fully at n, part way between, so one parameter plays the explosion step by step. step 0 (the default) is always moved in full. Exploded Trail draws the line each part travels. turn also turns the part in its step, about the axis (turnNx, turnNy, turnNz) through its middle once moved, as an explode step that rotates a part (a lid swung open, a pin turned out); it runs with the step's progress too."; useWhen "Use it to move a single part away from a centre for an exploded view; for a list of parts use ExplodeSolids."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point centre required;
    parameter Real factor domain [-10,10] default 0.5;
    parameter String direction domain ["radial", "x", "y", "z", "vector"] default "radial";
    parameter Real dx default 0; parameter Real dy default 0; parameter Real dz default 1;
    parameter Length distance default 0 m;
    parameter Boolean shown default true;
    parameter Boolean trail default true;
    parameter Integer step default 0;
    parameter Real progress default 1000;
    parameter Angle turn domain [-360 deg,360 deg] default 0 deg;
    parameter Real turnNx default 0; parameter Real turnNy default 0; parameter Real turnNz default 1;
  }
  algorithm {
    operation explodeSolid;
  }
}
