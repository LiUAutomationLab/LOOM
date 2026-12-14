MT Rib {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A thin wall (rib or web) grown from an open line between existing walls, with a thickness and depth: stiffeners for plastic and cast parts. side both (the default) centres the thickness on the path; first puts it all on the left of the path (seen from the plane normal), second on the right; for a rib in the plane, first is along the normal and second against it. draft leans the two long walls so the rib narrows away from the sketch plane (positive), keeping its thickness at the sketch; for a rib along the normal, not with extend."; useWhen "Add a stiffener between existing walls using an open line, unlike ExtrudeThin which needs a closed profile."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Curve path required;
    parameter Plane plane required;
    parameter Length thickness domain [0.000001 m,100 m] default 2 mm;
    parameter Length depth domain [-100 m,100 m] default 10 mm;
    parameter String direction domain ["normal", "in plane"] default "normal";
    parameter Boolean flip default false;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Boolean extend default false;
    parameter String side domain ["both", "first", "second"] default "both";
    parameter Angle draft domain [-89 deg,89 deg] default 0 deg;
  }
  algorithm {
    operation ribWall;
  }
}
