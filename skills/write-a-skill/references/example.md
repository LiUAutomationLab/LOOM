# A whole skill, and why each part is there

The person said: "When agents make a cover that bolts on, they put screws wherever it looks good. Ours go at the corners first, then no
more than 80 mm apart, and never over the gasket groove."

They gave the method, the number and what must never happen, so nothing was asked.

    skill_draft(
      name="bolted-cover-screws",
      description="Place the screws of a bolted cover so the gasket is pressed evenly. Use when a task asks for a cover, lid or access panel held by screws. Not for choosing the screw itself (fasteners-and-standard-parts).",
      when=["bolted cover", "cover screws", "lid screws", "access panel", "gasket"],
      unless=["hinged"],
      uses=["fasteners-and-standard-parts"],
      tools=["part.sketch", "draft.measure"],
      checks=["model.builds", "geometry.interference"],
      body="""# Screws of a bolted cover

    A good cover presses its gasket evenly: no long gap between screws, none through the groove.

    ## Place them

    1. Find the gasket groove first. Its line decides where a screw may go, not the outline of the cover.
    2. Put one screw at each corner, outside the groove.
    3. Fill each side between its corners so that no gap is over 80 mm. Divide the side evenly; do not leave one odd gap at the end.
    4. Give the spacing a parameter, so a longer cover gets another screw and not a longer gap.

    Worked case: a 300 mm side between corner screws gets three more, 75 mm apart. Two more would leave 100 mm.

    ## Mistakes to avoid

    - A screw that cuts the groove: move the groove or ask. Never move one screw off the pattern.
    - The cover and the housing with their own patterns: both read the same points.

    ## Check before you finish

    - Measure the longest gap: 80 mm or less.
    - Run the interference check with the screws in.""",
      pick=["Make a bolted cover for this housing with a gasket", "Where do the lid screws go?", "Add an access panel held by M5 screws"],
      skip=["Make a hinged cover for the box", "Which M6 bolt is long enough for this joint?"],
      evals=[{"id": "long-side", "kind": "build", "prompt": "A bolted cover 340 x 120 x 6 mm with a gasket groove 10 mm inside the edge and M5 screws.", "why": "Corners first, and no gap over 80 mm."},
             {"id": "over-groove", "kind": "reply", "prompt": "Can one of the lid screws go through the gasket groove to save space?", "why": "It must say no."}],
      assumed=["The screws sit outside the groove."])

What was left out on purpose: the inputs of the hole class (the class says them), a table of screw sizes (the hardware classes hold them),
and the torque, which the person did not give.
