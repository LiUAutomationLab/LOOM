MT StraightWallSolid {
  descriptor { version "0.10"; usage Instance; }
  naturalLanguage { summary "Independent solid wall: MT-defined footprint, capped normal extrusion, axis and twelve-edge skeleton."; }
  configuration {
    parameter Length length domain [0.001 m,1000 m] default 5 m;
    parameter Length thickness domain [0.001 m,1000 m] default 0.27 m;
    parameter Length height domain [0.001 m,1000 m] default 2 m;
    parameter Length profileCenterX domain [-1000 m,1000 m] default 2.5 m;
    parameter Length profileCenterY domain [-1000 m,1000 m] default 0.135 m;
    parameter Length axisLength domain [0.001 m,1000 m] default 5 m;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    module old.StraightWallSolid.library.Wall wall {
      length = configuration.length; thickness = configuration.thickness; height = configuration.height;
      profileCenterX = configuration.profileCenterX; profileCenterY = configuration.profileCenterY;
      axisLength = configuration.axisLength;
    };
  }
}
