MT BasePlate {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native weldment base plate (a column's foot): a rectangle round the outline of the end face nearest the point at, overhang wider on every side and thickness thick, standing outside the end and joined to the member. holeDiameter cuts a bolt hole in each of its four corners, holeInset in from the plate's edges (0 means one and a half hole diameters); a holeDiameter of 0 leaves it plain. The member keeps its material and cut-list properties, adding a Base plate property."; useWhen "Use it to add a foot plate under a column end, sized by overhang and thickness."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at required;
    parameter Length thickness domain [0.001 m,0.1 m] default 0.01 m;
    parameter Length overhang domain [0 m,1 m] default 0.03 m;
    parameter Length holeDiameter domain [0 m,0.1 m] default 0.012 m;
    parameter Length holeInset domain [0 m,0.5 m] default 0 m;
  }
  algorithm {
    operation basePlate;
  }
}
