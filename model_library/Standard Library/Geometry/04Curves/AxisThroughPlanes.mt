MT AxisThroughPlanes {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The line where two planes meet, length long and centred on the point of it nearest to the first plane origin. Parallel planes are refused."; useWhen "Use it to get the line where two planes meet, for example to define a construction axis from two reference planes."; }
  methodSignature {
    values configuration;
    output Line axis;
  }
  configuration {
    parameter Plane planeA required;
    parameter Plane planeB required;
    parameter Length length domain [0.000001 m,1000 m] default 100 mm;
  }
  algorithm {
    operation axisThroughPlanes;
  }
}
