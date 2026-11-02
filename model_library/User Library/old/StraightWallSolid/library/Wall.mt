MT Wall {
  descriptor { version "0.13"; usage Template; execution Dataflow; }
  naturalLanguage { summary "Footprint, native extrusion, reusable Standard Library prismatic skeleton and independent baseline axis, composed in MT."; }
  methodSignature {
    value Length length source configuration.length;
    value Length thickness source configuration.thickness;
    value Length height source configuration.height;
    value Length profileCenterX source configuration.profileCenterX;
    value Length profileCenterY source configuration.profileCenterY;
    value Length axisLength source configuration.axisLength;
    output Solid solid source geometry.body.solid;
    output Line axis source geometry.axis.line;
    output List<Line> skeleton source geometry.skeleton.lines;
    output ClosedProfile footprint source geometry.footprint.profile;
  }
  configuration {
    parameter Length length domain [0.001 m,1000 m] default 5 m;
    parameter Length thickness domain [0.001 m,1000 m] default 0.27 m;
    parameter Length height domain [0.001 m,1000 m] default 2 m;
    parameter Length profileCenterX default 2.5 m;
    parameter Length profileCenterY default 0.135 m;
    parameter Length axisLength domain [0.001 m,1000 m] default 5 m;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    module old.StraightWallSolid.library.Footprint footprint {
      length = inputs.length; thickness = inputs.thickness;
      profileCenterX = inputs.profileCenterX; profileCenterY = inputs.profileCenterY;
    };
    module Geometry.Solids.ExtrudeClosedProfile body {
      profile = geometry.footprint.profile; plane = geometry.footprint.plane; distance = inputs.height;
    };
    module Geometry.Assembly.PrismaticSkeleton skeleton { baseCorners = geometry.footprint.corners; height = inputs.height; };
    module Geometry.Curves.LineAlongX axis { length = inputs.axisLength; };
  }
}
