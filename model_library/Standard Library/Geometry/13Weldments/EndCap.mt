MT EndCap {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Native weldment end cap: a plate closing the end of a member. The flat face nearest the point at is covered by a plate of that face's outer outline (a hollow tube's whole end, including the opening), thickness thick. direction outward stands the plate outside the end (the member gets longer), inward puts it inside the end (the member keeps its length) and internal sets it inset inside the end. offset pulls the plate's edge in from the member's outside edge (for example by the wall, so it sits in the bore). Works on mitred or square ends and keeps the member's material and cut-list properties, adding an End cap property. chamfer bevels the edges of the cap's outside face. offsetRatio gives the edge offset as a share of the member's wall instead (a hollow section: 0.5 sets the cap's edge half way across the wall). separate keeps the cap a body of its own (plate) beside the member, so it has its own line in the cut list and the parts list and the member is weighed without it, cut back where the cap takes its end; off joins the two into one solid. plateMaterial is the material of the plate (empty: that of the member)."; useWhen "Use it to close the end of a member with a plate, for a foot under a column use BasePlate."; }
  outputs {
    output Solid solid;
    output Solid plate;
  }
  parameters {
    parameter Solid solid required;
    parameter Point at required;
    parameter Length thickness domain [0.0005 m,0.1 m] default 0.005 m;
    parameter String direction domain ["outward", "inward", "internal"] default "outward";
    parameter Length offset domain [0 m,0.5 m] default 0 m;
    parameter Length inset domain [0 m,1 m] default 0 m;
    parameter Length chamfer domain [0 m,0.05 m] default 0 m;
    parameter Real offsetRatio domain [0,1] default 0;
    parameter Boolean separate default false;
    parameter String plateMaterial default "";
  }
  steps {
    operation endCap;
  }
}
