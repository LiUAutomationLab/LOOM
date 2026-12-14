MT PlaneFromFace {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A reference plane on a flat face of a solid, so a sketch can sit on the face: solid is the part, at is a point on the face (pick it in the 3D view; Sketch > New sketch > Pick a face writes this for you). No numbers to work out, and the plane follows the face when the part changes. The normal is the face's outward normal (flip = true points it into the solid, so a positive extrude or offset goes into the material). The origin is the model origin projected onto the face's plane (origin projected origin), so on a level face the sketch coordinates read like the world X and Y; origin picked point puts it at the picked point instead. Sketch axes, the same rule as every plane: u is level (world Z crossed with the normal: on a face looking toward -Y, u = +X), v = normal x u (up the face on a sloped or upright face); on a face looking straight up u = +X, v = +Y, looking straight down u = +X, v = -Y. A curved face is refused. offset moves the plane that far along its normal (into the solid when negative): a sketch offset from the face, in one step."; useWhen "Use it to place a sketch on a specific flat face of a solid, picking a point on that face."; }
  methodSignature {
    values configuration;
    output Plane plane;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String origin domain ["projected origin", "picked point"] default "projected origin";
    parameter Boolean flip default false;
    parameter Length offset domain [-100 m,100 m] default 0 m;
  }
  algorithm {
    operation planeFromFace;
  }
}
