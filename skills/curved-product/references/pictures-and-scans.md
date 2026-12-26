# A form from pictures or from a scan

## Pictures

1. Find one size you know in the picture (a battery, a screw, a stated length). Everything is scaled from it. None? Ask for one.
2. Read in this order: the outline from the side, the outline from above, the hard lines, the roundings. Leave small things out until the
   form stands.
3. A photo is taken from near by, so far things look smaller. Trust the middle of the picture, and drawings more than photos.
4. Draw the two outlines as guides and set the sections between them.
5. Look at your model from the same side as the picture and compare the outline at five places. Then say which shapes you read off the
   picture and which you guessed: the side nobody photographed is always a guess.

## A scan

1. It is a mesh with holes and noise. Say what it is good for before you start: the fit to a body matters, the noise does not.
2. Close its holes (Fill holes), then line it up with the planes (Line up mesh), its middle plane on the model's.
3. A blob with no hard lines (a grip, an ear piece, a clay model): fit a SubD body over it (SubD from scan), with more cage faces along
   the direction with more detail. Smooth a noisy scan first (Smooth mesh), or a fine cage follows the noise. Read how far it lies
   from the scan, then change the cage by hand where it misses.
4. Otherwise cut it with a few planes where sections belong, and draw one smooth curve over each cut. Do not follow every bump.
5. Build the form from those curves as any other.
6. Measure how far the form lies from the scan (`surface.distance`), and report the largest place, not just the mean.
