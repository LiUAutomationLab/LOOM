MT CoolingHoles {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Cutting tools for the film and trailing edge holes of a cooled turbine airfoil: rows of round holes spread from lowRadius to highRadius. Each row runs from the camber line at the chord fraction start (inside the hollow) to the one at finish, moved off the camber line by side (+ suction, - pressure). Takes the same velocity triangle as Airfoil, so the rows follow its twist."; useWhen "Use it with a hollow Airfoil (from and to set) for the cooled rows of the GasTurbine."; }
  outputs { output List<Solid> tools source steps.tools; }
  parameters {
    parameter Length x default 0 m;
    parameter Length meanRadius domain [20 mm,3 m] default 590 mm;
    parameter Length axialChord domain [2 mm,1 m] default 60 mm;
    parameter Real bladeSpeed domain [0,5] default 0;
    parameter Real swirlIn domain [-5,5] default 0;
    parameter Real swirlOut domain [-5,5] default 3;
    parameter Length lowRadius domain [20 mm,3 m] default 565 mm;
    parameter Length highRadius domain [20 mm,3 m] default 615 mm;
    parameter List<Real> start default [0.2, 0.2, 0.40, 0.70];
    parameter List<Real> finish default [-0.02, 0.28, 0.46, 1.03];
    parameter List<Length> side default [0 mm, 11 mm, -9 mm, 0 mm];
    parameter List<Integer> many default [8, 8, 8, 10];
    parameter List<Length> diameter default [0.8 mm, 0.8 mm, 0.8 mm, 1 mm];
  }
  steps {
    let List<Solid> tools = [];
    for each row in range(count(inputs.start)) {
      let Real a = inputs.start[row];
      let Real b = inputs.finish[row];
      let Real curveA = a - a * a - 0.16667;
      let Real curveB = b - b * b - 0.16667;
      let Real turnB = 1 - 2 * b;
      let Real sideways = inputs.side[row] / inputs.axialChord;
      let Length c = inputs.axialChord;
      let Length step = (inputs.highRadius - inputs.lowRadius) / inputs.many[row];
      let Length first = inputs.lowRadius + step / 2;
      let Length r = inputs.diameter[row] / 2;
      for each k in range(inputs.many[row]) {
        let Length z = first + step * k;
        let Real ratio = z / inputs.meanRadius;
        let Angle angleIn = atan2(inputs.swirlIn / ratio - inputs.bladeSpeed * ratio, 1);
        let Angle angleOut = atan2(inputs.swirlOut / ratio - inputs.bladeSpeed * ratio, 1);
        let Real lean = tan((angleIn + angleOut) / 2);
        let Real bend = tan((angleIn - angleOut) / 2);
        let Real slope = bend * turnB;
        let Real off = sideways / sqrt((1 + slope * slope) * (1 + lean * lean));
        let Real va = bend * curveA;
        let Real ub = b - 0.5 - off * slope;
        let Real vb = bend * curveB + off;
        let Length px = c * (a - 0.5 - va * lean);
        let Length py = c * ((a - 0.5) * lean + va);
        let Length dx = c * (ub - vb * lean) - px;
        let Length dy = c * (ub * lean + vb) - py;
        let Length long = sqrt(dx * dx + dy * dy);
        module Geometry.Points.PointXYZ from(x: inputs.x + px, y: py, z: z);
        module Geometry.Solids.CylinderAt hole(base: from.point, direction: "vector", dx: dx / long, dy: dy / long, dz: 0, height: long, radius: r);
        append hole.solid to tools;
      }
    }
  }
}
