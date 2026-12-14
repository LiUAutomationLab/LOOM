MT SquareRootReal {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Square root of a non-negative Real by fourteen Newton steps, r <- (r + x / r) / 2, from r = (1 + x) / 2. Relative error below 1e-12 for x between 1e-6 and 1e4; exactly 0 for x = 0."; useWhen "Use it to compute the square root of a non-negative real value, such as a distance derived from squared terms."; }
  methodSignature {
    value Real value source configuration.value;
    output Real root source algorithm.root;
  }
  configuration {
    parameter Real value domain [0,10000] default 1;
  }
  algorithm {
    let Real x = inputs.value;
    let Real r0 = (1 + x) / 2;
    let Real r1 = (r0 + x / r0) / 2;
    let Real r2 = (r1 + x / r1) / 2;
    let Real r3 = (r2 + x / r2) / 2;
    let Real r4 = (r3 + x / r3) / 2;
    let Real r5 = (r4 + x / r4) / 2;
    let Real r6 = (r5 + x / r5) / 2;
    let Real r7 = (r6 + x / r6) / 2;
    let Real r8 = (r7 + x / r7) / 2;
    let Real r9 = (r8 + x / r8) / 2;
    let Real r10 = (r9 + x / r9) / 2;
    let Real r11 = (r10 + x / r10) / 2;
    let Real r12 = (r11 + x / r11) / 2;
    let Real r13 = (r12 + x / r12) / 2;
    let Real r14 = (r13 + x / r13) / 2;
    let Real root = if x == 0 then 0 else r14;
  }
}
