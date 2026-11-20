MT NoseShape {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Circular nose section at a distance s behind the nose tip. With xi = s / noseLength, the radius blends an ellipse (bluntness 1) and a parabola (bluntness 0), both tangent to the cabin at xi = 1, and the section centre drops by droop at the tip. Behind the nose (s >= noseLength) the section is the cabin circle."; }
  methodSignature {
    input Length s source configuration.s;
    input Length noseLength source configuration.noseLength;
    input Length radius source configuration.radius;
    input Real bluntness source configuration.bluntness;
    input Length droop source configuration.droop;
    output Length sectionRadius source algorithm.sectionRadius;
    output Length centerZ source algorithm.centerZ;
    output Real xi source algorithm.xi;
  }
  configuration {
    parameter Length s default 1 m;
    parameter Length noseLength domain [0.5 m,30 m] default 4 m;
    parameter Length radius domain [0.2 m,10 m] default 1.5 m;
    parameter Real bluntness domain [0,1] default 0.5;
    parameter Length droop domain [-5 m,5 m] default 0.3 m;
  }
  algorithm {
    check inputs.s >= 0 m;
    let Real xi = if inputs.s < inputs.noseLength then inputs.s / inputs.noseLength else 1;
    // Ellipse: sqrt(xi (2 - xi)). Parabola: xi (2 - xi). Both reach 1 with zero slope at xi = 1.
    let Real parabola = xi * (2 - xi);
    module Collections.Math.SquareRootReal ellipse;
    ellipse.value = parabola;
    let Real shape = inputs.bluntness * ellipse.root + (1 - inputs.bluntness) * parabola;
    let Length sectionRadius = inputs.radius * shape;
    let Length centerZ = -inputs.droop * (1 - xi) * (1 - xi);
  }
}
