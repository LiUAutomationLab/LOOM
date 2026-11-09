MT CrossSectionGenerator {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Transforms any supplied closed profile into a positioned and scaled cross-section.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Profile profile cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    input Real scaleX source configuration.scaleX;
    input Real scaleY source configuration.scaleY;
    input Length offsetX source configuration.offsetX;
    input Length offsetY source configuration.offsetY;
    input Length offsetZ source configuration.offsetZ;
    input Angle rotation source configuration.rotation;
    output Profile crossSection;
    output Plane transformedPlane;
  }

  configuration {
    parameter Real scaleX domain [0.001, 1000] default 1;
    parameter Real scaleY domain [0.001, 1000] default 1;
    parameter Length offsetX domain [-1000 m, 1000 m] default 0 m;
    parameter Length offsetY domain [-1000 m, 1000 m] default 0 m;
    parameter Length offsetZ domain [-1000 m, 1000 m] default 0 m;
    parameter Angle rotation domain [-360 deg, 360 deg] default 0 deg;
  }

  algorithm {
    operation transformProfile;
    arguments {
      profile = inputs.profile;
      plane = inputs.plane;
      scaleX = inputs.scaleX;
      scaleY = inputs.scaleY;
      rotation = inputs.rotation;
      offset = [inputs.offsetX, inputs.offsetY, inputs.offsetZ];
      anchor = profileAnchor(inputs.profile);
    }
  }

}

