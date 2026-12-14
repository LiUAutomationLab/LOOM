MT LipOnRim {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A lip or a groove that follows the rim face of a shelled body, whatever its outline (rounded, L-shaped, any polygon): at is a point on the flat rim face. kind lip stands a wall height up from the rim, width wide, along its inside edge (side inside: the rim's opening) or its outside edge (side outside); it starts 1% of its height inside the rim so no coplanar faces remain. kind groove cuts the same strip height down into the rim, clearance wider on the wall side so the mating lip goes in. Corners of the outline stay sharp. For a plain rectangle anywhere on a face use Lip and Groove."; useWhen "Add a lip or groove to the flat rim of a shelled body with any outline, unlike Lip which needs a flat face."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String kind domain ["lip", "groove"] default "lip";
    parameter String side domain ["inside", "outside"] default "inside";
    parameter Length width domain [0.000001 m,1 m] default 1.2 mm;
    parameter Length height domain [0.000001 m,1 m] default 2 mm;
    parameter Length clearance domain [0 m,0.01 m] default 0.1 mm;
  }
  algorithm {
    operation lipOnRim;
  }
}
