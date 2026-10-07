MT dsa {
  naturalLanguage { summary "Reusable extracted geometry."; }
  descriptor { version "0.4"; usage Template; }
  methodSignature {
    input Point input_rib1_base_right cardinality [1, 1];
    input Point input_rib1_top_right cardinality [1, 1];
    input Point input_rib2_base_right cardinality [1, 1];
    input Point input_rib2_top_right cardinality [1, 1];
    output GeometryCollection classGeometry;
    expose Line rail1_base_right source geometryObjects.rail1_baseRight;
    expose Line rail1_top_right source geometryObjects.rail1_topRight;
  }
  configuration {

  
  }
  geometryObjects {

    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    object Line rail1_baseRight {
       label "Rail1 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail1_topRight {
       label "Rail1 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Point input_rib1_base_right { origin Provided; state Placeholder; }
    object Point input_rib1_top_right { origin Provided; state Placeholder; }
    object Point input_rib2_base_right { origin Provided; state Placeholder; }
    object Point input_rib2_top_right { origin Provided; state Placeholder; }
    relationships {
    }
  
    object GeometricAssembly classGeometry { origin Derived; state Resolved; members [rail1_baseRight, rail1_topRight]; }

    output GeometryCollection classGeometry { realization auto; }

  }
  geometryMethods {

    geometryObjects.rail1_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib1_base_right;
      endPoint = geometryObjects.input_rib2_base_right;
    };
    geometryObjects.rail1_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib1_top_right;
      endPoint = geometryObjects.input_rib2_top_right;
    };
    operation compositePointLine;

  }
  annotation {

    diagram {
    
      place rail1_baseRight x 80 y 80;
      place rail1_topRight x 80 y 560;
    }

  }
}
