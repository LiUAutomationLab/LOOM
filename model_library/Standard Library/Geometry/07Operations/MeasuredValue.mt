MT MeasuredValue {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A size read from the model as it is built, for later steps to use, and kept on the model as a reference dimension. One pick gives its length, area or radius; a body gives its volume, area and mass (kilograms, when it has a material); two picks, on one body or on two, give the distance and angle between them. It follows the model and changes nothing. A reading the pick does not have (the area of an edge) has no value."; }
  outputs {
    output Point start;
    output Point end;
    output Length distance;
    output Length length;
    output Area area;
    output Volume volume;
    output Real mass;
    output Angle angle;
    output Length radius;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at default [];
    parameter String of domain ["body", "face", "edge", "corner"] default "face";
    parameter Solid other optional;
    parameter List<Point> otherAt default [];
    parameter String otherOf domain ["body", "face", "edge", "corner"] default "face";
    parameter String how domain ["shortest", "centres", "along x", "along y", "along z"] default "shortest";
  }
  steps {
    operation measuredValue;
  }
}
