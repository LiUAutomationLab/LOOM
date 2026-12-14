MT InsertPointCloud {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Reads a point cloud kept inside the model library (.xyz, .csv, .txt, .pts or .asc, or the vertices of a .ply file; x y z on each line, separated by spaces, commas or semicolons; headers and extra columns are skipped) and fits a smooth surface through it; count is how many points the file held. maxPoints fits through at most that many, taken evenly through the file (0: all); filter outliers drops stray points (whose nearest neighbours are much further off than the cloud's usual spacing); origin centre or base moves the cloud's box middle or bottom middle to the origin."; useWhen "Use it to display raw coordinate data from a text file as a point cloud, not to fit a surface or show a mesh."; }
  methodSignature {
    values configuration;
    output Surface surface;
    output Integer count;
  }
  configuration {
    parameter String path required;
    parameter String unit domain ["m", "mm", "cm", "in", "ft"] default "mm";
    parameter Length tolerance domain [0.000000001 m,0.01 m] default 0.01 mm;
    parameter Integer maxPoints domain [0,10000000] default 0;
    parameter String filter domain ["none", "outliers"] default "none";
    parameter String origin domain ["file", "centre", "base"] default "file";
    parameter Real pointSize domain [0,64] default 0;
    parameter String colourBy domain ["file", "single", "height"] default "single";
    parameter String pointColour default "#0088ff";
    parameter String highColour default "#ff8800";
    parameter Length heightMin default 0 m;
    parameter Length heightMax default 0 m;
  }
  algorithm {
    operation insertPointCloud;
  }
}
