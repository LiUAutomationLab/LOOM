MT RibFrameCollections {
  descriptor { version "0.9"; usage Instance; }
  naturalLanguage { summary "New variable-count rectangular frame project, independent of the preserved DescriptorReview baseline."; }
  configuration {
    parameter Integer ribCount domain [2,64] default 7;
    parameter Length length domain [0.001 m,1000 m] default 8 m;
    parameter Length width domain [0.001 m,1000 m] default 4 m;
    parameter Length height domain [0.001 m,1000 m] default 3 m;
    parameter Ratio centreY domain [0,1] default 0.5;
    parameter Ratio centreZ domain [0,1] default 0.5;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
    module old.RibFrameCollections.library.Frame frame {
      ribCount = configuration.ribCount; length = configuration.length;
      width = configuration.width; height = configuration.height;
      centreY = configuration.centreY; centreZ = configuration.centreZ;
    };
  }
}
