MT RailGroup {
  naturalLanguage { summary "Reusable extracted geometry."; }
  descriptor { version "0.4"; usage Template; }
  methodSignature {
    input Point input_rib0_base_left cardinality [1, 1];
    input Point input_rib0_base_right cardinality [1, 1];
    input Point input_rib0_top_left cardinality [1, 1];
    input Point input_rib0_top_right cardinality [1, 1];
    input Point input_rib1_base_left cardinality [1, 1];
    input Point input_rib1_base_right cardinality [1, 1];
    input Point input_rib1_top_left cardinality [1, 1];
    input Point input_rib1_top_right cardinality [1, 1];
    output GeometryCollection classGeometry;
    expose Line rail0_base_left source geometryObjects.rail0_baseLeft;
    expose Line rail0_base_right source geometryObjects.rail0_baseRight;
    expose Line rail0_top_left source geometryObjects.rail0_topLeft;
    expose Line rail0_top_right source geometryObjects.rail0_topRight;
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
    object Line rail0_baseLeft {
       label "Rail0 Base Left"; origin Derived; state Resolved; frame world;
    }
    object Line rail0_baseRight {
       label "Rail0 Base Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail0_topRight {
       label "Rail0 Top Right"; origin Derived; state Resolved; frame world;
    }
    object Line rail0_topLeft {
       label "Rail0 Top Left"; origin Derived; state Resolved; frame world;
    }
    object Point input_rib0_base_left { origin Provided; state Placeholder; }
    object Point input_rib0_base_right { origin Provided; state Placeholder; }
    object Point input_rib0_top_right { origin Provided; state Placeholder; }
    object Point input_rib0_top_left { origin Provided; state Placeholder; }
    object Point input_rib1_base_left { origin Provided; state Placeholder; }
    object Point input_rib1_base_right { origin Provided; state Placeholder; }
    object Point input_rib1_top_right { origin Provided; state Placeholder; }
    object Point input_rib1_top_left { origin Provided; state Placeholder; }
    relationships {
    }
  
    object GeometricAssembly classGeometry { origin Derived; state Resolved; members [rail0_baseLeft, rail0_baseRight, rail0_topLeft, rail0_topRight]; }

    output GeometryCollection classGeometry { realization auto; }

  }
  geometryMethods {

    geometryObjects.rail0_baseLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib0_base_left;
      endPoint = geometryObjects.input_rib1_base_left;
    };
    geometryObjects.rail0_baseRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib0_base_right;
      endPoint = geometryObjects.input_rib1_base_right;
    };
    geometryObjects.rail0_topRight = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib0_top_right;
      endPoint = geometryObjects.input_rib1_top_right;
    };
    geometryObjects.rail0_topLeft = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.input_rib0_top_left;
      endPoint = geometryObjects.input_rib1_top_left;
    };
    operation compositePointLine;

  }
  annotation {

    diagram {
    
      place geometry_class_geometry x 80 y 720;
      place geometry_input_rib0_base_left x 380 y 240;
      place geometry_input_rib0_base_right x 680 y 240;
      place geometry_input_rib0_top_left x 380 y 400;
      place geometry_input_rib0_top_right x 80 y 400;
      place geometry_input_rib1_base_left x 680 y 400;
      place geometry_input_rib1_base_right x 80 y 560;
      place geometry_input_rib1_top_left x 680 y 560;
      place geometry_input_rib1_top_right x 380 y 560;
      place geometry_rail0_base_left x 80 y 80;
      place geometry_rail0_base_right x 380 y 80;
      place geometry_rail0_top_left x 80 y 240;
      place geometry_rail0_top_right x 680 y 80;
    }

  }
}
