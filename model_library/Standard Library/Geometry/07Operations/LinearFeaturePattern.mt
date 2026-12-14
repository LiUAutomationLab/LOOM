MT LinearFeaturePattern {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A row of copies of a feature on its own body: feature is the result of a cut, hole, boss (a Union that added material) or fillet (for example feature = slot1.solid), and it is made count times in all (the feature itself is the first), spacing apart along the direction (nx, ny, nz). Cuts cut the moved tool and Hole wizard holes stay real holes with their notes and records; a mirrored or patterned feature is copied with all its copies. Use it for a row of holes, slots or ribs on one part; Linear pattern (LinearPattern) copies whole solids instead. The output takes the place of the feature's result. count2 above 1 adds a second direction (nx2, ny2, nz2, spacing2 apart): a grid of count x count2 copies of the feature. skip lists instance numbers to leave out (the feature itself is 0 and stays; a row is 1, 2, ...; a grid is numbered row by row, row x count + column). seedOnly (with count2 above 1) patterns only the feature itself in the second direction, not the copies of the first: a row and a column instead of a full grid. The direction can also come from geometry: directionFrom plane normal (the normal of plane) or line or edge (axis, or a click on a straight edge or a round face: axisAt on axisSolid); reverse turns it the other way. features lists more features of the same body (each leading to the last), copied with feature in every instance. upToAt (one point) works the spacing out so the last instance of the first direction reaches it, measured along the direction from the feature's place (a hole's point, the middle of a cut). spacingIncrement makes each next gap that much longer (Vary instance): instance i lies at i * spacing + increment * i * (i - 1) / 2."; useWhen "Use it to repeat a single cut, hole, or boss in a straight row with constant spacing."; }
  methodSignature {
    value Solid feature source configuration.feature;
    value Real nx source configuration.nx;
    value Real ny source configuration.ny;
    value Real nz source configuration.nz;
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid feature required;
    parameter Real nx default 1; parameter Real ny default 0; parameter Real nz default 0;
    parameter String directionFrom domain ["xyz", "plane normal", "line or edge"] default "xyz";
    parameter Plane plane optional;
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter Boolean reverse default false;
    parameter Length spacing domain [-1000 m,1000 m] default 20 mm;
    parameter Integer count domain [1,512] default 3;
    parameter Real nx2 default 0; parameter Real ny2 default 1; parameter Real nz2 default 0;
    parameter Length spacing2 domain [-1000 m,1000 m] default 20 mm;
    parameter Integer count2 domain [1,256] default 1;
    parameter List<Integer> skip default [];
    parameter Boolean seedOnly default false;
    parameter List<Solid> features default [];
    parameter List<Point> upToAt default [];
    parameter Length spacingIncrement domain [-1000 m,1000 m] default 0 mm;
  }
  algorithm {
    operation linearFeaturePattern;
  }
}
