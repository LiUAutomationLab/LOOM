MT MyFuselage {
  descriptor { usage Template; }
  naturalLanguage { summary "My fuselage, built step by step in the LOOM fuselage tutorials."; }
  methodSignature {
    input Length length source configuration.length;
    input Length radius source configuration.radius;
    input Length noseLength source configuration.noseLength;
    input Length tailLength source configuration.tailLength;
    input Length tailRadius source configuration.tailRadius;
    input Length tailUpsweep source configuration.tailUpsweep;
    output List<SplineCurve> uppers source algorithm.uppers;
    output List<SplineCurve> lowers source algorithm.lowers;

    output Solid solid source algorithm.volume.solid;
    output List<Surface> skin source algorithm.skin;
    output List<Length> positions source algorithm.positions;
    output List<Length> radii source algorithm.radii;
    output List<Length> heights source algorithm.heights;
    
  }
  configuration {
    parameter Length length domain [1 m, 100 m] default 12 m;
    parameter Length radius domain [0.1 m, 10 m] default 1 m;
    parameter Length noseLength domain [0.1 m, 50 m] default 2.5 m;
    parameter Length tailLength domain [0.1 m, 50 m] default 4 m;
    parameter Length tailRadius domain [0.01 m, 10 m] default 0.2 m;
    parameter Length tailUpsweep domain [-5 m, 5 m] default 0.6 m;
}
  algorithm {

     // The cabin needs some length left between the nose and the tail.
    check inputs.noseLength + inputs.tailLength < inputs.length;
    let Length noseRadius = 0.25 * inputs.radius;
    
    // The four sections, nose first: where each is along X, its radius,
    // and the height of its centre.
    let List<Length> positions = [0 m, inputs.noseLength, inputs.length - inputs.tailLength, inputs.length];
    let List<Length> radii = [noseRadius, inputs.radius, inputs.radius, inputs.tailRadius];
    let List<Length> heights = [0 m, 0 m, 0 m, inputs.tailUpsweep];

    let List<SplineCurve> uppers = [];
    let List<SplineCurve> lowers = [];
    for each i in range(4) {
     module FuselageTutorial.CircleSection section;
     section.x = positions[i];
     section.radius = radii[i];
     section.height = heights[i];
     append section.upper to uppers;
     append section.lower to lowers;
    
    }
  // Skin: an upper and a lower ruled face between neighbouring sections.
    let List<Surface> skin = [];
    for each i in range(3) {
      module Geometry.Surfaces.RuledSplineSurface top;
      top.first = uppers[i];
      top.second = uppers[i + 1];
      module Geometry.Surfaces.RuledSplineSurface bottom;
      bottom.first = lowers[i];
      bottom.second = lowers[i + 1];
      append top.surface to skin;
      append bottom.surface to skin;
    }

    // Caps: both arcs run left to right, so one is read backwards to close
    // the loop. Nose and tail face opposite ways.
    module Geometry.Surfaces.PlanarSplineFace noseCap;
    noseCap.boundaryCurves = [uppers[0], lowers[0]];
    noseCap.reversed = [false, true];
    module Geometry.Surfaces.PlanarSplineFace tailCap;
    tailCap.boundaryCurves = [uppers[3], lowers[3]];
    tailCap.reversed = [true, false];
    append noseCap.surface to skin;
    append tailCap.surface to skin;

    // Sew the eight faces into one solid.
    module Geometry.Solids.ClosedSurfaceSolid volume;
    volume.surfaces = skin;
    outputs.skin.visibility = true;
    outputs.solid.visibility = false;
  }

  
  annotation {




    diagram {
    
      place "body:@inputs" x 0 y 0;
      place "body:@outputs" x 653.9514696707342 y 41.541426874485595;
      place "body:algorithm.centre" x 0 y 89;
      place "body:algorithm.lower" x 400 y 89;
      place "body:algorithm.plane" x 200 y 0;
      place "body:algorithm.upper" x 400 y 0;
    
      place "body:algorithm.newRuledSplineSurface" x 229.60102463984018 y 234.03127197533524;
    
      place "implementation:body:@inputs" x 0 y 0;
      place "implementation:body:@outputs" x 320 y 0;
    }
  }
}