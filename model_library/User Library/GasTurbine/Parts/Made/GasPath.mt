MT GasPath {
  // Written by tools/models/gas_turbine_path.py --mt from the cycle and mean-line calculation. Change the calculation, not this file.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "The gas path of the GasTurbine: for every blade row its axial place, chord, count, annulus and velocity triangle at the mean radius. One table, read by the discs, blades, vanes and casings, so they always fit each other. Machine axis X, x = 0 at the front flange of the compressor casing, flow along +X."; useWhen "Use it in any part of the GasTurbine that follows the gas path."; }

  outputs {
    output List<Length> compressorGapX source steps.compressorGapX;
    output List<Length> compressorHub source steps.compressorHub;
    output List<Length> compressorTip source steps.compressorTip;
    output List<Length> rotorX source steps.rotorX;
    output List<Length> rotorChord source steps.rotorChord;
    output List<Integer> rotorCount source steps.rotorCount;
    output List<Length> statorX source steps.statorX;
    output List<Length> statorChord source steps.statorChord;
    output List<Integer> statorCount source steps.statorCount;
    output List<Length> compressorMean source steps.compressorMean;
    output List<Real> compressorSpeed source steps.compressorSpeed;
    output List<Real> compressorSwirl1 source steps.compressorSwirl1;
    output List<Real> compressorSwirl2 source steps.compressorSwirl2;
    output List<Real> compressorSwirl3 source steps.compressorSwirl3;
    output List<Length> turbineGapX source steps.turbineGapX;
    output List<Length> turbineHub source steps.turbineHub;
    output List<Length> turbineTip source steps.turbineTip;
    output List<Length> vaneX source steps.vaneX;
    output List<Length> vaneChord source steps.vaneChord;
    output List<Integer> vaneCount source steps.vaneCount;
    output List<Length> bladeX source steps.bladeX;
    output List<Length> bladeChord source steps.bladeChord;
    output List<Integer> bladeCount source steps.bladeCount;
    output List<Length> turbineMean source steps.turbineMean;
    output List<Real> turbineSpeed source steps.turbineSpeed;
    output List<Real> turbineSwirl1 source steps.turbineSwirl1;
    output List<Real> turbineSwirl2 source steps.turbineSwirl2;
    output List<Real> turbineSwirl3 source steps.turbineSwirl3;
  }

  steps {
    // axial place of the gap before rotor 1, after rotor 1, after stator 1, after rotor 2 ...
    let List<Length> compressorGapX = [219.50 mm, 328.86 mm, 435.28 mm, 526.59 mm, 610.91 mm, 686.78 mm, 756.42 mm, 820.02 mm, 878.66 mm, 933.47 mm, 984.62 mm, 1033.16 mm, 1078.53 mm, 1122.15 mm, 1162.99 mm, 1202.67 mm, 1239.90 mm, 1276.40 mm, 1310.71 mm, 1344.61 mm, 1376.52 mm, 1409.75 mm, 1441.04 mm, 1473.98 mm, 1505.01 mm, 1537.66 mm, 1568.42 mm, 1600.77 mm, 1632.76 mm];
    // hub radius of the annulus at those gaps
    let List<Length> compressorHub = [297.14 mm, 309.07 mm, 322.53 mm, 334.25 mm, 345.09 mm, 354.45 mm, 363.01 mm, 370.45 mm, 377.28 mm, 383.25 mm, 388.78 mm, 393.74 mm, 398.35 mm, 402.56 mm, 406.49 mm, 410.15 mm, 413.57 mm, 416.81 mm, 419.84 mm, 422.75 mm, 425.48 mm, 428.13 mm, 430.59 mm, 433.02 mm, 435.29 mm, 437.54 mm, 439.65 mm, 440.22 mm, 440.51 mm];
    // casing radius of the annulus at those gaps
    let List<Length> compressorTip = [550.86 mm, 541.30 mm, 530.53 mm, 521.50 mm, 513.18 mm, 506.53 mm, 500.49 mm, 495.75 mm, 491.45 mm, 488.16 mm, 485.15 mm, 482.87 mm, 480.79 mm, 479.24 mm, 477.85 mm, 476.86 mm, 475.97 mm, 475.40 mm, 474.90 mm, 474.66 mm, 474.47 mm, 474.51 mm, 474.58 mm, 474.84 mm, 475.11 mm, 475.55 mm, 475.98 mm, 475.78 mm, 475.49 mm];
    // middle of each compressor rotor row
    let List<Length> rotorX = [278.18 mm, 481.31 mm, 649.39 mm, 788.55 mm, 906.07 mm, 1008.89 mm, 1100.34 mm, 1182.83 mm, 1258.15 mm, 1327.66 mm, 1393.13 mm, 1457.51 mm, 1521.34 mm, 1584.60 mm];
    // its axial chord
    let List<Length> rotorChord = [87.37 mm, 78.07 mm, 64.47 mm, 53.95 mm, 45.82 mm, 39.54 mm, 34.61 mm, 30.68 mm, 27.50 mm, 24.90 mm, 24.23 mm, 23.94 mm, 23.65 mm, 23.35 mm];
    // its number of blades
    let List<Integer> rotorCount = [29, 31, 41, 47, 53, 61, 71, 79, 89, 97, 101, 101, 101, 101];
    // middle of each compressor stator row
    let List<Length> statorX = [382.07 mm, 568.75 mm, 721.60 mm, 849.34 mm, 959.05 mm, 1055.85 mm, 1142.57 mm, 1221.29 mm, 1293.56 mm, 1360.56 mm, 1425.39 mm, 1489.50 mm, 1553.04 mm, 1616.01 mm];
    // its axial chord
    let List<Length> statorChord = [92.45 mm, 71.83 mm, 59.32 mm, 49.63 mm, 42.15 mm, 36.37 mm, 31.84 mm, 28.23 mm, 25.30 mm, 22.91 mm, 22.29 mm, 22.03 mm, 21.76 mm, 21.48 mm];
    // its number of vanes
    let List<Integer> statorCount = [32, 36, 48, 52, 60, 72, 84, 96, 104, 112, 112, 112, 112, 112];
    // mean radius of each stage
    let List<Length> compressorMean = [424.00 mm, 426.62 mm, 429.23 mm, 431.85 mm, 434.46 mm, 437.08 mm, 439.69 mm, 442.31 mm, 444.92 mm, 447.54 mm, 450.15 mm, 452.77 mm, 455.38 mm, 458.00 mm];
    // blade speed over axial velocity at the mean radius
    let List<Real> compressorSpeed = [1.7038, 1.7376, 1.7723, 1.8081, 1.8448, 1.8826, 1.9215, 1.9616, 2.0028, 2.0453, 2.0892, 2.1344, 2.1810, 2.2292];
    // swirl over axial velocity before each rotor
    let List<Real> compressorSwirl1 = [0.4134, 0.5566, 0.5587, 0.5669, 0.5817, 0.5977, 0.6142, 0.6312, 0.6487, 0.6666, 0.6923, 0.7187, 0.7458, 0.7737];
    // swirl after each rotor
    let List<Real> compressorSwirl2 = [0.9997, 1.1809, 1.2136, 1.2411, 1.2632, 1.2849, 1.3073, 1.3304, 1.3541, 1.3787, 1.3968, 1.4157, 1.4352, 1.4555];
    // swirl after each stator (the last one straightens the flow)
    let List<Real> compressorSwirl3 = [0.5566, 0.5587, 0.5669, 0.5817, 0.5977, 0.6142, 0.6312, 0.6487, 0.6666, 0.6923, 0.7187, 0.7458, 0.7737, 0.0000];
    // axial place of the gap before vane 1, after vane 1, after blade 1, after vane 2 ...
    let List<Length> turbineGapX = [2675.76 mm, 2774.90 mm, 2863.01 mm, 2961.49 mm, 3049.40 mm, 3157.61 mm, 3257.89 mm, 3391.03 mm, 3510.43 mm];
    // hub radius of the annulus at those gaps
    let List<Length> turbineHub = [560.01 mm, 558.80 mm, 552.02 mm, 549.13 mm, 546.13 mm, 539.93 mm, 533.42 mm, 519.85 mm, 508.90 mm];
    // casing radius of the annulus at those gaps
    let List<Length> turbineTip = [619.99 mm, 621.20 mm, 629.79 mm, 645.43 mm, 660.19 mm, 683.16 mm, 705.48 mm, 741.80 mm, 771.10 mm];
    // middle of each turbine vane row
    let List<Length> vaneX = [2723.33 mm, 2911.75 mm, 3102.50 mm, 3322.96 mm];
    // its axial chord
    let List<Length> vaneChord = [75.14 mm, 69.48 mm, 76.22 mm, 96.14 mm];
    // its number of vanes
    let List<Integer> vaneCount = [36, 40, 38, 30];
    // middle of each turbine blade row
    let List<Length> bladeX = [2818.96 mm, 3005.45 mm, 3207.75 mm, 3454.73 mm];
    // its axial chord
    let List<Length> bladeChord = [60.11 mm, 57.90 mm, 66.27 mm, 87.40 mm];
    // its number of blades
    let List<Integer> bladeCount = [67, 67, 59, 43];
    // mean radius of each stage
    let List<Length> turbineMean = [590.00 mm, 602.00 mm, 618.00 mm, 640.00 mm];
    // blade speed over axial velocity at the mean radius
    let List<Real> turbineSpeed = [2.3810, 1.9231, 1.5385, 1.2500];
    // swirl before each vane row
    let List<Real> turbineSwirl1 = [0.0000, -0.2844, -0.1980, -0.0872];
    // swirl after each vane row
    let List<Real> turbineSwirl2 = [3.3321, 2.5057, 1.8103, 1.2808];
    // swirl after each blade row
    let List<Real> turbineSwirl3 = [-0.2844, -0.1980, -0.0872, 0.0192];
  }
}
