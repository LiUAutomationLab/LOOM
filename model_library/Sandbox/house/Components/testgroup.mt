MT testgroup {
  naturalLanguage { summary "Reusable extracted geometry."; }
  descriptor { version "0.4"; usage Template; }
  methodSignature {
    input Point input_rib1_base_left cardinality [1, 1];
    input Point input_rib1_base_right cardinality [1, 1];
    input Point input_rib1_top_left cardinality [1, 1];
    input Point input_rib1_top_right cardinality [1, 1];
    input Point input_rib2_base_left cardinality [1, 1];
    input Point input_rib2_base_right cardinality [1, 1];
    input Point input_rib2_top_left cardinality [1, 1];
    input Point input_rib2_top_right cardinality [1, 1];
    output GeometryCollection classGeometry;
    expose Line rail1_base_left source geometryObjects.rail1_baseLeft;
    expose Line rail1_base_right source geometryObjects.rail1_baseRight;
    expose Line rail1_top_left source geometryObjects.rail1_topLeft;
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
    object Line rail1_baseLeft {
       label "Rail1 Base Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail1_baseRight {
       label "Rail1 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail1_topRight {
       label "Rail1 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail1_topLeft {
       label "Rail1 Top Left"; origin Derived; state Resolved; frame world;
    }
    object Point input_rib1_base_left { origin Provided; state Placeholder; }
    object Point input_rib1_base_right { origin Provided; state Placeholder; }
    object Point input_rib1_top_right { origin Provided; state Placeholder; }
    object Point input_rib1_top_left { origin Provided; state Placeholder; }
    object Point input_rib2_base_left { origin Provided; state Placeholder; }
    object Point input_rib2_base_right { origin Provided; state Placeholder; }
    object Point input_rib2_top_right { origin Provided; state Placeholder; }
    object Point input_rib2_top_left { origin Provided; state Placeholder; }
    relationships {
    }
  
    object GeometricAssembly classGeometry { origin Derived; state Resolved; members [rail1_baseLeft, rail1_baseRight, rail1_topLeft, rail1_topRight]; }

    output GeometryCollection classGeometry { realization auto; }

  }
  geometryMethods {

    geometryObjects.rail1_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib1_base_left;
      endPoint = geometryObjects.input_rib2_base_left;
    };
    geometryObjects.rail1_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib1_base_right;
      endPoint = geometryObjects.input_rib2_base_right;
    };
    geometryObjects.rail1_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib1_top_right;
      endPoint = geometryObjects.input_rib2_top_right;
    };
    geometryObjects.rail1_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib1_top_left;
      endPoint = geometryObjects.input_rib2_top_left;
    };
    operation compositePointLine;

  }
  annotation {

    diagram {
    
      place rail1_baseLeft x 80 y 80;
      place rail1_baseRight x 80 y 260;
      place rail1_topLeft x 80 y 620;
      place rail1_topRight x 80 y 440;
    }

  }
}
