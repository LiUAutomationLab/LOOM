MT FuselageRing {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A flat ring plate across the x axis at a station, made of two half-ring solids (a ring with a hole is not one simple polygon). The ring is centred at (station, centerY, centerZ), reaches out to radius and is frameDepth deep; with frameDepth close to radius it is a disk. The plate is frameThickness thick and centred on the station."; }
  methodSignature {
    value Length station source configuration.station;
    value Length centerY source configuration.centerY;
    value Length centerZ source configuration.centerZ;
    value Length radius source configuration.radius;
    value Length frameDepth source configuration.frameDepth;
    value Length frameThickness source configuration.frameThickness;
    value Integer segments source configuration.segments;
    output Solid upperPlate source algorithm.upperPlate.solid;
    output Solid lowerPlate source algorithm.lowerPlate.solid;
  }
  configuration {
    parameter Length station default 0 m;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
    parameter Length radius domain [0.05 m,10 m] default 1.5 m;
    parameter Length frameDepth domain [0.005 m,10 m] default 0.1 m;
    parameter Length frameThickness domain [0.002 m,0.2 m] default 0.03 m;
    parameter Integer segments domain [4,63] default 16;
  }
  algorithm {
    check inputs.frameDepth < inputs.radius;
    let Length innerRadius = inputs.radius - inputs.frameDepth;
    let Length x0 = inputs.station - inputs.frameThickness / 2;
    module Geometry.Profiles.AnnularSectorProfile upperRing;
    module Geometry.Profiles.AnnularSectorProfile lowerRing;
    module Geometry.Points.PointXYZ origin;
    module Geometry.Planes.PlaneThroughPointNormal ringPlane;
    module Geometry.Solids.ExtrudeClosedProfile upperPlate;
    module Geometry.Solids.ExtrudeClosedProfile lowerPlate;
    upperRing.centerX = x0; upperRing.centerY = inputs.centerY; upperRing.centerZ = inputs.centerZ;
    upperRing.innerRadius = innerRadius; upperRing.outerRadius = inputs.radius;
    upperRing.startAngle = 0 deg; upperRing.endAngle = 180 deg; upperRing.segments = inputs.segments;
    lowerRing.centerX = x0; lowerRing.centerY = inputs.centerY; lowerRing.centerZ = inputs.centerZ;
    lowerRing.innerRadius = innerRadius; lowerRing.outerRadius = inputs.radius;
    lowerRing.startAngle = 180 deg; lowerRing.endAngle = 360 deg; lowerRing.segments = inputs.segments;
    origin.x = x0; origin.y = inputs.centerY; origin.z = inputs.centerZ;
    ringPlane.point = origin.point; ringPlane.nx = 1; ringPlane.ny = 0; ringPlane.nz = 0;
    upperPlate.profile = upperRing.profile; upperPlate.plane = ringPlane.plane; upperPlate.distance = inputs.frameThickness;
    lowerPlate.profile = lowerRing.profile; lowerPlate.plane = ringPlane.plane; lowerPlate.distance = inputs.frameThickness;
  }
}
