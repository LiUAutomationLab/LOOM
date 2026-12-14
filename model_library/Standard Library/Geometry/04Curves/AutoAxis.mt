MT AutoAxis {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "An axis worked out from whatever you pick on the solid, 1 or 2 picks (at): a round face (cylinder, cone, torus, sphere) gives its axis; a straight edge itself and a circular edge its axis; a flat face the axis square out of it at the pick, length long; two corners the line through them; two flat faces the line where they meet; a corner and a flat face the axis square to the face through the corner. method says which construction was used."; useWhen "Pick it to get an axis from a mixed selection of round faces, edges, or flat faces."; }
  methodSignature {
    values configuration;
    output Line axis;
    output String method;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length length domain [0.000001 m,100 m] default 50 mm;
  }
  algorithm {
    operation autoAxis;
  }
}
