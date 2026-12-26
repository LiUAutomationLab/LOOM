MT BarTape {
  // A part of the RoadBike: drawn in the Handlebar's own frame (the bar clamp centre on the origin, the bar across Y, x forward, z up),
  // on the same centre line as the bar, so it wraps the bar where the joint puts the bar.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "Cork bar tape, 2.5 mm thick over the 23.8 mm drop bar: on each side one wrap from the drop end up the drop, round the forward bend under the lever body and along the tops to the 31.8 mm clamp section, bent on the bar's own centre line and bend radius; and two bar-end plugs. width, reach and drop are the Handlebar's."; }

  outputs {
    output List<Solid> solids source steps.parts;
  }

  parameters {
    parameter Length width domain [0.36 m,0.46 m] default 0.42 m;
    parameter Length reach domain [0.06 m,0.1 m] default 0.08 m;
    parameter Length drop domain [0.11 m,0.14 m] default 0.125 m;
  }

  steps {
    let Length w = inputs.width * 0.5;
    let Length tapeDiameter = 0.0238 m + 0.005 m;
    let List<Solid> parts = [];
    for each s in [-1, 1] {
      // the bar's corner points on this side (Handlebar.mt): drop end, low bend, forward bend, the turn onto the tops
      module Geometry.Points.PointXYZ dropEnd;
      dropEnd.x = -0.02 m; dropEnd.y = s * w; dropEnd.z = 0 m - inputs.drop;
      module Geometry.Points.PointXYZ lowBend;
      lowBend.x = inputs.reach * 0.9; lowBend.y = s * w; lowBend.z = 0 m - inputs.drop * 0.8;
      // one wrap, as tape is wound: from the drop end up the drop, round the forward bend under the lever body, and along the tops
      // to the clamp section (the lever body in Handlebar.mt is cut to sit over it)
      module Geometry.Points.PointXYZ forwardBend;
      forwardBend.x = inputs.reach; forwardBend.y = s * w; forwardBend.z = 0 m;
      module Geometry.Points.PointXYZ topTurn;
      topTurn.x = 0 m; topTurn.y = s * (w - 0.05 m); topTurn.z = 0 m;
      module Geometry.Points.PointXYZ clampEdge;
      clampEdge.x = 0 m; clampEdge.y = s * 0.055 m; clampEdge.z = 0 m;
      module Geometry.Weldments.BentTube wrap;
      wrap.points = [dropEnd.point, lowBend.point, forwardBend.point, topTurn.point, clampEdge.point];
      wrap.diameter = tapeDiameter; wrap.wall = 0.0025 m; wrap.radius = 0.035 m; wrap.material = "Cork";
      module Geometry.Operations.SetProperty wrapNamed;
      wrapNamed.solid = wrap.solid; wrapNamed.name = "Name"; wrapNamed.value = "Bar tape";
      append wrapNamed.solid to parts;
      // bar-end plug: a 15 mm stem pushed into the bar's 20.2 mm bore and a 3 mm cap over the tape's end
      let Real ex = (-0.02 m - inputs.reach * 0.9) / 1 m;
      let Real ez = (inputs.drop * 0.8 - inputs.drop) / 1 m;
      module Collections.Math.SquareRootReal along;
      along.value = ex * ex + ez * ez;
      module Geometry.Points.PointXYZ plugIn;
      plugIn.x = -0.02 m - 0.015 m * ex / along.root; plugIn.y = s * w; plugIn.z = 0 m - inputs.drop - 0.015 m * ez / along.root;
      module Geometry.Points.PointXYZ plugFace;
      plugFace.x = -0.02 m + 0.003 m * ex / along.root; plugFace.y = s * w; plugFace.z = 0 m - inputs.drop + 0.003 m * ez / along.root;
      module Geometry.Curves.TwoPointLine stemLine;
      stemLine.startPoint = plugIn.point; stemLine.endPoint = dropEnd.point;
      module Geometry.Solids.Cylinder plugStem;
      plugStem.axis = stemLine.line; plugStem.radius = 0.0101 m;
      module Geometry.Curves.TwoPointLine capLine;
      capLine.startPoint = dropEnd.point; capLine.endPoint = plugFace.point;
      module Geometry.Solids.Cylinder plugCap;
      plugCap.axis = capLine.line; plugCap.radius = 0.0144 m;
      module Geometry.Boolean.BooleanUnion plugBody;
      plugBody.target = plugStem.solid; plugBody.tool = plugCap.solid;
      module Geometry.Operations.AssignMaterial plug;
      plug.solid = plugBody.solid; plug.material = "Polypropylene";
      append plug.solid to parts;
    }
  }
}
