MT OakTableTop {
  // A part of the TableAssembly: drawn with its underside on the ground, one corner at the origin.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A rectangular oak tabletop: a flat plate extruded upward by its thickness, with the places of the four legs under it and of a box and a cup on it."; }

  outputs {
    output Solid solid source steps.oak.solid;
    output Point leg1 source steps.leg1Place.point;
    output Point leg2 source steps.leg2Place.point;
    output Point leg3 source steps.leg3Place.point;
    output Point leg4 source steps.leg4Place.point;
    output Point box source steps.boxPlace.point;
    output Point cup source steps.cupPlace.point;
  }

  parameters {
    parameter Length length domain [0.1 m,10 m] default 1.6 m;
    parameter Length width domain [0.1 m,10 m] default 0.9 m;
    parameter Length thickness domain [0.01 m,0.5 m] default 0.04 m;
    parameter Length inset domain [0 m,1 m] default 0.08 m;
  }

  steps {
    module Geometry.Solids.PlanarQuadPlate plate;
    plate.ax = 0 m; plate.ay = 0 m; plate.az = 0 m;
    plate.bx = inputs.length; plate.by = 0 m; plate.bz = 0 m;
    plate.cx = inputs.length; plate.cy = inputs.width; plate.cz = 0 m;
    plate.dx = 0 m; plate.dy = inputs.width; plate.dz = 0 m;
    plate.thickness = inputs.thickness;

    module Geometry.Operations.AssignMaterial oak;
    oak.solid = plate.solid;
    oak.material = "Oak";

    // where the legs go: under the plate, inset from its corners
    module Geometry.Points.PointXYZ leg1Place;
    leg1Place.x = inputs.inset; leg1Place.y = inputs.inset; leg1Place.z = 0 m;
    module Geometry.Points.PointXYZ leg2Place;
    leg2Place.x = inputs.length - inputs.inset; leg2Place.y = inputs.inset; leg2Place.z = 0 m;
    module Geometry.Points.PointXYZ leg3Place;
    leg3Place.x = inputs.inset; leg3Place.y = inputs.width - inputs.inset; leg3Place.z = 0 m;
    module Geometry.Points.PointXYZ leg4Place;
    leg4Place.x = inputs.length - inputs.inset; leg4Place.y = inputs.width - inputs.inset; leg4Place.z = 0 m;

    // where the box and the cup stand: on the plate
    module Geometry.Points.PointXYZ boxPlace;
    boxPlace.x = 0.5 m; boxPlace.y = 0.3 m; boxPlace.z = inputs.thickness;
    module Geometry.Points.PointXYZ cupPlace;
    cupPlace.x = 1.1 m; cupPlace.y = 0.45 m; cupPlace.z = inputs.thickness;
  }
}
