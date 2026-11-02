MT SplineInputInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries spline points plus optional first- and last-point tangency definitions.";
    concepts {
      Interfaces.GeometryInterface;
      Geometry.SplineCurve;
    }
  }

  contract {
    interface SplineInput contract {
      field PointCollection points placeholder points(
      point3D(0 m, 0 m, 0 m),
      point3D(0.5 m, 0.2 m, 0 m),
      point3D(1 m, 0 m, 0 m)
      );
      field Plane startTangencyPlane optional placeholder standardPlane(XY);
      field Real startTangencyStrength optional placeholder 0;
      field Real startTangentX optional placeholder 1;
      field Real startTangentY optional placeholder 0;
      field Real startTangentZ optional placeholder 0;
      field Plane endTangencyPlane optional placeholder standardPlane(XY);
      field Real endTangencyStrength optional placeholder 0;
      field Real endTangentX optional placeholder 1;
      field Real endTangentY optional placeholder 0;
      field Real endTangentZ optional placeholder 0;
    }
  }

}

