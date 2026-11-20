MT Truss {
  descriptor { version "0.15"; usage Template; }
  naturalLanguage { summary "B2 truss: declared MT components connected through readable algorithm bindings. Open MovePoints to inspect the ordered point loop."; }
  methodSignature {
    input Line baseline source configuration.baseline;
    input Integer runCount source configuration.runCount;
    input Length height source configuration.height;
    input Length jointRadius source configuration.jointRadius;
    output List<Curve> beams source algorithm.beams.items;
    output List<Solid> joints source algorithm.jointSpheres.solids;
    output List<Point> jointCenters source algorithm.web.results;
  }
  configuration {
    parameter Line baseline default {startPoint:{coordinates:[0 m,0 m,0 m]},endPoint:{coordinates:[8 m,0 m,0 m]}};
    parameter Integer runCount domain [2,64] default 8;
    parameter Length height domain [0.001 m,1000 m] default 2 m;
    parameter Length jointRadius domain [0.000001 m,10 m] default 0.08 m;
  }

  algorithm {
    module Collections.Math.MultiplyInteger divisions;
    module Geometry.Curves.DivideLine divided;
    module Collections.Lists.DispatchPattern<Point> alternating;
    module Geometry.Points.MovePoints upper;
    module Collections.Lists.Interleave<Point> web;
    module Geometry.Curves.Polyline bottomBeam;
    module Geometry.Curves.Polyline topBeam;
    module Geometry.Curves.Polyline webBeam;
    module Geometry.Solids.SpheresAtPoints jointSpheres;
    module Collections.Lists.Pack3<Curve> beams;

    // Divide the supplied baseline into twice as many segments as runs.
    divisions.left = inputs.runCount;
    divisions.right = 2;
    divided.baseline = inputs.baseline;
    divided.divisions = divisions.product;

    // Keep alternating bottom points; lift the intervening points.
    alternating.items = divided.points;
    alternating.pattern = [true, false];
    upper.points = alternating.unmatched;
    upper.dz = inputs.height;

    // Weave the bottom and upper points into the web path.
    web.left = alternating.matched;
    web.right = upper.points;

    bottomBeam.points = alternating.matched;
    topBeam.points = upper.points;
    webBeam.points = web.results;
    jointSpheres.centers = web.results;
    jointSpheres.radius = inputs.jointRadius;

    // The list order is part of this component's explicit input bindings.
    beams.first = bottomBeam.curve;
    beams.second = topBeam.curve;
    beams.third = webBeam.curve;
  }
  annotation {























    diagram {

      place "body:algorithm.beams" x 2074.2741111606147 y -341.6790250426043;

      place "body:algorithm.jointSpheres" x 2153.8757671694584 y 335.46511758823397;

      place "body:algorithm.webBeam" x 1544.640088750794 y -380.60657221957695;

      place "body:algorithm.web" x 1272.5013647915482 y -112.8218291782738;

      place "body:algorithm.bottomBeam" x 1180.472833403627 y 484.3455616854667;

      place "body:algorithm.upper" x 969.1974608529723 y -302.0767322076813;

      place "body:algorithm.divisions" x -26.14089863413463 y 182.47010380332406;

      place "body:algorithm.divided" x 333.68695727490683 y 41.84092072854975;

      place "body:algorithm.alternating" x 590.4935058224664 y 335.2255916364167;

      place "body:algorithm.topBeam" x 1759.4399286742905 y 549.6019973305531;

      place "body:@inputs" x -478.31978602287165 y -116.51379403121234;
    }
  }
}
