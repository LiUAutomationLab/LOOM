MT AxisThroughRound {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The axis of a round face of a solid (a cylinder, a cone, a torus, a sphere, or any turned surface), as long as the face, for joints, patterns, Revolve and Rotate: at is a point on the face (pick it in the 3D view). radius is the face radius (a cone at its reference circle, a torus at its centre circle). startNear starts the line at the end nearest that point (a point at a hole's opening: a screw's head goes there and its shank runs into the hole, as IsoScrew and IsoHexBolt read their axis); flip turns it round; standOff starts the line that far out beyond the end (a screw's head then bears on the parts clamped on top of the hole's face)."; useWhen "Pick it to get the axis and radius of a specific round face, using a point on that face to identify it."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value List<Point> at source configuration.at;
    value Point startNear source configuration.startNear optional;
    value Boolean flip source configuration.flip;
    value Length standOff source configuration.standOff;
    output Line axis;
    output Length radius;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Point startNear optional;
    parameter Boolean flip default false;
    parameter Length standOff domain [0 m,1 m] default 0 m;
  }
  algorithm {
    operation axisThroughRound;
  }
}
